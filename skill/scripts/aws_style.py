"""AWS architecture-diagram group styles (colours per AWS4 shape set / AWS icon deck)."""
import exlib

# type -> style. icon: group icon slug drawn flush in the top-left corner (None = text only).
GROUP_STYLES = {
    "aws-cloud":            {"label": "AWS Cloud",             "color": "#232F3E", "dash": False, "fill": None,      "icon": "group-aws-cloud-logo"},
    "aws-account":          {"label": "AWS Account",           "color": "#CD2264", "dash": False, "fill": None,      "icon": "group-aws-account"},
    "region":               {"label": "Region",                "color": "#00A4A6", "dash": True,  "fill": None,      "icon": "group-region"},
    "availability-zone":    {"label": "Availability Zone",     "color": "#147EBA", "dash": True,  "fill": None,      "icon": None},
    "vpc":                  {"label": "VPC",                   "color": "#8C4FFF", "dash": False, "fill": None,      "icon": "group-virtual-private-cloud-vpc"},
    "public-subnet":        {"label": "Public subnet",         "color": "#7AA116", "dash": False, "fill": "#F2F6E8", "icon": "group-public-subnet"},
    "private-subnet":       {"label": "Private subnet",        "color": "#00A4A6", "dash": False, "fill": "#E6F6F7", "icon": "group-private-subnet"},
    "security-group":       {"label": "Security group",        "color": "#DD3522", "dash": False, "fill": None,      "icon": None},
    "auto-scaling-group":   {"label": "Auto Scaling group",    "color": "#D86613", "dash": True,  "fill": None,      "icon": "group-auto-scaling-group"},
    "ec2-instance-contents": {"label": "EC2 instance contents", "color": "#D86613", "dash": False, "fill": None,      "icon": "group-ec2-instance-contents"},
    "corporate-data-center": {"label": "Corporate data center", "color": "#7D8998", "dash": False, "fill": None,     "icon": "group-corporate-data-center"},
    "generic":              {"label": "Group",                 "color": "#7D8998", "dash": True,  "fill": None,      "icon": None},
}

GROUP_ALIASES = {"cloud": "aws-cloud", "account": "aws-account", "az": "availability-zone",
                 "asg": "auto-scaling-group", "sg": "security-group", "on-prem": "corporate-data-center",
                 "data-center": "corporate-data-center", "public": "public-subnet", "private": "private-subnet"}

ICON = 32          # group icon size (corner badge)
HEADER = 40        # vertical space reserved for the header row
LABEL_SIZE = 14
EDGE_COLOR = "#545B64"


def resolve_group_type(t):
    t = exlib.norm(t)
    t = GROUP_ALIASES.get(t, t)
    if t not in GROUP_STYLES:
        raise ValueError("unknown group type %r; valid: %s" % (t, ", ".join(GROUP_STYLES)))
    return t


def group_elements(gtype, x, y, w, h, label=None, group_ids=None, frame_id=None):
    """Border rectangle + corner icon + label. Returns elements; first one is the border rect."""
    st = GROUP_STYLES[gtype]
    gids = list(group_ids or [])
    border = exlib.rect(x, y, w, h, id=frame_id, strokeColor=st["color"],
                        backgroundColor=st["fill"] or "transparent",
                        strokeStyle="dashed" if st["dash"] else "solid",
                        strokeWidth=1, groupIds=gids)
    els = [border]
    tx = x + 8
    if st["icon"]:
        els += exlib.icon_elements(st["icon"], x, y, ICON, exlib.new_id("gic"))
        for e in els[1:]:
            e["groupIds"] = e["groupIds"] + gids
        tx = x + ICON + 8
    text = label or st["label"]
    els.append(exlib.text(tx, y + (ICON - LABEL_SIZE * 1.25) / 2, text, size=LABEL_SIZE, align="left",
                          strokeColor="#232F3E" if gtype == "aws-cloud" else st["color"], groupIds=gids))
    return els
