
"""Manage module — project storage, deploy streaming, drift detection.

D56: Independent top-level Manage page for deploying and continuously
managing Terraform projects.

Storage: local filesystem, projects/<name>/ directory.
SSE: Server-Sent Events for real-time terraform output streaming.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator

_PROJECTS_DIR = Path(os.environ.get("TFGEN_PROJECTS_DIR", "projects"))


def _projects_root() -> Path:
    _PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    return _PROJECTS_DIR


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ProjectMeta:
    name: str
    provider: str
    region: str
    environment: str | None = None
    resource_count: int = 0
    created_at: str = ""
    updated_at: str = ""
    last_deploy: str | None = None
    deploy_status: str = "idle"
    archived: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "provider": self.provider,
            "region": self.region,
            "environment": self.environment,
            "resource_count": self.resource_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_deploy": self.last_deploy,
            "deploy_status": self.deploy_status,
            "archived": self.archived,
        }


def _project_dir(name: str) -> Path:
    return _projects_root() / name


def _meta_path(name: str) -> Path:
    return _project_dir(name) / "meta.json"


def _tf_dir(name: str) -> Path:
    return _project_dir(name) / "tf"


def list_projects() -> list[dict[str, Any]]:
    root = _projects_root()
    projects = []
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        meta_file = d / "meta.json"
        if meta_file.exists():
            try:
                projects.append(json.loads(meta_file.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, OSError):
                continue
    return projects


def get_project(name: str) -> dict[str, Any]:
    meta_file = _meta_path(name)
    if not meta_file.exists():
        raise FileNotFoundError(f"project not found: {name}")
    return json.loads(meta_file.read_text(encoding="utf-8"))


def save_project(name: str, project_data: dict[str, Any]) -> dict[str, Any]:
    pdir = _project_dir(name)
    pdir.mkdir(parents=True, exist_ok=True)
    tfdir = _tf_dir(name)
    tfdir.mkdir(parents=True, exist_ok=True)

    created_at = _now_iso()
    existing = _meta_path(name)
    if existing.exists():
        old = json.loads(existing.read_text(encoding="utf-8"))
        created_at = old.get("created_at", created_at)

    resources = project_data.get("resources", [])
    meta = ProjectMeta(
        name=name,
        provider=project_data.get("provider", ""),
        region=project_data.get("region", ""),
        environment=project_data.get("environment"),
        resource_count=len(resources),
        created_at=created_at,
        updated_at=_now_iso(),
    )
    meta_dict = meta.to_dict()
    _meta_path(name).write_text(json.dumps(meta_dict, indent=2), encoding="utf-8")
    (pdir / "project.json").write_text(json.dumps(project_data, indent=2), encoding="utf-8")
    return meta_dict


def delete_project(name: str) -> None:
    pdir = _project_dir(name)
    if pdir.exists():
        shutil.rmtree(pdir)


def archive_project(name: str) -> dict[str, Any]:
    meta_file = _meta_path(name)
    if not meta_file.exists():
        raise FileNotFoundError(f"project not found: {name}")
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    meta["archived"] = True
    meta["updated_at"] = _now_iso()
    meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def store_tf_files(name: str, files: list[dict[str, str]]) -> None:
    tfdir = _tf_dir(name)
    tfdir.mkdir(parents=True, exist_ok=True)
    for f in tfdir.glob("*.tf"):
        f.unlink()
    for f in tfdir.glob("*.tfvars*"):
        f.unlink()
    for f in files:
        fname = Path(f["path"]).name
        (tfdir / fname).write_text(f["content"], encoding="utf-8")


def get_tf_files(name: str) -> list[dict[str, str]]:
    tfdir = _tf_dir(name)
    if not tfdir.exists():
        return []
    files = []
    for f in sorted(tfdir.iterdir()):
        if f.is_file():
            files.append({"path": f.name, "content": f.read_text(encoding="utf-8")})
    return files


def _history_path(name: str) -> Path:
    return _project_dir(name) / "history.json"


def add_history_entry(name: str, action: str, status: str, output: str = "", duration_ms: int = 0) -> dict[str, Any]:
    hp = _history_path(name)
    history = []
    if hp.exists():
        try:
            history = json.loads(hp.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            history = []
    entry = {"action": action, "status": status, "output": output[-4000:], "duration_ms": duration_ms, "timestamp": _now_iso()}
    history.append(entry)
    history = history[-50:]
    hp.write_text(json.dumps(history, indent=2), encoding="utf-8")
    return entry


def get_history(name: str) -> list[dict[str, Any]]:
    hp = _history_path(name)
    if not hp.exists():
        return []
    try:
        return json.loads(hp.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _update_deploy_status(name: str, status: str) -> None:
    meta_file = _meta_path(name)
    if not meta_file.exists():
        return
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    meta["deploy_status"] = status
    if status in ("success", "failed"):
        meta["last_deploy"] = _now_iso()
    meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")


def find_terraform() -> str | None:
    p = os.environ.get("TFGEN_TERRAFORM_PATH")
    if p and Path(p).exists():
        return p
    for candidate in [Path(".tools/terraform/terraform.exe"), Path(".tools/terraform/terraform")]:
        if candidate.exists():
            return str(candidate)
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "tfgen-tools" / "terraform"
    for exe in [local / "terraform.exe", local / "terraform"]:
        if exe.exists():
            return str(exe)
    return shutil.which("terraform")


async def _run_terraform(action: str, workdir: str, env: dict[str, str]) -> AsyncGenerator[dict[str, Any], None]:
    tf_bin = find_terraform()
    if not tf_bin:
        yield {"type": "error", "data": "terraform binary not found"}
        yield {"type": "done", "data": "failed"}
        return

    if action == "plan":
        cmd = [tf_bin, "plan", "-detailed-exitcode", "-no-color"]
    elif action == "apply":
        cmd = [tf_bin, "apply", "-auto-approve", "-no-color"]
    elif action == "destroy":
        cmd = [tf_bin, "destroy", "-auto-approve", "-no-color"]
    elif action == "init":
        cmd = [tf_bin, "init", "-backend=false", "-no-color"]
    else:
        yield {"type": "error", "data": f"unknown action: {action}"}
        yield {"type": "done", "data": "failed"}
        return

    yield {"type": "status", "data": f"running: {' '.join(cmd)}"}

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, cwd=workdir, env=env
        )
    except Exception as exc:
        yield {"type": "error", "data": f"failed to start: {exc}"}
        yield {"type": "done", "data": "failed"}
        return

    start_time = time.time()

    async def read_stream(stream: Any) -> list[str]:
        lines = []
        while True:
            line = await stream.readline()
            if not line:
                break
            lines.append(line.decode("utf-8", errors="replace").rstrip())
        return lines

    stdout_lines, stderr_lines = await asyncio.gather(read_stream(proc.stdout), read_stream(proc.stderr))

    for line in stdout_lines:
        yield {"type": "stdout", "data": line}
    for line in stderr_lines:
        yield {"type": "stderr", "data": line}

    exit_code = await proc.wait()
    duration_ms = int((time.time() - start_time) * 1000)

    if action == "plan" and exit_code == 2:
        yield {"type": "status", "data": "drift detected (exit code 2)"}
        yield {"type": "done", "data": "drift", "exit_code": exit_code, "duration_ms": duration_ms}
    elif exit_code == 0:
        yield {"type": "status", "data": "success"}
        yield {"type": "done", "data": "success", "exit_code": exit_code, "duration_ms": duration_ms}
    else:
        yield {"type": "status", "data": f"failed (exit code {exit_code})"}
        yield {"type": "done", "data": "failed", "exit_code": exit_code, "duration_ms": duration_ms}


async def deploy_stream(project_name: str, action: str) -> AsyncGenerator[dict[str, Any], None]:
    tfdir = _tf_dir(project_name)
    if not tfdir.exists() or not any(tfdir.glob("*.tf")):
        yield {"type": "error", "data": "no .tf files found for project"}
        yield {"type": "done", "data": "failed"}
        return

    _update_deploy_status(project_name, "running")
    env = dict(os.environ)
    env.setdefault("TF_LOG", "")

    if action in ("plan", "apply", "destroy"):
        yield {"type": "status", "data": "running terraform init..."}
        async for event in _run_terraform("init", str(tfdir), env):
            yield event
            if event.get("type") == "done" and event.get("data") == "failed":
                _update_deploy_status(project_name, "failed")
                add_history_entry(project_name, action, "failed", "init failed")
                return

    yield {"type": "status", "data": f"running terraform {action}..."}
    output_lines: list[str] = []
    final_status = "failed"

    async for event in _run_terraform(action, str(tfdir), env):
        yield event
        if event.get("type") in ("stdout", "stderr"):
            output_lines.append(event["data"])
        elif event.get("type") == "done":
            final_status = event.get("data", "failed")

    _update_deploy_status(project_name, final_status)
    add_history_entry(project_name, action, final_status, "\n".join(output_lines))


async def detect_drift(project_name: str) -> dict[str, Any]:
    tfdir = _tf_dir(project_name)
    if not tfdir.exists() or not any(tfdir.glob("*.tf")):
        return {"drifted": False, "output": "no .tf files", "exit_code": -1}

    tf_bin = find_terraform()
    if not tf_bin:
        return {"drifted": False, "output": "terraform not found", "exit_code": -1}

    env = dict(os.environ)
    init_proc = await asyncio.create_subprocess_exec(
        tf_bin, "init", "-backend=false", "-no-color",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, cwd=str(tfdir), env=env,
    )
    await init_proc.wait()

    plan_proc = await asyncio.create_subprocess_exec(
        tf_bin, "plan", "-detailed-exitcode", "-no-color",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, cwd=str(tfdir), env=env,
    )
    stdout, stderr = await plan_proc.communicate()
    output = stdout.decode("utf-8", errors="replace")
    err_output = stderr.decode("utf-8", errors="replace")
    exit_code = plan_proc.returncode

    full_output = output + ("\n" + err_output if err_output else "")
    return {"drifted": exit_code == 2, "output": full_output[-4000:], "exit_code": exit_code}


async def get_outputs(project_name: str) -> dict[str, Any]:
    """Run `terraform output -json` and return the output variables."""
    tfdir = _tf_dir(project_name)
    if not tfdir.exists() or not any(tfdir.glob("*.tf")):
        return {"outputs": {}, "error": "no .tf files"}

    tf_bin = find_terraform()
    if not tf_bin:
        return {"outputs": {}, "error": "terraform not found"}

    env = dict(os.environ)
    proc = await asyncio.create_subprocess_exec(
        tf_bin, "output", "-json", "-no-color",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, cwd=str(tfdir), env=env,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        err = stderr.decode("utf-8", errors="replace").strip()
        return {"outputs": {}, "error": err or f"exit code {proc.returncode}"}

    try:
        raw = json.loads(stdout.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return {"outputs": {}, "error": "failed to parse output JSON"}

    # Flatten: terraform output -json returns {key: {value: ..., type: ..., sensitive: ...}}
    outputs: list[dict[str, Any]] = []
    for key, info in raw.items():
        outputs.append({
            "name": key,
            "value": str(info.get("value", "")) if not info.get("sensitive") else "(sensitive)",
            "type": str(info.get("type", "")),
            "sensitive": bool(info.get("sensitive", False)),
        })
    return {"outputs": outputs, "error": None}


def get_resource_status(project_name: str) -> list[dict[str, Any]]:
    pdir = _project_dir(project_name)
    project_file = pdir / "project.json"
    if not project_file.exists():
        return []
    try:
        project = json.loads(project_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []

    resources = project.get("resources", [])
    meta = {}
    meta_file = _meta_path(project_name)
    if meta_file.exists():
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
    deploy_status = meta.get("deploy_status", "idle")

    return [
        {"type": r.get("type", ""), "name": r.get("name", ""), "status": deploy_status if deploy_status != "idle" else "not_deployed", "drifted": False}
        for r in resources
    ]


def get_metrics() -> dict[str, Any]:
    projects = list_projects()
    active = [p for p in projects if not p.get("archived")]
    archived = [p for p in projects if p.get("archived")]

    type_counts: dict[str, int] = {}
    status_counts = {"idle": 0, "running": 0, "success": 0, "failed": 0}
    provider_counts: dict[str, int] = {}

    for p in active:
        provider = p.get("provider", "unknown")
        provider_counts[provider] = provider_counts.get(provider, 0) + 1
        status = p.get("deploy_status", "idle")
        status_counts[status] = status_counts.get(status, 0) + 1
        pdir = _project_dir(p["name"])
        pf = pdir / "project.json"
        if pf.exists():
            try:
                proj = json.loads(pf.read_text(encoding="utf-8"))
                for r in proj.get("resources", []):
                    rtype = r.get("type", "unknown")
                    type_counts[rtype] = type_counts.get(rtype, 0) + 1
            except (json.JSONDecodeError, OSError):
                pass

    return {
        "total_projects": len(projects),
        "active_projects": len(active),
        "archived_projects": len(archived),
        "total_resources": sum(type_counts.values()),
        "type_distribution": type_counts,
        "status_distribution": status_counts,
        "provider_distribution": provider_counts,
    }
