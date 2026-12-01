"""AWS architecture-diagram group styles (colours per AWS4 shape set / AWS icon deck).

Provider style modules expose: GROUP_STYLES, GROUP_ALIASES, EDGE_COLOR.
icon: group icon slug (this provider) drawn flush in the group's top-left corner, or None.
"""

GROUP_STYLES = {
    "aws-cloud":             {"label": "AWS Cloud",             "color": "#232F3E", "dash": False, "fill": None,      "icon": "group-aws-cloud-logo"},
    "aws-account":           {"label": "AWS Account",           "color": "#CD2264", "dash": False, "fill": None,      "icon": "group-aws-account"},
    "region":                {"label": "Region",                "color": "#00A4A6", "dash": True,  "fill": None,      "icon": "group-region"},
    "availability-zone":     {"label": "Availability Zone",     "color": "#147EBA", "dash": True,  "fill": None,      "icon": None},
    "vpc":                   {"label": "VPC",                   "color": "#8C4FFF", "dash": False, "fill": None,      "icon": "group-virtual-private-cloud-vpc"},
    "public-subnet":         {"label": "Public subnet",         "color": "#7AA116", "dash": False, "fill": "#F2F6E8", "icon": "group-public-subnet"},
    "private-subnet":        {"label": "Private subnet",        "color": "#00A4A6", "dash": False, "fill": "#E6F6F7", "icon": "group-private-subnet"},
    "security-group":        {"label": "Security group",        "color": "#DD3522", "dash": False, "fill": None,      "icon": None},
    "auto-scaling-group":    {"label": "Auto Scaling group",    "color": "#D86613", "dash": True,  "fill": None,      "icon": "group-auto-scaling-group"},
    "ec2-instance-contents": {"label": "EC2 instance contents", "color": "#D86613", "dash": False, "fill": None,      "icon": "group-ec2-instance-contents"},
    "corporate-data-center": {"label": "Corporate data center", "color": "#7D8998", "dash": False, "fill": None,      "icon": "group-corporate-data-center"},
}

GROUP_ALIASES = {"cloud": "aws-cloud", "account": "aws-account", "az": "availability-zone",
                 "asg": "auto-scaling-group", "sg": "security-group", "on-prem": "corporate-data-center",
                 "data-center": "corporate-data-center", "public": "public-subnet", "private": "private-subnet"}

EDGE_COLOR = "#545B64"
