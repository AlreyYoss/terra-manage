
"""End-to-end test: generate a Terraform project, ZIP it, upload via API, verify parsing."""

import sys
import io
import json
import base64
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.models import Project
from app.catalog import load_catalog
from app.generator import generate
from app.templates import apply_template, TEMPLATE_ALB_WEB
from app.template_upload import parse_zip, store_template, list_uploaded_templates, UploadError


def test_e2e_upload():
    print("=" * 60)
    print("E2E Test: Generate -> ZIP -> Upload -> Verify")
    print("=" * 60)

    # Step 1: Generate a complex Terraform project using ALB web cluster template
    print("\n[1] Generating Terraform project (ALB web cluster template)...")
    project = Project(provider="aws", name="prod-web-cluster", region="us-east-1")
    result = apply_template(project, TEMPLATE_ALB_WEB, "public", {
        "instance_type": "t3.small",
        "ingress_cidr": "0.0.0.0/0",
        "ports": [80, 443],
        "acknowledge_worldwide": True,
    })
    print(f"    Template applied: {len(result.added)} resources, {len(result.added_data_sources)} data sources")

    # Generate Terraform files
    catalog = load_catalog(provider="aws")
    files = generate(result.project, catalog)
    print(f"    Generated {len(files)} .tf files: {list(files.keys())}")

    # Step 2: Package into ZIP
    print("\n[2] Packaging .tf files into ZIP...")
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for filename, content in files.items():
            zf.writestr(filename, content)
    zip_bytes = zip_buffer.getvalue()
    print(f"    ZIP size: {len(zip_bytes)} bytes")

    # Step 3: Parse the ZIP (simulating upload)
    print("\n[3] Parsing ZIP with hcl2...")
    parsed = parse_zip(zip_bytes)
    parsed.name = "prod-web-cluster"
    parsed.description = "ALB web cluster with VPC, 2 subnets, SG, ALB and EC2"
    print(f"    Provider detected: {parsed.provider} ({parsed.provider_display})")
    print(f"    Resources found: {len(parsed.resources)}")
    for r in parsed.resources:
        print(f"      - {r['type']} '{r['label']}' ({len(r['attributes'])} attributes)")
    print(f"    .tf files: {list(parsed.tf_files.keys())}")

    # Step 4: Store the template
    print("\n[4] Storing template to disk...")
    storage_dir = Path(__file__).resolve().parent / "uploaded_templates"
    metadata = store_template(parsed, storage_dir)
    print(f"    Stored: {metadata['id']}")
    print(f"    Resource count: {metadata['resource_count']}")
    print(f"    Resource types: {metadata['resource_types']}")

    # Step 5: List uploaded templates
    print("\n[5] Listing uploaded templates...")
    templates = list_uploaded_templates(storage_dir)
    print(f"    Found {len(templates)} uploaded template(s):")
    for t in templates:
        print(f"      - {t['name']} ({t['provider_display']}, {t['resource_count']} resources)")

    # Step 6: Verify
    print("\n[6] Verification...")
    assert parsed.provider == "aws", f"Expected provider 'aws', got '{parsed.provider}'"
    assert len(parsed.resources) >= 6, f"Expected >= 6 resources, got {len(parsed.resources)}"
    assert any(r["type"] == "aws_lb" or r["type"] == "aws_alb" or "elb" in r["type"] for r in parsed.resources), "Expected an ALB resource"
    assert len(templates) >= 1, "Expected at least 1 uploaded template"
    print("    All assertions passed!")

    # Cleanup
    import shutil
    if storage_dir.exists():
        shutil.rmtree(storage_dir)
        print("\n    Cleanup: removed test uploaded_templates/")

    print("\n" + "=" * 60)
    print("E2E Test PASSED!")
    print("=" * 60)
    return True


if __name__ == "__main__":
    try:
        test_e2e_upload()
    except Exception as exc:
        print(f"\nTEST FAILED: {exc}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
