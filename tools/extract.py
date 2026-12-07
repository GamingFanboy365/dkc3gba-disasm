#!/usr/bin/env python3
"""Extract the game's assets from a ROM into extracted/<ver>/<kind>/.

    tools/extract.py <ver|all> [-o DIR] [--only kind,kind] [--skip kind,kind] [--list]

Each asset kind is a module tools/extract_<kind>.py exposing KIND and extract(ver, outdir, log) -> summary dict.
The modules are found automatically; --list shows them. Output is ROM-derived: it is ignored by git (extracted/)
and must not be committed. Every output folder has an index.json describing its files.
"""
import argparse
import glob
import importlib
import json
import os
import sys
import time
import traceback

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
from common import REPO_ROOT, VERSIONS  # noqa: E402

ORDER = ["palettes", "sprites", "backgrounds", "audio", "text", "levels", "swanky", "tables", "raw"]


def modules():
    found = {}
    for path in sorted(glob.glob(os.path.join(TOOLS, "extract_*.py"))):
        name = os.path.splitext(os.path.basename(path))[0]
        mod = importlib.import_module(name)
        if hasattr(mod, "extract"):
            found[getattr(mod, "KIND", name[len("extract_"):])] = mod
    return dict(sorted(found.items(), key=lambda kv: (ORDER.index(kv[0]) if kv[0] in ORDER else 99, kv[0])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ver", nargs="?", help="us, eu, jp, e3 or all")
    ap.add_argument("-o", default=os.path.join(REPO_ROOT, "extracted"), help="output root (default: extracted/)")
    ap.add_argument("--only", default="", help="comma-separated kinds to run")
    ap.add_argument("--skip", default="", help="comma-separated kinds to leave out")
    ap.add_argument("--list", action="store_true", help="list the available kinds")
    a = ap.parse_args()
    mods = modules()
    if a.list or not a.ver:
        for kind, mod in mods.items():
            doc = (mod.__doc__ or "").strip().split("\n")[0]
            print("%-12s %s" % (kind, doc))
        return 0
    only = [k for k in a.only.split(",") if k]
    skip = [k for k in a.skip.split(",") if k]
    for k in only + skip:
        if k not in mods:
            ap.error("unknown kind %r (have: %s)" % (k, ", ".join(mods)))
    kinds = [k for k in mods if (not only or k in only) and k not in skip]
    versions = VERSIONS if a.ver == "all" else [a.ver]
    failed = 0
    for ver in versions:
        root = os.path.join(a.o, ver)
        os.makedirs(root, exist_ok=True)
        summary = {}
        idx_path = os.path.join(root, "index.json")
        if os.path.exists(idx_path):
            try:
                summary = json.load(open(idx_path)).get("kinds", {})
            except ValueError:
                summary = {}
        for kind in kinds:
            out = os.path.join(root, kind)
            os.makedirs(out, exist_ok=True)
            t0 = time.time()
            print("[%s] %s ..." % (ver, kind), flush=True)

            def log(msg, _k=kind):
                print("[%s/%s] %s" % (ver, _k, msg), flush=True)
            try:
                res = mods[kind].extract(ver, out, log) or {}
                res["seconds"] = round(time.time() - t0, 1)
                summary[kind] = res
                print("[%s] %s done: %s" % (ver, kind, json.dumps(res)), flush=True)
            except Exception:
                failed += 1
                traceback.print_exc()
                summary[kind] = {"error": traceback.format_exc().strip().split("\n")[-1]}
        with open(idx_path, "w") as f:
            json.dump({"version": ver, "kinds": summary}, f, indent=1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
