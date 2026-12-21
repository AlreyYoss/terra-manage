
"""Upload and parse Terraform template ZIP files.

User uploads a .zip containing .tf files. We parse them with hcl2,
extract resource types + attributes, auto-detect the provider,
and store the template metadata to disk so it persists across restarts.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

try:
    import hcl2  # type: ignore
except ImportError:
    hcl2 = None  # parsing will fail with a clear error

# Provider detection maps
_PROVIDER_PATTERNS = {
    "aws": re.compile(r"\baws_"),
    "huaweicloud": re.compile(r"\bhuaweicloud_"),
    "docker": re.compile(r"\bdocker_"),
    "azurerm": re.compile(r"\bazurerm_"),
    "google": re.compile(r"\bgoogle_"),
}

_PROVIDER_NAMES = {
    "aws": "AWS",
    "huaweicloud": "Huawei Cloud",
    "docker": "Docker",
    "azurerm": "Azure",
    "google": "Google Cloud",
}


class UploadError(ValueError):
    """Raised when an upload cannot be processed."""


@dataclass
class ParsedTemplate:
    name: str
    description: str
    provider: str
    provider_display: str
    resources: list[dict] = field(default_factory=list)
    tf_files: dict[str, str] = field(default_factory=dict)


def _detect_provider(resource_types: list[str], provider_blocks: list[str]) -> str:
    """Auto-detect provider from resource type prefixes and provider blocks."""
    # Check provider blocks first
    for p in provider_blocks:
        if p in _PROVIDER_NAMES:
            return p
    # Then check resource type prefixes
    for rtype in resource_types:
        for prov, pattern in _PROVIDER_PATTERNS.items():
            if pattern.search(rtype):
                return prov
    return "unknown"


def parse_tf_content(content: str) -> tuple[list[dict], list[str]]:
    """Parse .tf file content with hcl2. Returns (resources, provider_names).

    Each resource dict has: type, label, attributes.
    """
    if hcl2 is None:
        raise UploadError("python-hcl2 is not installed; cannot parse .tf files.")

    try:
        parsed = hcl2.loads(content)
    except Exception as exc:
        raise UploadError(f"Failed to parse .tf content: {exc}") from exc

    resources: list[dict] = []
    provider_names: list[str] = []

    # Extract provider blocks
    for prov_block in parsed.get("provider", []):
        for prov_name in prov_block:
            provider_names.append(prov_name)

    # Extract resource blocks
    for res_block in parsed.get("resource", []):
        for rtype, instances in res_block.items():
            if not isinstance(instances, list):
                instances = [instances]
            for inst in instances:
                if not isinstance(inst, dict):
                    continue
                for label, attrs in inst.items():
                    resources.append({
                        "type": rtype.strip(chr(34)),
                        "label": label.strip(chr(34)) if isinstance(label, str) else label,
                        "attributes": attrs if isinstance(attrs, dict) else {},
                    })

    return resources, provider_names


def parse_zip(zip_bytes: bytes) -> ParsedTemplate:
    """Parse a ZIP file containing .tf files.

    Returns a ParsedTemplate with all resources and file contents.
    The caller sets name/description afterwards.
    """
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as exc:
        raise UploadError(f"Invalid ZIP file: {exc}") from exc

    tf_files: dict[str, str] = {}
    all_resources: list[dict] = []
    all_providers: list[str] = []

    for info in zf.infolist():
        if info.is_dir():
            continue
        if not info.filename.endswith(".tf"):
            continue
        try:
            raw = zf.read(info.filename)
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        tf_files[info.filename] = content
        resources, providers = parse_tf_content(content)
        all_resources.extend(resources)
        all_providers.extend(providers)

    if not tf_files:
        raise UploadError("ZIP file contains no .tf files.")

    if not all_resources:
        raise UploadError("No Terraform resources found in .tf files.")

    provider = _detect_provider(
        [r["type"] for r in all_resources],
        all_providers,
    )

    return ParsedTemplate(
        name="",  # set by caller
        description="",  # set by caller
        provider=provider,
        provider_display=_PROVIDER_NAMES.get(provider, provider),
        resources=all_resources,
        tf_files=tf_files,
    )


def store_template(
    parsed: ParsedTemplate,
    storage_dir: Path,
) -> dict:
    """Store a parsed template to disk.

    Creates a JSON metadata file and saves the .tf files.
    Returns the template metadata dict for the API response.
    """
    storage_dir.mkdir(parents=True, exist_ok=True)

    # Sanitize name for filesystem
    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", parsed.name).strip("_")
    if not safe_name:
        safe_name = "uploaded_template"
    template_dir = storage_dir / safe_name
    template_dir.mkdir(parents=True, exist_ok=True)

    # Save .tf files
    for filename, content in parsed.tf_files.items():
        # Flatten directory structure, keep only filename
        flat_name = Path(filename).name
        (template_dir / flat_name).write_text(content, encoding="utf-8")

    # Save metadata
    metadata = {
        "id": f"uploaded-{safe_name}",
        "name": parsed.name,
        "description": parsed.description,
        "provider": parsed.provider,
        "provider_display": parsed.provider_display,
        "resource_count": len(parsed.resources),
        "resource_types": sorted({r["type"] for r in parsed.resources}),
        "tf_files": list(parsed.tf_files.keys()),
        "uploaded": True,
        "resources": parsed.resources,
    }
    (template_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return metadata


def list_uploaded_templates(storage_dir: Path) -> list[dict]:
    """List all uploaded templates from the storage directory."""
    if not storage_dir.exists():
        return []
    templates: list[dict] = []
    for child in sorted(storage_dir.iterdir()):
        if not child.is_dir():
            continue
        meta_file = child / "metadata.json"
        if not meta_file.exists():
            continue
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            templates.append(meta)
        except (json.JSONDecodeError, OSError):
            continue
    return templates


def delete_uploaded_template(storage_dir: Path, dir_name: str) -> bool:
    """Delete an uploaded template directory. Returns True if deleted."""
    import shutil
    target = storage_dir / dir_name
    if not target.exists() or not target.is_dir():
        return False
    # Safety: only delete inside the uploaded_templates dir
    if not target.resolve().is_relative_to(storage_dir.resolve()):
        return False
    shutil.rmtree(target)
    return True
