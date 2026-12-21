import json
with open(r"C:\Users\Y60115~1\AppData\Local\Temp\tfgen-hw-ecs-scrrt_dg\schema.txt", "r") as f:
    schema = json.load(f)
provider = schema["provider_schemas"]["registry.terraform.io/huaweicloud/huaweicloud"]

for res_name in ["huaweicloud_vpc_subnet", "huaweicloud_networking_secgroup", "huaweicloud_vpc"]:
    res = provider.get("resource_schemas", {}).get(res_name, {})
    attrs = list(res.get("block", {}).get("attributes", {}).keys())
    block_types = list(res.get("block", {}).get("block_types", {}).keys())
    print(f"=== {res_name} ===")
    print(f"  attrs: {sorted(attrs)}")
    print(f"  blocks: {sorted(block_types)}")
