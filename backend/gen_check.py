import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from app.models import Project
from app.templates import apply_template, TEMPLATE_AWS_SSH
from app.generator import generate
from app.catalog import load_catalog
import tempfile, pathlib

p = Project(provider="aws", name="demo", region="us-east-1")
r = apply_template(p, TEMPLATE_AWS_SSH, "public", {"key_name": "my-key", "acknowledge_worldwide": True})
c = load_catalog(provider="aws")
files = generate(r.project, c)

tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="tfgen-check-"))
for fname, content in files.items():
    fpath = tmpdir / fname
    fpath.parent.mkdir(parents=True, exist_ok=True)
    fpath.write_text(content, encoding="utf-8")

print(f"WORKDIR={tmpdir}")
for fname in sorted(files.keys()):
    print(f"FILE={fname}")
