#!/usr/bin/env python3
"""Open a .excalidraw file in the local Excalidraw (Docker) with the AWS library preinstalled.

Usage:
  open_diagram.py DIAGRAM.excalidraw          # publish + open http://localhost:5050 with scene + library
  open_diagram.py --install-library           # only (re)install the AWS library in the browser
  open_diagram.py --pull DIAGRAM.excalidraw   # copy back the newest ~/Downloads/<name>*.excalidraw
                                              # (what "Save to disk" in the browser produces)
  --print-url                                 # print the URL instead of opening the browser

How it works: the repo's docker-compose runs the Excalidraw app on :5050 (patched to accept
libraries from localhost) and a static file server on :5051 that serves libraries/ and served/.
The diagram is copied into served/ and loaded via  #url=  ; the library via  ?addLibrary= .
Browser edits live in the browser (localStorage) until saved back with "Save to disk" + --pull.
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
LIB_URL = FILES + "/libraries/aws-official.excalidrawlib"


def up(url, timeout=2):
    try:
        urllib.request.urlopen(url, timeout=timeout)
        return True
    except Exception:
        return False


def ensure_services():
    if up(APP) and up(FILES + "/libraries/"):
        return
    print("starting excalidraw containers...", file=sys.stderr)
    subprocess.run(["docker", "compose", "-f", str(REPO / "docker-compose.yml"), "up", "-d", "--build"],
                   check=True)
    for _ in range(30):
        if up(APP) and up(FILES + "/libraries/"):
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


def app_url(served_name=None, with_library=True):
    q = "?addLibrary=" + urllib.parse.quote(LIB_URL, safe="") if with_library else ""
    h = "#url=" + urllib.parse.quote("%s/diagrams/%s?t=%d" % (FILES, served_name, time.time()), safe="") \
        if served_name else ""
    return APP + "/" + q + h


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
    ap.add_argument("--install-library", action="store_true")
    ap.add_argument("--pull", action="store_true")
    ap.add_argument("--no-library", action="store_true", help="do not pass ?addLibrary")
    ap.add_argument("--print-url", action="store_true")
    args = ap.parse_args()

    if args.pull:
        if not args.diagram:
            sys.exit("--pull needs the diagram path")
        return pull(Path(args.diagram))
    ensure_services()
    if args.install_library:
        return open_url(app_url(None, True), args.print_url)
    if not args.diagram:
        ap.error("diagram path required")
    served = publish(Path(args.diagram))
    open_url(app_url(served, not args.no_library), args.print_url)


if __name__ == "__main__":
    main()
