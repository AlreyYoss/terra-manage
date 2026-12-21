
"""Compare original generated .tf files with uploaded template .tf files for round-trip integrity."""

import sys
import zipfile
import io
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.models import Project
from app.catalog import load_catalog
from app.generator import generate
from app.templates import apply_template, TEMPLATE_ALB_WEB, TEMPLATE_HUAWEI_ECS
from app.template_upload import parse_zip


def _zip_tf_files(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            if name.endswith(".tf"):
                zf.writestr(name, content)
    return buf.getvalue()


def compare_template(label, template_id, provider, project_name, options):
    print(f"\n{'=' * 70}")
    print(f"Comparing: {label}")
    print(f"{'=' * 70}")

    # 1. Generate original
    project = Project(provider=provider, name=project_name, region="us-east-1" if provider == "aws" else "cn-north-4")
    result = apply_template(project, template_id, "public", options)
    catalog = load_catalog(provider=provider)
    original_files = generate(result.project, catalog)

    # 2. Read uploaded files from disk
    upload_dir = Path(__file__).resolve().parent / "uploaded_templates" / project_name
    uploaded_files = {}
    if upload_dir.exists():
        for tf in upload_dir.glob("*.tf"):
            uploaded_files[tf.name] = tf.read_text(encoding="utf-8")

    # 3. Compare .tf files
    tf_names = sorted(f for f in original_files if f.endswith(".tf"))
    print(f"\n  .tf files to compare: {tf_names}")
    print(f"  Uploaded files found: {sorted(uploaded_files.keys())}")

    all_match = True
    for name in tf_names:
        original = original_files[name]
        uploaded = uploaded_files.get(name, "")

        if original == uploaded:
            print(f"\n  [{name}] EXACT MATCH ({len(original)} chars)")
        else:
            all_match = False
            print(f"\n  [{name}] DIFFERENCES FOUND!")
            print(f"    Original: {len(original)} chars")
            print(f"    Uploaded: {len(uploaded)} chars")

            # Show line-by-line diff
            orig_lines = original.splitlines()
            up_lines = uploaded.splitlines()
            max_lines = max(len(orig_lines), len(up_lines))
            diffs = 0
            for i in range(max_lines):
                o = orig_lines[i] if i < len(orig_lines) else "<MISSING>"
                u = up_lines[i] if i < len(up_lines) else "<MISSING>"
                if o != u:
                    diffs += 1
                    if diffs <= 10:  # Show first 10 diffs
                        print(f"    Line {i+1}:")
                        print(f"      ORIG: {o}")
                        print(f"      UPLD: {u}")
            print(f"    Total differing lines: {diffs}")

    # 4. Also compare via ZIP parse round-trip
    zip_bytes = _zip_tf_files(original_files)
    parsed = parse_zip(zip_bytes)

    print(f"\n  ZIP round-trip parse:")
    print(f"    Provider: {parsed.provider}")
    print(f"    Resources: {len(parsed.resources)}")
    print(f"    .tf files: {len(parsed.tf_files)}")

    # Compare parsed tf content with original
    for name in tf_names:
        original = original_files[name]
        parsed_content = parsed.tf_files.get(name, "")
        if original == parsed_content:
            print(f"    [{name}] parsed content EXACT MATCH")
        else:
            print(f"    [{name}] parsed content DIFFERS!")
            all_match = False

    return all_match


def main():
    aws_ok = compare_template(
        "AWS ALB Web Cluster",
        TEMPLATE_ALB_WEB,
        "aws",
        "prod-aws-web-cluster",
        {"instance_type": "t3.small", "ingress_cidr": "0.0.0.0/0", "ports": [80, 443], "acknowledge_worldwide": True},
    )

    huawei_ok = compare_template(
        "Huawei ECS",
        TEMPLATE_HUAWEI_ECS,
        "huaweicloud",
        "prod-huawei-ecs",
        {"flavor_id": "s6.medium.2", "image_id": "Ubuntu 22.04.*server.*64bit",
         "vpc_cidr": "192.168.0.0/16", "subnet_cidr": "192.168.1.0/24",
         "ingress_cidr": "0.0.0.0/0", "ports": [22, 80, 443], "acknowledge_worldwide": True},
    )

    print(f"\n{'=' * 70}")
    print(f"SUMMARY")
    print(f"{'=' * 70}")
    print(f"  AWS:   {'EXACT MATCH - no differences' if aws_ok else 'DIFFERENCES FOUND!'}")
    print(f"  Huawei: {'EXACT MATCH - no differences' if huawei_ok else 'DIFFERENCES FOUND!'}")

    if aws_ok and huawei_ok:
        print(f"\n  Round-trip integrity VERIFIED for both providers.")
    else:
        print(f"\n  WARNING: Differences detected!")


if __name__ == "__main__":
    main()
