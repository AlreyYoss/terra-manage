import json, sys
with open(r"C:\Users\Y60115~1\AppData\Local\Temp\tfgen-hw-ecs-scrrt_dg\schema.txt", "r") as f:
    schema = json.load(f)
provider = schema["provider_schemas"]["registry.terraform.io/huaweicloud/huaweicloud"]
# Resource types
res_types = list(provider.get("resource_schemas", {}).keys())
print("=== All resource types with subnet/sec/image/vpc ===")
for r in sorted(res_types):
    if any(k in r for k in ["subnet", "sec", "image", "vpc"]):
        print(r)
# Data sources
ds_types = list(provider.get("data_source_schemas", {}).keys())
print("=== All data sources with image ===")
for d in sorted(ds_types):
    if "image" in d:
        print(d)
        # Print attributes of this data source
        attrs = provider["data_source_schemas"][d]["block"].get("attributes", {})
        for a in sorted(attrs.keys()):
            print(f"  attr: {a}")
