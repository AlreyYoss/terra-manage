
"""ZIP packaging for generated projects.

Packaging requirements (docs/REQUIREMENTS.md §15):

- Never include Terraform state (``terraform.tfstate*``), the ``.terraform/``
  cache directory, provider caches, temporary workspaces, populated local secret
  files, or unrelated files.
- Include a valid ``terraform.lock.hcl`` only when one is actually available;
  never fabricate one. (The MVP does not produce lock files, so they are absent.)
- Never write real secret values: generation already redirects sensitive fields
  to variables with no values.
"""

from __future__ import annotations

import io
import re
import zipfile

from .catalog import Catalog
from .generator import generate
from .models import Project

_EXCLUDED_EXACT = frozenset(
    {
        "terraform.tfstate",
        "terraform.tfstate.backup",
        "terraform.tfvars",
        "crash.log",
    }
)

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def is_excluded(name: str) -> bool:
    """Return True when a file must never appear in a ZIP package."""
    if not name or name.startswith("/") or name.startswith("\\") or ".." in name:
        return True
    normalized = name.replace("\\", "/")
    if normalized in _EXCLUDED_EXACT:
        return True
    if normalized.startswith("terraform.tfstate."):
        return True
    if normalized == ".terraform" or normalized.startswith(".terraform/"):
        return True
    if normalized.endswith(".auto.tfvars"):
        return True
    if normalized.endswith(".tfstate") or normalized.endswith(".tfstate.backup"):
        return True
    return False


def package_filename(project: Project) -> str:
    """Build a safe download filename from the project name."""
    base = _SAFE_NAME.sub("-", project.name).strip("-._") or "terraform-project"
    return f"{base}.zip"


def build_zip(project: Project, catalog: Catalog, lock_file: str | None = None) -> bytes:
    """Return the project's generated files packaged as ZIP bytes.

    If ``lock_file`` is provided (from a real ``terraform init`` run per D13),
    it is included as ``.terraform.lock.hcl``. Never fabricated.
    """
    files = generate(project, catalog)
    included = {name: content for name, content in files.items() if not is_excluded(name)}

    # D13: 仅包含来自真实 init 的 lock file，不伪造
    if lock_file and lock_file.strip():
        included[".terraform.lock.hcl"] = lock_file.strip()

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(included):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, included[name])
    return buffer.getvalue()