#!/usr/bin/env python3
"""Language-learning helper for the guides in docs/learn/.

The guides quote only short pieces of the game text. This tool reads the rest from your own ROMs:

  learn.py reader <lang|all>        side-by-side script (target language | English), one file per scene, written to
                                    extracted/learn/<lang>/ (git-ignored: it is the game's text, do not commit it)
  learn.py words <lang>             word list with counts and string ids -> extracted/learn/<lang>/words.tsv
                                    (Japanese has no word spaces: katakana words and particle-free kana runs)
  learn.py find <lang> <text>       every string that contains <text>, with its English counterpart
  learn.py show <lang> <id>[-<id>]  print strings
  learn.py check [lang]             check every quote and dictionary row in docs/learn/ against the ROM

<lang>: french spanish italian german (EU ROM, English = EU bank 0), japanese (JP ROM, English = US bank 0).

Citation rules that `check` enforces (see docs/learn/README.md):
  “quoted text” [#136]       the text must be in string 136 of the guide's language ([#136, #140]: in one of them)
  “quoted text” [en#136]     the same for the English counterpart
  [...] inside a quote       skips text; the pieces must follow each other in the string
  dictionary*.md table rows  | headword | in-game form | ... | #12 #34 |  the form must be in every listed string
Line and page breaks count as one space (as nothing in Japanese).
"""
import collections
import os
import re
import sys

from common import load
from decompress import Archive
from text import bank_strings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs", "learn")
OUT = os.path.join(ROOT, "extracted", "learn")
LANGS = {"french": ("eu", 1), "spanish": ("eu", 2), "italian": ("eu", 3), "german": ("eu", 4), "japanese": ("jp", 0)}

# (file name, title, EU id ranges)
SCENES = [
    ("01_places", "Worlds, levels and places", [(0, 4), (19, 19), (443, 443), (455, 455)]),
    ("02_menus", "Menus, saving and messages", [(5, 18), (20, 59), (424, 442)]),
    ("03_swanky", "Swanky's Dash", [(60, 103)]),
    ("04_wrinkly", "Wrinkly's Retreat", [(104, 131)]),
    ("05_funky", "Funky's Rentals and Funky's Challenges", [(132, 173), (446, 454)]),
    ("06_cranky", "Cranky's Dojo and Cranky after the bosses", [(174, 196)]),
    ("07_bazaar", "Bear: Bazaar", [(197, 235)]),
    ("08_blunder", "Bear: Blunder", [(236, 252)]),
    ("09_bramble", "Bear: Bramble", [(253, 259), (444, 445)]),
    ("10_barter", "Bear: Barter", [(260, 278)]),
    ("11_bachelor", "Bear: Bachelor", [(279, 289)]),
    ("12_barnacle", "Bear: Barnacle", [(290, 297)]),
    ("13_brash", "Bear: Brash", [(298, 309)]),
    ("14_blue", "Bear: Blue", [(310, 320)]),
    ("15_brigadier", "Bear: Brigadier Bazooka", [(321, 331)]),
    ("16_blizzard", "Bear: Blizzard", [(332, 340)]),
    ("17_benny_bjorn", "Bears: Benny and Björn", [(341, 362)]),
    ("18_baffle", "Bear: Baffle", [(363, 374)]),
    ("19_boomer", "Bear: Boomer", [(375, 396)]),
    ("20_kaos_krool", "KAOS, Baron K. Roolenstein and the ending", [(397, 413)]),
    ("21_banana_queen", "The Banana Queen", [(414, 423)]),
]
EU_ONLY = (53, 57)   # "Language" and the language list
MAX_QUOTE = 160      # characters in one quote
MAX_SHARE = 0.15     # of the bank's text, all quotes of one language together


def jp_id(i):
    """EU string id -> JP/US id, or None for the two EU-only strings."""
    if i in EU_ONLY:
        return None
    return i - sum(1 for x in EU_ONLY if i > x)


def bank(ver, n):
    d = load(ver)
    return {i: t for i, (h, t) in bank_strings(d, Archive(d).types[8][n]).items()}


def texts(lang):
    ver, n = LANGS[lang]
    return bank(ver, n), bank("us" if lang == "japanese" else "eu", 0)


def norm(s, lang):
    s = s.replace("\n", " ").replace("\x0c", " ")
    s = re.sub(r"[\x00-\x1f]", "", s).replace("\u2019", "'").replace("\x92", "'").replace("\xa0", " ")
    return re.sub(r"\s+", "" if lang == "japanese" else " ", s).strip()


def scenes(lang):
    for name, title, ranges in SCENES:
        ids = [i for a, b in ranges for i in range(a, b + 1)]
        if lang == "japanese":
            ids = [jp_id(i) for i in ids if jp_id(i) is not None]
        yield name, title, ids


def reader(lang):
    t, en = texts(lang)
    d = os.path.join(OUT, lang)
    os.makedirs(d, exist_ok=True)

    def cell(s):
        s = re.sub(r"[\x00-\x09\x0b\x0e-\x1f]", "", s)
        return s.replace("|", "\\|").replace("\x0c", "<br>▼<br>").replace("\n", "<br>")
    for name, title, ids in scenes(lang):
        with open(os.path.join(d, name + ".md"), "w", encoding="utf-8") as f:
            f.write("# %s (%s)\n\nBuilt from your ROM by tools/learn.py. ▼ = next dialogue page. "
                    "XXXXX = the player's name, XX / YY = numbers.\n\n| id | %s | English |\n|---|---|---|\n"
                    % (title, lang.capitalize(), lang.capitalize()))
            for i in ids:
                f.write("| %d | %s | %s |\n" % (i, cell(t.get(i, "")), cell(en.get(i, ""))))
    print("wrote %d scenes to %s" % (len(SCENES), os.path.relpath(d, ROOT)))


def words(lang):
    t, _ = texts(lang)
    n, where = collections.Counter(), collections.defaultdict(list)
    for i, s in sorted(t.items()):
        s = norm(s, "x")
        if lang == "japanese":
            found = re.findall(r"[ァ-ヺー～]{2,}|[ぁ-ゖー～]{2,}", s)
        else:
            found = [w.lower() for w in re.findall(r"[^\W\d_]+(?:['-][^\W\d_]+)*'?", s) if "XX" not in w]
        for w in found:
            n[w] += 1
            if i not in where[w]:
                where[w].append(i)
    d = os.path.join(OUT, lang)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "words.tsv")
    with open(p, "w", encoding="utf-8") as f:
        for w, c in sorted(n.items(), key=lambda x: (-x[1], x[0])):
            f.write("%d\t%s\t%s\n" % (c, w, " ".join("#%d" % i for i in where[w][:12])))
    print("wrote %d words to %s" % (len(n), os.path.relpath(p, ROOT)))


def check(lang):
    t, en = texts(lang)
    nt = {i: norm(s, lang) for i, s in t.items()}
    ne = {i: norm(s, "x") for i, s in en.items()}
    bad, seen, nq, nd = [], {}, 0, 0
    base = os.path.join(DOCS, lang)
    for dp, _, fs in sorted(os.walk(base)):
        for fn in sorted(fs):
            if not fn.endswith(".md"):
                continue
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, ROOT)
            body = open(p, encoding="utf-8").read()
            line = lambda pos: body.count("\n", 0, pos) + 1
            cited = set()
            for m in re.finditer(r"“([^”]*)”[*_]*\s*\[((?:en)?#\d+(?:,\s*(?:en)?#\d+)*)\]", body):
                nq += 1
                cited.add(m.start())
                q = m.group(1).replace("**", "").replace("<br>", " ")
                english = m.group(2).startswith("en")
                src, lg = (ne, "x") if english else (nt, lang)
                parts = [norm(x, lg) for x in re.split(r"\[(?:\.\.\.|…)\]", q)]
                ok = False
                for i in map(int, re.findall(r"#(\d+)", m.group(2))):
                    pos = 0
                    for x in parts:
                        k = src.get(i, "").find(x, pos)
                        if k < 0:
                            break
                        pos = k + len(x)
                    else:
                        ok = True
                        if not english:
                            for x in parts:
                                k = src[i].find(x)
                                seen.setdefault(i, set()).update(range(k, k + len(x)))
                if not ok:
                    bad.append("%s:%d: not in %s: %s" % (rel, line(m.start()), m.group(2), q))
                if len(q) > MAX_QUOTE:
                    bad.append("%s:%d: quote longer than %d characters" % (rel, line(m.start()), MAX_QUOTE))
            for m in re.finditer(r"“[^”]*”", body):
                if m.start() not in cited:
                    bad.append("%s:%d: “ ” quote without an [#id]: %s" % (rel, line(m.start()), m.group(0)[:60]))
            if fn.startswith("dictionary"):
                for n, l in enumerate(body.split("\n"), 1):
                    c = [x.strip() for x in re.split(r"(?<!\\)\|", l)[1:-1]]
                    if len(c) < 3 or not re.search(r"#\d+", c[-1]):
                        continue
                    nd += 1
                    forms = [norm(x, lang).lower() for x in re.split(r"\s+/\s+", re.sub(r"[*`_]", "", c[1]))]
                    for i in map(int, re.findall(r"#(\d+)", c[-1])):
                        if not any(x and x in nt.get(i, "").lower() for x in forms):
                            bad.append("%s:%d: '%s' is not in #%d" % (rel, n, c[1], i))
    total = sum(map(len, nt.values()))
    share = sum(map(len, seen.values())) / total
    if share > MAX_SHARE:
        bad.append("%s: quotes cover %.1f%% of the text (limit %d%%)" % (lang, 100 * share, 100 * MAX_SHARE))
    for b in bad:
        print(b)
    print("%-9s %4d quotes, %4d dictionary rows, %4.1f%% of the text quoted, %d problems"
          % (lang, nq, nd, 100 * share, len(bad)))
    return not bad


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("reader", "words", "find", "show", "check"):
        sys.exit(__doc__)
    langs = list(LANGS) if len(a) < 2 or a[1] == "all" else [a[1]]
    if any(l not in LANGS for l in langs):
        sys.exit("languages: " + " ".join(LANGS))
    if a[0] == "check":
        ok = [check(l) for l in langs if len(langs) == 1 or os.path.isdir(os.path.join(DOCS, l))]
        sys.exit(0 if all(ok) else 1)
    if a[0] in ("find", "show") and len(a) < 3:
        sys.exit(__doc__)
    for l in langs:
        if a[0] == "reader":
            reader(l)
        elif a[0] == "words":
            words(l)
        else:
            t, en = texts(l)
            if a[0] == "find":
                want = norm(a[2], l).lower()
                ids = [i for i, s in sorted(t.items()) if want in norm(s, l).lower()]
            else:
                r = [int(x) for x in a[2].lstrip("#").split("-")]
                ids = range(r[0], r[-1] + 1)
            for i in ids:
                print("#%d  %s\n      en: %s" % (i, norm(t.get(i, ""), "x"), norm(en.get(i, ""), "x")))


if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    main()
