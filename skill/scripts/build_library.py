#!/usr/bin/env python3
"""Build libraries/aws-official.excalidrawlib from the icon index (native vector elements).

Usage: build_library.py [--out PATH] [--kinds service,group,resource]

Items:
  - one per icon: 48px vector icon + caption (services, resources)
  - one per AWS group type: bordered container with group icon + label, ready to resize
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exlib  # noqa: E402
from aws_style import GROUP_STYLES, group_elements  # noqa: E402

REPO = exlib.SKILL_DIR.parent
DEFAULT_OUT = REPO / "libraries" / "aws-official.excalidrawlib"
KIND_ORDER = {"group": 0, "service": 1, "resource": 2}


def item(name, elements):
    return {"id": exlib.new_id("lib"), "status": "published", "created": exlib.now_ms(),
            "name": name, "elements": elements}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--kinds", default="group,service,resource")
    args = ap.parse_args()
    kinds = set(args.kinds.split(","))
    idx = exlib.load_index()
    items = []

    if "group" in kinds:
        for gtype in GROUP_STYLES:
            gid = exlib.new_id("grp")
            els = group_elements(gtype, 0, 0, 320, 200, label=None, group_ids=[gid])
            items.append(item("Group: " + GROUP_STYLES[gtype]["label"], els))

    icons = sorted(((s, m) for s, m in idx["icons"].items() if m["kind"] in kinds and m["kind"] != "group"),
                   key=lambda kv: (KIND_ORDER[kv[1]["kind"]], kv[1]["category"], kv[0]))
    for slug, meta in icons:
        gid = exlib.new_id("grp")
        els = exlib.icon_elements(slug, 0, 0, 48, gid)
        label = meta["name"]
        t = exlib.text(-26, 54, label, size=12, w=100, groupIds=[gid])
        els.append(t)
        items.append(item(label, els))

    lib = {"type": "excalidrawlib", "version": 2, "source": "system-design-aide (AWS %s)" % idx["package"],
           "libraryItems": items}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(lib, separators=(",", ":")))
    print("wrote %s: %d items, %.1f MB" % (out, len(items), out.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
