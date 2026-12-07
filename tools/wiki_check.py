#!/usr/bin/env python3
"""Check the wiki articles: links to missing titles, missing templates, images not in wiki/images.json, and
mentions of outside sites. Usage: tools/wiki_check.py [--list-missing]"""
import glob
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(ROOT, "wiki")


def title(path):
    return os.path.splitext(os.path.basename(path))[0].replace("_", " ")


def main():
    arts = {title(p): open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(W, "articles", "*.wiki"))}
    tmpls = {title(p).lower() for p in glob.glob(os.path.join(W, "templates", "*.wiki"))}
    images = json.load(open(os.path.join(W, "images.json"))) if os.path.exists(os.path.join(W, "images.json")) else {}
    have = {t.lower() for t in arts}
    redirects = {t.lower() for t, s in arts.items() if s.lstrip().upper().startswith("#REDIRECT")}
    missing, badimg, badtpl, banned = Counter(), Counter(), Counter(), []
    for t, s in arts.items():
        for m in re.finditer(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]", s):
            target = m.group(1).strip()
            low = target.lower()
            if low.startswith("category:") or low.startswith(":category:"):
                continue
            if low.startswith("file:") or low.startswith("image:"):
                f = target.split(":", 1)[1].strip().replace(" ", "_")
                if f not in images:
                    badimg[f] += 1
                continue
            if low.replace("_", " ") not in have:
                missing[target] += 1
        for m in re.finditer(r"\{\{\s*([^|}]+)", s):
            n = m.group(1).strip().lower().replace(" ", "_").replace("_", " ")
            if n.startswith("#") or n in ("!", "pagename", "reflist"):
                continue
            if n not in tmpls:
                badtpl[n] += 1
        if re.search(r"tcrf|cutting room floor|mariowiki|super mario wiki|fandom|wikia", s, re.I):
            banned.append(t)
        if re.search(r"image=\s*([^|\n}]+)", s):
            for m in re.finditer(r"image\s*=\s*([^|\n}]+)", s):
                f = m.group(1).strip().replace(" ", "_")
                if f and f not in images:
                    badimg[f] += 1
    print("%d articles (%d redirects), %d templates, %d images in manifest" % (len(arts), len(redirects), len(tmpls), len(images)))
    print("links to missing titles: %d distinct, %d uses" % (len(missing), sum(missing.values())))
    if "--list-missing" in sys.argv:
        for k, v in missing.most_common():
            print("  %3d %s" % (v, k))
    print("images not in manifest: %d %s" % (len(badimg), list(badimg)[:10]))
    print("unknown templates: %s" % dict(badtpl))
    print("articles mentioning outside sites: %s" % banned)
    return 1 if banned else 0


if __name__ == "__main__":
    sys.exit(main())
