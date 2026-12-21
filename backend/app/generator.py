
"""Terraform (HCL) generation from the structured project model.

Produces a consistent file set from one authoritative model:

    versions.tf  provider.tf  variables.tf
    <category files>  data.tf  outputs.tf
    terraform.tfvars.example  .gitignore  README.md

Only catalog-enabled resource types are emitted. Multi-resource labels are
expanded into their approved supporting resources (see expanders.py).
"""

from __future__ import annotations

import json
from typing import Any

from .catalog import Catalog, ResourceType
from .expanders import expand
from .hcl import Raw, render_attributes, render_block
from .models import Project, ResourceConfig

REF_KEY = "$ref"
DATA_KEY = "$data"
_GITIGNORE = """.terraform/
*.tfstate
*.tfstate.*
crash.log
terraform.tfvars
*.auto.tfvars
!terraform.tfvars.example
"""


class GenerationError(ValueError):
    """Raised when a project cannot be generated."""


def _singular(key: str) -> str:
    return key[:-1] if key.endswith("s") else key


def _resolve_reference(
    value: Any,
    type_by_name: dict[str, str],
    context: str,
    data_type_by_name: dict[str, str] | None = None,
) -> Any:
    """Convert {"$ref": ...} / {"$data": ...} objects into ``Raw`` expressions."""
    data_types = data_type_by_name or {}
    if isinstance(value, dict):
        if REF_KEY in value:
            ref = value[REF_KEY]
            if not isinstance(ref, str) or "." not in ref:
                raise GenerationError(f"{context}: invalid reference {ref!r}")
            label, _, attr = ref.partition(".")
            if label in type_by_name:
                return Raw(f"{type_by_name[label]}.{label}.{attr}")
            if label in data_types:
                return Raw(f"data.{data_types[label]}.{label}.{attr}")
            raise GenerationError(f"{context}: reference to unknown resource or data source {label!r}")
        if DATA_KEY in value:
            ref = value[DATA_KEY]
            if not isinstance(ref, str) or "." not in ref:
                raise GenerationError(f"{context}: invalid data reference {ref!r}")
            label, _, attr = ref.partition(".")
            if label not in data_types:
                raise GenerationError(f"{context}: reference to unknown data source {label!r}")
            return Raw(f"data.{data_types[label]}.{label}.{attr}")
        return {
            k: _resolve_reference(v, type_by_name, context, data_types) for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_resolve_reference(item, type_by_name, context, data_types) for item in value]
    return value


def _expanded_rules(
    rt: ResourceType, resource: ResourceConfig
) -> list[tuple[str, str, list[str]]]:
    """Return (terraform_type, label, body_lines) for security-group rules."""
    blocks: list[tuple[str, str, list[str]]] = []
    for key, terraform_type in rt.expansions.items():
        rules = resource.attributes.get(key)
        if not rules:
            continue
        for index, rule in enumerate(rules, start=1):
            rule_attrs = dict(rule)
            rule_attrs.pop("security_group_id", None)
            rule_attrs["security_group_id"] = Raw(f"{rt.terraform_type}.{resource.name}.id")
            label = f"{resource.name}_{_singular(key)}_{index}"
            blocks.append((terraform_type, label, render_attributes(rule_attrs)))
    return blocks


def _versions_tf(catalog: Catalog) -> str:
    return (
        "terraform {\n"
        f"  required_version = {json.dumps(catalog.terraform_min_version)}\n\n"
        "  required_providers {\n"
        f"    {catalog.provider} = {{\n"
        f"      source  = {json.dumps(catalog.provider_source)}\n"
        f"      version = {json.dumps(catalog.provider_version_constraint)}\n"
        "    }\n"
        "  }\n"
        "}"
    )


def _provider_tf(catalog: Catalog) -> str:
    if catalog.provider == "docker":
        return 'provider "docker" {\n  host = "unix:///var/run/docker.sock"\n}'
    return f'provider "{catalog.provider}" {{\n  region = var.region\n}}'


def _variables_tf(sensitive_names: list[str]) -> str:
    blocks = [
        'variable "region" {\n'
        "  type        = string\n"
        '  description = "Region for this project."\n'
        "}"
    ]
    for name in sensitive_names:
        blocks.append(
            f'variable "{name}" {{\n'
            "  type        = string\n"
            "  sensitive   = true\n"
            f'  description = "Sensitive value for {name}. Supply at apply time; never commit a real value."\n'
            "}"
        )
    return "\n\n".join(blocks)


def _outputs_tf(project: Project, catalog: Catalog, type_by_name: dict[str, str]) -> str:
    blocks: list[str] = []
    for resource in project.resources:
        rt = catalog.get(resource.type)
        if rt is None or not rt.enabled:
            continue
        for entry in rt.outputs:
            out_name = f"{rt.id}_{resource.name}_{entry['name']}"
            blocks.append(
                f'output "{out_name}" {{\n'
                f"  value       = {type_by_name[resource.name]}.{resource.name}.{entry['attribute']}\n"
                f"  description = {json.dumps(entry['description'])}\n"
                "}"
            )
    return "\n\n".join(blocks)


def _tfvars_example(project: Project, sensitive_names: list[str]) -> str:
    lines = [f"region = {json.dumps(project.region)}", ""]
    for name in sensitive_names:
        lines.append(f'# {name} = "<set out of band; never commit a real value>"')
    return "\n".join(lines).rstrip() + "\n"


def _readme(project: Project, catalog: Catalog) -> str:
    env = f" ({project.environment})" if project.environment else ""

    # Detect SSH-accessible resources for SSH instructions
    has_ssh = False
    ssh_key_hint = ""
    for r in project.resources:
        if r.type == "instance" and "key_name" in r.attributes:
            has_ssh = True
            ssh_key_hint = f"ssh -i <your-key.pem> ec2-user@<public-ip>"
        if r.type == "ecs" and "key_pair" in r.attributes:
            has_ssh = True
            ssh_key_hint = f"ssh -i <your-key.pem> root@<public-ip>"
        if r.type == "eip":
            has_ssh = True

    lines = [
        f"# {project.name}{env}",
        "",
        f"Generated infrastructure-as-code for provider **{catalog.display_name}**, "
        f"region `{project.region}`.",
        "",
        "## Prerequisites",
        "",
        f"- Terraform CLI {catalog.terraform_min_version}",
        f"- {catalog.provider} provider {catalog.provider_version_constraint}",
        "",
    ]

    # Provider-specific credential instructions
    if catalog.provider == "huaweicloud":
        lines += [
            "## Authentication (Huawei Cloud)",
            "",
            "Terraform needs your Huawei Cloud Access Key (AK) and Secret Key (SK) to manage resources.",
            "",
            "### Get your AK/SK",
            "",
            "1. Log in to the [Huawei Cloud Console](https://console.huaweicloud.com).",
            "2. Go to **My Credentials** (top-right avatar).",
            "3. Under **Access Keys**, click **Add Access Key**.",
            "4. Save the **Access Key ID (AK)** and **Secret Access Key (SK)** — SK is shown only once!",
            "",
            "### Configure credentials",
            "",
            "**Option A: Environment variables (recommended, secure)**",
            "",
            "```bash",
            "export HW_ACCESS_KEY=\"your-access-key-id\"",
            "export HW_SECRET_KEY=\"your-secret-access-key\"",
            "```",
            "",
            "On Windows (CMD):",
            "```cmd",
            "set HW_ACCESS_KEY=your-access-key-id",
            "set HW_SECRET_KEY=your-secret-access-key",
            "```",
            "",
            "On Windows (PowerShell):",
            "```powershell",
            '$env:HW_ACCESS_KEY = "your-access-key-id"',
            '$env:HW_SECRET_KEY = "your-secret-access-key"',
            "```",
            "",
            "**Option B: provider.tf (quick but do NOT commit to Git)**",
            "",
            "```hcl",
            'provider "huaweicloud" {',
            '  region     = "' + project.region + '"',
            '  access_key = "your-access-key-id"',
            '  secret_key = "your-secret-access-key"',
            "}",
            "```",
            "",
            "### Temporary access token (optional)",
            "",
            "If you are using a temporary security token, also set:",
            "",
            "```bash",
            "export HW_SECURITY_TOKEN=\"your-security-token\"",
            "```",
            "",
            "On Windows (PowerShell):",
            "```powershell",
            '$env:HW_SECURITY_TOKEN = "your-security-token"',
            "```",
            "",
            "### Proxy configuration (if behind a corporate proxy)",
            "",
            "```bash",
            'export HTTPS_PROXY="http://username:password@proxy.huawei.com:8080"',
            'export HTTP_PROXY="http://username:password@proxy.huawei.com:8080"',
            "```",
            "",
            "On Windows (PowerShell):",
            "```powershell",
            '$env:HTTPS_PROXY = "http://username:password@proxy.huawei.com:8080"',
            '$env:HTTP_PROXY = "http://username:password@proxy.huawei.com:8080"',
            "```",
            "",
            "If your proxy password contains special characters (e.g. `!`),",
            "URL-encode them (e.g. `!` → `%21`) in the proxy URL.",
            "",
        ]
    elif catalog.provider == "aws":
        lines += [
            "## Authentication (AWS)",
            "",
            "Terraform needs your AWS credentials to manage resources.",
            "",
            "### Get your access keys",
            "",
            "1. Log in to the [AWS Console](https://console.aws.amazon.com).",
            "2. Go to **IAM** > **Users** > your user > **Security credentials**.",
            "3. Under **Access keys**, click **Create access key**.",
            "4. Save the **Access Key ID** and **Secret Access Key**.",
            "",
            "### Configure credentials",
            "",
            "**Option A: Environment variables (recommended, secure)**",
            "",
            "```bash",
            "export AWS_ACCESS_KEY_ID=\"your-access-key-id\"",
            "export AWS_SECRET_ACCESS_KEY=\"your-secret-access-key\"",
            "```",
            "",
            "On Windows (CMD):",
            "```cmd",
            "set AWS_ACCESS_KEY_ID=your-access-key-id",
            "set AWS_SECRET_ACCESS_KEY=your-secret-access-key",
            "```",
            "",
            "On Windows (PowerShell):",
            "```powershell",
            '$env:AWS_ACCESS_KEY_ID = "your-access-key-id"',
            '$env:AWS_SECRET_ACCESS_KEY = "your-secret-access-key"',
            "```",
            "",
            "**Option B: AWS credentials file (~/.aws/credentials)**",
            "",
            "```ini",
            "[default]",
            "aws_access_key_id = your-access-key-id",
            "aws_secret_access_key = your-secret-access-key",
            "```",
            "",
        ]

    lines += [
        "## Usage",
        "",
        "1. Review `terraform.tfvars.example` and create a `terraform.tfvars` with your values.",
        "2. Initialize Terraform:",
        "   ```bash",
        "   terraform init",
        "   ```",
        "3. Review the execution plan:",
        "   ```bash",
        "   terraform plan",
        "   ```",
        "4. Apply the configuration (creates the infrastructure):",
        "   ```bash",
        "   terraform apply",
        "   ```",
        "5. View outputs (IPs, IDs, etc.):",
        "   ```bash",
        "   terraform output",
        "   ```",
    ]

    if has_ssh:
        lines += [
            "",
            "## SSH Access",
            "",
            "After `terraform apply`, get the public IP from outputs and connect:",
            "   ```bash",
            f"   {ssh_key_hint}",
            "   ```",
            "Replace `<your-key.pem>` with your SSH private key file path.",
        ]

    lines += [
        "",
        "## Cleanup",
        "",
        "To destroy all created resources:",
        "   ```bash",
        "   terraform destroy",
        "   ```",
        "",
        "> This project was generated by the Terraform Generator and is **not** deployed "
        "automatically. Review it before applying. Local state may contain sensitive data.",
    ]

    return "\n".join(lines) + "\n"


def generate(project: Project, catalog: Catalog) -> dict[str, str]:
    """Return a mapping of filename -> content for the project."""
    type_by_name: dict[str, str] = {}
    for resource in project.resources:
        rt = catalog.get(resource.type)
        if rt is None:
            raise GenerationError(f"unknown resource type '{resource.type}'")
        if not rt.enabled:
            raise GenerationError(
                f"resource type '{rt.label}' is not available yet ({rt.reason})"
            )
        if resource.name in type_by_name:
            raise GenerationError(f"duplicate resource label '{resource.name}'")
        type_by_name[resource.name] = rt.terraform_type

    data_type_by_name: dict[str, str] = {}
    for data_source in project.data_sources:
        if data_source.name in type_by_name or data_source.name in data_type_by_name:
            raise GenerationError(f"duplicate data source/resource label '{data_source.name}'")
        data_type_by_name[data_source.name] = data_source.type

    category_blocks: dict[str, list[str]] = {
        filename: [] for filename in catalog.categories.values()
    }
    sensitive_names: list[str] = []

    for resource in project.resources:
        rt = catalog.get(resource.type)
        assert rt is not None  # validated above
        filename = catalog.categories[rt.category]

        resolved: dict[str, Any] = {
            key: _resolve_reference(value, type_by_name, resource.name, data_type_by_name)
            for key, value in resource.attributes.items()
        }
        expansion = expand(
            resource.type,
            ResourceConfig(type=resource.type, name=resource.name, attributes=resolved),
            type_by_name,
        )

        attributes: dict[str, Any] = {}
        for key, value in resolved.items():
            if key in expansion.consumed or key in rt.sensitive or key in rt.expansions:
                continue
            attributes[key] = value

        for field in rt.sensitive:
            attributes[field] = Raw(f"var.{field}")
            if field not in sensitive_names:
                sensitive_names.append(field)

        attributes.update(expansion.overrides)

        # Filter out tags if the resource type doesn't support it in the catalog
        if "tags" not in rt.optional and "tags" not in rt.required:
            attributes.pop("tags", None)

        body = render_attributes(attributes, block_names=rt.block_names)
        category_blocks[filename].append(
            render_block("resource", body, [rt.terraform_type, resource.name])
        )

        for terraform_type, label, rule_body in _expanded_rules(rt, resource):
            category_blocks[filename].append(
                render_block("resource", rule_body, [terraform_type, label])
            )

        for extra in expansion.extras:
            extra_attrs = {k: v for k, v in extra.attributes.items() if v is not None}
            extra_body = render_attributes(extra_attrs, block_names=extra.block_names)
            category_blocks[filename].append(
                render_block("resource", extra_body, [extra.terraform_type, extra.label])
            )

    files: dict[str, str] = {
        "versions.tf": _versions_tf(catalog),
        "provider.tf": _provider_tf(catalog),
        "variables.tf": _variables_tf(sensitive_names),
    }

    for filename in catalog.categories.values():
        blocks = category_blocks.get(filename)
        if blocks:
            files[filename] = "\n\n".join(blocks)

    if project.data_sources:
        data_blocks: list[str] = []
        for data_source in project.data_sources:
            data_attrs = {
                key: _resolve_reference(
                    value, type_by_name, data_source.name, data_type_by_name
                )
                for key, value in data_source.attributes.items()
            }
            data_body = render_attributes(data_attrs, block_names=frozenset({"filter"}))
            data_blocks.append(
                render_block("data", data_body, [data_source.type, data_source.name])
            )
        files["data.tf"] = "\n\n".join(data_blocks)

    outputs = _outputs_tf(project, catalog, type_by_name) if project.enable_outputs else ""
    if outputs:
        files["outputs.tf"] = outputs

    files["terraform.tfvars.example"] = _tfvars_example(project, sensitive_names)
    files[".gitignore"] = _GITIGNORE
    files["README.md"] = _readme(project, catalog)
    return files