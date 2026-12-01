#!/usr/bin/env python3
"""Spec (JSON) -> AWS-style .excalidraw diagram with native vector icons.

Usage: build_diagram.py SPEC.json [-o OUT.excalidraw]

See references/spec-format.md. Layout is left-to-right: each node gets a column from the
longest path in the edge graph (override with "col"/"row"); inside every container, items are
placed in columns and stacked vertically; containers are sized bottom-up from their content.
Every node/group carries customData.sda = {"kind", "id"} so edit_diagram.py can find it later.
"""
import argparse
import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exlib  # noqa: E402
from aws_style import EDGE_COLOR, HEADER, group_elements, resolve_group_type  # noqa: E402

ICON = 48
NODE_W = 140
LABEL_SIZE = 13
COL_GAP = 90
ROW_GAP = 36
PAD_X = 28
PAD_TOP = HEADER + 18
PAD_BOTTOM = 26
TITLE_SIZE = 24


class SpecError(Exception):
    pass


def wrap(label, width=18):
    return "\n".join(textwrap.wrap(label, width)) or label


def node_size(n):
    lines = wrap(n.get("label", n["id"])).count("\n") + 1
    return NODE_W, ICON + 8 + lines * LABEL_SIZE * 1.25


# ------------------------------------------------------------------ validation

def validate(spec):
    nodes = {n["id"]: n for n in spec.get("nodes", [])}
    if len(nodes) != len(spec.get("nodes", [])):
        raise SpecError("duplicate node ids")
    errors = []
    for n in nodes.values():
        slug = exlib.resolve_icon(n.get("icon", ""))
        if not slug:
            sugg = [s for _, s, _ in exlib.search_icons(n.get("icon", "") or n["id"], 5)]
            errors.append("node %r: unknown icon %r; try: %s" % (n["id"], n.get("icon"), ", ".join(sugg)))
        n["_slug"] = slug
    groups, seen_nodes = {}, set()

    def walk(g, parent):
        if g["id"] in groups or g["id"] in nodes:
            errors.append("duplicate id %r" % g["id"])
        try:
            g["_type"] = resolve_group_type(g.get("type", "generic"))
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
    """Longest-path column per node (cycles broken by DFS order)."""
    out = {n: [] for n in nodes}
    for e in edges:
        if e.get("from") == e.get("to"):
            continue
        if e.get("back"):  # drawn as-is, but ranked as if reversed (target sits left of source)
            out[e["to"]].append(e["from"])
        else:
            out[e["from"]].append(e["to"])
    order, state = [], {}

    def dfs(u):
        state[u] = 1
        for v in out[u]:
            if state.get(v) == 1:
                continue  # back edge -> ignore
            if v not in state:
                dfs(v)
        state[u] = 2
        order.append(u)

    for n in nodes:
        if n not in state:
            dfs(n)
    rank = {n: 0 for n in nodes}
    for u in reversed(order):
        for v in out[u]:
            if order.index(v) < order.index(u):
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


def build_tree(spec, nodes, groups, rank):
    def node_box(nid):
        b = Box("node", nodes[nid], *node_size(nodes[nid]))
        b.col, b.row = rank[nid], nodes[nid].get("row", 0)
        return b

    def group_box(g):
        b = Box("group", g)
        b.items = [group_box(c) for c in g.get("children", [])] + [node_box(n) for n in g.get("nodes", [])]
        if not b.items:
            b.col = 0
        else:
            b.col = g.get("col", min(i.col for i in b.items))
        b.row = g.get("row", min((i.row for i in b.items), default=0))
        return b

    root = Box("root", None)
    root.items = [group_box(g) for g in spec.get("groups", [])]
    root.items += [node_box(nid) for nid, n in nodes.items() if "_group" not in n]
    return root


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
    stack_h = box.kind == "group" and box.ref.get("stack") == "horizontal"
    pad_x, pad_top, pad_bottom = (PAD_X, PAD_TOP, PAD_BOTTOM) if box.kind == "group" else (0, 0, 0)
    if stack_h:  # one row: everything side by side in item order
        columns = [[it] for it in sorted(box.items, key=lambda i: (i.col, i.row))]
    x = pad_x
    max_h = 0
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
    box.w = max(inner_w + pad_x, 220 if box.kind == "group" else 0)
    box.h = max(max_h + pad_bottom, pad_top + 40)
    # vertically centre short columns against the tallest one
    for colitems in columns:
        col_h = sum(i.h for i in colitems) + ROW_GAP * (len(colitems) - 1)
        off = (max_h - pad_top - col_h) / 2
        for it in colitems:
            it.y += off


def stretch(box, w):
    """Widen a measured group to w, keeping its content centred."""
    extra = w - box.w
    if extra <= 0:
        return
    box.w = w
    for it in box.items:
        it.x += extra / 2


def place(box, ox, oy):
    box.x += ox
    box.y += oy
    for it in box.items:
        place(it, box.x, box.y)


# ------------------------------------------------------------------ emit

def emit(box, els, node_hit):
    if box.kind == "group":
        g = box.ref
        gid = exlib.new_id("grp")
        ges = group_elements(g["_type"], box.x, box.y, box.w, box.h, label=g.get("label"), group_ids=[gid])
        ges[0]["customData"] = {"sda": {"kind": "group", "id": g["id"], "type": g["_type"]}}
        els.extend(ges)
    if box.kind == "node":
        n = box.ref
        gid = exlib.new_id("node")
        ix = box.x + (box.w - ICON) / 2
        hit = exlib.rect(ix, box.y, ICON, ICON, strokeColor="transparent", groupIds=[gid],
                         customData={"sda": {"kind": "node", "id": n["id"], "icon": n["_slug"]}})
        els.append(hit)
        els.extend(exlib.icon_elements(n["_slug"], ix, box.y, ICON, gid))
        label = wrap(n.get("label", n["id"]))
        els.append(exlib.text(box.x, box.y + ICON + 6, label, size=LABEL_SIZE, w=box.w, groupIds=[gid],
                              strokeColor="#232F3E"))
        node_hit[n["id"]] = hit
        return
    for it in sorted(box.items, key=lambda i: i.kind == "node"):
        emit(it, els, node_hit)


def anchor(r, toward):
    """Point on the side of rect r facing point `toward`."""
    cx, cy = r["x"] + r["width"] / 2, r["y"] + r["height"] / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    gap = 6
    if abs(dx) >= abs(dy):
        return (r["x"] + r["width"] + gap if dx > 0 else r["x"] - gap, cy)
    return (cx, r["y"] + r["height"] + gap if dy > 0 else r["y"] - gap)


def add_edge(els, src, dst, e):
    c_s = (src["x"] + src["width"] / 2, src["y"] + src["height"] / 2)
    c_d = (dst["x"] + dst["width"] / 2, dst["y"] + dst["height"] / 2)
    p1, p2 = anchor(src, c_d), anchor(dst, c_s)
    a = exlib.arrow(p1[0], p1[1], p2[0], p2[1], start_id=src["id"], end_id=dst["id"], color=EDGE_COLOR,
                    strokeStyle="dashed" if e.get("style") == "dashed" else "solid",
                    customData={"sda": {"kind": "edge", "from": e["from"], "to": e["to"]}})
    if e.get("bidirectional"):
        a["startArrowhead"] = "arrow"
    for r in (src, dst):
        r["boundElements"].append({"id": a["id"], "type": "arrow"})
    els.append(a)
    if e.get("label"):
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        t = exlib.text(mx, my, e["label"], size=12, containerId=a["id"], strokeColor="#545B64")
        t["x"] -= t["width"] / 2
        t["y"] -= t["height"] / 2
        t["verticalAlign"] = "middle"
        a["boundElements"].append({"id": t["id"], "type": "text"})
        els.append(t)


def build(spec):
    nodes, groups = validate(spec)
    rank = ranks(nodes, spec.get("edges", []))
    root = build_tree(spec, nodes, groups, rank)
    measure(root)
    top = TITLE_SIZE * 2 + 20 if spec.get("title") else 0
    place(root, 0, top)
    els, node_hit = [], {}
    if spec.get("title"):
        els.append(exlib.text(0, 0, spec["title"], size=TITLE_SIZE, align="left", strokeColor="#232F3E"))
        if spec.get("subtitle"):
            els.append(exlib.text(0, TITLE_SIZE * 1.4, spec["subtitle"], size=14, align="left",
                                  strokeColor="#545B64"))
    emit(root, els, node_hit)
    for e in spec.get("edges", []):
        add_edge(els, node_hit[e["from"]], node_hit[e["to"]], e)
    return exlib.scene(els, spec.get("title", ""))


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
    out = Path(args.out) if args.out else Path(args.spec).with_suffix("").with_suffix(".excalidraw")
    if out.name.endswith(".spec"):
        out = out.with_name(out.name[:-5] + ".excalidraw")
    sc["appState"]["name"] = out.name[: -len(".excalidraw")] if out.name.endswith(".excalidraw") else out.stem
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(sc, indent=1))
    n_nodes = sum(1 for e in sc["elements"] if (e.get("customData") or {}).get("sda", {}).get("kind") == "node")
    print("wrote %s (%d nodes, %d edges, %d elements)" % (out, n_nodes, len(spec.get("edges", [])),
                                                          len(sc["elements"])))


if __name__ == "__main__":
    main()
