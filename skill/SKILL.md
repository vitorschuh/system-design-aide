---
name: aws-system-design
description: Design a system and draw it as an AWS architecture diagram in Excalidraw (.excalidraw) using the official AWS Architecture Icons. Use when the user asks for a system design, an AWS/cloud architecture, an architecture diagram, or to draw/update/evolve an .excalidraw diagram ("desenhe o system design de...", "arquitetura AWS para...", "diagrama de arquitetura", "adicione X ao diagrama", "abre o desenho no excalidraw").
---

# AWS System Design → Excalidraw

Turns a short brief into (1) a reasoned system design and (2) an editable `.excalidraw` diagram
that follows AWS architecture-diagram conventions, with native vector AWS icons (official
package, see `assets/icon-index.json` → `package`). The user can then open it in a local
Excalidraw (Docker, `localhost:5050`) with the AWS library preinstalled, or in VS Code.

All scripts are stdlib Python 3.9+: run them as `python3 <skill-dir>/scripts/<name>.py`
(`<skill-dir>` = directory of this file; resolve it with `realpath` — it is a symlink into
`~/dev/system-design-aide/skill`).

## Workflow

1. **Clarify (only what is missing; max 2–4 questions, one message).** Pick from: scale (users,
   RPS, data volume, growth), read/write ratio & access patterns, latency/availability targets
   (SLO, multi-AZ/multi-region), consistency needs, constraints (budget, serverless vs
   containers, existing stack, compliance). If the brief already answers them, or the user says
   "assume", state the assumptions and continue.
2. **Design.** Back-of-the-envelope estimate (QPS peak, storage/yr, bandwidth), then choose
   components and justify each one in a sentence. Prefer managed services; show HA explicitly
   when availability matters (2+ AZs).
3. **Pick icons.** `scripts/find_icon.py "api gateway" kafka "nat gateway"` → use the returned slug
   or a known alias (alb, nlb, s3, sqs, sns, ecs, eks, rds, aurora, dynamodb, lambda, cdn,
   cache/redis, kinesis, msk/kafka, apigw, route53, users, client, mobile, internet, server...).
4. **Write the spec** (format: `references/spec-format.md`, example: `examples/*.json`). Follow
   `references/aws-conventions.md` (nesting order, what goes outside AWS Cloud, edge labels).
   Keep ≤ ~25 nodes per diagram; beyond that split into views (context view + detail views).
5. **Build:**
   `scripts/build_diagram.py <out>/<name>.spec.json -o <out>/<name>.excalidraw`
   - `<out>` = `docs/architecture/` of the current project (create it); if there is no project
     (cwd is `~` or not a repo/workspace), use `~/dev/system-design-aide/diagrams/`.
   - Always save the spec next to the diagram as `<name>.spec.json`.
6. **Check:** `scripts/validate.py <file>` (must say OK) and
   `scripts/preview.py <file> --png`, then Read the PNG and fix layout problems (wrong nesting,
   cramped/crossing edges → adjust `col`/`row`/`stack` in the spec and rebuild). Delete the
   `.preview.*` files afterwards.
7. **Open:** `scripts/open_diagram.py <file>` — opens localhost:5050 with the scene and the AWS
   library. (VS Code alternative: `code <file>` with the Excalidraw extension.)
8. **Reply** with: the file path, the assumptions, the component list with the *why*, key
   trade-offs, bottlenecks / scaling path, and what you'd do next. Keep it tight.

## Evolving an existing diagram

Decide which source of truth to edit:

- **Diagram not hand-edited** (`.excalidraw` mtime ≈ spec mtime, or user confirms): edit the
  `.spec.json` and rebuild — gives the cleanest layout.
- **Diagram was edited by hand** (in the browser or VS Code): never rebuild over it. Use
  `scripts/edit_diagram.py FILE list` to see nodes/groups/edges (hand-added library icons show
  as `(manual)` and are addressed by caption), then `add-node`, `add-edge`, `remove`,
  `remove-edge`, `relabel`. Validate + preview afterwards. Also update the spec so it doesn't
  drift too far (note in it what was done by hand).
- If the user edited in the **browser**, those edits live in the browser until they use
  *Menu → Save to…* (downloads `<name>.excalidraw`); then run
  `scripts/open_diagram.py --pull <file>` to copy it back (a `.bak` is kept). Ask them to do
  this before you edit, otherwise their browser edits and yours diverge.
- After editing, run `open_diagram.py <file>` again; the browser asks to replace the current
  canvas — that is expected.

## Environment (one-time, already done on this machine)

- Repo: `~/dev/system-design-aide` (`README.md` explains everything).
- Docker: `docker compose -f ~/dev/system-design-aide/docker-compose.yml up -d --build` →
  Excalidraw on :5050 (official image + patch allowing libraries from localhost) and a CORS file
  server on :5051. `open_diagram.py` starts them if needed.
- Library: `~/dev/system-design-aide/libraries/aws-official.excalidrawlib`. If the browser didn't
  pick it up, run `open_diagram.py --install-library`.
- Refresh icons when AWS publishes a new package: `scripts/fetch_icons.py` then
  `scripts/build_library.py`.

## Gotchas

- Unknown icon → build fails listing suggestions; use one of them.
- Every node must belong to at most one group; edges reference node ids only (not groups).
- Users, mobile clients, third-party APIs and on-prem systems go **outside** the AWS Cloud group.
- Long labels wrap at ~18 chars; keep them short ("Orders API", not a sentence).
