#!/usr/bin/env python3
"""Collect the images the wiki articles use from extracted/ into a folder for uploading.

    tools/wiki_images.py [-o DIR] [--extracted DIR]

Reads wiki/images.json ({"File_name.png": {"ver": "us", "path": "<kind>/<path inside extracted/<ver>/>"}}) and copies
each source to DIR/<File_name> (default wiki_images/, ignored by git). Run tools/extract.py first. The images are
ROM-derived: never commit them. Upload the folder with MediaWiki's maintenance/importImages.php.
"""
import argparse
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", default=os.path.join(ROOT, "wiki_images"))
    ap.add_argument("--extracted", default=os.path.join(ROOT, "extracted"))
    a = ap.parse_args()
    manifest = json.load(open(os.path.join(ROOT, "wiki", "images.json")))
    os.makedirs(a.o, exist_ok=True)
    missing = 0
    for name, src in sorted(manifest.items()):
        p = os.path.join(a.extracted, src["ver"], src["path"])
        if not os.path.exists(p):
            print("missing: %s (%s)" % (name, p))
            missing += 1
            continue
        shutil.copyfile(p, os.path.join(a.o, name))
    print("%d images copied to %s, %d missing" % (len(manifest) - missing, a.o, missing))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
