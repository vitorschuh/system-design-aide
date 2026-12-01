# Diagram spec format (`build_diagram.py`)

```json
{
  "title": "URL Shortener",                     // optional, drawn top-left
  "subtitle": "100M redirects/day, p99 < 50ms", // optional
  "nodes": [
    {"id": "users", "icon": "users", "label": "Users"},
    {"id": "api", "icon": "apigw", "label": "API Gateway"},
    {"id": "fn", "icon": "lambda", "label": "Shorten / Resolve", "col": 2, "row": 0}
  ],
  "groups": [
    {"id": "cloud", "type": "aws-cloud", "nodes": ["api"], "children": [
      {"id": "region", "type": "region", "label": "us-east-1", "nodes": ["fn"], "children": []}
    ]}
  ],
  "edges": [
    {"from": "users", "to": "api", "label": "HTTPS"},
    {"from": "fn", "to": "table", "label": "GetItem", "style": "dashed", "bidirectional": false}
  ]
}
```

## Nodes
| field | required | meaning |
|---|---|---|
| `id` | yes | unique, used by edges/groups and by `edit_diagram.py` |
| `icon` | yes | slug or alias from `find_icon.py` |
| `label` | no | text under the icon (defaults to id); wraps at ~18 chars |
| `col` | no | force column (default: longest path from sources in the edge graph) |
| `row` | no | ordering inside a column (lower = higher up) |

Nodes not listed in any group are drawn at the top level (use this for users/clients/external
systems).

## Groups
| field | meaning |
|---|---|
| `id` | unique |
| `type` | `aws-cloud`, `aws-account`, `region`, `availability-zone` (`az`), `vpc`, `public-subnet`, `private-subnet`, `security-group` (`sg`), `auto-scaling-group` (`asg`), `ec2-instance-contents`, `corporate-data-center` (`on-prem`), `generic` |
| `label` | header text (defaults to the type name, e.g. "VPC"); use for "us-east-1", "Data subnet", "AZ a" |
| `nodes` | node ids directly inside |
| `children` | nested groups |
| `col` / `row` | placement of the whole group inside its parent |
| `stack` | `"horizontal"` puts children side by side in one row (default: by column, stacked vertically) |

## Edges
`from`/`to` = node ids. Optional `label`, `style: "dashed"` (async, replication, optional
paths), `bidirectional: true`, `back: true` (ignore this edge when computing columns — use for
feedback loops such as callbacks so they don't push nodes rightwards).

## Layout rules (so you can steer it)
- Flow is left → right. A node's column = longest edge path from a source, unless `col` is set.
- Within a container, items sharing a column stack vertically, ordered by `row`.
- Groups in the same column get the same width; containers grow to fit their content.
- To put two AZs side by side, give the AZ groups different `col`s (or `stack: "horizontal"` on
  the parent); by default they stack vertically, which is the usual AWS layout for LR flows.
