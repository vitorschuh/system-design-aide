---
name: system-design
description: Design a software system and draw its architecture diagram in Excalidraw (.excalidraw) with official cloud provider icons (currently AWS). Use when the user asks for a system design, a cloud/AWS architecture, an architecture diagram, or to draw/update/evolve an .excalidraw diagram ("desenhe o system design de...", "arquitetura para...", "diagrama de arquitetura", "adicione X ao diagrama", "abre o desenho no excalidraw").
---

# System Design → Excalidraw

Turns a short brief into (1) a reasoned system design and (2) an editable `.excalidraw`
architecture diagram: official provider SVG icons, names in Excalifont, provider group
conventions (e.g. AWS Cloud › Region › VPC › AZ › Subnet) and orthogonal arrows. The user opens it
in a local Excalidraw (Docker, `localhost:5050`) or in VS Code.

Scripts are stdlib Python 3.9+: `python3 <skill-dir>/scripts/<name>.py` (`<skill-dir>` = this
file's directory; it is a symlink into `~/dev/system-design-aide/skill`, resolve with `realpath`).

Providers available: see `assets/icons/*/` (today: `aws`). Before writing a spec, read
`references/providers/<provider>.md` for that provider's diagram conventions.

## Workflow

1. **Clarify (only what is missing; max 2–4 questions, one message).** Scale (users, RPS, data
   volume, growth), read/write ratio & access patterns, latency/availability targets (SLO,
   multi-AZ/region), consistency, constraints (budget, serverless vs containers, existing stack,
   compliance). If the brief covers them or the user says "assume", state assumptions and go on.
2. **Design.** Back-of-the-envelope (peak QPS, storage/yr, bandwidth), pick components and justify
   each in one sentence. Prefer managed services; show HA explicitly when availability matters.
3. **Pick icons.** `scripts/find_icon.py "api gateway" kafka "nat gateway"` → use the returned ref
   (`aws:amazon-api-gateway`) or a known alias (alb, s3, sqs, sns, ecs, rds, aurora, dynamodb,
   lambda, cdn, redis, kinesis, kafka, apigw, route53, users, client, mobile, internet, server…).
4. **Write the spec** (`references/spec-format.md`, examples in `examples/`). ≤ ~25 nodes per
   diagram; beyond that split into views (context view + detail views).
5. **Build:** `scripts/build_diagram.py <out>/<name>.spec.json -o <out>/<name>.excalidraw`
   - `<out>` = `docs/architecture/` of the current project (create it); with no project (cwd is
     `~` or not a repo/workspace) use `~/dev/system-design-aide/diagrams/`.
   - Always keep the spec next to the diagram as `<name>.spec.json`.
6. **Check:**
   - `scripts/validate.py <file>` must print OK.
   - `scripts/screenshot.py <file> --size 2400x1500 --scale 1` renders the REAL Excalidraw
     (headless Chrome) → Read the PNG. Fix: wrong nesting, arrows crossing icons or overlapping,
     cramped areas → adjust `col`/`row`/`stack`/`back` in the spec and rebuild. (No Chrome →
     `scripts/preview.py <file> --png`, approximate.) Delete the PNGs afterwards.
7. **Open:** `scripts/open_diagram.py <file>` (loads it at localhost:5050; press Shift+1 to fit). It also
   opens the **official-icon palette** in a second tab (127.0.0.1:5050, a different origin so it can't
   overwrite the diagram) — works from any project folder; tell the user it's there for manual work.
   VS Code alternative: `code <file>` (Excalidraw extension).
8. **Reply** with: file path, assumptions, components with the *why*, key trade-offs,
   bottlenecks / scaling path, next steps. Tight.

## Evolving an existing diagram

- **Not hand-edited** (`.excalidraw` mtime ≈ spec mtime, or user confirms): edit the spec and
  rebuild — cleanest layout.
- **Hand-edited** (browser or VS Code): never rebuild over it. `scripts/edit_diagram.py FILE list`
  shows nodes/groups/edges (copy-pasted icons appear as `<id>~2`; hand-dragged SVGs by caption or
  `img:<id>`), then `add-node`, `add-edge` (orthogonal, picks free ports), `remove`,
  `remove-edge`, `relabel`. Validate + screenshot afterwards; mirror the change in the spec.
- **Browser edits** live in the browser until the user does *Menu → Save to…* (lands in
  `~/Downloads`); then `scripts/open_diagram.py --pull <file>` copies it back (`.bak` kept). Ask
  for this before editing, or the two versions diverge.
- After editing, `open_diagram.py <file>` again; the browser asks to replace the canvas — expected.

## Manual editing tips for the user
There is no Excalidraw *library* with the official icons: libraries can't hold images (inserting a
library item passes no file data), and a vector-converted library was tried and dropped. Instead
`open_diagram.py` opens the **icon palette** next to every diagram (`--no-palette` to skip;
`scripts/build_palette.py [provider] --open` for the palette alone): all official icons of the providers
used, labelled and grouped by category, same 48px icon + Excalifont label as generated nodes.
User: select an icon+label in the palette tab, Cmd+C, Cmd+V into the diagram.
Also: copy-paste an existing node, or drag an SVG from `skill/assets/icons/<provider>/`.
Any old library in the Library sidebar (vector conversions) isn't the official icons; clear it there.

## Environment (one-time, done on this machine)
- Repo `~/dev/system-design-aide` (README explains everything).
- `docker compose -f ~/dev/system-design-aide/docker-compose.yml up -d` → official Excalidraw on
  :5050 + CORS file server on :5051 (open_diagram.py starts them if needed).
- Refresh AWS icons when AWS publishes a new package: `scripts/providers/aws/fetch_icons.py`.
- Adding a provider: `assets/icons/<p>/index.json` (+ SVGs), optional
  `scripts/providers/<p>/styles.py` (GROUP_STYLES, GROUP_ALIASES, EDGE_COLOR) and
  `references/providers/<p>.md`.

## Gotchas
- Unknown icon → build fails listing suggestions; use one of them.
- A node belongs to at most one group; edges reference node ids only (not groups).
- Users, clients, third parties and on-prem systems go **outside** the provider cloud group.
- Labels wrap at ~16 chars; keep them short ("Orders API", not a sentence).
- Excalidraw re-routes an elbow arrow itself when you drag a connected node; it stays orthogonal
  but may not keep the lane chosen by the generator.
