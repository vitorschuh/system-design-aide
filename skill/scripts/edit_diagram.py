#!/usr/bin/env python3
"""Incremental edits on an existing .excalidraw (keeps manual edits made in the editor).

Usage:
  edit_diagram.py FILE list
  edit_diagram.py FILE add-node --id ID --icon ICON --label TEXT
                                (--right-of REF | --below REF | --left-of REF | --above REF | --at X,Y)
                                [--in GROUP]   # grows GROUP (and its ancestors) to fit
  edit_diagram.py FILE add-edge --from REF --to REF [--label TEXT] [--dashed] [--bidirectional]
  edit_diagram.py FILE remove REF               # node (+ its arrows) or group (border/label only)
  edit_diagram.py FILE remove-edge --from REF --to REF
  edit_diagram.py FILE relabel REF "New label"

REF = spec id (customData) or, for icons dragged in from the library, their caption text.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exlib  # noqa: E402
from build_diagram import ICON, LABEL_SIZE, NODE_W, add_edge, wrap  # noqa: E402

GAP_X, GAP_Y = 230, 150


def sda(e):
    return (e.get("customData") or {}).get("sda") or {}


class Scene:
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text())
        self.els = [e for e in self.data["elements"] if not e.get("isDeleted")]
        self.by_id = {e["id"]: e for e in self.els}

    def save(self):
        self.data["elements"] = [e for e in self.data["elements"] if not e.get("isDeleted")]
        self.path.write_text(json.dumps(self.data, indent=1))

    # ---- lookup
    def nodes(self):
        """{ref: {"anchor": el, "gid": groupId, "label": str, "managed": bool}}"""
        out = {}
        for e in self.els:
            m = sda(e)
            if m.get("kind") == "node":
                gid = e["groupIds"][0] if e["groupIds"] else None
                out[m["id"]] = {"anchor": e, "gid": gid, "label": self.group_text(gid), "managed": True}
        managed_gids = {v["gid"] for v in out.values()}
        managed_gids |= {e["groupIds"][0] for e in self.els if sda(e).get("kind") == "group" and e["groupIds"]}
        # unmanaged: groups containing polygons + a caption (library items)
        groups = {}
        for e in self.els:
            if e["groupIds"] and e["type"] in ("line", "text", "rectangle") and not sda(e):
                groups.setdefault(e["groupIds"][-1], []).append(e)
        for gid, members in groups.items():
            if gid in managed_gids or not any(m["type"] == "line" for m in members):
                continue
            label = self.group_text(gid, members)
            if not label:
                continue
            anchor = max((m for m in members if m["type"] != "text"), key=lambda m: m["width"] * m["height"])
            out.setdefault(label, {"anchor": anchor, "gid": gid, "label": label, "managed": False})
        return out

    def group_text(self, gid, members=None):
        members = members or [e for e in self.els if gid in e.get("groupIds", [])]
        texts = [e["text"].replace("\n", " ") for e in members if e["type"] == "text"]
        return texts[-1] if texts else ""

    def groups(self):
        return {sda(e)["id"]: e for e in self.els if sda(e).get("kind") == "group"}

    def find_node(self, ref):
        ns = self.nodes()
        if ref in ns:
            return ns[ref]
        low = {k.lower(): v for k, v in ns.items()}
        for k, v in ns.items():
            if v["label"].lower() == ref.lower():
                return v
        if ref.lower() in low:
            return low[ref.lower()]
        sys.exit("node %r not found; known: %s" % (ref, ", ".join(sorted(ns))))

    def members(self, gid):
        return [e for e in self.els if gid in e.get("groupIds", [])]

    def delete(self, els):
        for e in els:
            e["isDeleted"] = True
        ids = {e["id"] for e in els}
        for e in self.els:
            if e.get("boundElements"):
                e["boundElements"] = [b for b in e["boundElements"] if b["id"] not in ids]
        self.els = [e for e in self.els if not e.get("isDeleted")]


def bbox(els):
    xs = [e["x"] for e in els] + [e["x"] + e["width"] for e in els]
    ys = [e["y"] for e in els] + [e["y"] + e["height"] for e in els]
    return min(xs), min(ys), max(xs), max(ys)


def cmd_list(sc, a):
    print("GROUPS")
    for gid, e in sc.groups().items():
        m = sda(e)
        print("  %-18s %-18s at (%d,%d) %dx%d" % (gid, m.get("type"), e["x"], e["y"], e["width"], e["height"]))
    print("NODES")
    for ref, n in sc.nodes().items():
        an = n["anchor"]
        print("  %-18s %-40s at (%d,%d)%s" % (ref, "%s [%s]" % (n["label"], sda(an).get("icon", "?")),
                                              an["x"], an["y"], "" if n["managed"] else "  (manual)"))
    print("EDGES")
    anchors = {n["anchor"]["id"]: ref for ref, n in sc.nodes().items()}
    for e in sc.els:
        if e["type"] == "arrow":
            s = anchors.get((e.get("startBinding") or {}).get("elementId"), "?")
            t = anchors.get((e.get("endBinding") or {}).get("elementId"), "?")
            lbl = next((sc.by_id[b["id"]]["text"] for b in e.get("boundElements") or []
                        if b["type"] == "text" and b["id"] in sc.by_id), "")
            print("  %s -> %s %s" % (s, t, ("(%s)" % lbl) if lbl else ""))


def grow_group(sc, gref, box):
    groups = sc.groups()
    if gref not in groups:
        sys.exit("group %r not found; known: %s" % (gref, ", ".join(groups)))
    pad = 28
    target = groups[gref]
    # grow target and every group border that contains it
    chain = [g for g in groups.values()
             if g["x"] <= target["x"] and g["y"] <= target["y"]
             and g["x"] + g["width"] >= target["x"] + target["width"]
             and g["y"] + g["height"] >= target["y"] + target["height"]]
    x0, y0, x1, y1 = box
    for g in sorted(chain, key=lambda g: g["width"] * g["height"]):
        nx0 = min(g["x"], x0 - pad)
        ny0 = min(g["y"], y0 - pad - 40)  # keep room for the group header
        nx1 = max(g["x"] + g["width"], x1 + pad)
        ny1 = max(g["y"] + g["height"], y1 + pad)
        if (nx0, ny0) != (g["x"], g["y"]):
            # move header (icon + label) together with the border's top-left corner
            for m in sc.members(g["groupIds"][0]) if g["groupIds"] else []:
                if m is not g:
                    m["x"] += nx0 - g["x"]
                    m["y"] += ny0 - g["y"]
        g["x"], g["y"], g["width"], g["height"] = nx0, ny0, nx1 - nx0, ny1 - ny0
        pad += 28
    print("note: grew %d group border(s); check for overlaps with sibling groups" % len(chain))


def cmd_add_node(sc, a):
    slug = exlib.resolve_icon(a.icon)
    if not slug:
        sys.exit("unknown icon %r; try: %s" % (a.icon, ", ".join(s for _, s, _ in exlib.search_icons(a.icon, 6))))
    if a.id in sc.nodes():
        sys.exit("id %r already exists" % a.id)
    if a.at:
        ix, iy = (float(v) for v in a.at.split(","))
    else:
        ref, direction = next((getattr(a, k), k) for k in ("right_of", "below", "left_of", "above") if getattr(a, k))
        an = sc.find_node(ref)["anchor"]
        dx, dy = {"right_of": (GAP_X, 0), "left_of": (-GAP_X, 0), "below": (0, GAP_Y), "above": (0, -GAP_Y)}[direction]
        ix, iy = an["x"] + dx, an["y"] + dy
    gid = exlib.new_id("node")
    hit = exlib.rect(ix, iy, ICON, ICON, strokeColor="transparent", groupIds=[gid],
                     customData={"sda": {"kind": "node", "id": a.id, "icon": slug}})
    new = [hit] + exlib.icon_elements(slug, ix, iy, ICON, gid)
    lx = ix + ICON / 2 - NODE_W / 2
    new.append(exlib.text(lx, iy + ICON + 6, wrap(a.label), size=LABEL_SIZE, w=NODE_W, groupIds=[gid],
                          strokeColor="#232F3E"))
    if a.in_group:
        grow_group(sc, a.in_group, bbox(new))
    # insert before the first arrow so arrows stay on top
    first_arrow = next((i for i, e in enumerate(sc.data["elements"]) if e["type"] == "arrow"),
                       len(sc.data["elements"]))
    sc.data["elements"][first_arrow:first_arrow] = new
    print("added node %s (%s) at (%d,%d)" % (a.id, slug, ix, iy))


def cmd_add_edge(sc, a):
    s, t = sc.find_node(a.src)["anchor"], sc.find_node(a.dst)["anchor"]
    s.setdefault("boundElements", [])
    t.setdefault("boundElements", [])
    tmp = []
    add_edge(tmp, s, t, {"from": a.src, "to": a.dst, "label": a.label,
                         "style": "dashed" if a.dashed else None, "bidirectional": a.bidirectional})
    sc.data["elements"].extend(tmp)
    print("added edge %s -> %s" % (a.src, a.dst))


def arrows_between(sc, s_id=None, t_id=None, any_end=None):
    out = []
    for e in sc.els:
        if e["type"] != "arrow":
            continue
        sb = (e.get("startBinding") or {}).get("elementId")
        eb = (e.get("endBinding") or {}).get("elementId")
        if any_end and any_end in (sb, eb) or (s_id and sb == s_id and eb == t_id):
            out.append(e)
            out += [sc.by_id[b["id"]] for b in e.get("boundElements") or [] if b["id"] in sc.by_id]
    return out


def cmd_remove(sc, a):
    groups = sc.groups()
    if a.ref in groups:
        g = groups[a.ref]
        sc.delete(sc.members(g["groupIds"][0]) if g["groupIds"] else [g])
        print("removed group %s (contents kept)" % a.ref)
        return
    n = sc.find_node(a.ref)
    victims = sc.members(n["gid"]) if n["gid"] else [n["anchor"]]
    victims += arrows_between(sc, any_end=n["anchor"]["id"])
    sc.delete(victims)
    print("removed node %s and %d attached element(s)" % (a.ref, len(victims)))


def cmd_remove_edge(sc, a):
    s, t = sc.find_node(a.src)["anchor"], sc.find_node(a.dst)["anchor"]
    v = arrows_between(sc, s["id"], t["id"])
    if not v:
        sys.exit("no edge %s -> %s" % (a.src, a.dst))
    sc.delete(v)
    print("removed edge %s -> %s" % (a.src, a.dst))


def cmd_relabel(sc, a):
    groups = sc.groups()
    if a.ref in groups:
        gid = groups[a.ref]["groupIds"][0]
    else:
        gid = sc.find_node(a.ref)["gid"]
    txt = [e for e in sc.members(gid) if e["type"] == "text"][-1]
    txt["text"] = txt["originalText"] = wrap(a.label) if a.ref not in groups else a.label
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
