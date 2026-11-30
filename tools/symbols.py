#!/usr/bin/env python3
"""Symbol files and disassembly progress.

  symbols.py port <from> <to>     carry symbols over by matching code bytes
  symbols.py progress             per-version progress table (Markdown)

Symbol files live in symbols/<ver>.sym: "<hexaddr> <name> [; comment]".

Porting: for each symbol, the first 32 bytes at the source address are used
as a pattern (Thumb BL pairs and anything that looks like a literal-pool
pointer are wildcarded). If the pattern occurs exactly once in the target
ROM's first 1 MiB, the symbol is carried over.

Progress = named functions / known functions, where known functions are
BL targets that start with PUSH (tools/funcmatch.py) plus every named
address. This counts code only; data formats are tracked in docs/notes.md.
"""
import os
import re
import sys

from common import REPO_ROOT, ROM_BASE, VERSIONS, load
from funcmatch import bl_targets

SYMDIR = os.path.join(REPO_ROOT, "symbols")
LABELS = {"us": "USA (BDQE)", "eu": "Europe (BDQP)", "jp": "Japan (BDQJ)",
          "e3": "Prototype 2005-05-06 (A5NE)"}


def read_syms(ver):
    path = os.path.join(SYMDIR, ver + ".sym")
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path):
        line = line.split("#", 1)[0] if line.startswith("#") else line
        m = re.match(r"\s*([0-9A-Fa-f]{8})\s+(\S+)\s*(;.*)?$", line.rstrip("\n"))
        if m:
            out.append((int(m.group(1), 16), m.group(2), (m.group(3) or "").lstrip("; ")))
    return out


def write_syms(ver, syms, header):
    with open(os.path.join(SYMDIR, ver + ".sym"), "w") as f:
        f.write(header)
        for a, n, c in sorted(syms):
            f.write("%08X %-32s%s\n" % (a, n, ("; " + c) if c else ""))


def pattern(d, off, n=32):
    pat = bytearray(d[off:off + n])
    mask = bytearray(b"\xff" * n)
    i = 0
    while i + 3 < n:
        h1 = pat[i] | pat[i + 1] << 8
        h2 = pat[i + 2] | pat[i + 3] << 8
        if (h1 & 0xF800) == 0xF000 and (h2 & 0xF800) == 0xF800:
            mask[i:i + 4] = bytes(4)
            i += 4
        else:
            i += 2
    for j in range((4 - off % 4) % 4, n - 3, 4):
        if pat[j + 3] in (0x02, 0x03, 0x08, 0x09):
            mask[j:j + 4] = bytes(4)
    return bytes(pat), bytes(mask)


def find_unique(d, pat, mask, limit=0x100000):
    # anchor on the longest fully-unmasked run
    best, cur, start = (0, 0), 0, 0
    for i, m in enumerate(mask + b"\0"):
        if m == 0xFF:
            if cur == 0:
                start = i
            cur += 1
        else:
            if cur > best[1]:
                best = (start, cur)
            cur = 0
    a0, ln = best
    if ln < 6:
        return None
    key = pat[a0:a0 + ln]
    hits = []
    i = d.find(key, 0, limit)
    while i >= 0:
        base = i - a0
        if base >= 0 and base % 2 == 0 and all(
                (d[base + k] == pat[k]) or not mask[k] for k in range(len(pat))):
            hits.append(base)
            if len(hits) > 1:
                return None
        i = d.find(key, i + 1, limit)
    return hits[0] if len(hits) == 1 else None


def matches_at(d, base, pat, mask):
    return all(d[base + k] == pat[k] or not mask[k] for k in range(len(pat)))


def port(src, dst):
    ds, dd = load(src), load(dst)
    out, miss = [], []
    syms = read_syms(src)
    found = {}
    for a, n, c in syms:
        p, m = pattern(ds, a - ROM_BASE)
        hit = find_unique(dd, p, m)
        if hit is not None:
            found[a] = hit
    # fallback: same distance from the nearest ported neighbour (handles twins
    # such as the WRAM/VRAM decoder pairs that differ only in a literal)
    for a, n, c in syms:
        if a in found:
            continue
        p, m = pattern(ds, a - ROM_BASE)
        for ref in sorted(found, key=lambda r: abs(r - a)):
            if abs(ref - a) > 0x400:
                break
            cand = found[ref] + (a - ref)
            if 0 <= cand < len(dd) - 32 and matches_at(dd, cand, p, m):
                found[a] = cand
                break
    for a, n, c in syms:
        if a in found:
            out.append((ROM_BASE + found[a], n, c))
        else:
            miss.append(n)
    write_syms(dst, out, "# %s symbols, ported from %s by tools/symbols.py (edit freely).\n"
               "# Format: <address> <name> [; comment]\n" % (LABELS[dst], src))
    print("%s -> %s: %d ported, %d not found%s" % (src, dst, len(out), len(miss),
          (": " + ", ".join(miss)) if miss else ""))


def progress():
    """Code decoded: share of the code area the generated asm decodes as instructions/literals
    (asm/<ver>/stats.json). Functions named: symbols/<ver>.sym out of all functions gen_asm found."""
    import json
    print("| Version | Builds byte-identical | Code area decoded | Functions named | Progress (named) |")
    print("|---------|-----------------------|-------------------|-----------------|------------------|")
    for v in VERSIONS:
        named = {a for a, _, _ in read_syms(v)}
        st_path = os.path.join(REPO_ROOT, "asm", v, "stats.json")
        if os.path.exists(st_path):
            st = json.load(open(st_path))
            funcs = set()
            for line in open(os.path.join(REPO_ROOT, "asm", v, "functions.txt")):
                if not line.startswith("#"):
                    funcs.add(int(line.split()[0], 16))
            total = len(funcs | named)
            decoded = "%.1f%%" % (100.0 * st["decoded_bytes"] / st["code_area"])
            match = "yes" if st["match"] else "NO"
        else:
            try:
                d = load(v)
            except OSError:
                continue
            total = len({ROM_BASE + t for t in bl_targets(d)} | named)
            decoded, match = "-", "-"
        print("| %s | %s | %s | %d / %d | %.2f%% |" % (LABELS[v], match, decoded, len(named), total,
                                                     100.0 * len(named) / total))


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "port":
        port(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 2 and sys.argv[1] == "progress":
        progress()
    else:
        print(__doc__)
