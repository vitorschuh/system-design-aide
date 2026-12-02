# system-design-aide

Claude Code skill **`system-design`**: from a short brief to a reasoned system design + an
architecture diagram in Excalidraw, using **official provider icons** (today: AWS Architecture
Icons 07/2026) embedded as SVG, names in Excalifont and orthogonal (90°) arrows.

```
skill/                          -> symlinked as ~/.claude/skills/system-design
  SKILL.md                      workflow the agent follows
  references/spec-format.md     diagram spec (JSON) format
  references/providers/aws.md   AWS diagram conventions (nesting, colours, labels)
  assets/icons/aws/             official SVGs (service/resource/group) + index.json (aliases)
  scripts/
    build_diagram.py            spec -> .excalidraw (layout, provider groups, elbow arrows)
    routing.py                  orthogonal router: spread ports, lanes, obstacle avoidance
    edit_diagram.py             incremental edits that keep manual changes
    find_icon.py                fuzzy icon search across providers
    build_palette.py            all official icons as a copy-paste palette scene
    open_diagram.py             open in the local Excalidraw (+ --pull browser edits back)
    screenshot.py               real render via headless Chrome (for checking layouts)
    validate.py / preview.py    structural checks / approximate SVG preview
    exlib.py, groups.py         element factories, icon registry, group drawing
    providers/aws/              fetch_icons.py (refresh from AWS), styles.py (group styles)
  examples/                     sample specs
docker-compose.yml              official Excalidraw :5050 + CORS file server :5051
diagrams/                       fallback output folder + rendered examples
```

## Setup (already done here)
```sh
docker compose up -d                                   # http://localhost:5050
ln -s "$PWD/skill" ~/.claude/skills/system-design
code --install-extension pomdtr.excalidraw-editor      # VS Code: open .excalidraw natively
```

## Use
New Claude Code session: *"desenhe o system design de um encurtador de URL com 100M acessos/dia"*.
The skill asks a few questions, writes `docs/architecture/<name>.spec.json` + `.excalidraw`
(or `diagrams/` here when there's no project), checks a real screenshot and opens it at
`localhost:5050` (Shift+1 = zoom to fit).

Evolving a diagram:
- **Agent**: "adicione uma fila SQS entre X e Y" — edits the spec and rebuilds, or uses
  `edit_diagram.py` if you've edited by hand (keeps your changes).
- **Browser**: edit freely; to persist use *Menu → Save to…* (lands in `~/Downloads`), then
  "puxa minhas edições" (`open_diagram.py --pull FILE`).
- **VS Code**: `code FILE` edits the file directly.
- Adding icons by hand: `open_diagram.py` opens the **icon palette** (all official icons, labelled,
  by category) in a second tab at `127.0.0.1:5050` (other origin, so it can't clobber your diagram's
  autosave). Cmd+C an icon there, Cmd+V into your diagram. Works from any project folder; `--no-palette`
  skips it, `build_palette.py aws --open` opens just the palette. (No Library-sidebar `.excalidrawlib`:
  libraries can't hold images, and the official SVGs are the point.)

## Updating icons / adding providers
```sh
python3 skill/scripts/providers/aws/fetch_icons.py   # latest package from aws.amazon.com/architecture/icons
```
New provider `<p>`: `skill/assets/icons/<p>/index.json` + SVGs, optional
`skill/scripts/providers/<p>/styles.py` and `skill/references/providers/<p>.md`.

Icons © Amazon Web Services, used unmodified under the AWS Architecture Icons terms.
