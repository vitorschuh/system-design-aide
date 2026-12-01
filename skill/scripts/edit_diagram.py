#!/usr/bin/env python3
"""Incremental edits on an existing .excalidraw (keeps manual edits made in the editor).

Usage:
  edit_diagram.py FILE list
  edit_diagram.py FILE add-node --id ID --icon ICON --label TEXT
                                (--right-of REF | --below REF | --left-of REF | --above REF | --at X,Y)
                                [--in GROUP]   # grows GROUP (and its ancestors) to fit
  edit_diagram.py FILE add-edge --from REF --to REF [--label TEXT] [--dashed] [--bidirectional]
  edit_diagram.py FILE remove REF               # node (+ its arrows) or group (border/header only)
  edit_diagram.py FILE remove-edge --from REF --to REF
  edit_diagram.py FILE relabel REF "New label"

REF = spec id (customData) or the caption text. Icons copy-pasted in the editor keep the
original's id and are listed as <id>~2, <id>~3...; SVGs dragged in by hand are listed by the
nearest caption below them, or as img:<elementId>.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exlib  # noqa: E402
import routing  # noqa: E402
from build_diagram import arrow_from_route, edge_label_size, node_elements, wrap  # noqa: E402
import groups as G  # noqa: E402

GAP_X, GAP_Y = 260, 170


def sda(e):
    return (e.get("customData") or {}).get("sda") or {}


class Scene:
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text())
        self.data["elements"] = [e for e in self.data["elements"] if not e.get("isDeleted")]
        self.files = exlib.Files(self.data.get("files"))

    @property
    def els(self):
        return self.data["elements"]

    def by_id(self):
        return {e["id"]: e for e in self.els}

    def save(self):
        self.data["elements"] = [e for e in self.els if not e.get("isDeleted")]
        used = {e.get("fileId") for e in self.els if e["type"] == "image"}
        self.data["files"] = {k: v for k, v in self.files.map.items() if k in used}
        self.path.write_text(json.dumps(self.data, indent=1))

    def members(self, gid):
        return [e for e in self.els if gid in e.get("groupIds", [])]

    def caption(self, img):
        """Text grouped with the image, else the closest text right below it."""
        if img["groupIds"]:
            t = [e for e in self.members(img["groupIds"][0]) if e["type"] == "text"]
            if t:
                return t[-1]
        cx = img["x"] + img["width"] / 2
        below = [e for e in self.els if e["type"] == "text" and not e.get("containerId")
                 and 0 <= e["y"] - (img["y"] + img["height"]) < 30 and e["x"] <= cx <= e["x"] + e["width"]]
        return below[0] if below else None

    def nodes(self):
        """{ref: {"img": el, "label": str, "managed": bool}} for every icon image (not group badges)."""
        badge_gids = {e["groupIds"][0] for e in self.els if sda(e).get("kind") == "group" and e["groupIds"]}
        out = {}
        for e in self.els:
            if e["type"] != "image" or (e["groupIds"] and e["groupIds"][-1] in badge_gids):
                continue
            cap = self.caption(e)
            label = cap["text"].replace("\n", " ") if cap else ""
            m = sda(e)
            if m.get("kind") == "node":
                ref, k = m["id"], 2
                while ref in out:
                    ref, k = "%s~%d" % (m["id"], k), k + 1
                out[ref] = {"img": e, "label": label, "managed": True}
            else:
                out[label or "img:" + e["id"]] = {"img": e, "label": label, "managed": False}
        return out

    def groups(self):
        return {sda(e)["id"]: e for e in self.els if sda(e).get("kind") == "group"}

    def find_node(self, ref):
        ns = self.nodes()
        if ref in ns:
            return ref, ns[ref]
        for k, v in ns.items():
            if v["label"].lower() == ref.lower() or k.lower() == ref.lower():
                return k, v
        sys.exit("node %r not found; known: %s" % (ref, ", ".join(sorted(ns))))

    def delete(self, victims):
        ids = {e["id"] for e in victims}
        self.data["elements"] = [e for e in self.els if e["id"] not in ids]
        for e in self.els:
            if e.get("boundElements"):
                e["boundElements"] = [b for b in e["boundElements"] if b["id"] not in ids]

    def obstacles(self):
        obs = []
        for ref, n in self.nodes().items():
            img, cap = n["img"], self.caption(n["img"])
            boxes = [(img["x"], img["y"], img["width"], img["height"])]
            if cap:
                boxes.append((cap["x"], cap["y"], cap["width"], cap["height"]))
            x0 = min(b[0] for b in boxes)
            y0 = min(b[1] for b in boxes)
            x1 = max(b[0] + b[2] for b in boxes)
            y1 = max(b[1] + b[3] for b in boxes)
            obs.append(((x0, y0, x1 - x0, y1 - y0), img["id"]))
        for g in self.groups().values():
            hdr = [e for e in self.members(g["groupIds"][0]) if e is not g] if g["groupIds"] else []
            if hdr:
                x0 = min(e["x"] for e in hdr)
                y0 = min(e["y"] for e in hdr)
                obs.append(((x0, y0, max(e["x"] + e["width"] for e in hdr) - x0,
                             max(e["y"] + e["height"] for e in hdr) - y0), None))
        return obs

    def arrow_segments(self):
        segs = []
        for e in self.els:
            if e["type"] == "arrow":
                pts = [(e["x"] + p[0], e["y"] + p[1]) for p in e["points"]]
                segs += list(zip(pts, pts[1:]))
        return segs


def bbox(els):
    xs = [e["x"] for e in els] + [e["x"] + e["width"] for e in els]
    ys = [e["y"] for e in els] + [e["y"] + e["height"] for e in els]
    return min(xs), min(ys), max(xs), max(ys)


def cmd_list(sc, a):
    print("GROUPS")
    for gid, e in sc.groups().items():
        print("  %-18s %-18s at (%d,%d) %dx%d" % (gid, sda(e).get("type"), e["x"], e["y"], e["width"], e["height"]))
    print("NODES")
    ns = sc.nodes()
    for ref, n in ns.items():
        img = n["img"]
        print("  %-18s %-44s at (%d,%d)%s" % (ref, "%s [%s]" % (n["label"], sda(img).get("icon", "?")),
                                              img["x"], img["y"], "" if n["managed"] else "  (manual)"))
    print("EDGES")
    refs = {n["img"]["id"]: r for r, n in ns.items()}
    byid = sc.by_id()
    for e in sc.els:
        if e["type"] == "arrow":
            s = refs.get((e.get("startBinding") or {}).get("elementId"), "?")
            t = refs.get((e.get("endBinding") or {}).get("elementId"), "?")
            lbl = next((byid[b["id"]]["text"] for b in e.get("boundElements") or []
                        if b["type"] == "text" and b["id"] in byid), "")
            print("  %s -> %s %s" % (s, t, ("(%s)" % lbl) if lbl else ""))


def grow_group(sc, gref, box):
    groups = sc.groups()
    if gref not in groups:
        sys.exit("group %r not found; known: %s" % (gref, ", ".join(groups)))
    target = groups[gref]
    chain = [g for g in groups.values()
             if g["x"] <= target["x"] and g["y"] <= target["y"]
             and g["x"] + g["width"] >= target["x"] + target["width"]
             and g["y"] + g["height"] >= target["y"] + target["height"]]
    x0, y0, x1, y1 = box
    pad = 30
    for g in sorted(chain, key=lambda g: g["width"] * g["height"]):
        nx0, ny0 = min(g["x"], x0 - pad), min(g["y"], y0 - pad - G.HEADER)
        nx1, ny1 = max(g["x"] + g["width"], x1 + pad), max(g["y"] + g["height"], y1 + pad)
        if (nx0, ny0) != (g["x"], g["y"]) and g["groupIds"]:
            for m in sc.members(g["groupIds"][0]):
                if m is not g:
                    m["x"] += nx0 - g["x"]
                    m["y"] += ny0 - g["y"]
        g["x"], g["y"], g["width"], g["height"] = nx0, ny0, nx1 - nx0, ny1 - ny0
        pad += 30
    print("note: grew %d group border(s); check for overlaps with sibling groups" % len(chain))


def cmd_add_node(sc, a):
    ref = exlib.resolve_icon(a.icon)
    if not ref:
        sys.exit("unknown icon %r; try: %s" % (a.icon, ", ".join(s for _, s, _ in exlib.search_icons(a.icon, 6))))
    if a.id in sc.nodes():
        sys.exit("id %r already exists" % a.id)
    if a.at:
        ix, iy = (float(v) for v in a.at.split(","))
    else:
        rel, direction = next((getattr(a, k), k) for k in ("right_of", "below", "left_of", "above") if getattr(a, k))
        img = sc.find_node(rel)[1]["img"]
        dx, dy = {"right_of": (GAP_X, 0), "left_of": (-GAP_X, 0), "below": (0, GAP_Y), "above": (0, -GAP_Y)}[direction]
        ix, iy = img["x"] + dx, img["y"] + dy
    new, _ = node_elements(sc.files, ref, a.id, a.label, ix, iy)
    if a.in_group:
        grow_group(sc, a.in_group, bbox(new))
    first_arrow = next((i for i, e in enumerate(sc.els) if e["type"] == "arrow"), len(sc.els))
    sc.els[first_arrow:first_arrow] = new
    print("added node %s (%s) at (%d,%d)" % (a.id, ref, ix, iy))


SIDE_OF_FP = lambda fp: ("left" if fp[0] <= 0.01 else "right" if fp[0] >= 0.99  # noqa: E731
                         else "top" if fp[1] <= 0.01 else "bottom")


def free_port(sc, img):
    """Returns side -> t picking a port not used by existing arrows bound to img."""
    used = {}
    for e in sc.els:
        if e["type"] != "arrow":
            continue
        for k in ("startBinding", "endBinding"):
            b = e.get(k) or {}
            if b.get("elementId") == img["id"] and b.get("fixedPoint"):
                fp = b["fixedPoint"]
                side = SIDE_OF_FP(fp)
                used.setdefault(side, []).append(fp[1] if side in ("left", "right") else fp[0])

    def pick(side):
        taken = used.get(side, [])
        for t in (0.5, 0.25, 0.75, 0.15, 0.85, 0.35, 0.65):
            if all(abs(t - u) > 0.12 for u in taken):
                return t
        return 0.5
    return pick


def cmd_add_edge(sc, a):
    sref, s = sc.find_node(a.src)
    dref, d = sc.find_node(a.dst)
    si, di = s["img"], d["img"]
    e = {"from": sref, "to": dref, "label": a.label, "style": "dashed" if a.dashed else None,
         "bidirectional": a.bidirectional}
    boxes = {sref: (si["x"], si["y"], si["width"], si["height"]),
             dref: (di["x"], di["y"], di["width"], di["height"])}
    obstacles = [(b, {si["id"]: sref, di["id"]: dref}.get(owner)) for b, owner in sc.obstacles()]
    spec_edge = {"from": sref, "to": dref, "label_size": edge_label_size(e),
                 "start_t": free_port(sc, si), "end_t": free_port(sc, di)}
    route = routing.route_edges(boxes, obstacles, [spec_edge],
                                existing_segments=sc.arrow_segments())[0]
    si.setdefault("boundElements", [])
    di.setdefault("boundElements", [])
    sc.els.extend(arrow_from_route(route, si, di, e, G.edge_color(exlib.DEFAULT_PROVIDER)))
    print("added edge %s -> %s" % (sref, dref))


def arrows_of(sc, img_id=None, pair=None):
    out = []
    byid = sc.by_id()
    for e in sc.els:
        if e["type"] != "arrow":
            continue
        sb = (e.get("startBinding") or {}).get("elementId")
        eb = (e.get("endBinding") or {}).get("elementId")
        if (img_id and img_id in (sb, eb)) or (pair and (sb, eb) == pair):
            out.append(e)
            out += [byid[b["id"]] for b in e.get("boundElements") or [] if b["id"] in byid]
    return out


def cmd_remove(sc, a):
    groups = sc.groups()
    if a.ref in groups:
        g = groups[a.ref]
        sc.delete(sc.members(g["groupIds"][0]) if g["groupIds"] else [g])
        print("removed group %s (contents kept)" % a.ref)
        return
    ref, n = sc.find_node(a.ref)
    img = n["img"]
    victims = sc.members(img["groupIds"][0]) if img["groupIds"] else [img]
    victims += arrows_of(sc, img_id=img["id"])
    sc.delete(victims)
    print("removed node %s and %d element(s)" % (ref, len(victims)))


def cmd_remove_edge(sc, a):
    s, d = sc.find_node(a.src)[1]["img"], sc.find_node(a.dst)[1]["img"]
    v = arrows_of(sc, pair=(s["id"], d["id"]))
    if not v:
        sys.exit("no edge %s -> %s" % (a.src, a.dst))
    sc.delete(v)
    print("removed edge %s -> %s" % (a.src, a.dst))


def cmd_relabel(sc, a):
    groups = sc.groups()
    if a.ref in groups:
        g = groups[a.ref]
        txt = [e for e in sc.members(g["groupIds"][0]) if e["type"] == "text"][-1]
        new = a.label
    else:
        txt = sc.caption(sc.find_node(a.ref)[1]["img"])
        if not txt:
            sys.exit("node %r has no caption" % a.ref)
        new = wrap(a.label)
    txt["text"] = txt["originalText"] = new
    txt["fontFamily"] = exlib.FONT_EXCALIFONT
    txt["version"] += 1
    print("relabeled %s -> %s" % (a.ref, a.label))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("add-node")
    p.add_argument("--id", required=True)
    p.add_argument("--icon", required=True)
    p.add_argument("--label", required=True)
    p.add_argument("--in", dest="in_group")
    for k in ("right-of", "below", "left-of", "above", "at"):
        p.add_argument("--" + k)
    p = sub.add_parser("add-edge")
    p.add_argument("--from", dest="src", required=True)
    p.add_argument("--to", dest="dst", required=True)
    p.add_argument("--label")
    p.add_argument("--dashed", action="store_true")
    p.add_argument("--bidirectional", action="store_true")
    p = sub.add_parser("remove")
    p.add_argument("ref")
    p = sub.add_parser("remove-edge")
    p.add_argument("--from", dest="src", required=True)
    p.add_argument("--to", dest="dst", required=True)
    p = sub.add_parser("relabel")
    p.add_argument("ref")
    p.add_argument("label")
    a = ap.parse_args()
    sc = Scene(a.file)
    if a.cmd == "add-node" and not any(getattr(a, k) for k in ("right_of", "below", "left_of", "above", "at")):
        sys.exit("add-node needs a position: --right-of/--below/--left-of/--above REF or --at X,Y")
    {"list": cmd_list, "add-node": cmd_add_node, "add-edge": cmd_add_edge, "remove": cmd_remove,
     "remove-edge": cmd_remove_edge, "relabel": cmd_relabel}[a.cmd](sc, a)
    if a.cmd != "list":
        sc.save()


if __name__ == "__main__":
    main()
