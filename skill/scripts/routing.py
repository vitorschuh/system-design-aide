"""Orthogonal edge router for Excalidraw elbow arrows.

route_edges(boxes, obstacles, edges) -> one route per edge with:
  points (global, axis-aligned segments only), start/end side + fixedPoint, label centre.

Strategy:
  1. Sides: target to the right -> right/left; to the left -> left/right; overlapping columns
     -> right/right ("C" shape, avoids crossing the label under the source icon).
  2. Ports: edges sharing a node side get distinct fixedPoints spread along that side, ordered
     by the other end's position so they don't cross at the node.
  3. Lanes: candidate 3-segment routes scan the free x range between the ports; candidates are
     scored (obstacle hits >> overlap with already-routed segments > label collisions >
     crossings > distance from gap middle). If no clean 3-segment route exists, 5-segment
     detours through a horizontal corridor are tried.
Pure stdlib, no Excalidraw specifics beyond the fixedPoint convention ([0..1, 0..1] of the box).
"""

GAP = 8          # distance between node side and arrow endpoint (binding gap)
STEP = 8         # lane scan step
CLEAR = 6        # obstacle inflation
PAR_TOL = 7      # parallel segments closer than this count as overlapping

SIDE_FP = {
    "right": lambda t: [1.0, t], "left": lambda t: [0.0, t],
    "top": lambda t: [t, 0.0], "bottom": lambda t: [t, 1.0],
}


def _port(box, side, t):
    x, y, w, h = box
    if side == "right":
        return (x + w + GAP, y + h * t)
    if side == "left":
        return (x - GAP, y + h * t)
    if side == "top":
        return (x + w * t, y - GAP)
    return (x + w * t, y + h + GAP)


def _center(b):
    return (b[0] + b[2] / 2, b[1] + b[3] / 2)


def _sides(sb, db):
    if db[0] >= sb[0] + sb[2] + 2 * GAP + 16:
        return "right", "left"
    if db[0] + db[2] + 2 * GAP + 16 <= sb[0]:
        return "left", "right"
    return "right", "right"


def _segments(pts):
    return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]


def _seg_hits_box(seg, box, pad=CLEAR):
    (x1, y1), (x2, y2) = seg
    bx, by, bw, bh = box[0] - pad, box[1] - pad, box[2] + 2 * pad, box[3] + 2 * pad
    lo_x, hi_x = min(x1, x2), max(x1, x2)
    lo_y, hi_y = min(y1, y2), max(y1, y2)
    return lo_x < bx + bw and hi_x > bx and lo_y < by + bh and hi_y > by


def _box_hits_box(a, b, pad=2):
    return a[0] - pad < b[0] + b[2] and a[0] + a[2] + pad > b[0] and \
        a[1] - pad < b[1] + b[3] and a[1] + a[3] + pad > b[1]


def _overlap(s, t):
    """Parallel + collinear-ish + overlapping range."""
    (a1, a2), (b1, b2) = s, t
    if a1[0] == a2[0] and b1[0] == b2[0] and abs(a1[0] - b1[0]) < PAR_TOL:
        lo, hi = max(min(a1[1], a2[1]), min(b1[1], b2[1])), min(max(a1[1], a2[1]), max(b1[1], b2[1]))
        return hi - lo > 1
    if a1[1] == a2[1] and b1[1] == b2[1] and abs(a1[1] - b1[1]) < PAR_TOL:
        lo, hi = max(min(a1[0], a2[0]), min(b1[0], b2[0])), min(max(a1[0], a2[0]), max(b1[0], b2[0]))
        return hi - lo > 1
    return False


def _cross(s, t):
    (a1, a2), (b1, b2) = s, t
    av, bv = a1[0] == a2[0], b1[0] == b2[0]
    if av == bv:
        return False
    v, h = (s, t) if av else (t, s)
    x, ylo, yhi = v[0][0], min(v[0][1], v[1][1]), max(v[0][1], v[1][1])
    y, xlo, xhi = h[0][1], min(h[0][0], h[1][0]), max(h[0][0], h[1][0])
    return xlo < x < xhi and ylo < y < yhi


def _clean(pts):
    out = []
    for p in pts:
        p = (round(p[0], 1), round(p[1], 1))
        if out and abs(out[-1][0] - p[0]) < 0.5 and abs(out[-1][1] - p[1]) < 0.5:
            continue
        out.append(p)
    # drop middle points on straight runs
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
            out.pop(i)
        else:
            i += 1
    return out


def label_center(pts):
    """Where Excalidraw puts a bound label (LinearElementEditor.getBoundTextElementPosition):
    odd point count -> the middle vertex; even -> midpoint of the middle segment."""
    n = len(pts)
    if n % 2 == 1:
        return pts[n // 2]
    (x1, y1), (x2, y2) = pts[n // 2 - 1], pts[n // 2]
    return ((x1 + x2) / 2, (y1 + y2) / 2)


class Router:
    def __init__(self, obstacles):
        self.obstacles = obstacles          # [(box, owner_id)]
        self.routed = []                    # segments of routed edges
        self.labels = []                    # boxes of placed labels

    def cost(self, pts, src, dst, label_size):
        segs = _segments(pts)
        c = 0.0
        for i, s in enumerate(segs):
            for box, owner in self.obstacles:
                if owner in (src, dst) and i in (0, len(segs) - 1) and len(segs) > 1:
                    continue  # first/last segment touches its own node
                if owner in (src, dst) and len(segs) == 1:
                    continue
                if _seg_hits_box(s, box):
                    c += 10000
            for r in self.routed:
                if _overlap(s, r):
                    c += 400
                elif _cross(s, r):
                    c += 15
        if label_size:
            cx, cy = label_center(pts)
            lb = (cx - label_size[0] / 2, cy - label_size[1] / 2, label_size[0], label_size[1])
            for box, owner in self.obstacles:
                if _box_hits_box(lb, box):
                    c += 300
            for other in self.labels:
                if _box_hits_box(lb, other, pad=4):
                    c += 300
        c += sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in segs) / 200
        c += 3 * (len(segs) - 1)
        return c

    def candidates(self, p0, p3, s_side, d_side, src_range=None, dst_range=None):
        x0, y0 = p0
        x3, y3 = p3
        if s_side != d_side:
            # straight run if the ports' allowed y ranges overlap (ports slide when free)
            lo = max((src_range or (y0, y0))[0], (dst_range or (y3, y3))[0])
            hi = min((src_range or (y0, y0))[1], (dst_range or (y3, y3))[1])
            if lo <= hi + 0.5:
                y = min(max(y0, lo), hi) if src_range is None else min(max(y3, lo), hi) \
                    if dst_range is None else (lo + hi) / 2
                yield [(x0, y), (x3, y)], 0
        if s_side == "right" and d_side == "left":
            lo, hi = x0 + 12, x3 - 12
        elif s_side == "left" and d_side == "right":
            lo, hi = x3 + 12, x0 - 12
        else:  # C shape on the right
            lo, hi = max(x0, x3) + 16, max(x0, x3) + 220
        mid = (lo + hi) / 2 if s_side != d_side else lo
        x = lo
        while x <= hi:
            yield [p0, (x, y0), (x, y3), p3], abs(x - mid) / 40
            x += STEP

    def detours(self, p0, p3, s_side, d_side, ylo, yhi):
        x0, y0 = p0
        x3, y3 = p3
        out_dir = 1 if s_side == "right" else -1
        in_dir = 1 if d_side == "right" else -1
        for dx1 in range(16, 140, 16):
            x1 = x0 + out_dir * dx1
            for dx2 in range(16, 140, 16):
                x2 = x3 + in_dir * dx2
                y = ylo
                while y <= yhi:
                    yield [p0, (x1, y0), (x1, y), (x2, y), (x2, y3), p3], (dx1 + dx2) / 60
                    y += STEP * 2

    def route(self, p0, p3, s_side, d_side, src, dst, label_size, bounds, src_range=None, dst_range=None):
        best, best_c = None, float("inf")
        for pts, pref in self.candidates(p0, p3, s_side, d_side, src_range, dst_range):
            c = self.cost(pts, src, dst, label_size) + pref
            if c < best_c:
                best, best_c = pts, c
        if best_c >= 10000:
            for pts, pref in self.detours(p0, p3, s_side, d_side, bounds[1] - 40, bounds[3] + 40):
                c = self.cost(pts, src, dst, label_size) + pref
                if c < best_c:
                    best, best_c = pts, c
        best = _clean(best)
        self.routed.extend(_segments(best))
        if label_size:
            cx, cy = label_center(best)
            self.labels.append((cx - label_size[0] / 2, cy - label_size[1] / 2, label_size[0], label_size[1]))
        return best


def route_edges(boxes, obstacles, edges, existing_segments=None, existing_labels=None):
    """boxes: {node_id: (x,y,w,h)} of the bindable element (icon).
    obstacles: [((x,y,w,h), owner_id)] - node icon+label boxes, group headers (owner None)...
    edges: [{"from", "to", "label_size": (w,h) or None}]
    Returns list (same order) of {"points", "start_fp", "end_fp", "label_center"}."""
    sides = []
    ports = {}
    for i, e in enumerate(edges):
        sb, db = boxes[e["from"]], boxes[e["to"]]
        s_side, d_side = _sides(sb, db)
        sides.append((s_side, d_side))
        ports.setdefault((e["from"], s_side), []).append((i, "start"))
        ports.setdefault((e["to"], d_side), []).append((i, "end"))

    fps = {}
    for (nid, side), uses in ports.items():
        def other_pos(use):
            i, end = use
            e = edges[i]
            ob = boxes[e["to"] if end == "start" else e["from"]]
            cx, cy = _center(ob)
            return cy if side in ("left", "right") else cx
        uses.sort(key=other_pos)
        n = len(uses)
        for k, use in enumerate(uses):
            fps[use] = (k + 1) / (n + 1)

    allb = [b for b, _ in obstacles] + list(boxes.values())
    bounds = (min(b[0] for b in allb), min(b[1] for b in allb),
              max(b[0] + b[2] for b in allb), max(b[1] + b[3] for b in allb))
    router = Router(obstacles)
    router.routed.extend(existing_segments or [])
    router.labels.extend(existing_labels or [])

    def span(i):
        e = edges[i]
        (sx, sy), (dx, dy) = _center(boxes[e["from"]]), _center(boxes[e["to"]])
        return abs(sx - dx) + abs(sy - dy)

    results = [None] * len(edges)
    for i in sorted(range(len(edges)), key=span):  # short edges first get the best lanes
        e = edges[i]
        s_side, d_side = sides[i]
        ts, td = fps[(i, "start")], fps[(i, "end")]
        if e.get("start_t") is not None:  # caller-chosen port (e.g. avoiding existing arrows)
            ts = e["start_t"](s_side) if callable(e["start_t"]) else e["start_t"]
        if e.get("end_t") is not None:
            td = e["end_t"](d_side) if callable(e["end_t"]) else e["end_t"]
        p0 = _port(boxes[e["from"]], s_side, ts)
        p3 = _port(boxes[e["to"]], d_side, td)
        sb, db = boxes[e["from"]], boxes[e["to"]]

        def slide(box, nid, side):
            # a port may slide along its side only if it is the sole edge there
            if e.get("start_t") is not None or e.get("end_t") is not None:
                return None
            if side in ("left", "right") and len(ports[(nid, side)]) == 1:
                return (box[1] + 0.15 * box[3], box[1] + 0.85 * box[3])
            return None
        pts = router.route(p0, p3, s_side, d_side, e["from"], e["to"], e.get("label_size"), bounds,
                           slide(sb, e["from"], s_side), slide(db, e["to"], d_side))
        if s_side in ("left", "right"):
            ts = (pts[0][1] - sb[1]) / sb[3]
        if d_side in ("left", "right"):
            td = (pts[-1][1] - db[1]) / db[3]
        results[i] = {"points": pts, "start_fp": SIDE_FP[s_side](ts), "end_fp": SIDE_FP[d_side](td),
                      "label_center": label_center(pts) if len(pts) > 1 else pts[0]}
    return results
