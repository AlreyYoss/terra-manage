"""Optional Terraform CLI validation (release gate 3).

Only these commands are ever executed, in this order, inside an isolated
temporary workspace:

    1. terraform version
    2. terraform init -backend=false
    3. terraform fmt -check
    4. terraform validate

Hard safety rules (docs/REQUIREMENTS.md §14):

- never run ``plan``, ``apply``, ``destroy``, or arbitrary commands
- no shell interpolation (``shell=False``, fixed argument list)
- minimal environment allowlist so cloud credentials never reach the process
- per-command timeout, bounded output
- missing CLI / plugins / network => ``blocked`` (never ``passed``)
- no automatic retry
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from .catalog import Catalog
from .generator import generate
from .models import Project

ALLOWED_SUBCOMMANDS = frozenset({"version", "init", "fmt", "validate"})
MAX_OUTPUT_CHARS = 4000
DEFAULT_TIMEOUT = 120
INIT_TIMEOUT = 300  # terraform init downloads providers, needs more time

_ENV_ALLOWLIST = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "COMSPEC",
    "TEMP",
    "TMP",
    "HOME",
    "USERPROFILE",
    "LANG",
    "LC_ALL",
    "WINDIR",
    "APPDATA",
    "LOCALAPPDATA",
    "TF_PLUGIN_CACHE_DIR",
    "TF_REGISTRY_DISCOVERY_RETRY",
    "TF_REGISTRY_CLIENT_TIMEOUT",
    "TF_CLI_ARGS",
    "TF_LOG",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "no_proxy",
    "SSL_CERT_FILE",
    "REQUESTS_CA_BUNDLE",
    "CURL_CA_BUNDLE",
)

_NETWORK_MARKERS = (
    "failed to query available provider packages",
    "could not download",
    "could not retrieve",
    "no such host",
    "connection timed out",
    "connection refused",
    "tls handshake",
    "proxyconnect",
    "network is unreachable",
    "i/o timeout",
)


@dataclass
class CheckResult:
    name: str
    status: str  # passed | failed | skipped | blocked
    message: str
    exit_code: int | None = None
    output: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "message": self.message,
            "exit_code": self.exit_code,
            "output": self.output,
        }


@dataclass
class CliValidationReport:
    cli_available: bool
    cli_version: str | None = None
    checks: list[CheckResult] = field(default_factory=list)
    lock_file: str | None = None  # D13: .terraform.lock.hcl 内容，仅来自真实 init

    @property
    def status(self) -> str:
        statuses = {check.status for check in self.checks}
        if not self.cli_available or "blocked" in statuses:
            return "blocked"
        if "failed" in statuses:
            return "failed"
        if statuses and statuses == {"passed"}:
            return "passed"
        return "skipped"

    def to_dict(self) -> dict[str, Any]:
        return {
            "cli_available": self.cli_available,
            "cli_version": self.cli_version,
            "status": self.status,
            "checks": [check.to_dict() for check in self.checks],
            "lock_file": self.lock_file,
        }


@dataclass
class RunResult:
    returncode: int | None
    stdout: str
    stderr: str
    timed_out: bool = False


def _binary_name() -> str:
    return "terraform.exe" if os.name == "nt" else "terraform"


def _candidate_paths() -> list[Path]:
    candidates = [Path(__file__).resolve().parents[2] / ".tools" / "terraform" / _binary_name()]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "tfgen-tools" / "terraform" / _binary_name())
    return candidates


def find_terraform() -> str | None:
    """Locate Terraform: explicit env, project-local, user-local, then PATH."""
    explicit = os.environ.get("TFGEN_TERRAFORM_PATH")
    if explicit:
        candidate = Path(explicit)
        if candidate.is_file():
            return str(candidate)
    for candidate in _candidate_paths():
        if candidate.is_file():
            return str(candidate)
    return shutil.which("terraform")


def _as_base_command(binary: str | Sequence[str]) -> list[str]:
    if isinstance(binary, (str, os.PathLike)):
        return [str(binary)]
    return [str(part) for part in binary]


def _safe_env() -> dict[str, str]:
    return {key: os.environ[key] for key in _ENV_ALLOWLIST if key in os.environ}


def _bound(text: str) -> str:
    text = text or ""
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[:MAX_OUTPUT_CHARS] + "\n... [truncated]"


def _run(base: list[str], args: Sequence[str], cwd: Path, timeout: int) -> RunResult:
    assert args[0] in ALLOWED_SUBCOMMANDS, f"command not allowed: {args[0]}"
    command = [*base, *args]
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=_safe_env(),
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        partial = exc.stdout or ""
        if isinstance(partial, bytes):
            partial = partial.decode("utf-8", "replace")
        return RunResult(None, _bound(partial), f"timed out after {timeout}s", timed_out=True)
    except OSError as exc:
        return RunResult(None, "", f"could not start Terraform: {exc}", timed_out=False)
    return RunResult(completed.returncode, _bound(completed.stdout), _bound(completed.stderr))


def _looks_like_network_failure(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in _NETWORK_MARKERS)


def _write_workspace(files: dict[str, str], directory: Path) -> None:
    for name, content in files.items():
        if not name or name.startswith(("/", "\\")) or ".." in name:
            continue
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def _detail(result: RunResult) -> str:
    for text in (result.stderr, result.stdout):
        cleaned = (text or "").strip()
        if cleaned:
            return cleaned
    return "no output"


def validate_with_cli(
    project: Project,
    catalog: Catalog,
    *,
    terraform_binary: str | Sequence[str] | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> CliValidationReport:
    """Run the allowlisted Terraform checks, or report why they were blocked."""
    if terraform_binary is None:
        found = find_terraform()
        if not found:
            return CliValidationReport(
                cli_available=False,
                checks=[
                    CheckResult(
                        "terraform",
                        "blocked",
                        "Terraform CLI not found. Install Terraform and retry. "
                        "Validation was not run and is not reported as passing.",
                    )
                ],
            )
        base = [found]
    else:
        base = _as_base_command(terraform_binary)

    version = _run(base, ["version"], Path.cwd(), timeout)
    if version.timed_out or version.returncode != 0:
        return CliValidationReport(
            cli_available=False,
            checks=[
                CheckResult(
                    "terraform",
                    "blocked",
                    f"Could not determine Terraform version: {_detail(version)}",
                    version.returncode,
                    _detail(version),
                )
            ],
        )
    version_line = (version.stdout or "").strip().splitlines()[0] if version.stdout.strip() else None

    checks: list[CheckResult] = []
    lock_file_content: str | None = None
    with tempfile.TemporaryDirectory(prefix="tfgen-", ignore_cleanup_errors=True) as tmp:
        workdir = Path(tmp)
        _write_workspace(generate(project, catalog), workdir)

        init = _run(base, ["init", "-backend=false"], workdir, INIT_TIMEOUT)
        if init.timed_out:
            checks.append(
                CheckResult(
                    "init", "blocked",
                    f"terraform init timed out after {INIT_TIMEOUT}s. "
                    "This usually means the network is slow or blocked. "
                    "Try: set TF_PLUGIN_CACHE_DIR to a local cache, or configure HTTP_PROXY/HTTPS_PROXY.",
                    init.returncode, _detail(init),
                )
            )
        elif init.returncode == 0:
            checks.append(CheckResult("init", "passed", "Terraform initialized (backend disabled)."))
            lock_path = workdir / ".terraform.lock.hcl"
            if lock_path.is_file():
                lock_file_content = lock_path.read_text(encoding="utf-8")
            else:
                lock_file_content = None
        elif _looks_like_network_failure(init.stdout + init.stderr):
            checks.append(
                CheckResult(
                    "init",
                    "blocked",
                    "terraform init could not download providers (network/plugin issue). "
                    "Check: 1) network connection to registry.terraform.io, "
                    "2) set HTTP_PROXY/HTTPS_PROXY if behind a proxy, "
                    "3) set TF_PLUGIN_CACHE_DIR if providers are cached locally.",
                    init.returncode,
                    _detail(init),
                )
            )
        else:
            checks.append(
                CheckResult("init", "failed", "terraform init failed.", init.returncode, _detail(init))
            )

        if init.returncode != 0:
            reasons = "init did not succeed"
            checks.append(CheckResult("fmt", "skipped", reasons))
            checks.append(CheckResult("validate", "skipped", reasons))
            return CliValidationReport(True, version_line, checks, lock_file=lock_file_content)

        fmt = _run(base, ["fmt", "-check"], workdir, timeout)
        if fmt.timed_out:
            checks.append(
                CheckResult("fmt", "blocked", "terraform fmt timed out.", fmt.returncode, _detail(fmt))
            )
        elif fmt.returncode == 0:
            checks.append(CheckResult("fmt", "passed", "Formatting is canonical."))
        else:
            checks.append(
                CheckResult("fmt", "failed", "Files are not canonically formatted.", fmt.returncode, _detail(fmt))
            )

        validate = _run(base, ["validate"], workdir, timeout)
        if validate.timed_out:
            checks.append(
                CheckResult(
                    "validate", "blocked", "terraform validate timed out.", validate.returncode, _detail(validate)
                )
            )
        elif validate.returncode == 0:
            checks.append(CheckResult("validate", "passed", "Configuration is valid."))
        else:
            checks.append(
                CheckResult(
                    "validate", "failed", "terraform validate failed.", validate.returncode, _detail(validate)
                )
            )

    return CliValidationReport(True, version_line, checks, lock_file=lock_file_content)