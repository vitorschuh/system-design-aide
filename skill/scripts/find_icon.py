#!/usr/bin/env python3
"""Fuzzy-search the AWS icon index.

Usage: find_icon.py QUERY [QUERY...] [-n 8]
Prints: score  slug  [kind / category]  name   -- use the slug (or any alias) as "icon" in specs.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exlib  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queries", nargs="+")
    ap.add_argument("-n", type=int, default=8)
    a = ap.parse_args()
    for q in a.queries:
        print("== %s" % q)
        for score, slug, meta in exlib.search_icons(q, a.n):
            print("  %5.1f  %-55s [%s / %s]" % (score, slug, meta["kind"], meta["category"]))


if __name__ == "__main__":
    main()
