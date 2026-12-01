#!/usr/bin/env python3
"""Render a .excalidraw scene to SVG (and PNG on macOS via qlmanage) for a quick visual check.

Usage: preview.py DIAGRAM.excalidraw [-o OUT.svg] [--png]
Approximate renderer: rectangles, lines/arrows, images (icons), text. Good enough to review layout;
for pixel-exact checks screenshot the real app (see SKILL.md).
"""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape


def render(scene):
    els = [e for e in scene["elements"] if not e.get("isDeleted")]
    if not els:
        return '<svg xmlns="http://www.w3.org/2000/svg"/>'
    xs = [e["x"] for e in els] + [e["x"] + e["width"] for e in els]
    ys = [e["y"] for e in els] + [e["y"] + e["height"] for e in els]
    m = 30
    x0, y0, x1, y1 = min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m
    side = max(x1 - x0, y1 - y0)  # square canvas: qlmanage thumbnails are square-cropped
    x1, y1 = x0 + side, y0 + side
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s %s %s %s" width="%d" height="%d">'
           % (x0, y0, x1 - x0, y1 - y0, x1 - x0, y1 - y0),
           '<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
           'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#545B64"/></marker></defs>',
           '<rect x="%s" y="%s" width="%s" height="%s" fill="#fff"/>' % (x0, y0, x1 - x0, y1 - y0)]

    def col(c):
        return "none" if c in (None, "transparent") else c

    for e in els:
        dash = ' stroke-dasharray="6 4"' if e.get("strokeStyle") == "dashed" else ""
        if e["type"] == "rectangle":
            out.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="%s" stroke-width="%s"%s/>'
                       % (e["x"], e["y"], e["width"], e["height"], col(e["backgroundColor"]),
                          col(e["strokeColor"]), e["strokeWidth"], dash))
        elif e["type"] in ("line", "arrow"):
            pts = " ".join("%s,%s" % (e["x"] + p[0], e["y"] + p[1]) for p in e["points"])
            if e["type"] == "line":
                out.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="%s"/>'
                           % (pts, col(e["backgroundColor"]), col(e["strokeColor"]), e["strokeWidth"]))
            else:
                ms = ' marker-start="url(#ah)"' if e.get("startArrowhead") else ""
                me = ' marker-end="url(#ah)"' if e.get("endArrowhead") else ""
                out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s"%s%s%s/>'
                           % (pts, col(e["strokeColor"]), e["strokeWidth"], dash, ms, me))
        elif e["type"] == "image":
            f = scene.get("files", {}).get(e.get("fileId"), {})
            out.append('<image x="%s" y="%s" width="%s" height="%s" href="%s"/>'
                       % (e["x"], e["y"], e["width"], e["height"], f.get("dataURL", "")))
        elif e["type"] == "text":
            anchor = {"left": "start", "center": "middle", "right": "end"}[e.get("textAlign", "left")]
            tx = e["x"] + {"start": 0, "middle": e["width"] / 2, "end": e["width"]}[anchor]
            lh = e["fontSize"] * 1.25
            for i, line in enumerate(e["text"].split("\n")):
                bg = ""
                if e.get("containerId"):
                    bg = ' paint-order="stroke" stroke="#fff" stroke-width="4"'
                out.append('<text x="%s" y="%s" font-family="Chalkboard SE, Comic Sans MS, cursive" font-size="%s" fill="%s" '
                           'text-anchor="%s"%s>%s</text>' % (tx, e["y"] + lh * (i + 0.8), e["fontSize"],
                                                              e["strokeColor"], anchor, bg, escape(line)))
    out.append("</svg>")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("diagram")
    ap.add_argument("-o", "--out")
    ap.add_argument("--png", action="store_true", help="also write PNG (macOS qlmanage)")
    args = ap.parse_args()
    src = Path(args.diagram)
    svg = Path(args.out) if args.out else src.with_suffix(".preview.svg")
    svg.write_text(render(json.loads(src.read_text())))
    print("svg:", svg)
    if args.png and shutil.which("qlmanage"):
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(["qlmanage", "-t", "-s", "1600", "-o", td, str(svg)], capture_output=True)
            produced = Path(td) / (svg.name + ".png")
            if produced.exists():
                png = svg.with_suffix(".png")
                shutil.move(str(produced), png)
                print("png:", png)


if __name__ == "__main__":
    main()
