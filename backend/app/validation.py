"""Built-in validation (no Terraform CLI required).

Severity model (requirement / decision D19):

- ``error``   blocks download/ZIP
- ``warning`` is acknowledged but non-blocking
- ``info``    is advisory
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Any

from .catalog import Catalog, ResourceType
from .dependencies import analyze
from .models import Project, ResourceConfig

SEVERITIES = ("error", "warning", "info")
_CIDR_FIELDS = frozenset({"cidr_block", "cidr_ipv4", "cidr_ipv6"})
_WORLD_IPV4 = "0.0.0.0/0"


@dataclass(frozen=True)
class Finding:
    severity: str
    message: str
    resource: str | None = None
    field: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "message": self.message,
            "resource": self.resource,
            "field": self.field,
        }


def _validate_cidr(rid: str, name: str, field: str, value: Any) -> list[Finding]:
    findings: list[Finding] = []
    if not isinstance(value, str):
        findings.append(
            Finding("error", f"'{field}' must be a CIDR string (IPv4).", name, field)
        )
        return findings
    try:
        network = ipaddress.ip_network(value, strict=False)
    except ValueError:
        findings.append(
            Finding("error", f"'{field}' is not a valid CIDR block: {value!r}.", name, field)
        )
        return findings
    if network.version != 4:
        findings.append(
            Finding("error", f"'{field}' must be IPv4; IPv6 is not supported yet.", name, field)
        )
    return findings


def _validate_expansion(
    rt: ResourceType, resource: ResourceConfig, acknowledged_worldwide: bool
) -> list[Finding]:
    findings: list[Finding] = []
    for key, terraform_type in rt.expansions.items():
        rules = resource.attributes.get(key)
        if rules is None:
            continue
        if not isinstance(rules, (list, tuple)):
            findings.append(
                Finding("error", f"'{key}' must be a list of rule objects.", resource.name, key)
            )
            continue
        for index, rule in enumerate(rules, start=1):
            where = f"{key}[{index}]"
            if not isinstance(rule, dict):
                findings.append(
                    Finding("error", f"{where} must be an object.", resource.name, key)
                )
                continue
            if "ip_protocol" not in rule:
                findings.append(
                    Finding(
                        "error",
                        f"{where} is missing required 'ip_protocol' for {terraform_type}.",
                        resource.name,
                        key,
                    )
                )
            cidr = rule.get("cidr_ipv4")
            if cidr is not None:
                findings.extend(_validate_cidr(rt.id, resource.name, f"{where}.cidr_ipv4", cidr))
                if cidr == _WORLD_IPV4:
                    if acknowledged_worldwide:
                        findings.append(
                            Finding(
                                "warning",
                                f"{where} exposes 0.0.0.0/0 (worldwide access explicitly acknowledged).",
                                resource.name,
                                key,
                            )
                        )
                    else:
                        findings.append(
                            Finding(
                                "error",
                                f"{where} exposes 0.0.0.0/0; tick the worldwide-access "
                                "acknowledgement before this can be generated.",
                                resource.name,
                                key,
                            )
                        )
    return findings


def validate(project: Project, catalog: Catalog) -> list[Finding]:
    """Validate a project against the catalog. Returns all findings."""
    findings: list[Finding] = []

    if project.provider != catalog.provider:
        findings.append(
            Finding(
                "error",
                f"project provider '{project.provider}' does not match catalog provider "
                f"'{catalog.provider}'.",
            )
        )

    seen_labels: set[str] = set()
    for resource in project.resources:
        if resource.name in seen_labels:
            findings.append(
                Finding("error", f"duplicate resource label '{resource.name}'.", resource.name)
            )
        seen_labels.add(resource.name)

        rt = catalog.get(resource.type)
        if rt is None:
            findings.append(
                Finding("error", f"unknown resource type '{resource.type}'.", resource.name, "type")
            )
            continue
        if not rt.enabled:
            findings.append(
                Finding(
                    "error",
                    f"resource type '{rt.label}' is not available yet: "
                    f"{rt.reason or 'gate 2 pending'}",
                    resource.name,
                    "type",
                )
            )
            continue

        for field in rt.required:
            if field not in resource.attributes:
                findings.append(
                    Finding("error", f"missing required field '{field}'.", resource.name, field)
                )

        for field, value in resource.attributes.items():
            if field in _CIDR_FIELDS:
                findings.extend(_validate_cidr(rt.id, resource.name, field, value))

        for field in rt.sensitive:
            if field in resource.attributes:
                findings.append(
                    Finding(
                        "warning",
                        f"'{field}' is sensitive; the supplied value is ignored and replaced by "
                        "a variable (never written to generated files).",
                        resource.name,
                        field,
                    )
                )

        findings.extend(_validate_expansion(rt, resource, project.acknowledged_worldwide))

    report = analyze(project, catalog)
    for cycle in report.cycles:
        findings.append(Finding("error", f"circular dependency: {' -> '.join(cycle)}."))
    for missing in report.missing_references:
        findings.append(
            Finding(
                "error",
                f"references unknown resource '{missing['reference']}'.",
                missing["resource"],
            )
        )
    for duplicate in report.duplicates:
        findings.append(
            Finding(
                "warning",
                f"duplicate {duplicate['type']} definitions with identical configuration: "
                f"{', '.join(duplicate['labels'])}.",
            )
        )

    return findings


def has_errors(findings: list[Finding]) -> bool:
    return any(f.severity == "error" for f in findings)