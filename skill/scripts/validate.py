#!/usr/bin/env python3
"""Structural checks for a .excalidraw scene. Exit 1 on problems.

Usage: validate.py FILE [FILE...]
Checks: unique ids, required fields, arrow bindings point at live elements and are
back-referenced in boundElements, bound text containers exist, image fileIds exist in files,
texts use Excalifont, elbow arrows are axis-aligned.
"""
import json
import sys

REQUIRED = ("id", "type", "x", "y", "width", "height", "angle", "strokeColor", "backgroundColor",
            "fillStyle", "strokeWidth", "roughness", "opacity", "seed", "version", "versionNonce",
            "isDeleted", "groupIds", "boundElements")


def check(path):
    data = json.load(open(path))
    errs = []
    if data.get("type") != "excalidraw" or data.get("version") != 2:
        errs.append("not an excalidraw v2 scene")
    els = [e for e in data.get("elements", []) if not e.get("isDeleted")]
    ids = [e["id"] for e in els]
    if len(ids) != len(set(ids)):
        errs.append("duplicate element ids")
    by = {e["id"]: e for e in els}
    for e in els:
        miss = [k for k in REQUIRED if k not in e]
        if miss:
            errs.append("%s missing %s" % (e["id"], miss))
        if e["type"] == "arrow":
            for k in ("startBinding", "endBinding"):
                b = e.get(k)
                if b:
                    t = by.get(b["elementId"])
                    if not t:
                        errs.append("%s %s -> missing %s" % (e["id"], k, b["elementId"]))
                    elif not any(x["id"] == e["id"] for x in t.get("boundElements") or []):
                        errs.append("%s not back-referenced by %s" % (e["id"], t["id"]))
        if e["type"] == "text" and e.get("containerId") and e["containerId"] not in by:
            errs.append("text %s container %s missing" % (e["id"], e["containerId"]))
        for b in e.get("boundElements") or []:
            if b["id"] not in by:
                errs.append("%s boundElements -> missing %s" % (e["id"], b["id"]))
        if e["type"] == "text" and e.get("fontFamily") != 5:
            errs.append("text %s not Excalifont (fontFamily %s)" % (e["id"], e.get("fontFamily")))
        if e["type"] == "arrow" and e.get("elbowed"):
            pts = e["points"]
            for a, b in zip(pts, pts[1:]):
                if abs(a[0] - b[0]) > 0.5 and abs(a[1] - b[1]) > 0.5:
                    errs.append("elbow arrow %s has a diagonal segment" % e["id"])
                    break
        if e["type"] == "image" and e.get("fileId") not in data.get("files", {}):
            errs.append("image %s fileId missing" % e["id"])
    return errs


def main():
    bad = 0
    for p in sys.argv[1:]:
        errs = check(p)
        print("%s: %s" % (p, "OK" if not errs else "%d problem(s)" % len(errs)))
        for e in errs[:20]:
            print("  -", e)
        bad |= bool(errs)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
