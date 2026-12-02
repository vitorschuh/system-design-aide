#!/usr/bin/env python3
"""Build an icon palette scene: every official icon of a provider, labelled, by category.

Excalidraw libraries can't hold images (inserting a library item passes files=None), so the
official SVGs can't live in the Library sidebar. Instead, open this palette in a second tab,
select an icon+label (they're grouped), Cmd+C, and Cmd+V into your diagram: the image data
travels with the clipboard. Same 48px icon + Excalifont label as the generated nodes.

Usage: build_palette.py [provider=aws] [-o OUT.excalidraw] [--open]
"""
import argparse
import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exlib  # noqa: E402

ICON, CELL_W, CELL_H, COLS, LABEL = 48, 130, 120, 12, 12
REPO = Path(__file__).resolve().parent.parent.parent
KIND_ORDER = {"service": 0, "resource": 1, "group": 2}
KIND_TITLE = {"service": "Services", "resource": "Resources", "group": "Groups"}


def build(provider):
    index = exlib.load_index(provider)["icons"]
    sections = {}
    for slug, meta in index.items():
        sections.setdefault((meta["kind"], meta["category"]), []).append((slug, meta))
    files, els, y = exlib.Files(), [], 0
    for (kind, cat) in sorted(sections, key=lambda k: (KIND_ORDER.get(k[0], 9), k[1])):
        items = sorted(sections[(kind, cat)], key=lambda s: s[1]["name"].lower())
        els.append(exlib.text(0, y, "%s - %s (%d)" % (KIND_TITLE.get(kind, kind), cat, len(items)),
                              size=28, align="left"))
        y += 60
        for i, (slug, meta) in enumerate(items):
            x, cy = (i % COLS) * CELL_W, y + (i // COLS) * CELL_H
            gid = exlib.new_id("grp")
            ref = "%s:%s" % (provider, slug)
            els.append(exlib.icon_image(files, ref, x + (CELL_W - ICON) / 2, cy, ICON, groupIds=[gid],
                                        customData={"icon": ref}))
            label = "\n".join(textwrap.wrap(meta["name"], 18)[:3])
            els.append(exlib.text(x, cy + ICON + 6, label, size=LABEL, w=CELL_W - 10, groupIds=[gid]))
        y += ((len(items) + COLS - 1) // COLS) * CELL_H + 40
    sc = exlib.scene(els, files, "%s-icon-palette" % provider)
    sc["appState"].update({"zoom": {"value": 0.5}, "scrollX": 40, "scrollY": 40})
    return sc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("provider", nargs="?", default=exlib.DEFAULT_PROVIDER)
    ap.add_argument("-o", "--out")
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args()
    if a.open and not a.out:
        import open_diagram
        open_diagram.ensure_services()
        return open_diagram.open_url(open_diagram.palette_url(a.provider), False)
    out = Path(a.out) if a.out else REPO / "diagrams" / ("%s-icon-palette.excalidraw" % a.provider)
    out.parent.mkdir(parents=True, exist_ok=True)
    sc = build(a.provider)
    out.write_text(json.dumps(sc))
    print("palette: %s (%d icons)" % (out, len(sc["files"])))


if __name__ == "__main__":
    main()
