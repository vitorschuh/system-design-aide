#!/usr/bin/env python3
"""Open a .excalidraw file in the local Excalidraw (Docker).

Usage:
  open_diagram.py DIAGRAM.excalidraw          # publish + open http://localhost:5050 with the scene
  open_diagram.py --pull DIAGRAM.excalidraw   # copy back the newest ~/Downloads/<name>*.excalidraw
                                              # (what "Menu > Save to..." in the browser produces)
  --print-url                                 # print the URL instead of opening the browser
  --no-palette                                # don't open the icon palette tab next to the diagram

The official-icon palette (all icons of the providers the diagram uses, built by build_palette.py)
opens in a second tab on http://127.0.0.1:5050: another origin than localhost:5050, so its
autosaved scene can't overwrite the diagram's. Cmd+C an icon there, Cmd+V into the diagram.

How it works: the repo's docker-compose runs the official Excalidraw app on :5050 and a static
file server (CORS) on :5051 serving served/. The diagram is copied into served/ and loaded via
#url= . Browser edits live in the browser (localStorage) until saved back with Save to + --pull.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
SERVED = REPO / "served"
MANIFEST = SERVED / "manifest.json"
APP = "http://localhost:5050"
FILES = "http://localhost:5051"


def up(url, timeout=2):
    try:
        urllib.request.urlopen(url, timeout=timeout)
        return True
    except Exception:
        return False


def ensure_services():
    if up(APP) and up(FILES + "/diagrams/"):
        return
    print("starting excalidraw containers...", file=sys.stderr)
    subprocess.run(["docker", "compose", "-f", str(REPO / "docker-compose.yml"), "up", "-d", "--build"],
                   check=True)
    for _ in range(30):
        if up(APP) and up(FILES + "/diagrams/"):
            return
        time.sleep(1)
    sys.exit("excalidraw services did not come up on :5050/:5051")


def load_manifest():
    try:
        return json.loads(MANIFEST.read_text())
    except Exception:
        return {}


def publish(src: Path) -> str:
    data = json.loads(src.read_text())
    if data.get("type") != "excalidraw":
        sys.exit("%s is not an Excalidraw scene" % src)
    SERVED.mkdir(exist_ok=True)
    tag = hashlib.sha1(str(src.resolve()).encode()).hexdigest()[:6]
    name = "%s-%s.excalidraw" % (src.name.replace(".excalidraw", ""), tag)
    shutil.copyfile(src, SERVED / name)
    m = load_manifest()
    m[name] = str(src.resolve())
    MANIFEST.write_text(json.dumps(m, indent=1))
    return name


def app_url(served_name):
    return APP + "/#url=" + urllib.parse.quote("%s/diagrams/%s?t=%d" % (FILES, served_name, time.time()), safe="")


def diagram_providers(src: Path):
    """Providers whose icons the diagram uses (from node customData); aws if none can be told."""
    provs = set()
    for e in json.loads(src.read_text()).get("elements", []):
        ref = ((e.get("customData") or {}).get("sda") or {}).get("icon", "")
        if ":" in ref:
            provs.add(ref.split(":")[0])
    return sorted(provs) or ["aws"]


def palette_url(provider):
    """Build (if missing/stale) served/<provider>-icon-palette.excalidraw; URL on the 2nd origin."""
    import build_palette
    import exlib
    name = "%s-icon-palette.excalidraw" % provider
    out = SERVED / name
    idx = exlib.ICONS_DIR / provider / "index.json" if hasattr(exlib, "ICONS_DIR") else None
    stale = (not out.exists() or Path(build_palette.__file__).stat().st_mtime > out.stat().st_mtime
             or (idx and idx.exists() and idx.stat().st_mtime > out.stat().st_mtime))
    if stale:
        SERVED.mkdir(exist_ok=True)
        out.write_text(json.dumps(build_palette.build(provider)))
    return "http://127.0.0.1:5050/#url=" + urllib.parse.quote("%s/diagrams/%s?t=%d" % (FILES, name, time.time()), safe="")


def open_url(url, print_only):
    print(url)
    if not print_only:
        subprocess.run(["open", url], check=False)


def pull(src: Path):
    """Copy the newest browser export of this diagram from ~/Downloads back over src."""
    name = json.loads(src.read_text()).get("appState", {}).get("name") or src.name.replace(".excalidraw", "")
    cands = sorted(Path.home().joinpath("Downloads").glob(name + "*.excalidraw"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    cands = [c for c in cands if c.stat().st_mtime > src.stat().st_mtime]
    if not cands:
        sys.exit("no ~/Downloads/%s*.excalidraw newer than %s (use Menu > Save to... in the browser)"
                 % (name, src))
    new = cands[0]
    if json.loads(new.read_text()).get("type") != "excalidraw":
        sys.exit("%s is not an Excalidraw scene" % new)
    backup = src.with_suffix(".excalidraw.bak")
    shutil.copyfile(src, backup)
    shutil.copyfile(new, src)
    print("updated %s from %s (backup: %s)" % (src, new, backup))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("diagram", nargs="?")
    ap.add_argument("--pull", action="store_true")
    ap.add_argument("--print-url", action="store_true")
    ap.add_argument("--no-palette", action="store_true")
    args = ap.parse_args()

    if args.pull:
        if not args.diagram:
            sys.exit("--pull needs the diagram path")
        return pull(Path(args.diagram))
    ensure_services()
    if not args.diagram:
        ap.error("diagram path required")
    served = publish(Path(args.diagram))
    open_url(app_url(served), args.print_url)
    if not args.no_palette:
        for prov in diagram_providers(Path(args.diagram)):
            open_url(palette_url(prov), args.print_url)


if __name__ == "__main__":
    main()
