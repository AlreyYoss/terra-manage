
"""Per-resource expansions that emit supporting Terraform resources.

Some catalog labels map to more than one Terraform resource. The approved AWS
MVP scope (docs/CATALOG_AWS.md, C1-C5) defines:

- IAM      -> aws_iam_role + policy attachments + instance profile
- RDS      -> aws_db_subnet_group + aws_db_instance
- ELB      -> aws_lb + aws_lb_target_group + aws_lb_listener
- ECS      -> aws_ecs_cluster + aws_ecs_task_definition + aws_ecs_service
- EKS      -> aws_eks_cluster + aws_eks_node_group
- Auto Scaling -> aws_launch_template + aws_autoscaling_group

Expansions are deterministic and only add supporting resources when their
driver attributes are supplied, so a bare cluster/role still generates cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .hcl import Raw, render_value
from .models import ResourceConfig


@dataclass
class ExtraResource:
    terraform_type: str
    label: str
    attributes: dict[str, Any] = field(default_factory=dict)
    block_names: frozenset[str] = frozenset()


@dataclass
class Expansion:
    consumed: set[str] = field(default_factory=set)
    overrides: dict[str, Any] = field(default_factory=dict)
    extras: list[ExtraResource] = field(default_factory=list)


def _iam(resource: ResourceConfig) -> Expansion:
    attrs = resource.attributes
    consumed = {"managed_policy_arns", "create_instance_profile"}
    extras: list[ExtraResource] = []

    for index, policy_arn in enumerate(attrs.get("managed_policy_arns", []), start=1):
        extras.append(
            ExtraResource(
                "aws_iam_role_policy_attachment",
                f"{resource.name}_policy_{index}",
                {
                    "role": Raw(f"aws_iam_role.{resource.name}.name"),
                    "policy_arn": policy_arn,
                },
            )
        )

    if attrs.get("create_instance_profile", True):
        profile_base = attrs.get("name") or resource.name
        extras.append(
            ExtraResource(
                "aws_iam_instance_profile",
                f"{resource.name}_profile",
                {"name": f"{profile_base}-instance-profile", "role": Raw(f"aws_iam_role.{resource.name}.name")},
            )
        )

    return Expansion(consumed=consumed, extras=extras)


def _rds(resource: ResourceConfig) -> Expansion:
    attrs = resource.attributes
    consumed = {"subnet_ids"}
    overrides: dict[str, Any] = {}
    extras: list[ExtraResource] = []

    subnet_ids = attrs.get("subnet_ids")
    if subnet_ids:
        group_name = f"{attrs.get('identifier') or resource.name}-subnet-group"
        extras.append(
            ExtraResource(
                "aws_db_subnet_group",
                f"{resource.name}_subnet_group",
                {"name": group_name, "subnet_ids": subnet_ids},
            )
        )
        overrides["db_subnet_group_name"] = Raw(f"aws_db_subnet_group.{resource.name}_subnet_group.name")

    return Expansion(consumed=consumed, overrides=overrides, extras=extras)


def _elb(resource: ResourceConfig) -> Expansion:
    attrs = resource.attributes
    consumed = {
        "listener_port",
        "listener_protocol",
        "target_group_name",
        "target_group_port",
        "target_group_protocol",
        "target_group_vpc_id",
        "health_check_path",
    }
    extras: list[ExtraResource] = []

    tg_label = f"{resource.name}_tg"
    tg_attrs: dict[str, Any] = {
        "name": attrs.get("target_group_name") or f"{attrs.get('name') or resource.name}-tg",
        "port": attrs.get("target_group_port", 80),
        "protocol": attrs.get("target_group_protocol", "HTTP"),
    }
    if attrs.get("target_group_vpc_id"):
        tg_attrs["vpc_id"] = attrs["target_group_vpc_id"]
    if attrs.get("health_check_path"):
        tg_attrs["health_check"] = [{"path": attrs["health_check_path"], "protocol": "HTTP"}]

    extras.append(
        ExtraResource(
            "aws_lb_target_group",
            tg_label,
            tg_attrs,
            block_names=frozenset({"health_check"}),
        )
    )
    extras.append(
        ExtraResource(
            "aws_lb_listener",
            f"{resource.name}_listener",
            {
                "load_balancer_arn": Raw(f"aws_lb.{resource.name}.arn"),
                "port": attrs.get("listener_port", 80),
                "protocol": attrs.get("listener_protocol", "HTTP"),
                "default_action": [
                    {
                        "type": "forward",
                        "target_group_arn": Raw(f"aws_lb_target_group.{tg_label}.arn"),
                    }
                ],
            },
            block_names=frozenset({"default_action"}),
        )
    )
    return Expansion(consumed=consumed, extras=extras)


def _ecs(resource: ResourceConfig) -> Expansion:
    attrs = resource.attributes
    # Only consume for AWS ECS Fargate (has container_image), not Huawei ECS instances
    if not attrs.get("container_image"):
        return Expansion()
    consumed = {
        "container_name",
        "container_image",
        "container_port",
        "task_cpu",
        "task_memory",
        "family",
        "service_desired_count",
        "subnet_ids",
        "security_group_ids",
    }
    extras: list[ExtraResource] = []

    if attrs.get("container_image"):
        family = attrs.get("family") or resource.name
        container = {
            "name": attrs.get("container_name", "app"),
            "image": attrs["container_image"],
            "essential": True,
            "portMappings": [
                {"containerPort": attrs.get("container_port", 80), "protocol": "tcp"}
            ],
        }
        task_label = f"{resource.name}_task"
        extras.append(
            ExtraResource(
                "aws_ecs_task_definition",
                task_label,
                {
                    "family": family,
                    "cpu": str(attrs.get("task_cpu", "256")),
                    "memory": str(attrs.get("task_memory", "512")),
                    "network_mode": "awsvpc",
                    "requires_compatibilities": ["FARGATE"],
                    "container_definitions": Raw(f"jsonencode({render_value([container])})"),
                },
            )
        )
        extras.append(
            ExtraResource(
                "aws_ecs_service",
                f"{resource.name}_service",
                {
                    "name": f"{attrs.get('name') or resource.name}-service",
                    "cluster": Raw(f"aws_ecs_cluster.{resource.name}.id"),
                    "task_definition": Raw(f"aws_ecs_task_definition.{task_label}.arn"),
                    "desired_count": attrs.get("service_desired_count", 1),
                    "launch_type": "FARGATE",
                    "network_configuration": [
                        {
                            "subnets": attrs.get("subnet_ids", []),
                            "security_groups": attrs.get("security_group_ids", []),
                        }
                    ],
                },
                block_names=frozenset({"network_configuration"}),
            )
        )

    return Expansion(consumed=consumed, extras=extras)


def _eks(resource: ResourceConfig) -> Expansion:
    attrs = resource.attributes
    consumed = {
        "node_role_arn",
        "node_subnet_ids",
        "node_instance_types",
        "node_desired_size",
        "node_min_size",
        "node_max_size",
        "node_group_name",
    }
    extras: list[ExtraResource] = []

    if attrs.get("node_role_arn"):
        extras.append(
            ExtraResource(
                "aws_eks_node_group",
                f"{resource.name}_node_group",
                {
                    "cluster_name": Raw(f"aws_eks_cluster.{resource.name}.name"),
                    "node_group_name": attrs.get("node_group_name")
                    or f"{attrs.get('name') or resource.name}-ng",
                    "node_role_arn": attrs["node_role_arn"],
                    "subnet_ids": attrs.get("node_subnet_ids", []),
                    "instance_types": attrs.get("node_instance_types", ["t3.medium"]),
                    "scaling_config": [
                        {
                            "desired_size": attrs.get("node_desired_size", 2),
                            "min_size": attrs.get("node_min_size", 1),
                            "max_size": attrs.get("node_max_size", 3),
                        }
                    ],
                },
                block_names=frozenset({"scaling_config"}),
            )
        )

    return Expansion(consumed=consumed, extras=extras)


def _autoscaling(resource: ResourceConfig) -> Expansion:
    attrs = resource.attributes
    consumed = {"ami", "instance_type", "key_name", "security_group_ids", "launch_template_name"}
    overrides: dict[str, Any] = {}
    extras: list[ExtraResource] = []

    if attrs.get("ami") and attrs.get("instance_type"):
        lt_label = f"{resource.name}_launch_template"
        lt_attrs: dict[str, Any] = {
            "name_prefix": f"{attrs.get('launch_template_name') or resource.name}-",
            "image_id": attrs["ami"],
            "instance_type": attrs["instance_type"],
        }
        if attrs.get("key_name"):
            lt_attrs["key_name"] = attrs["key_name"]
        if attrs.get("security_group_ids"):
            lt_attrs["vpc_security_group_ids"] = attrs["security_group_ids"]
        extras.append(ExtraResource("aws_launch_template", lt_label, lt_attrs))
        overrides["launch_template"] = [
            {"id": Raw(f"aws_launch_template.{lt_label}.id"), "version": "$Latest"}
        ]

    return Expansion(consumed=consumed, overrides=overrides, extras=extras)


_EXPANDERS: dict[str, Callable[[ResourceConfig], Expansion]] = {
    "iam": _iam,
    "rds": _rds,
    "elb": _elb,
    "ecs": _ecs,
    "eks": _eks,
    "autoscaling": _autoscaling,
}


def expand(resource_type: str, resource: ResourceConfig, type_by_name: dict[str, str] | None = None) -> Expansion:
    """Return the expansion for a catalog resource type (no-op if none)."""
    expander = _EXPANDERS.get(resource_type)
    if expander is None:
        return Expansion()
    return expander(resource)