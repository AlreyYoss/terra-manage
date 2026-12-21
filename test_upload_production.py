
"""E2E test: Generate production-grade Terraform for AWS + Huawei, upload, parse, verify round-trip, keep templates."""

import sys
import io
import json
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.models import Project, ResourceConfig
from app.catalog import load_catalog
from app.generator import generate
from app.templates import apply_template, TEMPLATE_ALB_WEB, TEMPLATE_HUAWEI_ECS
from app.template_upload import parse_zip, store_template, list_uploaded_templates


def _zip_files(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            if name.endswith(".tf"):
                zf.writestr(name, content)
    return buf.getvalue()


def _verify_round_trip(label: str, files: dict[str, str], parsed, expected_types: set[str]):
    print(f"\n  [{label}] Round-trip verification:")
    # 1. Provider detected
    print(f"    Provider: {parsed.provider} ({parsed.provider_display})")
    # 2. Resource count
    actual_types = {r["type"] for r in parsed.resources}
    print(f"    Resources: {len(parsed.resources)}")
    print(f"    Types: {sorted(actual_types)}")
    # 3. Check all expected types present
    missing = expected_types - actual_types
    if missing:
        raise AssertionError(f"Missing expected resource types: {missing}")
    # 4. .tf files parsed
    tf_count = len(parsed.tf_files)
    print(f"    .tf files parsed: {tf_count}")
    if tf_count < 3:
        raise AssertionError(f"Expected >= 3 .tf files, got {tf_count}")
    # 5. Each resource has attributes
    for r in parsed.resources:
        if not isinstance(r["attributes"], dict):
            raise AssertionError(f"Resource {r['type']} has non-dict attributes")
    print(f"    All {len(parsed.resources)} resources have valid attributes")


def test_aws_production():
    print("=" * 70)
    print("AWS Production-Grade Test")
    print("=" * 70)

    # Generate using ALB web cluster (most complex AWS template)
    print("\n[1] Generating AWS ALB web cluster (production config)...")
    project = Project(provider="aws", name="prod-aws-web-cluster", region="us-east-1")
    result = apply_template(project, TEMPLATE_ALB_WEB, "public", {
        "instance_type": "t3.small",
        "ingress_cidr": "0.0.0.0/0",
        "ports": [80, 443],
        "acknowledge_worldwide": True,
    })
    catalog = load_catalog(provider="aws")
    files = generate(result.project, catalog)
    print(f"    Resources: {len(result.added)}, Data sources: {len(result.added_data_sources)}")
    print(f"    Files: {sorted(files.keys())}")

    # ZIP
    print("\n[2] Packaging .tf files into ZIP...")
    zip_bytes = _zip_files(files)
    print(f"    ZIP size: {len(zip_bytes)} bytes")

    # Parse
    print("\n[3] Parsing ZIP with hcl2...")
    parsed = parse_zip(zip_bytes)
    parsed.name = "prod-aws-web-cluster"
    parsed.description = "Production AWS ALB web cluster: VPC + 2 subnets + SG + ALB + EC2"

    # Verify
    expected = {"aws_vpc", "aws_internet_gateway", "aws_subnet", "aws_security_group",
                "aws_instance", "aws_lb", "aws_lb_target_group", "aws_lb_listener"}
    _verify_round_trip("AWS", files, parsed, expected)

    # Store (keep on disk)
    print("\n[4] Storing template to uploaded_templates/...")
    storage_dir = Path(__file__).resolve().parent / "uploaded_templates"
    metadata = store_template(parsed, storage_dir)
    print(f"    Stored: {metadata['id']} ({metadata['resource_count']} resources)")

    return parsed, metadata


def test_huawei_production():
    print("\n" + "=" * 70)
    print("Huawei Cloud Production-Grade Test")
    print("=" * 70)

    # Generate using Huawei ECS template
    print("\n[1] Generating Huawei ECS basic server (production config)...")
    project = Project(provider="huaweicloud", name="prod-huawei-ecs", region="cn-north-4")
    result = apply_template(project, TEMPLATE_HUAWEI_ECS, "public", {
        "flavor_id": "s6.medium.2",
        "image_id": "Ubuntu 22.04.*server.*64bit",
        "vpc_cidr": "192.168.0.0/16",
        "subnet_cidr": "192.168.1.0/24",
        "ingress_cidr": "0.0.0.0/0",
        "ports": [22, 80, 443],
        "acknowledge_worldwide": True,
    })
    catalog = load_catalog(provider="huaweicloud")
    files = generate(result.project, catalog)
    print(f"    Resources: {len(result.added)}, Data sources: {len(result.added_data_sources)}")
    print(f"    Files: {sorted(files.keys())}")

    # ZIP
    print("\n[2] Packaging .tf files into ZIP...")
    zip_bytes = _zip_files(files)
    print(f"    ZIP size: {len(zip_bytes)} bytes")

    # Parse
    print("\n[3] Parsing ZIP with hcl2...")
    parsed = parse_zip(zip_bytes)
    parsed.name = "prod-huawei-ecs"
    parsed.description = "Production Huawei ECS: VPC + subnet + SG + rules + ECS + data source"

    # Verify
    expected = {"huaweicloud_vpc", "huaweicloud_vpc_subnet", "huaweicloud_networking_secgroup",
                "huaweicloud_networking_secgroup_rule", "huaweicloud_compute_instance"}
    _verify_round_trip("Huawei", files, parsed, expected)

    # Store
    print("\n[4] Storing template to uploaded_templates/...")
    storage_dir = Path(__file__).resolve().parent / "uploaded_templates"
    metadata = store_template(parsed, storage_dir)
    print(f"    Stored: {metadata['id']} ({metadata['resource_count']} resources)")

    return parsed, metadata


def main():
    aws_parsed, aws_meta = test_aws_production()
    huawei_parsed, huawei_meta = test_huawei_production()

    # Final: list all uploaded templates
    print("\n" + "=" * 70)
    print("Final: Uploaded Templates on Disk")
    print("=" * 70)
    storage_dir = Path(__file__).resolve().parent / "uploaded_templates"
    templates = list_uploaded_templates(storage_dir)
    print(f"\n  {len(templates)} template(s) stored in uploaded_templates/:")
    for t in templates:
        print(f"    - {t['name']} ({t['provider_display']}, {t['resource_count']} resources)")
        print(f"      types: {t['resource_types']}")
        print(f"      dir: uploaded_templates/{t['id'].replace('uploaded-', '')}/")

    print("\n" + "=" * 70)
    print("ALL TESTS PASSED - Templates kept on disk for manual testing")
    print("=" * 70)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nTEST FAILED: {exc}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
