# Diagram spec format (`build_diagram.py`)

```json
{
  "provider": "aws",                            // optional, default "aws"; icon + group set to use
  "title": "URL Shortener",                     // optional, drawn top-left
  "subtitle": "100M redirects/day, p99 < 50ms", // optional
  "nodes": [
    {"id": "users", "icon": "users", "label": "Users"},
    {"id": "api", "icon": "apigw", "label": "API Gateway"},
    {"id": "fn", "icon": "aws:aws-lambda", "label": "Shorten / Resolve", "col": 2, "row": 0}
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
| `id` | yes | unique; used by edges/groups and by `edit_diagram.py` |
| `icon` | yes | ref from `find_icon.py` (`aws:amazon-dynamodb`), bare slug, or alias (`dynamodb`, `ddb`) — bare names resolve in the spec's provider first |
| `label` | no | name under the icon (Excalifont; defaults to id); wraps at ~16 chars |
| `col` | no | force column (default: longest path from sources in the edge graph) |
| `row` | no | ordering inside a column (lower = higher up) |

Nodes not listed in any group are drawn at the top level (users/clients/external systems).

## Groups
| field | meaning |
|---|---|
| `id` | unique |
| `type` | provider group type (AWS: `aws-cloud`, `aws-account`, `region`, `availability-zone`/`az`, `vpc`, `public-subnet`, `private-subnet`, `security-group`/`sg`, `auto-scaling-group`/`asg`, `ec2-instance-contents`, `corporate-data-center`/`on-prem`) or `generic` (any provider) |
| `label` | header text (defaults to the type name); e.g. "us-east-1", "Data subnet", "AZ a" |
| `nodes` | node ids directly inside |
| `children` | nested groups |
| `col` / `row` | placement of the whole group inside its parent |
| `stack` | `"horizontal"` puts children side by side in one row (default: by column, stacked vertically) |

## Edges
`from`/`to` = node ids. Optional `label`, `style: "dashed"` (async, replication, optional paths),
`bidirectional: true`, `back: true` (ranked as if reversed: the target is placed left of the
source — use for consumers that read from something, e.g. Athena → S3, or callbacks).

Edges are drawn as orthogonal elbow arrows: straight when both ends line up, otherwise one bend
pair in a dedicated lane in the gap between columns; several edges on the same node side get
spread-out ports.

## Layout rules (to steer it)
- Flow is left → right. A node's column = longest edge path from a source, unless `col` is set.
- Within a container, items sharing a column stack vertically, ordered by `row`.
- Groups in the same column get the same width; containers grow to fit their content.
- Two AZs side by side: give the AZ groups different `col`s (or `stack: "horizontal"` on the
  parent); by default they stack vertically, the usual layout for left→right flows.
- If an arrow takes a long detour, the target is probably in the wrong column: set `col`, or mark
  the edge `back`.
