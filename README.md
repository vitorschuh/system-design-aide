# system-design-aide

Claude Code skill **`aws-system-design`**: from a short brief to a system design + an AWS-style
architecture diagram in Excalidraw, built with the **official AWS Architecture Icons** converted
to native (editable) Excalidraw vectors.

```
skill/                      -> symlinked as ~/.claude/skills/aws-system-design
  SKILL.md                  workflow the agent follows
  references/               spec format + AWS diagram conventions
  scripts/
    fetch_icons.py          download official AWS icon package -> assets/icons + icon-index.json
    build_library.py        icons -> libraries/aws-official.excalidrawlib (vector, 781 items)
    find_icon.py            fuzzy icon search
    build_diagram.py        spec.json -> .excalidraw (auto layout, AWS groups, bound arrows)
    edit_diagram.py         incremental edits that keep manual changes (add/remove/relabel)
    open_diagram.py         open in local Excalidraw with the AWS library preinstalled
    preview.py / validate.py  PNG preview + structural checks
  examples/                 sample specs
libraries/                  aws-official.excalidrawlib (+ community childishgirl lib, extra)
docker/ + docker-compose.yml  Excalidraw :5050 (+ localhost library patch) and file server :5051
diagrams/                   fallback output folder + rendered examples
```

## Setup (already done here)
```sh
docker compose up -d --build                     # Excalidraw at http://localhost:5050
ln -s "$PWD/skill" ~/.claude/skills/aws-system-design
code --install-extension pomdtr.excalidraw-editor   # VS Code: open .excalidraw natively
```

## Use
In Claude Code: *"desenhe o system design de um encurtador de URL com 100M acessos/dia"*.
The skill asks a few questions, writes `docs/architecture/<name>.spec.json` + `.excalidraw`,
checks the preview and opens it at `localhost:5050` with the AWS library loaded.

Manual evolution:
- **Browser** (`open_diagram.py FILE`): edit freely, library in the sidebar. To persist, use
  *Menu → Save to…* (lands in `~/Downloads`), then `open_diagram.py --pull FILE`.
- **VS Code**: `code FILE` edits the file directly (this repo's `.vscode/settings.json` points
  the extension to the AWS library; copy that setting to other workspaces, or import the library
  once via the library sidebar).
- **Agent**: "adicione uma fila SQS entre X e Y" — it uses `edit_diagram.py` when you've edited by
  hand, or edits the spec and rebuilds otherwise.

## Updating icons
```sh
python3 skill/scripts/fetch_icons.py      # scrapes aws.amazon.com/architecture/icons for the latest zip
python3 skill/scripts/build_library.py
```
Icons © Amazon Web Services, used under the AWS Architecture Icons terms (diagram use, not modified).

## Why the Docker image is patched
Excalidraw only accepts `addLibrary` URLs from excalidraw.com / the excalidraw-libraries GitHub
repo. `docker/Dockerfile` adds `localhost` to that allowlist (build fails loudly if the bundle
changes), so the library can be served locally from :5051.
