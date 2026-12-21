
"""Catalog loading and accessors.

The catalog is versioned data (see docs/CATALOG_AWS.md and release gate 1):
each entry records a verified Terraform resource type, the required/optional
attributes the tool exposes, and whether the resource is enabled for generation
or still planned (visible but disabled, per decision D27).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_CATALOG_BASE = Path("catalog") / "providers"

# Default provider for backward compatibility
_DEFAULT_PROVIDER = "aws"


class CatalogError(ValueError):
    """Raised when the catalog file is missing or malformed."""


def default_catalog_path(provider: str = _DEFAULT_PROVIDER) -> Path:
    """Return the catalog path for a given provider, relative to the repo root."""
    return Path(__file__).resolve().parents[2] / _CATALOG_BASE / provider / "catalog.json"


def available_providers() -> list[str]:
    """Return list of provider names that have a catalog.json on disk."""
    base = Path(__file__).resolve().parents[2] / _CATALOG_BASE
    if not base.is_dir():
        return [_DEFAULT_PROVIDER]
    return sorted(
        p.name for p in base.iterdir()
        if p.is_dir() and (p / "catalog.json").exists()
    )


@dataclass(frozen=True)
class ResourceType:
    """A single catalog entry (one service-level label)."""

    id: str
    label: str
    category: str
    terraform_type: str
    status: str
    required: tuple[str, ...]
    optional: tuple[str, ...]
    sensitive: tuple[str, ...]
    outputs: tuple[dict[str, str], ...]
    block_names: frozenset[str]
    expansions: dict[str, str]
    reason: str | None = None

    @property
    def enabled(self) -> bool:
        return self.status == "enabled"

    @property
    def attribute_names(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*self.required, *self.optional, *self.sensitive)))

    @classmethod
    def from_dict(cls, data: Any) -> "ResourceType":
        if not isinstance(data, dict):
            raise CatalogError("catalog resource entry must be an object")
        try:
            rid = data["id"]
            terraform_type = data["terraform_type"]
            category = data["category"]
            label = data["label"]
        except KeyError as exc:  # pragma: no cover - defensive
            raise CatalogError(f"catalog entry missing key: {exc}") from exc
        return cls(
            id=rid,
            label=label,
            category=category,
            terraform_type=terraform_type,
            status=data.get("status", "planned"),
            required=tuple(data.get("required", [])),
            optional=tuple(data.get("optional", [])),
            sensitive=tuple(data.get("sensitive", [])),
            outputs=tuple(data.get("outputs", [])),
            block_names=frozenset(data.get("block_names", [])),
            expansions=dict(data.get("expansions", {})),
            reason=data.get("reason"),
        )


@dataclass(frozen=True)
class Catalog:
    provider: str
    display_name: str
    provider_source: str
    provider_version_constraint: str
    terraform_min_version: str
    verified_at: str
    categories: dict[str, str]
    resources: dict[str, ResourceType]

    def get(self, resource_id: str) -> ResourceType | None:
        return self.resources.get(resource_id)

    def enabled_resources(self) -> list[ResourceType]:
        return [r for r in self.resources.values() if r.enabled]

    def to_summary(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "display_name": self.display_name,
            "provider_source": self.provider_source,
            "provider_version_constraint": self.provider_version_constraint,
            "terraform_min_version": self.terraform_min_version,
            "verified_at": self.verified_at,
            "resources": [
                {
                    "id": r.id,
                    "label": r.label,
                    "category": r.category,
                    "terraform_type": r.terraform_type,
                    "status": r.status,
                    "reason": r.reason,
                    "required": list(r.required),
                    "optional": list(r.optional),
                    "sensitive": list(r.sensitive),
                }
                for r in self.resources.values()
            ],
        }


def load_catalog(path: Path | None = None, provider: str | None = None) -> Catalog:
    """Load a catalog from disk. If *path* is given, use it directly;
    otherwise load by *provider* name (default: aws)."""
    if path is None:
        catalog_path = default_catalog_path(provider or _DEFAULT_PROVIDER)
    else:
        catalog_path = path
    if not catalog_path.exists():
        raise CatalogError(f"catalog file not found: {catalog_path}")
    try:
        raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CatalogError(f"catalog file is not valid JSON: {exc}") from exc

    entries = raw.get("resources")
    if not isinstance(entries, list) or not entries:
        raise CatalogError("catalog must contain a non-empty 'resources' array")

    resources = [ResourceType.from_dict(item) for item in entries]
    ids = [r.id for r in resources]
    if len(ids) != len(set(ids)):
        raise CatalogError("catalog contains duplicate resource ids")

    terraform_types = [r.terraform_type for r in resources]
    if len(terraform_types) != len(set(terraform_types)):
        raise CatalogError("catalog contains duplicate terraform_type values")

    return Catalog(
        provider=raw["provider"],
        display_name=raw.get("display_name", raw["provider"]),
        provider_source=raw["provider_source"],
        provider_version_constraint=raw["provider_version_constraint"],
        terraform_min_version=raw["terraform_min_version"],
        verified_at=raw.get("verified_at", "unknown"),
        categories=dict(raw.get("categories", {})),
        resources={r.id: r for r in resources},
    )