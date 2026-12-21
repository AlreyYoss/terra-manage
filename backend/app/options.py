
"""Curated option lists for selector inputs.

Only *enumerable, non-account-specific* values live here. We deliberately do
**not** ship AMI IDs: they are region- and account-specific and must never be
fabricated (docs/REQUIREMENTS.md §9/§12). AMI selection needs either a
Terraform data source or a live lookup, decided separately.

Everything here is static and safe to cache; the UI still allows manual entry
for values not in the list.
"""

from __future__ import annotations

from typing import Any

AWS_REGIONS: tuple[str, ...] = (
    "us-east-1",
    "us-east-2",
    "us-west-1",
    "us-west-2",
    "af-south-1",
    "ap-east-1",
    "ap-east-2",
    "ap-south-1",
    "ap-south-2",
    "ap-northeast-1",
    "ap-northeast-2",
    "ap-northeast-3",
    "ap-southeast-1",
    "ap-southeast-2",
    "ap-southeast-3",
    "ap-southeast-4",
    "ap-southeast-5",
    "ap-southeast-6",
    "ap-southeast-7",
    "ca-central-1",
    "ca-west-1",
    "eu-central-1",
    "eu-central-2",
    "eu-west-1",
    "eu-west-2",
    "eu-west-3",
    "eu-north-1",
    "eu-south-1",
    "eu-south-2",
    "il-central-1",
    "mx-central-1",
    "me-central-1",
    "me-south-1",
    "sa-east-1",
)

# Region code -> human-friendly label for UI display
AWS_REGION_LABELS: dict[str, str] = {
    "us-east-1": "US East (N. Virginia)",
    "us-east-2": "US East (Ohio)",
    "us-west-1": "US West (N. California)",
    "us-west-2": "US West (Oregon)",
    "af-south-1": "Africa (Cape Town)",
    "ap-east-1": "Asia Pacific (Hong Kong)",
    "ap-east-2": "Asia Pacific (Taipei)",
    "ap-south-1": "Asia Pacific (Mumbai)",
    "ap-south-2": "Asia Pacific (Hyderabad)",
    "ap-northeast-1": "Asia Pacific (Tokyo)",
    "ap-northeast-2": "Asia Pacific (Seoul)",
    "ap-northeast-3": "Asia Pacific (Osaka)",
    "ap-southeast-1": "Asia Pacific (Singapore)",
    "ap-southeast-2": "Asia Pacific (Sydney)",
    "ap-southeast-3": "Asia Pacific (Jakarta)",
    "ap-southeast-4": "Asia Pacific (Melbourne)",
    "ap-southeast-5": "Asia Pacific (Malaysia)",
    "ap-southeast-6": "Asia Pacific (New Zealand)",
    "ap-southeast-7": "Asia Pacific (Thailand)",
    "ca-central-1": "Canada (Central)",
    "ca-west-1": "Canada West (Calgary)",
    "eu-central-1": "Europe (Frankfurt)",
    "eu-central-2": "Europe (Zurich)",
    "eu-west-1": "Europe (Ireland)",
    "eu-west-2": "Europe (London)",
    "eu-west-3": "Europe (Paris)",
    "eu-north-1": "Europe (Stockholm)",
    "eu-south-1": "Europe (Milan)",
    "eu-south-2": "Europe (Spain)",
    "il-central-1": "Israel (Tel Aviv)",
    "mx-central-1": "Mexico (Central)",
    "me-central-1": "Middle East (UAE)",
    "me-south-1": "Middle East (Bahrain)",
    "sa-east-1": "South America (São Paulo)",
}

# Huawei Cloud regions
HUAWEI_REGIONS: tuple[str, ...] = (
    "cn-north-1",
    "cn-north-4",
    "cn-north-9",
    "cn-north-12",
    "cn-east-2",
    "cn-east-3",
    "cn-east-4",
    "cn-east-5",
    "cn-south-1",
    "cn-southwest-2",
    "ap-southeast-1",
    "ap-southeast-2",
    "ap-southeast-3",
    "ap-southeast-4",
    "ap-southeast-5",
    "af-south-1",
    "af-north-1",
    "na-mexico-1",
    "la-north-2",
    "sa-brazil-1",
    "la-south-2",
    "me-east-1",
    "tr-west-1",
    "eu-west-101",
)

HUAWEI_REGION_LABELS: dict[str, str] = {
    "cn-north-1": "CN North (Beijing 1)",
    "cn-north-4": "CN North (Beijing 4)",
    "cn-north-9": "CN North (Ulanqab 1)",
    "cn-north-12": "CN North 3",
    "cn-east-2": "CN East (Shanghai 2)",
    "cn-east-3": "CN East (Shanghai 1)",
    "cn-east-4": "CN East 2",
    "cn-east-5": "CN East (Qingdao)",
    "cn-south-1": "CN South (Guangzhou)",
    "cn-southwest-2": "CN Southwest (Guiyang 1)",
    "ap-southeast-1": "CN (Hong Kong)",
    "ap-southeast-2": "AP (Bangkok)",
    "ap-southeast-3": "AP (Singapore)",
    "ap-southeast-4": "AP (Jakarta)",
    "ap-southeast-5": "AP (Manila)",
    "af-south-1": "AF (Johannesburg)",
    "af-north-1": "AF (Cairo)",
    "na-mexico-1": "LA (Mexico City 1)",
    "la-north-2": "LA (Mexico City 2)",
    "sa-brazil-1": "LA (Sao Paulo 1)",
    "la-south-2": "LA (Santiago)",
    "me-east-1": "ME (Riyadh)",
    "tr-west-1": "TR (Istanbul)",
    "eu-west-101": "Europe (Paris)",
}

# Huawei ECS flavors
HUAWEI_FLAVORS: tuple[str, ...] = (
    "s6.small.1",
    "s6.medium.1",
    "s6.large.1",
    "s6.xlarge.1",
    "s7.small.1",
    "s7.medium.1",
    "s7.large.1",
    "s7.xlarge.1",
    "c6.large.2",
    "c6.xlarge.2",
    "c6.2xlarge.2",
    "m6.large.8",
    "m6.xlarge.8",
    "g6.xlarge.1",
)

HUAWEI_IMAGES: tuple[str, ...] = (
    "Huawei Cloud EulerOS 2.5 64bit",
    "Ubuntu 22.04 server 64bit",
    "Ubuntu 20.04 server 64bit",
    "CentOS 7.6 64bit",
    "CentOS 8.2 64bit",
    "Debian 10.0 64bit",
    "Windows Server 2019 Datacenter 64bit",
    "Windows Server 2022 Datacenter 64bit",
)

INSTANCE_TYPES: tuple[str, ...] = (
    # Burstable (t series) - low cost, dev/test/light workloads
    "t2.nano",
    "t2.micro",
    "t2.small",
    "t2.medium",
    "t2.large",
    "t2.xlarge",
    "t3.nano",
    "t3.micro",
    "t3.small",
    "t3.medium",
    "t3.large",
    "t3.xlarge",
    "t3.2xlarge",
    "t4g.nano",
    "t4g.micro",
    "t4g.small",
    "t4g.medium",
    "t4g.large",
    "t4g.xlarge",
    # General Purpose (m series) - balanced CPU/memory, web servers
    "m5.large",
    "m5.xlarge",
    "m5.2xlarge",
    "m6i.large",
    "m6i.xlarge",
    "m6i.2xlarge",
    "m7i.large",
    "m7i.xlarge",
    "m7i.2xlarge",
    # Compute Optimized (c series) - high CPU, compute-intensive
    "c5.large",
    "c5.xlarge",
    "c5.2xlarge",
    "c6i.large",
    "c6i.xlarge",
    "c6i.2xlarge",
    "c7i.large",
    "c7i.xlarge",
    "c7i.2xlarge",
    # Memory Optimized (r series) - high memory, databases/caching
    "r5.large",
    "r5.xlarge",
    "r6i.large",
    "r6i.xlarge",
    "r7i.large",
    "r7i.xlarge",
    # GPU (g/p series) - ML/inference/graphics
    "g4dn.xlarge",
    "g4dn.2xlarge",
    "g5.xlarge",
    "g5.2xlarge",
    "p3.2xlarge",
    "p4d.24xlarge",
)

COMMON_PORTS: tuple[int, ...] = (22, 80, 443, 3306, 5432, 6379, 8080, 8443)

PORT_PRESETS: tuple[str, ...] = (
    "80",
    "443",
    "80,443",
    "22,80,443",
    "8080",
    "8443",
)

CIDR_PRESETS: tuple[str, ...] = (
    "10.0.0.0/16",
    "10.0.0.0/24",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "0.0.0.0/0",
)

# Image presets drive a Terraform `data "aws_ami"` lookup. We never ship AMI
# IDs (region/account-specific); the lookup resolves the current image at plan
# time. Users can also choose "custom" with their own owner + name filter.
AMI_IMAGE_PRESETS: tuple[dict[str, str], ...] = (
    {
        "id": "amazon-linux-2023",
        "label": "Amazon Linux 2023",
        "owner": "amazon",
        "name_filter": "al2023-ami-2023.*-x86_64",
    },
    {
        "id": "amazon-linux-2",
        "label": "Amazon Linux 2",
        "owner": "amazon",
        "name_filter": "amzn2-ami-hvm-*-x86_64-gp2",
    },
    {
        "id": "ubuntu-22.04",
        "label": "Ubuntu 22.04 LTS",
        "owner": "099720109477",
        "name_filter": "ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*",
    },
    {
        "id": "windows-server-2022",
        "label": "Windows Server 2022",
        "owner": "amazon",
        "name_filter": "Windows_Server-2022-English-Full-Base-*",
    },
)


def image_preset(image_id: str) -> dict[str, str] | None:
    for preset in AMI_IMAGE_PRESETS:
        if preset["id"] == image_id:
            return preset
    return None

FIELD_OPTIONS: dict[str, tuple[str, ...]] = {
    "domain": ("vpc",),
    "instance_type": INSTANCE_TYPES,
    "engine": ("postgres", "mysql", "mariadb", "oracle-se2", "sqlserver-ex"),
    "instance_class": (
        "db.t3.micro",
        "db.t3.small",
        "db.t3.medium",
        "db.m6i.large",
        "db.r6i.large",
    ),
    "load_balancer_type": ("application", "network"),
    "ip_protocol": ("tcp", "udp", "icmp", "-1"),
    "protocol": ("HTTP", "HTTPS", "TCP", "TLS"),
    "availability_zone": (),
    "associate_public_ip_address": ("true", "false"),
    "map_public_ip_on_launch": ("true", "false"),
    "publicly_accessible": ("true", "false"),
    "multi_az": ("true", "false"),
    "direction": ("ingress", "egress"),
    "volume_type": ("SATA", "SAS", "SSD", "GPSSD", "ESSD"),
    "container_network_type": ("overlay_l2", "vpc-router"),
    "flavor_id": HUAWEI_FLAVORS,
    "image_id": HUAWEI_IMAGES,
}


def options_payload(provider: str = "aws") -> dict[str, Any]:
    """Return the curated option lists consumed by the frontend selectors."""
    base = {
        "common_ports": list(COMMON_PORTS),
        "port_presets": list(PORT_PRESETS),
        "cidr_presets": list(CIDR_PRESETS),
        "allow_custom_image": True,
        "field_options": {name: list(values) for name, values in FIELD_OPTIONS.items()},
    }
    if provider == "huaweicloud":
        return {
            **base,
            "regions": list(HUAWEI_REGIONS),
            "region_labels": dict(HUAWEI_REGION_LABELS),
            "instance_types": list(HUAWEI_FLAVORS),
            "ami_images": [],
            "huawei_images": list(HUAWEI_IMAGES),
            "notes": {"worldwide_cidr": "0.0.0.0/0 requires explicit acknowledgement."},
        }
    return {
        **base,
        "regions": list(AWS_REGIONS),
        "region_labels": dict(AWS_REGION_LABELS),
        "instance_types": list(INSTANCE_TYPES),
        "ami_images": [dict(preset) for preset in AMI_IMAGE_PRESETS],
        "notes": {
            "ami": (
                "AMI selection uses a Terraform `data \"aws_ami\"` lookup with an image "
                "preset (or a custom owner/name filter), so no region-specific AMI ID is "
                "invented. An explicit AMI ID remains available as an override."
            ),
            "worldwide_cidr": "0.0.0.0/0 requires explicit acknowledgement.",
        },
    }