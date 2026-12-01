#!/usr/bin/env python3
"""Screenshot the REAL Excalidraw rendering of a diagram (local Docker app + headless Chrome).

Usage: screenshot.py DIAGRAM.excalidraw [-o OUT.png] [--size 1800x1100] [--scale 2]

Publishes the diagram like open_diagram.py, loads it in a throwaway headless Chrome profile
(fresh profile -> no "replace canvas?" prompt) and writes a PNG. Falls back with an error if
Chrome isn't installed; use preview.py in that case.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import open_diagram  # noqa: E402

CHROMES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    shutil.which("google-chrome") or "", shutil.which("chromium") or "",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("diagram")
    ap.add_argument("-o", "--out")
    ap.add_argument("--size", default="1800x1100")
    ap.add_argument("--scale", default="2")
    a = ap.parse_args()
    chrome = next((c for c in CHROMES if c and Path(c).exists()), None)
    if not chrome:
        sys.exit("Chrome/Chromium not found; use preview.py instead")
    open_diagram.ensure_services()
    url = open_diagram.app_url(open_diagram.publish(Path(a.diagram)))
    out = Path(a.out) if a.out else Path(a.diagram).with_suffix(".screenshot.png")
    w, h = a.size.split("x")
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([chrome, "--headless=new", "--user-data-dir=" + prof, "--hide-scrollbars",
                        "--window-size=%s,%s" % (w, h), "--force-device-scale-factor=" + a.scale,
                        "--virtual-time-budget=15000", "--screenshot=" + str(out.resolve()), url],
                       capture_output=True, timeout=120)
    if not out.exists():
        sys.exit("screenshot failed")
    print("png:", out)


if __name__ == "__main__":
    main()
