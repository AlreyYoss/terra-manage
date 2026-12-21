import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from app.models import Project
from app.templates import apply_template, TEMPLATE_HUAWEI_ECS, TEMPLATE_HUAWEI_SSH
from app.generator import generate
from app.catalog import load_catalog
import tempfile, pathlib

# Test Huawei ECS basic
p1 = Project(provider="huaweicloud", name="demo", region="cn-north-4")
r1 = apply_template(p1, TEMPLATE_HUAWEI_ECS, "public", {"ingress_cidr": "0.0.0.0/0", "acknowledge_worldwide": True, "key_pair": "my-key", "image_id": "Ubuntu 22.04 server 64bit"})
c = load_catalog(provider="huaweicloud")
files1 = generate(r1.project, c)
tmpdir1 = pathlib.Path(tempfile.mkdtemp(prefix="tfgen-hw-ecs-"))
for fname, content in files1.items():
    fpath = tmpdir1 / fname
    fpath.parent.mkdir(parents=True, exist_ok=True)
    fpath.write_text(content, encoding="utf-8")
print(f"HW_ECS_WORKDIR={tmpdir1}")

# Test Huawei SSH
p2 = Project(provider="huaweicloud", name="demo", region="cn-north-4")
r2 = apply_template(p2, TEMPLATE_HUAWEI_SSH, "public", {"key_pair": "my-key", "image_id": "Ubuntu 22.04 server 64bit", "acknowledge_worldwide": True})
files2 = generate(r2.project, c)
tmpdir2 = pathlib.Path(tempfile.mkdtemp(prefix="tfgen-hw-ssh-"))
for fname, content in files2.items():
    fpath = tmpdir2 / fname
    fpath.parent.mkdir(parents=True, exist_ok=True)
    fpath.write_text(content, encoding="utf-8")
print(f"HW_SSH_WORKDIR={tmpdir2}")
