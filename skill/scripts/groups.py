"""Provider-agnostic group (container) drawing. Styles come from providers/<name>/styles.py."""
import importlib

import exlib

GENERIC = {"label": "Group", "color": "#7D8998", "dash": True, "fill": None, "icon": None}
ICON = 32          # group icon size (corner badge)
HEADER = 40        # vertical space reserved for the header row
LABEL_SIZE = 16


def style_module(provider):
    try:
        return importlib.import_module("providers.%s.styles" % provider)
    except ModuleNotFoundError:
        return None


def styles(provider):
    mod = style_module(provider)
    out = dict(getattr(mod, "GROUP_STYLES", {}))
    out["generic"] = GENERIC
    return out


def edge_color(provider):
    return getattr(style_module(provider), "EDGE_COLOR", "#545B64")


def resolve_group_type(provider, t):
    t = exlib.norm(t)
    t = getattr(style_module(provider), "GROUP_ALIASES", {}).get(t, t)
    st = styles(provider)
    if t not in st:
        raise ValueError("unknown group type %r for provider %r; valid: %s" % (t, provider, ", ".join(st)))
    return t


def group_elements(files, provider, gtype, x, y, w, h, label=None, group_ids=None):
    """Border rectangle + corner icon (SVG image) + label. First element is the border rect."""
    st = styles(provider)[gtype]
    gids = list(group_ids or [])
    border = exlib.rect(x, y, w, h, strokeColor=st["color"], backgroundColor=st["fill"] or "transparent",
                        strokeStyle="dashed" if st["dash"] else "solid", strokeWidth=1, groupIds=gids)
    els = [border]
    tx = x + 10
    if st["icon"]:
        els.append(exlib.icon_image(files, "%s:%s" % (provider, st["icon"]), x, y, ICON, groupIds=gids))
        tx = x + ICON + 8
    els.append(exlib.text(tx, y + (ICON - LABEL_SIZE * 1.25) / 2, label or st["label"], size=LABEL_SIZE,
                          align="left", strokeColor=st["color"], groupIds=gids))
    return els
