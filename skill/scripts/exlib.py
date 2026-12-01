"""Shared helpers: Excalidraw element factories, image icons and the multi-provider icon registry.

Icons are the providers' original SVGs embedded as Excalidraw `image` elements (files map,
deduplicated by content hash). Text uses Excalifont. Providers live in assets/icons/<provider>/
with an index.json ({"package", "icons": {slug: {name, kind, category, path}}, "aliases"}).
Stdlib only.
"""
import base64
import hashlib
import json
import random
import re
import time
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ICONS_DIR = SKILL_DIR / "assets" / "icons"
DEFAULT_PROVIDER = "aws"
FONT_EXCALIFONT = 5
TEXT_COLOR = "#1e1e1e"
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


def text_width(content, size):
    # Excalifont is wide-ish; overestimate a bit so wrapping/centering stays sane.
    return max(len(l) for l in content.split("\n")) * size * 0.62


def text(x, y, content, size=14, align="center", w=None, **kw):
    lines = content.split("\n")
    width = w if w is not None else text_width(content, size)
    height = len(lines) * size * 1.25
    container = kw.pop("containerId", None)
    el = base("text", x, y, width, height, **kw)
    el.update({
        "text": content, "originalText": content, "fontSize": size, "fontFamily": FONT_EXCALIFONT,
        "textAlign": align, "verticalAlign": "top", "containerId": container,
        "lineHeight": 1.25, "autoResize": w is None,
    })
    if "strokeColor" not in kw:
        el["strokeColor"] = TEXT_COLOR
    return el


class Files:
    """Collects the scene's `files` map; one entry per distinct SVG."""

    def __init__(self, existing=None):
        self.map = dict(existing or {})

    def add(self, svg_path):
        data = Path(svg_path).read_bytes()
        fid = hashlib.sha1(data).hexdigest()
        if fid not in self.map:
            self.map[fid] = {"mimeType": "image/svg+xml", "id": fid, "created": now_ms(),
                             "dataURL": "data:image/svg+xml;base64," + base64.b64encode(data).decode()}
        return fid


def image(files, svg_path, x, y, size, **kw):
    fid = files.add(svg_path)
    el = base("image", x, y, size, size, strokeColor="transparent", **kw)
    el.update({"fileId": fid, "status": "saved", "scale": [1, 1], "crop": None})
    return el


def icon_image(files, ref, x, y, size, **kw):
    prov, slug = split_ref(ref)
    return image(files, icon_path(prov, slug), x, y, size, **kw)


def fit_view(elements, vw=1500, vh=850, margin=60):
    """appState zoom/scroll so the whole drawing fits a typical browser viewport on open."""
    els = [e for e in elements if not e.get("isDeleted")]
    if not els:
        return {}
    x0 = min(e["x"] for e in els) - margin
    y0 = min(e["y"] for e in els) - margin
    x1 = max(e["x"] + e["width"] for e in els) + margin
    y1 = max(e["y"] + e["height"] for e in els) + margin
    z = max(0.1, min(1.0, vw / (x1 - x0), vh / (y1 - y0)))
    z = int(z * 20) / 20  # Excalidraw-friendly zoom steps
    # Excalidraw: screen = (scene + scroll) * zoom
    return {"zoom": {"value": z}, "scrollX": -x0 + (vw / z - (x1 - x0)) / 2, "scrollY": -y0 + 40 / z}


def scene(elements, files, title=""):
    app = {"viewBackgroundColor": "#ffffff", "gridSize": 20, "name": title,
           "currentItemFontFamily": FONT_EXCALIFONT}
    app.update(fit_view(elements))
    return {
        "type": "excalidraw", "version": 2, "source": "system-design-aide",
        "elements": elements,
        "appState": app,
        "files": files.map if isinstance(files, Files) else files,
    }


# ---------------------------------------------------------------- icon registry

_indexes = {}


def providers():
    return sorted(p.parent.name for p in ICONS_DIR.glob("*/index.json"))


def load_index(provider):
    if provider not in _indexes:
        path = ICONS_DIR / provider / "index.json"
        if not path.exists():
            raise ValueError("unknown provider %r (available: %s)" % (provider, ", ".join(providers())))
        _indexes[provider] = json.loads(path.read_text())
    return _indexes[provider]


def icon_path(provider, slug):
    return ICONS_DIR / provider / load_index(provider)["icons"][slug]["path"]


def norm(q):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", q.lower())).strip("-")


def split_ref(ref):
    """'aws:lambda-x' -> ('aws', 'lambda-x'); a bare ref is assumed resolved for DEFAULT_PROVIDER."""
    if ":" in ref:
        p, s = ref.split(":", 1)
        return p, s
    return DEFAULT_PROVIDER, ref


def _resolve_in(provider, q):
    idx = load_index(provider)
    if q in idx["icons"]:
        return q
    if q in idx["aliases"]:
        return idx["aliases"][q]
    for pref in ("amazon-", "aws-", "group-"):
        if pref + q in idx["icons"]:
            return pref + q
    return None


def resolve_icon(name, provider=DEFAULT_PROVIDER):
    """'lambda' / 'aws:lambda' -> 'aws:aws-lambda' (provider-qualified), else None.
    Bare names are looked up in `provider` first, then in every other provider."""
    if ":" in name:
        p, q = name.split(":", 1)
        s = _resolve_in(p, norm(q))
        return "%s:%s" % (p, s) if s else None
    q = norm(name)
    for p in [provider] + [x for x in providers() if x != provider]:
        s = _resolve_in(p, q)
        if s:
            return "%s:%s" % (p, s)
    return None


def search_icons(query, limit=10, provider=None):
    """Ranked fuzzy search across providers. Returns [(score, 'prov:slug', meta)]."""
    import difflib
    q = norm(query.split(":", 1)[-1])
    toks = [t for t in q.split("-") if t]
    results = {}
    for prov in ([provider] if provider else providers()):
        idx = load_index(prov)
        exact = _resolve_in(prov, q)
        if exact:
            results["%s:%s" % (prov, exact)] = 100.0
        for alias, slug in idx["aliases"].items():
            if q and q in alias:
                key = "%s:%s" % (prov, slug)
                results[key] = max(results.get(key, 0), 60 + 20 * len(q) / len(alias))
        for slug, meta in idx["icons"].items():
            hay = slug + " " + norm(meta["category"])
            hit = sum(1 for t in toks if t in hay)
            if toks and hit:
                score = 40 * hit / len(toks) + 20 * difflib.SequenceMatcher(None, q, slug).ratio()
                if meta["kind"] == "service":
                    score += 5
                key = "%s:%s" % (prov, slug)
                results[key] = max(results.get(key, 0), score)
    ranked = sorted(results.items(), key=lambda kv: -kv[1])[:limit]
    out = []
    for ref, s in ranked:
        p, slug = ref.split(":", 1)
        out.append((round(s, 1), ref, load_index(p)["icons"][slug]))
    return out
