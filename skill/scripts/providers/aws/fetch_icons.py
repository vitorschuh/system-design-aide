#!/usr/bin/env python3
"""Download the official AWS Architecture Icons package and build the icon index.

Usage:
  fetch_icons.py                 # scrape aws.amazon.com/architecture/icons for the latest zip
  fetch_icons.py --zip PATH      # use an already-downloaded package zip
  fetch_icons.py --url URL       # explicit package URL

Output (relative to the skill dir), paths in the index are relative to assets/icons/aws/:
  assets/icons/aws/service/<slug>.svg    Architecture-Service icons (64px set)
  assets/icons/aws/resource/<slug>.svg   Resource icons (48px, light variant)
  assets/icons/aws/group/<slug>.svg      Architecture-Group icons (32px, light variant)
  assets/icons/aws/index.json            {"package", "icons": {slug: {...}}, "aliases": {alias: slug}}

SVGs are copied unmodified. Stdlib only.
"""
import argparse
import io
import json
import re
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[3]
ICON_DIR = SKILL_DIR / "assets" / "icons" / "aws"
INDEX_PATH = ICON_DIR / "index.json"
ICONS_PAGE = "https://aws.amazon.com/architecture/icons/"
UA = {"User-Agent": "Mozilla/5.0 (aws-icon-fetcher)"}

# Hand-curated aliases for names people actually say. Values are slugs produced below.
MANUAL_ALIASES = {
    "alb": "elastic-load-balancing-application-load-balancer",
    "nlb": "elastic-load-balancing-network-load-balancer",
    "elb": "elastic-load-balancing",
    "load-balancer": "elastic-load-balancing",
    "sqs": "simple-queue-service",
    "sns": "simple-notification-service",
    "ses": "simple-email-service",
    "s3": "simple-storage-service",
    "apigw": "api-gateway",
    "api-gw": "api-gateway",
    "ddb": "dynamodb",
    "rds": "rds",
    "aurora": "aurora",
    "redis": "elasticache",
    "memcached": "elasticache",
    "cache": "elasticache",
    "cdn": "cloudfront",
    "dns": "route-53",
    "route53": "route-53",
    "msk": "managed-streaming-for-apache-kafka",
    "kafka": "managed-streaming-for-apache-kafka",
    "kinesis": "kinesis-data-streams",
    "firehose": "data-firehose",
    "opensearch": "opensearch-service",
    "elasticsearch": "opensearch-service",
    "ecs": "elastic-container-service",
    "eks": "elastic-kubernetes-service",
    "ecr": "elastic-container-registry",
    "efs": "efs",
    "ebs": "elastic-block-store",
    "iam": "identity-and-access-management",
    "kms": "key-management-service",
    "waf": "waf",
    "step-functions": "step-functions",
    "sfn": "step-functions",
    "eventbridge": "eventbridge",
    "glue": "glue",
    "emr": "emr",
    "athena": "athena",
    "redshift": "redshift",
    "sagemaker": "sagemaker-ai",
    "bedrock": "bedrock",
    "vpc": "virtual-private-cloud",
    "nat": "vpc-nat-gateway",
    "nat-gateway": "vpc-nat-gateway",
    "igw": "vpc-internet-gateway",
    "internet-gateway": "vpc-internet-gateway",
    "user": "user",
    "users": "users",
    "client": "client",
    "mobile": "mobile-client",
    "browser": "client",
    "internet": "internet",
    "server": "server",
    "on-prem": "group-corporate-data-center",
}

STOP_PREFIXES = ("amazon-", "aws-")


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return re.sub(r"-+", "-", s)


def strip_vendor(slug: str) -> str:
    for p in STOP_PREFIXES:
        if slug.startswith(p):
            return slug[len(p):]
    return slug


def find_package_url() -> str:
    req = urllib.request.Request(ICONS_PAGE, headers=UA)
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    urls = sorted(set(re.findall(r"https://[^\"' ]+/Icon-package_[0-9]+[^\"' ]*\.zip", html)))
    if not urls:
        sys.exit("Could not find Icon-package zip on %s; download it manually and pass --zip" % ICONS_PAGE)
    return urls[-1]


def load_zip(args) -> tuple:
    if args.zip:
        return zipfile.ZipFile(args.zip), Path(args.zip).name
    url = args.url or find_package_url()
    print("downloading", url, file=sys.stderr)
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
    return zipfile.ZipFile(io.BytesIO(data)), url.rsplit("/", 1)[-1]


def classify(path: str):
    """Return (kind, display_name, category) for wanted SVGs, else None."""
    if "__MACOSX" in path or not path.endswith(".svg"):
        return None
    parts = path.split("/")
    fname = parts[-1][:-4]
    top = next((p for p in parts if re.match(r"(Architecture-Service|Architecture-Group|Resource)-Icons", p)), None)
    if top is None:
        return None
    if top.startswith("Architecture-Service"):
        m = re.match(r"Arch_(.+)_64$", fname)
        if not m:
            return None
        cat = next((p[5:] for p in parts if p.startswith("Arch_") and p != parts[-1]), "")
        return "service", m.group(1), cat
    if top.startswith("Architecture-Group"):
        if fname.endswith("_Dark"):
            return None
        m = re.match(r"(.+)_32$", fname)
        return ("group", m.group(1), "Groups") if m else None
    # Resource icons
    if fname.endswith("_Dark"):
        return None
    m = re.match(r"Res_(.+?)_48(_Light)?$", fname)
    if not m:
        return None
    cat = next((p[4:] for p in parts if p.startswith("Res_") and p != parts[-1]), "")
    return "resource", m.group(1), cat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip")
    ap.add_argument("--url")
    args = ap.parse_args()

    zf, package = load_zip(args)
    for kind in ("service", "resource", "group"):
        if (ICON_DIR / kind).exists():
            shutil.rmtree(ICON_DIR / kind)
    icons, aliases = {}, {}

    for info in zf.infolist():
        c = classify(info.filename)
        if not c:
            continue
        kind, name, cat = c
        slug = slugify(name)
        if kind == "group":
            slug = "group-" + slug
        elif kind == "resource" and slug in icons:
            slug = "res-" + slug
        if slug in icons:
            continue
        out = ICON_DIR / kind / (slug + ".svg")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(zf.read(info))
        icons[slug] = {
            "name": name.replace("-", " "),
            "kind": kind,
            "category": cat.replace("-", " "),
            "path": str(out.relative_to(ICON_DIR)),
        }

    # Derived aliases: vendor-stripped names (services win over resources).
    for kind in ("resource", "service"):
        for slug, meta in icons.items():
            if meta["kind"] != kind:
                continue
            short = strip_vendor(slug)
            if short != slug and short not in icons:
                aliases[short] = slug
            if kind == "resource" and "_" in meta["name"]:
                pass

    def resolve(target):
        if target in icons:
            return target
        if target in aliases:
            return aliases[target]
        for pref in ("amazon-", "aws-"):
            if pref + target in icons:
                return pref + target
        return None

    missing = []
    for alias, target in MANUAL_ALIASES.items():
        r = resolve(target)
        if r:
            aliases[alias] = r
        else:
            missing.append((alias, target))

    INDEX_PATH.write_text(json.dumps({"package": package, "icons": icons, "aliases": aliases}, indent=1, sort_keys=True))
    counts = {}
    for m in icons.values():
        counts[m["kind"]] = counts.get(m["kind"], 0) + 1
    print("package:", package)
    print("icons:", counts, "aliases:", len(aliases))
    if missing:
        print("WARNING unresolved manual aliases:", missing, file=sys.stderr)


if __name__ == "__main__":
    main()
