"""Core project model for the Terraform Generator.

The model is intentionally provider-neutral at the top level (one provider per
project) and mirrors the requirements in docs/REQUIREMENTS.md:

- one provider per project
- one environment per project (descriptive label only)
- single Terraform root module
- multiple individually configured resource instances (no count/for_each)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class ModelError(ValueError):
    """Raised when input data cannot be interpreted as a project."""


@dataclass
class ResourceConfig:
    """A single configured resource instance.

    ``type`` is the catalog id (e.g. ``"vpc"``); ``name`` is the unique
    Terraform label used inside the generated module.
    """

    type: str
    name: str
    attributes: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Any) -> "ResourceConfig":
        if not isinstance(data, dict):
            raise ModelError("each resource must be a JSON object")
        rtype = data.get("type")
        name = data.get("name")
        if not isinstance(rtype, str) or not rtype:
            raise ModelError("resource.type must be a non-empty string")
        if not isinstance(name, str) or not name:
            raise ModelError("resource.name must be a non-empty string")
        attributes = data.get("attributes", {})
        if not isinstance(attributes, dict):
            raise ModelError("resource.attributes must be a JSON object")
        return cls(type=rtype, name=name, attributes=attributes)

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "name": self.name, "attributes": dict(self.attributes)}


@dataclass
class DataSourceConfig:
    """A Terraform data source (resolved at plan time, never deployed)."""

    type: str
    name: str
    attributes: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Any) -> "DataSourceConfig":
        if not isinstance(data, dict):
            raise ModelError("each data source must be a JSON object")
        dtype = data.get("type")
        name = data.get("name")
        if not isinstance(dtype, str) or not dtype:
            raise ModelError("data_source.type must be a non-empty string")
        if not isinstance(name, str) or not name:
            raise ModelError("data_source.name must be a non-empty string")
        attributes = data.get("attributes", {})
        if not isinstance(attributes, dict):
            raise ModelError("data_source.attributes must be a JSON object")
        return cls(type=dtype, name=name, attributes=attributes)

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "name": self.name, "attributes": dict(self.attributes)}


@dataclass
class Project:
    """The authoritative structured project model.

    All previews, individual downloads, and ZIP packages are produced from this
    single model.
    """

    provider: str
    name: str
    region: str
    environment: str | None = None
    resources: list[ResourceConfig] = field(default_factory=list)
    data_sources: list[DataSourceConfig] = field(default_factory=list)
    acknowledged_worldwide: bool = False
    enable_outputs: bool = True

    @classmethod
    def from_dict(cls, data: Any) -> "Project":
        if not isinstance(data, dict):
            raise ModelError("project must be a JSON object")

        provider = data.get("provider")
        name = data.get("name")
        region = data.get("region")
        if not isinstance(provider, str) or not provider:
            raise ModelError("project.provider must be a non-empty string")
        if not isinstance(name, str) or not name:
            raise ModelError("project.name must be a non-empty string")
        if not isinstance(region, str) or not region:
            raise ModelError("project.region must be a non-empty string")

        raw_resources = data.get("resources", [])
        if not isinstance(raw_resources, list):
            raise ModelError("project.resources must be a JSON array")

        environment = data.get("environment")
        if environment is not None and not isinstance(environment, str):
            raise ModelError("project.environment must be a string when present")

        enable_outputs = data.get("enable_outputs", True)
        if not isinstance(enable_outputs, bool):
            raise ModelError("project.enable_outputs must be a boolean")

        raw_data_sources = data.get("data_sources", [])
        if not isinstance(raw_data_sources, list):
            raise ModelError("project.data_sources must be a JSON array")

        acknowledged = data.get("acknowledged_worldwide", False)
        if not isinstance(acknowledged, bool):
            raise ModelError("project.acknowledged_worldwide must be a boolean")

        return cls(
            provider=provider,
            name=name,
            region=region,
            environment=environment,
            resources=[ResourceConfig.from_dict(item) for item in raw_resources],
            data_sources=[DataSourceConfig.from_dict(item) for item in raw_data_sources],
            acknowledged_worldwide=acknowledged,
            enable_outputs=enable_outputs,
        )

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "provider": self.provider,
            "name": self.name,
            "region": self.region,
            "resources": [resource.to_dict() for resource in self.resources],
            "data_sources": [data_source.to_dict() for data_source in self.data_sources],
            "acknowledged_worldwide": self.acknowledged_worldwide,
            "enable_outputs": self.enable_outputs,
        }
        if self.environment is not None:
            data["environment"] = self.environment
        return data