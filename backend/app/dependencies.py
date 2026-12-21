"""Dependency analysis: graph, cycles, missing references, duplicates, suggestions.

Requirements (§8):
- detect missing dependencies, circular references, duplicate resources/labels;
- suggest and offer to auto-add required dependencies;
- prefer expression references.

This module is pure analysis over the structured project model; it never mutates
the project and never invents infrastructure on its own.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Iterator

from .catalog import Catalog
from .models import Project, ResourceConfig

# Fields that should point at another resource, and the catalog type they need.
REFERENCE_FIELDS: dict[str, str] = {
    "vpc_id": "vpc",
    "subnet_id": "subnet",
    "subnet_ids": "subnet",
    "subnets": "subnet",
    "vpc_zone_identifier": "subnet",
    "node_subnet_ids": "subnet",
    "vpc_security_group_ids": "security_group",
    "security_group_ids": "security_group",
    "security_groups": "security_group",
    "target_group_vpc_id": "vpc",
    "role_arn": "iam",
    "node_role_arn": "iam",
}

_MULTIPLE_FIELDS = frozenset(
    {
        "subnet_ids",
        "subnets",
        "vpc_zone_identifier",
        "node_subnet_ids",
        "vpc_security_group_ids",
        "security_group_ids",
        "security_groups",
    }
)
_ARN_FIELDS = frozenset({"role_arn", "node_role_arn"})


def _iter_refs(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        ref = value.get("$ref")
        if isinstance(ref, str) and "." in ref:
            yield ref.split(".", 1)[0]
        for item in value.values():
            yield from _iter_refs(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _iter_refs(item)


@dataclass
class DependencyReport:
    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    cycles: list[list[str]] = field(default_factory=list)
    missing_references: list[dict[str, str]] = field(default_factory=list)
    duplicates: list[dict[str, Any]] = field(default_factory=list)
    suggestions: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "cycles": self.cycles,
            "missing_references": self.missing_references,
            "duplicates": self.duplicates,
            "suggestions": self.suggestions,
        }


def _find_cycles(graph: dict[str, list[str]]) -> list[list[str]]:
    cycles: list[list[str]] = []
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def visit(node: str) -> None:
        visiting.add(node)
        stack.append(node)
        for neighbour in graph.get(node, []):
            if neighbour in visiting:
                index = stack.index(neighbour)
                cycle = stack[index:] + [neighbour]
                if cycle not in cycles:
                    cycles.append(cycle)
            elif neighbour not in visited:
                visit(neighbour)
        stack.pop()
        visiting.discard(node)
        visited.add(node)

    for node in graph:
        if node not in visited:
            visit(node)
    return cycles


def _duplicates(project: Project) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[str]] = {}
    for resource in project.resources:
        key = (resource.type, json.dumps(resource.attributes, sort_keys=True, default=str))
        groups.setdefault(key, []).append(resource.name)
    return [
        {"type": key[0], "labels": labels}
        for key, labels in groups.items()
        if len(labels) > 1
    ]


def _unique_label(base: str, existing: set[str]) -> str:
    candidate = base
    index = 2
    while candidate in existing:
        candidate = f"{base}_{index}"
        index += 1
    existing.add(candidate)
    return candidate


def _default_attributes(
    target: str, project: Project, existing: set[str]
) -> tuple[str, dict[str, Any]] | None:
    first_vpc = next((r for r in project.resources if r.type == "vpc"), None)
    label = _unique_label(target, existing)
    if target == "vpc":
        return label, {"cidr_block": "10.0.0.0/16"}
    if target == "subnet" and first_vpc is not None:
        return label, {"vpc_id": {"$ref": f"{first_vpc.name}.id"}, "cidr_block": "10.0.0.0/24"}
    if target == "security_group" and first_vpc is not None:
        return label, {"name": f"{label}-sg", "vpc_id": {"$ref": f"{first_vpc.name}.id"}}
    return None


def _suggestions(project: Project, catalog: Catalog) -> list[dict[str, Any]]:
    existing = {resource.name for resource in project.resources}
    suggestions: list[dict[str, Any]] = []
    for resource in project.resources:
        rt = catalog.get(resource.type)
        if rt is None:
            continue
        for field_name in rt.required:
            if field_name in resource.attributes:
                continue
            target = REFERENCE_FIELDS.get(field_name)
            if target is None:
                continue
            suggestion: dict[str, Any] = {
                "resource": resource.name,
                "field": field_name,
                "suggested_type": target,
                "reason": f"{rt.label} requires '{field_name}' pointing to a {target}.",
                "multiple": field_name in _MULTIPLE_FIELDS,
                "reference_attribute": "arn" if field_name in _ARN_FIELDS else "id",
            }
            defaults = _default_attributes(target, project, existing)
            if defaults is not None:
                label, attributes = defaults
                suggestion["suggested_label"] = label
                suggestion["default_attributes"] = attributes
            suggestions.append(suggestion)
    return suggestions


def analyze(project: Project, catalog: Catalog) -> DependencyReport:
    """Build the dependency graph and report cycles/missing/duplicates/suggestions."""
    labels = {resource.name for resource in project.resources}
    graph: dict[str, list[str]] = {}
    missing: list[dict[str, str]] = []

    for resource in project.resources:
        referenced = set(_iter_refs(resource.attributes))
        graph[resource.name] = sorted(ref for ref in referenced if ref in labels)
        for ref in sorted(referenced):
            if ref not in labels:
                missing.append({"resource": resource.name, "reference": ref})

    nodes = []
    for resource in project.resources:
        rt = catalog.get(resource.type)
        nodes.append(
            {
                "label": resource.name,
                "type": resource.type,
                "terraform_type": rt.terraform_type if rt else None,
            }
        )

    edges = [
        {"from": resource.name, "to": ref}
        for resource in project.resources
        for ref in graph[resource.name]
    ]

    return DependencyReport(
        nodes=nodes,
        edges=edges,
        cycles=_find_cycles(graph),
        missing_references=missing,
        duplicates=_duplicates(project),
        suggestions=_suggestions(project, catalog),
    )