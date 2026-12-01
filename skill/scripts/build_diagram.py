#!/usr/bin/env python3
"""Spec (JSON) -> architecture diagram (.excalidraw) with official provider SVG icons.

Usage: build_diagram.py SPEC.json [-o OUT.excalidraw]

See references/spec-format.md. Layout is left-to-right: each node gets a column from the
longest path in the edge graph (override with "col"/"row"); inside every container, items are
placed in columns and stacked vertically; containers are sized bottom-up from their content.
Edges are orthogonal elbow arrows routed by routing.py.
Every node/group/edge carries customData.sda so edit_diagram.py can find it later.
"""
import argparse
import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exlib  # noqa: E402
import groups as G  # noqa: E402
import routing  # noqa: E402

ICON = 48
NODE_W = 150
LABEL_SIZE = 16
EDGE_LABEL_SIZE = 14
COL_GAP = 170
ROW_GAP = 56
PAD_X = 32
PAD_TOP = G.HEADER + 24
PAD_BOTTOM = 30
TITLE_SIZE = 28
ORIGIN = (90, 100)  # keeps the title clear of the app's top-left menu when opened at 100%


class SpecError(Exception):
    pass


def wrap(label, width=16):
    return "\n".join(textwrap.wrap(label, width)) or label


def node_size(n):
    lines = wrap(n.get("label", n["id"])).count("\n") + 1
    return NODE_W, ICON + 8 + lines * LABEL_SIZE * 1.25


# ------------------------------------------------------------------ validation

def validate(spec):
    provider = spec.setdefault("provider", exlib.DEFAULT_PROVIDER)
    nodes = {n["id"]: n for n in spec.get("nodes", [])}
    if len(nodes) != len(spec.get("nodes", [])):
        raise SpecError("duplicate node ids")
    errors = []
    for n in nodes.values():
        ref = exlib.resolve_icon(n.get("icon", ""), provider)
        if not ref:
            sugg = [s for _, s, _ in exlib.search_icons(n.get("icon", "") or n["id"], 5)]
            errors.append("node %r: unknown icon %r; try: %s" % (n["id"], n.get("icon"), ", ".join(sugg)))
        n["_icon"] = ref
    groups, seen_nodes = {}, set()

    def walk(g, parent):
        if g["id"] in groups or g["id"] in nodes:
            errors.append("duplicate id %r" % g["id"])
        try:
            g["_type"] = G.resolve_group_type(provider, g.get("type", "generic"))
        except ValueError as e:
            errors.append(str(e))
        g["_parent"] = parent
        groups[g["id"]] = g
        for nid in g.get("nodes", []):
            if nid not in nodes:
                errors.append("group %r references unknown node %r" % (g["id"], nid))
            elif nid in seen_nodes:
                errors.append("node %r is in more than one group" % nid)
            seen_nodes.add(nid)
            nodes.get(nid, {})["_group"] = g["id"]
        for c in g.get("children", []):
            walk(c, g["id"])

    for g in spec.get("groups", []):
        walk(g, None)
    for e in spec.get("edges", []):
        for k in ("from", "to"):
            if e.get(k) not in nodes:
                errors.append("edge %s->%s: unknown node %r" % (e.get("from"), e.get("to"), e.get(k)))
    if errors:
        raise SpecError("\n".join(errors))
    return nodes, groups


# ------------------------------------------------------------------ ranking

def ranks(nodes, edges):
    """Longest-path column per node (cycles broken by DFS order; `back` edges ranked reversed)."""
    out = {n: [] for n in nodes}
    for e in edges:
        if e.get("from") == e.get("to"):
            continue
        if e.get("back"):
            out[e["to"]].append(e["from"])
        else:
            out[e["from"]].append(e["to"])
    order, state = [], {}

    def dfs(u):
        state[u] = 1
        for v in out[u]:
            if state.get(v) == 1:
                continue
            if v not in state:
                dfs(v)
        state[u] = 2
        order.append(u)

    for n in nodes:
        if n not in state:
            dfs(n)
    pos = {u: i for i, u in enumerate(order)}
    rank = {n: 0 for n in nodes}
    for u in reversed(order):
        for v in out[u]:
            if pos[v] < pos[u]:
                rank[v] = max(rank[v], rank[u] + 1)
    for nid, n in nodes.items():
        if "col" in n:
            rank[nid] = n["col"]
    return rank


# ------------------------------------------------------------------ layout

class Box:
    def __init__(self, kind, ref, w=0, h=0):
        self.kind, self.ref, self.w, self.h = kind, ref, w, h
        self.items = []
        self.x = self.y = 0
        self.col = 0
        self.row = 0


def build_tree(spec, nodes, rank):
    def node_box(nid):
        b = Box("node", nodes[nid], *node_size(nodes[nid]))
        b.col, b.row = rank[nid], nodes[nid].get("row", 0)
        return b

    def group_box(g):
        b = Box("group", g)
        b.items = [group_box(c) for c in g.get("children", [])] + [node_box(n) for n in g.get("nodes", [])]
        b.col = g.get("col", min((i.col for i in b.items), default=0))
        b.row = g.get("row", min((i.row for i in b.items), default=0))
        return b

    root = Box("root", None)
    root.items = [group_box(g) for g in spec.get("groups", [])]
    root.items += [node_box(nid) for nid, n in nodes.items() if "_group" not in n]
    return root


def stretch(box, w):
    extra = w - box.w
    if extra > 0:
        box.w = w
        for it in box.items:
            it.x += extra / 2


def measure(box):
    """Size boxes bottom-up and position children relative to the box origin."""
    if box.kind == "node":
        return
    for it in box.items:
        measure(it)
    cols = sorted({it.col for it in box.items})
    colmap = {c: i for i, c in enumerate(cols)}
    columns = [[] for _ in cols]
    for it in box.items:
        columns[colmap[it.col]].append(it)
    is_group = box.kind == "group"
    if is_group and box.ref.get("stack") == "horizontal":
        columns = [[it] for it in sorted(box.items, key=lambda i: (i.col, i.row))]
    pad_x, pad_top, pad_bottom = (PAD_X, PAD_TOP, PAD_BOTTOM) if is_group else (0, 0, 0)
    x, max_h = pad_x, 0
    for colitems in columns:
        colitems.sort(key=lambda i: (i.row, i.kind != "group"))
        cw = max(i.w for i in colitems)
        y = pad_top
        for it in colitems:
            if it.kind == "group":
                stretch(it, cw)
                it.x = x
            else:
                it.x = x + (cw - it.w) / 2
            it.y = y
            y += it.h + ROW_GAP
        max_h = max(max_h, y - ROW_GAP)
        x += cw + COL_GAP
    inner_w = x - COL_GAP if columns else pad_x + 160
    box.w = max(inner_w + pad_x, 240 if is_group else 0)
    box.h = max(max_h + pad_bottom, pad_top + 40)
    for colitems in columns:
        col_h = sum(i.h for i in colitems) + ROW_GAP * (len(colitems) - 1)
        off = (max_h - pad_top - col_h) / 2
        for it in colitems:
            it.y += off


def place(box, ox, oy):
    box.x += ox
    box.y += oy
    for it in box.items:
        place(it, box.x, box.y)


# ------------------------------------------------------------------ emit

def node_elements(files, ref, nid, label, x, y):
    """Icon image (bindable, carries customData) + Excalifont label, grouped. Returns (els, image)."""
    gid = exlib.new_id("node")
    img = exlib.icon_image(files, ref, x, y, ICON, groupIds=[gid],
                           customData={"sda": {"kind": "node", "id": nid, "icon": ref}})
    txt = exlib.text(x + ICON / 2 - NODE_W / 2, y + ICON + 8, wrap(label), size=LABEL_SIZE, w=NODE_W,
                     groupIds=[gid])
    return [img, txt], img


def emit(box, ctx):
    if box.kind == "group":
        g = box.ref
        ges = G.group_elements(ctx["files"], ctx["provider"], g["_type"], box.x, box.y, box.w, box.h,
                               label=g.get("label"), group_ids=[exlib.new_id("grp")])
        ges[0]["customData"] = {"sda": {"kind": "group", "id": g["id"], "type": g["_type"]}}
        ctx["els"].extend(ges)
        header = [e for e in ges[1:]]
        hx0 = min(e["x"] for e in header)
        hy0 = min(e["y"] for e in header)
        hx1 = max(e["x"] + e["width"] for e in header)
        hy1 = max(e["y"] + e["height"] for e in header)
        ctx["obstacles"].append(((hx0, hy0, hx1 - hx0, hy1 - hy0), None))
    if box.kind == "node":
        n = box.ref
        ix = box.x + (box.w - ICON) / 2
        els, img = node_elements(ctx["files"], n["_icon"], n["id"], n.get("label", n["id"]), ix, box.y)
        ctx["els"].extend(els)
        ctx["images"][n["id"]] = img
        txt = els[1]
        lw = exlib.text_width(txt["text"], LABEL_SIZE)
        x0 = min(img["x"], txt["x"] + (txt["width"] - lw) / 2)
        x1 = max(img["x"] + ICON, txt["x"] + (txt["width"] + lw) / 2)
        ctx["obstacles"].append(((x0, img["y"], x1 - x0, txt["y"] + txt["height"] - img["y"]), n["id"]))
        return
    for it in sorted(box.items, key=lambda i: i.kind == "node"):
        emit(it, ctx)


def arrow_from_route(route, src_img, dst_img, e, color):
    pts = route["points"]
    x0, y0 = pts[0]
    rel = [[round(px - x0, 2), round(py - y0, 2)] for px, py in pts]
    xs, ys = [p[0] for p in rel], [p[1] for p in rel]
    a = exlib.base("arrow", x0, y0, max(xs) - min(xs), max(ys) - min(ys), strokeColor=color, strokeWidth=2,
                   strokeStyle="dashed" if e.get("style") == "dashed" else "solid",
                   customData={"sda": {"kind": "edge", "from": e["from"], "to": e["to"]}})
    a.update({
        "points": rel, "lastCommittedPoint": None,
        "startBinding": {"elementId": src_img["id"], "mode": "orbit", "fixedPoint": route["start_fp"]},
        "endBinding": {"elementId": dst_img["id"], "mode": "orbit", "fixedPoint": route["end_fp"]},
        "startArrowhead": "arrow" if e.get("bidirectional") else None, "endArrowhead": "arrow",
        "elbowed": True, "fixedSegments": None, "startIsSpecial": None, "endIsSpecial": None,
        "roundness": None,
    })
    src_img["boundElements"].append({"id": a["id"], "type": "arrow"})
    dst_img["boundElements"].append({"id": a["id"], "type": "arrow"})
    out = [a]
    if e.get("label"):
        cx, cy = route["label_center"]
        t = exlib.text(cx, cy, e["label"], size=EDGE_LABEL_SIZE, containerId=a["id"], strokeColor=color)
        t["x"] -= t["width"] / 2
        t["y"] -= t["height"] / 2
        t["verticalAlign"] = "middle"
        a["boundElements"].append({"id": t["id"], "type": "text"})
        out.append(t)
    return out


def edge_label_size(e):
    if not e.get("label"):
        return None
    return (exlib.text_width(e["label"], EDGE_LABEL_SIZE) + 8, EDGE_LABEL_SIZE * 1.25 + 4)


def build(spec):
    nodes, groups = validate(spec)
    provider = spec["provider"]
    rank = ranks(nodes, spec.get("edges", []))
    root = build_tree(spec, nodes, rank)
    measure(root)
    top = TITLE_SIZE * 2.4 + 20 if spec.get("title") else 0
    place(root, ORIGIN[0], ORIGIN[1] + top)
    files = exlib.Files()
    ctx = {"files": files, "provider": provider, "els": [], "images": {}, "obstacles": []}
    if spec.get("title"):
        ctx["els"].append(exlib.text(ORIGIN[0], ORIGIN[1], spec["title"], size=TITLE_SIZE, align="left"))
        if spec.get("subtitle"):
            ctx["els"].append(exlib.text(ORIGIN[0], ORIGIN[1] + TITLE_SIZE * 1.45, spec["subtitle"], size=16,
                                         align="left",
                                         strokeColor="#545B64"))
    emit(root, ctx)
    edges = spec.get("edges", [])
    boxes = {nid: (im["x"], im["y"], im["width"], im["height"]) for nid, im in ctx["images"].items()}
    routes = routing.route_edges(boxes, ctx["obstacles"],
                                 [{"from": e["from"], "to": e["to"], "label_size": edge_label_size(e)}
                                  for e in edges])
    color = G.edge_color(provider)
    for e, r in zip(edges, routes):
        ctx["els"].extend(arrow_from_route(r, ctx["images"][e["from"]], ctx["images"][e["to"]], e, color))
    return exlib.scene(ctx["els"], files, spec.get("title", ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("-o", "--out")
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text())
    try:
        sc = build(spec)
    except SpecError as e:
        sys.exit("spec error:\n" + str(e))
    out = Path(args.out) if args.out else Path(str(args.spec).replace(".spec.json", "").replace(".json", "")
                                               + ".excalidraw")
    sc["appState"]["name"] = out.name[: -len(".excalidraw")] if out.name.endswith(".excalidraw") else out.stem
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(sc, indent=1))
    n_nodes = sum(1 for e in sc["elements"] if (e.get("customData") or {}).get("sda", {}).get("kind") == "node")
    print("wrote %s (%d nodes, %d edges, %d elements, %d icon files)" % (
        out, n_nodes, len(spec.get("edges", [])), len(sc["elements"]), len(sc["files"])))


if __name__ == "__main__":
    main()
