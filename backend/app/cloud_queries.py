"""Cloud resource queries for real-time loading. Credentials in-memory only."""
from __future__ import annotations
import hashlib, hmac, json
from datetime import datetime, timezone
from urllib.parse import quote, urlparse, parse_qsl
try:
    import httpx
except ImportError:
    httpx = None

class CloudQueryError(ValueError):
    pass

def _huawei_sign(method, url, headers, body, ak, sk):
    parsed = urlparse(url)
    host = parsed.hostname or ""
    uri = parsed.path or "/"
    qs = sorted(parse_qsl(parsed.query, keep_blank_values=True))
    cqs = "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in qs)
    d = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    sh = {"host": host, "x-sdk-date": d}
    ch = "".join(f"{k}:{v}\n" for k, v in sorted(sh.items()))
    shn = ";".join(sorted(sh.keys()))
    hp = hashlib.sha256(body).hexdigest()
    cr = f"{method.upper()}\n{uri}\n{cqs}\n{ch}\n{shn}\n{hp}"
    hc = hashlib.sha256(cr.encode()).hexdigest()
    sts = f"SDK-HMAC-SHA256\n{d}\n{hc}"
    sig = hmac.new(sk.encode(), sts.encode(), hashlib.sha256).hexdigest()
    headers["x-sdk-date"] = d
    headers["Authorization"] = f"SDK-HMAC-SHA256 Access={ak}, SignedHeaders={shn}, Signature={sig}"
    return headers

def _huawei_request(method, url, ak, sk, security_token=None, body=None):
    if httpx is None:
        raise CloudQueryError("httpx not available")
    body_bytes = b""
    headers = {"Content-Type": "application/json"}
    if security_token:
        headers["X-Security-Token"] = security_token
    if body is not None:
        body_bytes = json.dumps(body).encode("utf-8")
    headers = _huawei_sign(method, url, headers, body_bytes, ak, sk)
    resp = httpx.request(method, url, headers=headers, content=body_bytes, timeout=30)
    if resp.status_code >= 400:
        raise CloudQueryError(f"API error {resp.status_code}: {resp.text[:500]}")
    return resp.json()

def huawei_list_images(region, ak, sk, security_token=None):
    data = _huawei_request("GET", f"https://ims.{region}.myhuaweicloud.com/v2/images", ak, sk, security_token)
    return [{"id": i.get("id",""), "name": i.get("name",""), "os": i.get("__os_version","")} for i in data.get("images",[])]

def huawei_list_flavors(region, ak, sk, security_token=None):
    data = _huawei_request("GET", f"https://ecs.{region}.myhuaweicloud.com/v1/{region}/flavors", ak, sk, security_token)
    return [{"id": f.get("id",""), "name": f.get("name",""), "vcpus": str(f.get("vcpus","")), "ram": str(f.get("ram",""))} for f in data.get("flavors",[])]

def huawei_list_azs(region, ak, sk, security_token=None):
    data = _huawei_request("GET", f"https://ecs.{region}.myhuaweicloud.com/v1/{region}/availability-zones", ak, sk, security_token)
    return [{"id": a.get("zoneName",""), "name": a.get("zoneName","")} for a in data.get("availabilityZoneInfo",[])]

def _get_boto3():
    try:
        import boto3
        return boto3
    except ImportError:
        raise CloudQueryError("boto3 not installed. Run: pip install boto3")

def aws_list_amis(region, akid, sk):
    b = _get_boto3()
    ec2 = b.client("ec2", region_name=region, aws_access_key_id=akid, aws_secret_access_key=sk)
    images = []
    for owner, filt, osl in [("amazon","al2023-ami-*","Amazon Linux 2023"),("099720109377","ubuntu/images/*/ubuntu-jammy-*","Ubuntu 22.04")]:
        r = ec2.describe_images(Owners=[owner], Filters=[{"Name":"name","Values":[filt]}])
        for i in r.get("Images",[]):
            images.append({"id": i.get("ImageId",""), "name": i.get("Name",""), "os": osl})
    return images

def aws_list_instance_types(region, akid, sk):
    b = _get_boto3()
    ec2 = b.client("ec2", region_name=region, aws_access_key_id=akid, aws_secret_access_key=sk)
    types = []
    for page in ec2.get_paginator("describe_instance_types").paginate():
        for it in page.get("InstanceTypes",[]):
            info = it.get("InstanceTypeInfo",{})
            types.append({"id": it.get("InstanceType",""), "name": it.get("InstanceType",""), "vcpus": str(info.get("VCpuInfo",{}).get("DefaultVCpus","")), "ram": str(info.get("MemoryInfo",{}).get("SizeInMiB",""))})
    return types

def aws_list_azs(region, akid, sk):
    b = _get_boto3()
    ec2 = b.client("ec2", region_name=region, aws_access_key_id=akid, aws_secret_access_key=sk)
    r = ec2.describe_availability_zones()
    return [{"id": a.get("ZoneName",""), "name": a.get("ZoneName","")} for a in r.get("AvailabilityZones",[])]