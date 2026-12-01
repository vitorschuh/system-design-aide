"""Shared helpers: Excalidraw element factories + AWS SVG icon -> native Excalidraw vector elements.

AWS icons are simple: an optional background <rect> plus one <path> (M/L/C/H/V/Z, absolute,
fill-rule=evenodd). Each subpath is flattened into a closed `line` polygon; even-odd holes are
emulated by filling odd-depth subpaths with the colour underneath. Result: fully native,
editable icons that work inside .excalidrawlib (which cannot carry image files).
Stdlib only.
"""
import json
import random
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
INDEX_PATH = SKILL_DIR / "assets" / "icon-index.json"
FONT_HELVETICA = 2
_rng = random.Random()


def new_id(prefix="el"):
    return "%s_%08x" % (prefix, _rng.getrandbits(32))


def now_ms():
    return int(time.time() * 1000)


def base(type_, x, y, w, h, **kw):
    el = {
        "id": kw.pop("id", None) or new_id(type_[:3]),
        "type": type_,
        "x": round(x, 2), "y": round(y, 2), "width": round(w, 2), "height": round(h, 2),
        "angle": 0,
        "strokeColor": "#1e1e1e",
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 1,
        "strokeStyle": "solid",
        "roughness": 0,
        "opacity": 100,
        "groupIds": [],
        "frameId": None,
        "roundness": None,
        "seed": _rng.randint(1, 2**31 - 1),
        "version": 1,
        "versionNonce": _rng.randint(1, 2**31 - 1),
        "isDeleted": False,
        "boundElements": [],
        "updated": now_ms(),
        "link": None,
        "locked": False,
    }
    el.update(kw)
    return el


def rect(x, y, w, h, **kw):
    return base("rectangle", x, y, w, h, **kw)


def text(x, y, content, size=14, align="center", w=None, **kw):
    lines = content.split("\n")
    width = w if w is not None else max(len(l) for l in lines) * size * 0.55
    height = len(lines) * size * 1.25
    el = base("text", x, y, width, height, **kw)
    el.update({
        "text": content, "originalText": content, "fontSize": size, "fontFamily": FONT_HELVETICA,
        "textAlign": align, "verticalAlign": "top", "containerId": kw.get("containerId"),
        "lineHeight": 1.25, "autoResize": True,
    })
    el.setdefault("strokeColor", "#1e1e1e")
    return el


def polygon(points, fill, **kw):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0, y0 = min(xs), min(ys)
    rel = [[round(px - x0, 2), round(py - y0, 2)] for px, py in points]
    if rel[0] != rel[-1]:
        rel.append(list(rel[0]))
    el = base("line", x0, y0, max(xs) - x0, max(ys) - y0,
              strokeColor=fill, backgroundColor=fill, strokeWidth=0.5, **kw)
    el.update({"points": rel, "lastCommittedPoint": None, "startBinding": None, "endBinding": None,
               "startArrowhead": None, "endArrowhead": None, "polygon": True})
    return el


def arrow(x1, y1, x2, y2, start_id=None, end_id=None, color="#545B64", **kw):
    el = base("arrow", x1, y1, abs(x2 - x1), abs(y2 - y1), strokeColor=color, strokeWidth=1.5, **kw)
    el.update({
        "points": [[0, 0], [round(x2 - x1, 2), round(y2 - y1, 2)]],
        "lastCommittedPoint": None,
        "startBinding": {"elementId": start_id, "focus": 0, "gap": 6} if start_id else None,
        "endBinding": {"elementId": end_id, "focus": 0, "gap": 6} if end_id else None,
        "startArrowhead": None, "endArrowhead": "arrow", "elbowed": False,
        "roundness": {"type": 2},
    })
    return el


def scene(elements, title=""):
    return {
        "type": "excalidraw", "version": 2, "source": "system-design-aide",
        "elements": elements,
        "appState": {"viewBackgroundColor": "#ffffff", "gridSize": 20, "name": title},
        "files": {},
    }


# ---------------------------------------------------------------- icon index

_index_cache = None


def load_index():
    global _index_cache
    if _index_cache is None:
        _index_cache = json.loads(INDEX_PATH.read_text())
    return _index_cache


def norm(q):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", q.lower())).strip("-")


def resolve_icon(name):
    """Exact slug or alias -> slug, else None."""
    idx = load_index()
    q = norm(name)
    if q in idx["icons"]:
        return q
    if q in idx["aliases"]:
        return idx["aliases"][q]
    for pref in ("amazon-", "aws-", "group-"):
        if pref + q in idx["icons"]:
            return pref + q
    return None


def search_icons(query, limit=10):
    """Ranked fuzzy search. Returns [(score, slug, meta)]."""
    import difflib
    idx = load_index()
    q = norm(query)
    toks = [t for t in q.split("-") if t]
    results = {}
    exact = resolve_icon(query)
    if exact:
        results[exact] = 100.0
    for alias, slug in idx["aliases"].items():
        if q and q in alias:
            results[slug] = max(results.get(slug, 0), 60 + 20 * len(q) / len(alias))
    for slug, meta in idx["icons"].items():
        hay = slug + " " + norm(meta["category"])
        hit = sum(1 for t in toks if t in hay)
        if toks and hit:
            score = 40 * hit / len(toks) + 20 * difflib.SequenceMatcher(None, q, slug).ratio()
            if meta["kind"] == "service":
                score += 5
            results[slug] = max(results.get(slug, 0), score)
    ranked = sorted(results.items(), key=lambda kv: -kv[1])[:limit]
    return [(round(s, 1), slug, idx["icons"][slug]) for slug, s in ranked]


# ---------------------------------------------------------------- SVG -> vectors

_TOKEN = re.compile(r"[MLCHVZmlchvz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?")


def _cubic(p0, p1, p2, p3):
    import math
    est = (math.dist(p0, p1) + math.dist(p1, p2) + math.dist(p2, p3))
    n = max(2, min(16, int(est / 1.2)))
    out = []
    for i in range(1, n + 1):
        t = i / n
        mt = 1 - t
        out.append((
            mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0],
            mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1],
        ))
    return out


def parse_path(d):
    """Absolute+relative M/L/C/H/V/Z -> list of point lists (subpaths)."""
    toks = _TOKEN.findall(d)
    i, cmd = 0, None
    cur = (0.0, 0.0)
    start = cur
    subs, pts = [], []

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd in "Zz":
                if pts:
                    subs.append(pts)
                pts = []
                cur = start
                continue
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = cur if rel else (0.0, 0.0)
        if c == "M":
            if pts:
                subs.append(pts)
            cur = (ox + num(), oy + num())
            start = cur
            pts = [cur]
            cmd = "l" if rel else "L"
        elif c == "L":
            cur = (ox + num(), oy + num())
            pts.append(cur)
        elif c == "H":
            cur = ((cur[0] if rel else 0) + num(), cur[1])
            pts.append(cur)
        elif c == "V":
            cur = (cur[0], (cur[1] if rel else 0) + num())
            pts.append(cur)
        elif c == "C":
            p1 = (ox + num(), oy + num())
            p2 = (ox + num(), oy + num())
            p3 = (ox + num(), oy + num())
            pts.extend(_cubic(cur, p1, p2, p3))
            cur = p3
        else:
            raise ValueError("unsupported path command %r" % cmd)
    if pts:
        subs.append(pts)
    return [_simplify(s) for s in subs if len(s) >= 3]


def _simplify(pts, eps=0.05):
    out = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) > eps:
            out.append(p)
    return out


def _inside(pt, poly):
    x, y = pt
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def _area(poly):
    return abs(sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly)))) / 2


def _probe(poly):
    """A point strictly inside-ish the polygon edge (midpoint of first edge, nudged)."""
    (x1, y1), (x2, y2) = poly[0], poly[1]
    return ((x1 + x2) / 2 + 1e-3, (y1 + y2) / 2 + 1e-3)


_SVG_NS = "{http://www.w3.org/2000/svg}"


def _translate(attr):
    m = re.search(r"translate\(\s*(-?[\d.]+)[ ,]*(-?[\d.]*)\s*\)", attr or "")
    if not m:
        return 0.0, 0.0
    return float(m.group(1)), float(m.group(2) or 0)


def svg_shapes(svg_path):
    """Return (viewbox_w, viewbox_h, [ (kind, data, fill) ]) in paint order."""
    root = ET.parse(svg_path).getroot()
    vb = [float(v) for v in root.get("viewBox", "0 0 48 48").split()]
    shapes = []

    def walk(node, dx, dy, fill):
        tag = node.tag.replace(_SVG_NS, "")
        if tag in ("defs", "clipPath", "title", "mask"):
            return
        tx, ty = _translate(node.get("transform"))
        dx, dy = dx + tx, dy + ty
        f = node.get("fill", fill)
        if tag == "rect" and f not in (None, "none"):
            x, y = float(node.get("x", 0)) + dx, float(node.get("y", 0)) + dy
            shapes.append(("rect", (x, y, float(node.get("width")), float(node.get("height"))), f))
        elif tag == "path" and f not in (None, "none"):
            subs = [[(px + dx, py + dy) for px, py in s] for s in parse_path(node.get("d", ""))]
            shapes.append(("path", subs, f))
        elif tag == "polygon" and f not in (None, "none"):
            nums = [float(v) for v in re.findall(r"-?[\d.]+", node.get("points", ""))]
            pts = [(nums[k] + dx, nums[k + 1] + dy) for k in range(0, len(nums) - 1, 2)]
            shapes.append(("path", [pts], f))
        for child in node:
            walk(child, dx, dy, f)

    walk(root, -vb[0], -vb[1], None)
    return vb[2], vb[3], shapes


def icon_elements(slug, x, y, size, group_id, hole_fallback="#ffffff"):
    """Native Excalidraw elements drawing icon `slug` in a size x size box at (x, y)."""
    meta = load_index()["icons"][slug]
    vw, vh, shapes = svg_shapes(SKILL_DIR / meta["path"])
    s = size / max(vw, vh)
    els = []
    under = hole_fallback
    for kind, data, fill in shapes:
        if kind == "rect":
            rx, ry, rw, rh = data
            els.append(rect(x + rx * s, y + ry * s, rw * s, rh * s, strokeColor=fill,
                            backgroundColor=fill, strokeWidth=0.5, groupIds=[group_id]))
            under = fill
            continue
        subs = data
        probes = [_probe(p) for p in subs]
        depth = [sum(1 for j, q in enumerate(subs) if j != i and _area(q) > _area(p) and _inside(probes[i], q))
                 for i, p in enumerate(subs)]
        # paint larger (outer) polygons first so holes land on top
        for i in sorted(range(len(subs)), key=lambda k: (depth[k], -_area(subs[k]))):
            colour = fill if depth[i] % 2 == 0 else under
            pts = [(x + px * s, y + py * s) for px, py in subs[i]]
            els.append(polygon(pts, colour, groupIds=[group_id]))
    return els
