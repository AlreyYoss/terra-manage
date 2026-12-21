
"""Starter templates (Phase 1: AWS basic web server, private/public variants).

Templates expand into ordinary, editable resource configurations. Applying a
template never overwrites user edits: if a generated label already exists with a
different type or configuration, the operation fails with an explicit conflict
list instead of silently replacing anything (docs/REQUIREMENTS.md §9).

AMI safety:
- the default path selects an **image preset** and emits a Terraform
  ``data "aws_ami"`` lookup, so no region/account-specific AMI ID is invented;
  Terraform resolves the current image at plan time
- an explicit ``ami`` ID remains available as an override
- a ``custom`` image requires an owner + name filter

Other safety rules:
- the public variant requires an explicit IPv4 ingress CIDR
- 0.0.0.0/0 requires explicit acknowledgement
- the private variant rejects 0.0.0.0/0
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, replace

from .models import DataSourceConfig, Project, ResourceConfig
from .options import image_preset

TEMPLATE_ID = "aws-basic-web-server"
TEMPLATE_SIMPLE_EC2 = "aws-simple-ec2"
TEMPLATE_S3_BUCKET = "aws-s3-bucket"
TEMPLATE_RDS = "aws-rds-database"
TEMPLATE_ALB_WEB = "aws-alb-web-cluster"
TEMPLATE_HUAWEI_ECS = "huawei-basic-ecs"
TEMPLATE_AWS_SSH = "aws-ssh-instance"
TEMPLATE_HUAWEI_SSH = "huawei-ssh-instance"
TEMPLATE_DOCKER_WEB = "docker-web-server"
TEMPLATE_DOCKER_SIMPLE = "docker-simple-container"

_ALL_TEMPLATE_IDS = frozenset({
    TEMPLATE_ID,
    TEMPLATE_SIMPLE_EC2,
    TEMPLATE_S3_BUCKET,
    TEMPLATE_RDS,
    TEMPLATE_ALB_WEB,
    TEMPLATE_HUAWEI_ECS,
    TEMPLATE_AWS_SSH,
    TEMPLATE_HUAWEI_SSH,
    TEMPLATE_DOCKER_WEB,
    TEMPLATE_DOCKER_SIMPLE,
})

_WORLD = "0.0.0.0/0"
_VARIANTS = ("private", "public")
_NO_VARIANTS = ("default",)
_DEFAULT_IMAGE = "amazon-linux-2023"
_DEFAULT_ARCHITECTURE = "x86_64"


class TemplateError(ValueError):
    """Raised when a template request is invalid."""


class TemplateConflict(TemplateError):
    """Raised when a template would overwrite existing user resources."""

    def __init__(self, conflicts: list[dict[str, str]]):
        self.conflicts = conflicts
        super().__init__("template conflicts with existing resources")


@dataclass
class TemplateResult:
    project: Project
    added: list[str]
    added_data_sources: list[str]


def list_templates() -> list[dict]:
    return [
        {
            "id": TEMPLATE_ID,
            "provider": "aws",
            "name": "AWS basic web server",
            "description": "VPC, subnet, security group and one EC2 web instance.",
            "variants": list(_VARIANTS),
            "parameters": [
                {
                    "name": "image",
                    "required": False,
                    "default": _DEFAULT_IMAGE,
                    "description": (
                        "Image preset resolved by a Terraform aws_ami data source. "
                        "Use 'custom' with ami_owner + ami_name_filter for anything else."
                    ),
                },
                {
                    "name": "ami",
                    "required": False,
                    "description": "Optional explicit AMI ID override (skips the data source).",
                },
                {"name": "ami_owner", "required": "custom", "description": "Owner for a custom image."},
                {"name": "ami_name_filter", "required": "custom", "description": "Name pattern for a custom image."},
                {"name": "image_architecture", "required": False, "default": _DEFAULT_ARCHITECTURE},
                {"name": "instance_type", "required": False, "default": "t3.micro"},
                {"name": "vpc_cidr", "required": False, "default": "10.0.0.0/16"},
                {"name": "subnet_cidr", "required": False, "default": "10.0.0.0/24"},
                {
                    "name": "ingress_cidr",
                    "required": "public",
                    "description": "Explicit IPv4 CIDR; defaults to the VPC CIDR for the private variant.",
                },
                {"name": "ports", "required": False, "default": [80, 443]},
                {"name": "key_name", "required": False},
                {"name": "acknowledge_worldwide", "required": False, "default": False},
            ],
        },
        {
            "id": TEMPLATE_SIMPLE_EC2,
            "provider": "aws",
            "name": "Simple EC2 (public)",
            "description": "One EC2 instance with public IP, minimal VPC and security group. Quickest way to get a running instance.",
            "variants": ["public"],
            "parameters": [
                {"name": "image", "required": False, "default": _DEFAULT_IMAGE},
                {"name": "ami", "required": False, "description": "Optional explicit AMI ID override."},
                {"name": "ami_owner", "required": "custom"},
                {"name": "ami_name_filter", "required": "custom"},
                {"name": "image_architecture", "required": False, "default": _DEFAULT_ARCHITECTURE},
                {"name": "instance_type", "required": False, "default": "t3.micro"},
                {"name": "ingress_cidr", "required": False, "default": "0.0.0.0/0"},
                {"name": "ports", "required": False, "default": [22, 80, 443]},
                {"name": "key_name", "required": False},
                {"name": "acknowledge_worldwide", "required": False, "default": True},
            ],
        },
        {
            "id": TEMPLATE_S3_BUCKET,
            "provider": "aws",
            "name": "S3 storage bucket",
            "description": "A single S3 bucket with versioning. Simplest storage setup.",
            "variants": list(_NO_VARIANTS),
            "parameters": [
                {"name": "bucket_name", "required": False, "description": "Defaults to project name."},
            ],
        },
        {
            "id": TEMPLATE_RDS,
            "provider": "aws",
            "name": "RDS database",
            "description": "VPC, subnet, security group and one RDS instance. Database with private networking.",
            "variants": list(_VARIANTS),
            "parameters": [
                {"name": "engine", "required": False, "default": "postgres"},
                {"name": "instance_class", "required": False, "default": "db.t3.micro"},
                {"name": "allocated_storage", "required": False, "default": 20},
                {"name": "vpc_cidr", "required": False, "default": "10.0.0.0/16"},
                {"name": "subnet_cidr", "required": False, "default": "10.0.0.0/24"},
                {"name": "ingress_cidr", "required": "public"},
                {"name": "acknowledge_worldwide", "required": False, "default": False},
            ],
        },
        {
            "id": TEMPLATE_ALB_WEB,
            "provider": "aws",
            "name": "ALB web cluster",
            "description": "VPC, two subnets, security group, Application Load Balancer and one EC2 web instance. Load-balanced web service.",
            "variants": ["public"],
            "parameters": [
                {"name": "image", "required": False, "default": _DEFAULT_IMAGE},
                {"name": "ami", "required": False, "description": "Optional explicit AMI ID override."},
                {"name": "ami_owner", "required": "custom"},
                {"name": "ami_name_filter", "required": "custom"},
                {"name": "image_architecture", "required": False, "default": _DEFAULT_ARCHITECTURE},
                {"name": "instance_type", "required": False, "default": "t3.small"},
                {"name": "vpc_cidr", "required": False, "default": "10.0.0.0/16"},
                {"name": "ingress_cidr", "required": False, "default": "0.0.0.0/0"},
                {"name": "ports", "required": False, "default": [80, 443]},
                {"name": "acknowledge_worldwide", "required": False, "default": True},
            ],
        },
        {
            "id": TEMPLATE_HUAWEI_ECS,
            "provider": "huaweicloud",
            "name": "Huawei ECS basic server",
            "description": "VPC, subnet, security group and one ECS instance. Basic Huawei Cloud compute setup.",
            "variants": list(_VARIANTS),
            "parameters": [
                {"name": "flavor_id", "required": False, "default": "s6.small.1"},
                {"name": "image_id", "required": False, "description": "Huawei Cloud image ID for the ECS instance."},
                {"name": "vpc_cidr", "required": False, "default": "10.0.0.0/16"},
                {"name": "subnet_cidr", "required": False, "default": "10.0.0.0/24"},
                {"name": "ingress_cidr", "required": "public"},
                {"name": "ports", "required": False, "default": [80, 443]},
                {"name": "acknowledge_worldwide", "required": False, "default": False},
                {"name": "auth_type", "required": False, "default": "key_pair"},
                {"name": "key_pair", "required": False, "description": "SSH key pair name."},
                {"name": "password", "required": False, "description": "ECS password (alternative to key pair)."},
                {"name": "username", "required": False, "default": "root"},
            ],
        },
        {
            "id": TEMPLATE_AWS_SSH,
            "provider": "aws",
            "name": "AWS SSH-accessible instance",
            "description": "EC2 with public IP, port 22 open, key pair auth. Run terraform apply then ssh in directly.",
            "variants": ["public"],
            "parameters": [
                {"name": "image", "required": False, "default": _DEFAULT_IMAGE},
                {"name": "ami", "required": False, "description": "Optional explicit AMI ID override."},
                {"name": "ami_owner", "required": "custom"},
                {"name": "ami_name_filter", "required": "custom"},
                {"name": "image_architecture", "required": False, "default": _DEFAULT_ARCHITECTURE},
                {"name": "instance_type", "required": False, "default": "t3.micro"},
                {"name": "ingress_cidr", "required": False, "default": "0.0.0.0/0"},
                {"name": "key_name", "required": False, "description": "SSH key pair name for SSH access."},
                {"name": "acknowledge_worldwide", "required": False, "default": True},
            ],
        },
        {
            "id": TEMPLATE_HUAWEI_SSH,
            "provider": "huaweicloud",
            "name": "Huawei SSH-accessible instance",
            "description": "ECS with EIP, port 22 open, key pair auth. Run terraform apply then ssh in directly.",
            "variants": ["public"],
            "parameters": [
                {"name": "flavor_id", "required": False, "default": "s6.small.1"},
                {"name": "image_id", "required": False, "description": "Huawei Cloud image name or ID."},
                {"name": "ingress_cidr", "required": False, "default": "0.0.0.0/0"},
                {"name": "key_pair", "required": False, "description": "SSH key pair name for SSH access."},
                {"name": "acknowledge_worldwide", "required": False, "default": True},
            ],
        },
        {
            "id": TEMPLATE_DOCKER_WEB,
            "provider": "docker",
            "name": "Docker web server",
            "description": "Docker network, volume and an nginx container serving on port 80. Basic containerised web setup.",
            "variants": list(_NO_VARIANTS),
            "parameters": [
                {"name": "image_name", "required": False, "default": "nginx:latest"},
                {"name": "container_port", "required": False, "default": 80},
                {"name": "host_port", "required": False, "default": 8080},
                {"name": "restart_policy", "required": False, "default": "always"},
            ],
        },
        {
            "id": TEMPLATE_DOCKER_SIMPLE,
            "provider": "docker",
            "name": "Simple Docker container",
            "description": "A single Docker image pull and container run. Quickest way to get a running container.",
            "variants": list(_NO_VARIANTS),
            "parameters": [
                {"name": "image_name", "required": False, "default": "nginx:latest"},
                {"name": "container_port", "required": False, "default": 80},
                {"name": "host_port", "required": False, "default": 8080},
                {"name": "restart_policy", "required": False, "default": "always"},
            ],
        },
    ]


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9_]+", "_", value.strip().lower()).strip("_")
    if not slug:
        slug = "web"
    if slug[0].isdigit():
        slug = "t_" + slug
    return slug


def _network(field: str, value: object) -> ipaddress.IPv4Network:
    if not isinstance(value, str) or not value:
        raise TemplateError(f"{field} must be a non-empty IPv4 CIDR string.")
    try:
        network = ipaddress.ip_network(value, strict=False)
    except ValueError as exc:
        raise TemplateError(f"{field} is not a valid CIDR: {value!r}.") from exc
    if network.version != 4:
        raise TemplateError(f"{field} must be IPv4; IPv6 is not supported yet.")
    return network


def _ports(value: object) -> list[int]:
    if value is None:
        return [80, 443]
    if not isinstance(value, (list, tuple)) or not value:
        raise TemplateError("ports must be a non-empty list of integers.")
    result: list[int] = []
    for port in value:
        if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
            raise TemplateError(f"invalid port {port!r}; expected 1-65535.")
        if port not in result:
            result.append(port)
    return result


def _image_source(
    slug: str, options: dict
) -> tuple[object, DataSourceConfig | None]:
    """Return (instance ami value, optional aws_ami data source)."""
    explicit = options.get("ami")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip(), None

    image_id = options.get("image") or _DEFAULT_IMAGE
    if not isinstance(image_id, str):
        raise TemplateError("image must be a string.")
    architecture = options.get("image_architecture") or _DEFAULT_ARCHITECTURE
    if not isinstance(architecture, str):
        raise TemplateError("image_architecture must be a string.")

    if image_id == "custom":
        owner = options.get("ami_owner")
        name_filter = options.get("ami_name_filter")
        if not isinstance(owner, str) or not owner.strip():
            raise TemplateError("a custom image requires ami_owner.")
        if not isinstance(name_filter, str) or not name_filter.strip():
            raise TemplateError("a custom image requires ami_name_filter.")
        owner = owner.strip()
        name_filter = name_filter.strip()
    else:
        preset = image_preset(image_id)
        if preset is None:
            raise TemplateError(
                f"unknown image preset {image_id!r}; use a listed preset or 'custom'."
            )
        owner = preset["owner"]
        name_filter = preset["name_filter"]

    data_source = DataSourceConfig(
        "aws_ami",
        f"{slug}_ami",
        {
            "most_recent": True,
            "owners": [owner],
            "filter": [
                {"name": "name", "values": [name_filter]},
                {"name": "architecture", "values": [architecture]},
                {"name": "virtualization-type", "values": ["hvm"]},
                {"name": "state", "values": ["available"]},
            ],
        },
    )
    return {"$data": f"{slug}_ami.id"}, data_source


def _build(
    project: Project, variant: str, options: dict
) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    instance_type = options.get("instance_type") or "t3.micro"
    if not isinstance(instance_type, str):
        raise TemplateError("instance_type must be a string.")

    vpc_cidr = _network("vpc_cidr", options.get("vpc_cidr") or "10.0.0.0/16")
    subnet_cidr = _network("subnet_cidr", options.get("subnet_cidr") or "10.0.0.0/24")
    if not subnet_cidr.subnet_of(vpc_cidr):
        raise TemplateError(f"subnet_cidr {subnet_cidr} is not inside vpc_cidr {vpc_cidr}.")

    acknowledge = options.get("acknowledge_worldwide") is True
    raw_ingress = options.get("ingress_cidr")
    if variant == "public":
        if raw_ingress is None:
            raise TemplateError(
                "the public variant requires an explicit ingress_cidr; it is never defaulted to 0.0.0.0/0."
            )
        ingress = _network("ingress_cidr", raw_ingress)
    else:
        ingress = _network("ingress_cidr", raw_ingress) if raw_ingress else vpc_cidr

    if str(ingress) == _WORLD:
        if variant == "private":
            raise TemplateError("the private variant must not use 0.0.0.0/0 ingress.")
        if not acknowledge:
            raise TemplateError(
                "0.0.0.0/0 requires explicit acknowledgement (set acknowledge_worldwide=true)."
            )

    ports = _ports(options.get("ports"))
    key_name = options.get("key_name")
    if key_name is not None and not isinstance(key_name, str):
        raise TemplateError("key_name must be a string when provided.")

    slug = _slug(project.name)
    tag = {"Name": f"{project.name}-web"}

    vpc_label = f"{slug}_vpc"
    subnet_label = f"{slug}_subnet"
    sg_label = f"{slug}_sg"
    instance_label = f"{slug}_web"

    ami_value, data_source = _image_source(slug, options)

    resources: list[ResourceConfig] = [
        ResourceConfig(
            "vpc",
            vpc_label,
            {"cidr_block": str(vpc_cidr), "enable_dns_hostnames": True, "tags": {"Name": f"{project.name}-vpc"}},
        )
    ]

    if variant == "public":
        resources.append(
            ResourceConfig("internet_gateway", f"{slug}_igw", {"vpc_id": {"$ref": f"{vpc_label}.id"}})
        )

    resources.append(
        ResourceConfig(
            "subnet",
            subnet_label,
            {
                "vpc_id": {"$ref": f"{vpc_label}.id"},
                "cidr_block": str(subnet_cidr),
                "map_public_ip_on_launch": variant == "public",
                "tags": {"Name": f"{project.name}-subnet"},
            },
        )
    )

    resources.append(
        ResourceConfig(
            "security_group",
            sg_label,
            {
                "name": f"{slug}-web-sg",
                "description": f"Web access for {project.name}",
                "vpc_id": {"$ref": f"{vpc_label}.id"},
                "ingress_rules": [
                    {
                        "ip_protocol": "tcp",
                        "from_port": port,
                        "to_port": port,
                        "cidr_ipv4": str(ingress),
                    }
                    for port in ports
                ],
                "tags": tag,
            },
        )
    )

    instance_attrs = {
        "ami": ami_value,
        "instance_type": instance_type,
        "subnet_id": {"$ref": f"{subnet_label}.id"},
        "vpc_security_group_ids": [{"$ref": f"{sg_label}.id"}],
        "associate_public_ip_address": variant == "public",
        "tags": tag,
    }
    if key_name:
        instance_attrs["key_name"] = key_name
    auth_type = options.get("auth_type")
    password = options.get("password")
    username = options.get("username", "ec2-user")
    if auth_type == "password" and isinstance(password, str) and password:
        instance_attrs["user_data"] = (
            f"#!/bin/bash\necho \"{username}:${password}\" | chpasswd\n"
        )
    resources.append(ResourceConfig("instance", instance_label, instance_attrs))
    return resources, ([data_source] if data_source else [])


def _build_s3_bucket(
    project: Project, variant: str, options: dict
) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    """S3 storage bucket -- simplest template."""
    slug = _slug(project.name)
    bucket_name = options.get("bucket_name")
    if not isinstance(bucket_name, str) or not bucket_name.strip():
        bucket_name = slug
    return [
        ResourceConfig("s3_bucket", f"{slug}_bucket", {
            "bucket": bucket_name.strip(),
            "tags": {"Name": f"{project.name}-bucket"},
        }),
    ], []


def _build_simple_ec2(
    project: Project, variant: str, options: dict
) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    """Simple EC2 with public IP -- minimal VPC + SG + instance."""
    instance_type = options.get("instance_type") or "t3.micro"
    if not isinstance(instance_type, str):
        raise TemplateError("instance_type must be a string.")

    acknowledge = options.get("acknowledge_worldwide") is True
    raw_ingress = options.get("ingress_cidr") or "0.0.0.0/0"
    ingress = _network("ingress_cidr", raw_ingress)
    if str(ingress) == _WORLD and not acknowledge:
        raise TemplateError("0.0.0.0/0 requires explicit acknowledgement.")

    ports = _ports(options.get("ports"))
    key_name = options.get("key_name")
    slug = _slug(project.name)

    vpc_label = f"{slug}_vpc"
    subnet_label = f"{slug}_subnet"
    sg_label = f"{slug}_sg"
    instance_label = f"{slug}_web"

    ami_value, data_source = _image_source(slug, options)

    resources = [
        ResourceConfig("vpc", vpc_label, {
            "cidr_block": "10.0.0.0/16",
            "enable_dns_hostnames": True,
            "tags": {"Name": f"{project.name}-vpc"},
        }),
        ResourceConfig("internet_gateway", f"{slug}_igw", {
            "vpc_id": {"$ref": f"{vpc_label}.id"},
        }),
        ResourceConfig("subnet", subnet_label, {
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "cidr_block": "10.0.0.0/24",
            "map_public_ip_on_launch": True,
            "tags": {"Name": f"{project.name}-subnet"},
        }),
        ResourceConfig("security_group", sg_label, {
            "name": f"{slug}-sg",
            "description": f"Access for {project.name}",
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "ingress_rules": [
                {"ip_protocol": "tcp", "from_port": p, "to_port": p, "cidr_ipv4": str(ingress)}
                for p in ports
            ],
            "tags": {"Name": f"{project.name}-sg"},
        }),
    ]

    instance_attrs = {
        "ami": ami_value,
        "instance_type": instance_type,
        "subnet_id": {"$ref": f"{subnet_label}.id"},
        "vpc_security_group_ids": [{"$ref": f"{sg_label}.id"}],
        "associate_public_ip_address": True,
        "tags": {"Name": f"{project.name}-web"},
    }
    if key_name and isinstance(key_name, str):
        instance_attrs["key_name"] = key_name
    auth_type = options.get("auth_type")
    password = options.get("password")
    username = options.get("username", "ec2-user")
    if auth_type == "password" and isinstance(password, str) and password:
        instance_attrs["user_data"] = (
            f"#!/bin/bash\necho \"{username}:${password}\" | chpasswd\n"
        )
    resources.append(ResourceConfig("instance", instance_label, instance_attrs))
    return resources, ([data_source] if data_source else [])


def _build_rds(
    project: Project, variant: str, options: dict
) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    """RDS database -- VPC + subnet + SG + RDS instance."""
    engine = options.get("engine") or "postgres"
    if not isinstance(engine, str):
        raise TemplateError("engine must be a string.")
    instance_class = options.get("instance_class") or "db.t3.micro"
    if not isinstance(instance_class, str):
        raise TemplateError("instance_class must be a string.")
    allocated_storage = options.get("allocated_storage") or 20
    if not isinstance(allocated_storage, int) or allocated_storage < 5:
        raise TemplateError("allocated_storage must be an integer >= 5.")

    vpc_cidr = _network("vpc_cidr", options.get("vpc_cidr") or "10.0.0.0/16")
    subnet_cidr = _network("subnet_cidr", options.get("subnet_cidr") or "10.0.0.0/24")
    if not subnet_cidr.subnet_of(vpc_cidr):
        raise TemplateError(f"subnet_cidr {subnet_cidr} is not inside vpc_cidr {vpc_cidr}.")

    acknowledge = options.get("acknowledge_worldwide") is True
    raw_ingress = options.get("ingress_cidr")
    if variant == "public":
        if raw_ingress is None:
            raise TemplateError("public variant requires explicit ingress_cidr.")
        ingress = _network("ingress_cidr", raw_ingress)
    else:
        ingress = _network("ingress_cidr", raw_ingress) if raw_ingress else vpc_cidr

    if str(ingress) == _WORLD:
        if variant == "private":
            raise TemplateError("private variant must not use 0.0.0.0/0 ingress.")
        if not acknowledge:
            raise TemplateError("0.0.0.0/0 requires explicit acknowledgement.")

    slug = _slug(project.name)
    vpc_label = f"{slug}_vpc"
    subnet_label = f"{slug}_subnet"
    sg_label = f"{slug}_sg"
    rds_label = f"{slug}_db"

    db_port = 5432 if engine in ("postgres", "mariadb") else 3306

    return [
        ResourceConfig("vpc", vpc_label, {
            "cidr_block": str(vpc_cidr),
            "enable_dns_hostnames": True,
            "tags": {"Name": f"{project.name}-vpc"},
        }),
        ResourceConfig("subnet", subnet_label, {
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "cidr_block": str(subnet_cidr),
            "tags": {"Name": f"{project.name}-subnet"},
        }),
        ResourceConfig("security_group", sg_label, {
            "name": f"{slug}-db-sg",
            "description": f"Database access for {project.name}",
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "ingress_rules": [
                {"ip_protocol": "tcp", "from_port": db_port, "to_port": db_port, "cidr_ipv4": str(ingress)},
            ],
            "tags": {"Name": f"{project.name}-db-sg"},
        }),
        ResourceConfig("rds", rds_label, {
            "engine": engine,
            "instance_class": instance_class,
            "allocated_storage": allocated_storage,
            "vpc_security_group_ids": [{"$ref": f"{sg_label}.id"}],
            "publicly_accessible": variant == "public",
            "tags": {"Name": f"{project.name}-db"},
        }),
    ], []


def _build_alb_web(
    project: Project, variant: str, options: dict
) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    """ALB web cluster -- VPC + 2 subnets + SG + ALB + EC2."""
    instance_type = options.get("instance_type") or "t3.small"
    if not isinstance(instance_type, str):
        raise TemplateError("instance_type must be a string.")

    acknowledge = options.get("acknowledge_worldwide") is True
    raw_ingress = options.get("ingress_cidr") or "0.0.0.0/0"
    ingress = _network("ingress_cidr", raw_ingress)
    if str(ingress) == _WORLD and not acknowledge:
        raise TemplateError("0.0.0.0/0 requires explicit acknowledgement.")

    ports = _ports(options.get("ports"))
    slug = _slug(project.name)

    vpc_label = f"{slug}_vpc"
    subnet1_label = f"{slug}_subnet_a"
    subnet2_label = f"{slug}_subnet_b"
    sg_label = f"{slug}_sg"
    instance_label = f"{slug}_web"
    alb_label = f"{slug}_alb"

    ami_value, data_source = _image_source(slug, options)

    resources = [
        ResourceConfig("vpc", vpc_label, {
            "cidr_block": "10.0.0.0/16",
            "enable_dns_hostnames": True,
            "tags": {"Name": f"{project.name}-vpc"},
        }),
        ResourceConfig("internet_gateway", f"{slug}_igw", {
            "vpc_id": {"$ref": f"{vpc_label}.id"},
        }),
        ResourceConfig("subnet", subnet1_label, {
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "cidr_block": "10.0.0.0/24",
            "map_public_ip_on_launch": True,
            "tags": {"Name": f"{project.name}-subnet-a"},
        }),
        ResourceConfig("subnet", subnet2_label, {
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "cidr_block": "10.1.0.0/24",
            "map_public_ip_on_launch": True,
            "tags": {"Name": f"{project.name}-subnet-b"},
        }),
        ResourceConfig("security_group", sg_label, {
            "name": f"{slug}-web-sg",
            "description": f"Web access for {project.name}",
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "ingress_rules": [
                {"ip_protocol": "tcp", "from_port": p, "to_port": p, "cidr_ipv4": str(ingress)}
                for p in ports
            ],
            "tags": {"Name": f"{project.name}-sg"},
        }),
        ResourceConfig("instance", instance_label, {
            "ami": ami_value,
            "instance_type": instance_type,
            "subnet_id": {"$ref": f"{subnet1_label}.id"},
            "vpc_security_group_ids": [{"$ref": f"{sg_label}.id"}],
            "associate_public_ip_address": True,
            "tags": {"Name": f"{project.name}-web"},
        }),
        ResourceConfig("elb", alb_label, {
            "load_balancer_type": "application",
            "subnets": [{"$ref": f"{subnet1_label}.id"}, {"$ref": f"{subnet2_label}.id"}],
            "security_groups": [{"$ref": f"{sg_label}.id"}],
            "listener_port": 80,
            "listener_protocol": "HTTP",
            "target_group_name": f"{slug}-tg",
            "target_group_port": 80,
            "target_group_protocol": "HTTP",
            "target_group_vpc_id": {"$ref": f"{vpc_label}.id"},
            "health_check_path": "/",
            "tags": {"Name": f"{project.name}-alb"},
        }),
    ]
    key_name = options.get("key_name")
    auth_type = options.get("auth_type")
    password = options.get("password")
    username = options.get("username", "ec2-user")
    if key_name and isinstance(key_name, str):
        resources[-2].attributes["key_name"] = key_name
    if auth_type == "password" and isinstance(password, str) and password:
        resources[-2].attributes["user_data"] = (
            f"#!/bin/bash\necho \"{username}:{password}\" | chpasswd\n"
        )
    return resources, ([data_source] if data_source else [])


def _build_huawei_ecs(project: Project, variant: str, options: dict) -> tuple[list[ResourceConfig], list[str]]:
    """Huawei Cloud basic ECS: VPC, subnet, security group, security group rules, ECS instance."""
    slug = _slug(project.name)
    vpc_cidr = _network("vpc_cidr", options.get("vpc_cidr", "10.0.0.0/16"))
    subnet_cidr = _network("subnet_cidr", options.get("subnet_cidr", "10.0.0.0/24"))

    raw_ingress = options.get("ingress_cidr")
    acknowledge = options.get("acknowledge_worldwide", False)
    if variant == "public":
        if not raw_ingress:
            raise TemplateError("public variant requires explicit ingress_cidr.")
        ingress = _network("ingress_cidr", raw_ingress)
    else:
        ingress = _network("ingress_cidr", raw_ingress) if raw_ingress else vpc_cidr

    if str(ingress) == _WORLD:
        if variant == "private":
            raise TemplateError("the private variant must not use 0.0.0.0/0 ingress.")
        if not acknowledge:
            raise TemplateError(
                "0.0.0.0/0 requires explicit acknowledgement (set acknowledge_worldwide=true)."
            )

    ports = _ports(options.get("ports"))
    flavor_id = options.get("flavor_id", "s6.small.1")
    image_id = options.get("image_id", "")

    vpc_label = f"{slug}_vpc"
    subnet_label = f"{slug}_subnet"
    sg_label = f"{slug}_sg"
    ecs_label = f"{slug}_ecs"
    image_data_label = f"{slug}_image"

    # If image_id is empty, default to Ubuntu 22.04 lookup via data source.
    # If image_id looks like a UUID (contains "-" in first 8 chars), use directly.
    # Otherwise treat as image name and use data source lookup.
    if not image_id:
        image_id = "Ubuntu 22.04.*server.*64bit"
    is_image_name = "-" not in image_id[:8]
    image_ref = {"$ref": f"{image_data_label}.id"} if is_image_name else image_id

    resources = [
        ResourceConfig("vpc", vpc_label, {
            "name": f"{project.name}-vpc",
            "cidr": str(vpc_cidr),
            "tags": {"Name": f"{project.name}-vpc"},
        }),
        ResourceConfig("subnet", subnet_label, {
            "name": f"{project.name}-subnet",
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "cidr": str(subnet_cidr),
            "gateway_ip": str(subnet_cidr.network_address + 1),
            "tags": {"Name": f"{project.name}-subnet"},
        }),
        ResourceConfig("security_group", sg_label, {
            "name": f"{project.name}-sg",
            "description": "ECS security group",
        }),
    ]

    # Security group rules (separate resources)
    for port in ports:
        resources.append(
            ResourceConfig("secgroup_rule", f"{sg_label}_rule_{port}", {
                "security_group_id": {"$ref": f"{sg_label}.id"},
                "direction": "ingress",
                "ethertype": "IPv4",
                "action": "allow",
                "protocol": "tcp",
                "ports": str(port),
                "remote_ip_prefix": str(ingress),
                "description": f"Allow port {port}",
            })
        )

    # ECS instance

    ecs_attrs = {
        "name": f"{project.name}-ecs",
        "image_id": image_ref,
        "flavor_id": flavor_id,
        "network": [{"uuid": {"$ref": f"{subnet_label}.id"}}],
        "security_group_ids": [{"$ref": f"{sg_label}.id"}],
        "tags": {"Name": f"{project.name}-ecs"},
    }

    # Auth: key pair or password
    auth_type = options.get("auth_type")
    key_pair = options.get("key_pair")
    password = options.get("password")
    username = options.get("username", "root")
    if auth_type == "password" and isinstance(password, str) and password:
        ecs_attrs["user_data"] = (
            f"#!/bin/bash\necho \"{username}:{password}\" | chpasswd\n"
        )
    elif isinstance(key_pair, str) and key_pair:
        ecs_attrs["key_pair"] = key_pair

    resources.append(ResourceConfig("ecs", ecs_label, ecs_attrs))

    data_sources: list[DataSourceConfig] = []
    if is_image_name:
        data_sources.append(DataSourceConfig(
            type="huaweicloud_images_image",
            name=image_data_label,
            attributes={"name_regex": image_id, "most_recent": True},
        ))

    return resources, data_sources


def _build_aws_ssh(project: Project, variant: str, options: dict) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    """AWS SSH-accessible EC2: VPC + IGW + public subnet + SG (port 22) + EC2 with public IP + key pair."""
    instance_type = options.get("instance_type") or "t3.micro"
    if not isinstance(instance_type, str):
        raise TemplateError("instance_type must be a string.")

    acknowledge = options.get("acknowledge_worldwide") is True
    raw_ingress = options.get("ingress_cidr") or "0.0.0.0/0"
    ingress = _network("ingress_cidr", raw_ingress)
    if str(ingress) == _WORLD and not acknowledge:
        raise TemplateError("0.0.0.0/0 requires explicit acknowledgement.")

    key_name = options.get("key_name")
    if key_name is not None and not isinstance(key_name, str):
        raise TemplateError("key_name must be a string when provided.")

    slug = _slug(project.name)
    vpc_label = f"{slug}_vpc"
    subnet_label = f"{slug}_subnet"
    sg_label = f"{slug}_sg"
    instance_label = f"{slug}_ssh"

    ami_value, data_source = _image_source(slug, options)

    resources = [
        ResourceConfig("vpc", vpc_label, {
            "cidr_block": "10.0.0.0/16",
            "enable_dns_hostnames": True,
            "tags": {"Name": f"{project.name}-vpc"},
        }),
        ResourceConfig("internet_gateway", f"{slug}_igw", {
            "vpc_id": {"$ref": f"{vpc_label}.id"},
        }),
        ResourceConfig("subnet", subnet_label, {
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "cidr_block": "10.0.0.0/24",
            "map_public_ip_on_launch": True,
            "tags": {"Name": f"{project.name}-subnet"},
        }),
        ResourceConfig("security_group", sg_label, {
            "name": f"{slug}-ssh-sg",
            "description": f"SSH access for {project.name}",
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "ingress_rules": [
                {"ip_protocol": "tcp", "from_port": 22, "to_port": 22, "cidr_ipv4": str(ingress)},
            ],
            "tags": {"Name": f"{project.name}-ssh-sg"},
        }),
    ]

    instance_attrs = {
        "ami": ami_value,
        "instance_type": instance_type,
        "subnet_id": {"$ref": f"{subnet_label}.id"},
        "vpc_security_group_ids": [{"$ref": f"{sg_label}.id"}],
        "associate_public_ip_address": True,
        "tags": {"Name": f"{project.name}-ssh"},
    }
    if key_name and isinstance(key_name, str):
        instance_attrs["key_name"] = key_name
    resources.append(ResourceConfig("instance", instance_label, instance_attrs))
    return resources, ([data_source] if data_source else [])


def _build_huawei_ssh(project: Project, variant: str, options: dict) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    """Huawei SSH-accessible ECS: VPC + subnet + SG (port 22) + ECS + EIP + key pair."""
    slug = _slug(project.name)
    acknowledge = options.get("acknowledge_worldwide") is True
    raw_ingress = options.get("ingress_cidr") or "0.0.0.0/0"
    ingress = _network("ingress_cidr", raw_ingress)
    if str(ingress) == _WORLD and not acknowledge:
        raise TemplateError("0.0.0.0/0 requires explicit acknowledgement.")

    flavor_id = options.get("flavor_id", "s6.small.1")
    image_id = options.get("image_id", "")
    key_pair = options.get("key_pair")
    if key_pair is not None and not isinstance(key_pair, str):
        raise TemplateError("key_pair must be a string when provided.")

    vpc_label = f"{slug}_vpc"
    subnet_label = f"{slug}_subnet"
    sg_label = f"{slug}_sg"
    ecs_label = f"{slug}_ssh"
    eip_label = f"{slug}_eip"
    image_data_label = f"{slug}_image"

    # If image_id is empty, default to Ubuntu 22.04 lookup via data source.
    # If image_id looks like a UUID (contains "-" in first 8 chars), use directly.
    # Otherwise treat as image name and use data source lookup.
    if not image_id:
        image_id = "Ubuntu 22.04.*server.*64bit"
    is_image_name = "-" not in image_id[:8]
    image_ref = {"$ref": f"{image_data_label}.id"} if is_image_name else image_id

    resources = [
        ResourceConfig("vpc", vpc_label, {
            "name": f"{project.name}-vpc",
            "cidr": "10.0.0.0/16",
            "tags": {"Name": f"{project.name}-vpc"},
        }),
        ResourceConfig("subnet", subnet_label, {
            "name": f"{project.name}-subnet",
            "vpc_id": {"$ref": f"{vpc_label}.id"},
            "cidr": "10.0.0.0/24",
            "gateway_ip": "10.0.0.1",
            "tags": {"Name": f"{project.name}-subnet"},
        }),
        ResourceConfig("security_group", sg_label, {
            "name": f"{project.name}-ssh-sg",
            "description": "SSH access",
        }),
    ]

    # Security group rule (separate resource)
    resources.append(
        ResourceConfig("secgroup_rule", f"{sg_label}_rule_ssh", {
            "security_group_id": {"$ref": f"{sg_label}.id"},
            "direction": "ingress",
            "ethertype": "IPv4",
            "action": "allow",
            "protocol": "tcp",
            "ports": "22",
            "remote_ip_prefix": str(ingress),
            "description": "Allow SSH",
        })
    )

    ecs_attrs = {
        "name": f"{project.name}-ssh",
        "image_id": image_ref,
        "flavor_id": flavor_id,
        "network": [{"uuid": {"$ref": f"{subnet_label}.id"}}],
        "security_group_ids": [{"$ref": f"{sg_label}.id"}],
        "tags": {"Name": f"{project.name}-ssh"},
    }
    if isinstance(key_pair, str) and key_pair:
        ecs_attrs["key_pair"] = key_pair
    resources.append(ResourceConfig("ecs", ecs_label, ecs_attrs))

    # EIP associated to ECS instance via port_id
    resources.append(ResourceConfig("eip", eip_label, {
        "name": f"{project.name}-eip",
        "publicip": [{"port_id": {"$ref": f"{ecs_label}.network.0.port"}}],
        "bandwidth": [{"share_type": "PER", "size": 5, "name": f"{project.name}-bw"}],
        "tags": {"Name": f"{project.name}-eip"},
    }))

    data_sources: list[DataSourceConfig] = []
    if is_image_name:
        data_sources.append(DataSourceConfig(
            type="huaweicloud_images_image",
            name=image_data_label,
            attributes={"name_regex": image_id, "most_recent": True},
        ))

    return resources, data_sources


def _build_docker_web(
    project: Project, variant: str, options: dict
) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    """Docker web server: network + volume + nginx container with port mapping."""
    slug = _slug(project.name)
    image_name = options.get("image_name", "nginx:latest")
    if not isinstance(image_name, str) or not image_name.strip():
        raise TemplateError("image_name must be a non-empty string.")
    container_port = options.get("container_port", 80)
    if not isinstance(container_port, int) or not 1 <= container_port <= 65535:
        raise TemplateError("container_port must be an integer 1-65535.")
    host_port = options.get("host_port", 8080)
    if not isinstance(host_port, int) or not 1 <= host_port <= 65535:
        raise TemplateError("host_port must be an integer 1-65535.")
    restart_policy = options.get("restart_policy", "always")
    if not isinstance(restart_policy, str) or restart_policy not in ("no", "on-failure", "always", "unless-stopped"):
        raise TemplateError("restart_policy must be one of: no, on-failure, always, unless-stopped.")

    net_label = f"{slug}_network"
    vol_label = f"{slug}_volume"
    img_label = f"{slug}_image"
    ctr_label = f"{slug}_web"

    resources = [
        ResourceConfig("docker_network", net_label, {
            "name": f"{project.name}-net",
            "driver": "bridge",
        }),
        ResourceConfig("docker_volume", vol_label, {
            "name": f"{project.name}-data",
        }),
        ResourceConfig("docker_image", img_label, {
            "name": image_name,
            "keep_locally": True,
        }),
        ResourceConfig("docker_container", ctr_label, {
            "name": f"{project.name}-web",
            "image": {"$ref": f"{img_label}.image_name"},
            "ports": [{"internal": container_port, "external": host_port}],
            "networks": [{"name": {"$ref": f"{net_label}.name"}}],
            "volumes": [{"volume_name": {"$ref": f"{vol_label}.name"}, "container_path": "/usr/share/nginx/html"}],
            "restart": restart_policy,
        }),
    ]
    return resources, []


def _build_docker_simple(
    project: Project, variant: str, options: dict
) -> tuple[list[ResourceConfig], list[DataSourceConfig]]:
    """Simple Docker container: pull image + run container with port mapping."""
    slug = _slug(project.name)
    image_name = options.get("image_name", "nginx:latest")
    if not isinstance(image_name, str) or not image_name.strip():
        raise TemplateError("image_name must be a non-empty string.")
    container_port = options.get("container_port", 80)
    if not isinstance(container_port, int) or not 1 <= container_port <= 65535:
        raise TemplateError("container_port must be an integer 1-65535.")
    host_port = options.get("host_port", 8080)
    if not isinstance(host_port, int) or not 1 <= host_port <= 65535:
        raise TemplateError("host_port must be an integer 1-65535.")
    restart_policy = options.get("restart_policy", "always")
    if not isinstance(restart_policy, str) or restart_policy not in ("no", "on-failure", "always", "unless-stopped"):
        raise TemplateError("restart_policy must be one of: no, on-failure, always, unless-stopped.")

    img_label = f"{slug}_image"
    ctr_label = f"{slug}_ctr"

    resources = [
        ResourceConfig("docker_image", img_label, {
            "name": image_name,
            "keep_locally": True,
        }),
        ResourceConfig("docker_container", ctr_label, {
            "name": f"{project.name}-ctr",
            "image": {"$ref": f"{img_label}.image_name"},
            "ports": [{"internal": container_port, "external": host_port}],
            "restart": restart_policy,
        }),
    ]
    return resources, []


_BUILDERS = {
    TEMPLATE_ID: _build,
    TEMPLATE_SIMPLE_EC2: _build_simple_ec2,
    TEMPLATE_S3_BUCKET: _build_s3_bucket,
    TEMPLATE_RDS: _build_rds,
    TEMPLATE_ALB_WEB: _build_alb_web,
    TEMPLATE_HUAWEI_ECS: _build_huawei_ecs,
    TEMPLATE_AWS_SSH: _build_aws_ssh,
    TEMPLATE_HUAWEI_SSH: _build_huawei_ssh,
    TEMPLATE_DOCKER_WEB: _build_docker_web,
    TEMPLATE_DOCKER_SIMPLE: _build_docker_simple,
}

_VARIANTS_BY_TEMPLATE = {
    TEMPLATE_ID: _VARIANTS,
    TEMPLATE_SIMPLE_EC2: ("public",),
    TEMPLATE_S3_BUCKET: _NO_VARIANTS,
    TEMPLATE_RDS: _VARIANTS,
    TEMPLATE_ALB_WEB: ("public",),
    TEMPLATE_HUAWEI_ECS: _VARIANTS,
    TEMPLATE_AWS_SSH: ("public",),
    TEMPLATE_HUAWEI_SSH: ("public",),
    TEMPLATE_DOCKER_WEB: _NO_VARIANTS,
    TEMPLATE_DOCKER_SIMPLE: _NO_VARIANTS,
}


def apply_template(project: Project, template_id: str, variant: str, options: dict) -> TemplateResult:
    """Expand a template into ``project`` without silently overwriting edits."""
    if template_id not in _ALL_TEMPLATE_IDS:
        raise TemplateError(f"unknown template {template_id!r}.")
    # Determine expected provider from template ID prefix
    _TEMPLATE_PROVIDER = {
        TEMPLATE_ID: "aws", TEMPLATE_SIMPLE_EC2: "aws", TEMPLATE_S3_BUCKET: "aws",
        TEMPLATE_RDS: "aws", TEMPLATE_ALB_WEB: "aws", TEMPLATE_HUAWEI_ECS: "huaweicloud",
        TEMPLATE_AWS_SSH: "aws", TEMPLATE_HUAWEI_SSH: "huaweicloud",
        TEMPLATE_DOCKER_WEB: "docker", TEMPLATE_DOCKER_SIMPLE: "docker",
    }
    expected_provider = _TEMPLATE_PROVIDER.get(template_id, "aws")
    if project.provider != expected_provider:
        raise TemplateError(f"this template requires provider '{expected_provider}'.")
    allowed_variants = _VARIANTS_BY_TEMPLATE.get(template_id, _VARIANTS)
    if variant not in allowed_variants:
        raise TemplateError(f"variant must be one of {list(allowed_variants)}.")
    if not isinstance(options, dict):
        raise TemplateError("options must be an object.")

    builder = _BUILDERS.get(template_id, _build)
    new_resources, new_data_sources = builder(project, variant, options)

    # Apply name prefix if provided — replaces the default slug prefix
    # e.g. slug "demo" → "demo_vpc", prefix "prod-" → "prod-vpc" (not "prod-demo_vpc")
    prefix = options.get("name_prefix", "")
    if isinstance(prefix, str) and prefix.strip():
        pfx = prefix.strip()
        slug = _slug(project.name)
        old_label_pfx = f"{slug}_"
        old_name_pfx = f"{project.name}-"

        def _replace_prefix(obj: Any) -> Any:
            """Recursively replace slug prefix with user prefix in $ref values."""
            if isinstance(obj, dict):
                if "$ref" in obj and isinstance(obj["$ref"], str):
                    ref = obj["$ref"]
                    parts = ref.split(".", 1)
                    name = parts[0]
                    if name.startswith(old_label_pfx):
                        name = pfx + name[len(old_label_pfx):]
                    return {"$ref": name + (f".{parts[1]}" if len(parts) > 1 else "")}
                return {k: _replace_prefix(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [_replace_prefix(item) for item in obj]
            return obj

        def _new_label(old: str) -> str:
            return pfx + old[len(old_label_pfx):] if old.startswith(old_label_pfx) else f"{pfx}{old}"

        def _new_tag_name(old: str) -> str:
            return pfx + old[len(old_name_pfx):] if old.startswith(old_name_pfx) else f"{pfx}{old}"

        new_resources = [
            ResourceConfig(
                r.type,
                _new_label(r.name),
                _replace_prefix({
                    **r.attributes,
                    "tags": {
                        **(r.attributes.get("tags", {})),
                        "Name": _new_tag_name(str(r.attributes.get("tags", {}).get("Name", r.name))),
                    },
                }),
            )
            for r in new_resources
        ]
        new_data_sources = [
            ResourceConfig(
                d.type,
                _new_label(d.name),
                _replace_prefix(d.attributes),
            )
            for d in new_data_sources
        ]

    existing = {resource.name: resource for resource in project.resources}
    existing_data = {data_source.name: data_source for data_source in project.data_sources}
    conflicts: list[dict[str, str]] = []
    added: list[str] = []
    added_data_sources: list[str] = []

    for resource in new_resources:
        if resource.name in existing_data:
            conflicts.append(
                {"label": resource.name, "reason": "already used by a data source"}
            )
            continue
        current = existing.get(resource.name)
        if current is None:
            existing[resource.name] = resource
            added.append(resource.name)
        elif current.type != resource.type:
            conflicts.append(
                {"label": resource.name, "reason": f"already used by resource type '{current.type}'"}
            )
        elif current.attributes != resource.attributes:
            conflicts.append(
                {"label": resource.name, "reason": "already exists with a different configuration"}
            )

    for data_source in new_data_sources:
        if data_source.name in existing:
            conflicts.append(
                {"label": data_source.name, "reason": "already used by a resource"}
            )
            continue
        current_data = existing_data.get(data_source.name)
        if current_data is None:
            existing_data[data_source.name] = data_source
            added_data_sources.append(data_source.name)
        elif current_data.type != data_source.type:
            conflicts.append(
                {"label": data_source.name, "reason": f"already used by data source type '{current_data.type}'"}
            )
        elif current_data.attributes != data_source.attributes:
            conflicts.append(
                {"label": data_source.name, "reason": "already exists with a different configuration"}
            )

    if conflicts:
        raise TemplateConflict(conflicts)

    acknowledged = project.acknowledged_worldwide
    raw_ingress = options.get("ingress_cidr")
    if options.get("acknowledge_worldwide") is True and isinstance(raw_ingress, str):
        try:
            if str(ipaddress.ip_network(raw_ingress, strict=False)) == _WORLD:
                acknowledged = True
        except ValueError:
            pass

    return TemplateResult(
        project=replace(
            project,
            resources=list(existing.values()),
            data_sources=list(existing_data.values()),
            acknowledged_worldwide=acknowledged,
        ),
        added=added,
        added_data_sources=added_data_sources,
    )