#!/usr/bin/env python3
"""Find Thumb functions and match them between two ROM versions.

Function starts are taken from BL call targets that land on a PUSH
instruction (so leaf functions / functions only reached by pointer are
missed). Each function is fingerprinted with BL offsets and
pointer-looking literal-pool words masked out, so code that only moved
still matches. Only fingerprints that are unique in both ROMs are paired.

Usage: tools/funcmatch.py us eu [--csv out.csv]
"""
import argparse
import hashlib
import struct

from common import ROM_BASE, load

CODE_LIMIT = 0x100000  # all game code sits below this in every version


def bl_targets(d, limit=CODE_LIMIT):
    hw = struct.unpack("<%dH" % (limit // 2), d[:limit])
    out = set()
    for i in range(len(hw) - 1):
        a, b = hw[i], hw[i + 1]
        if (a & 0xF800) == 0xF000 and (b & 0xF800) == 0xF800:
            off = ((a & 0x7FF) << 12) | ((b & 0x7FF) << 1)
            if off & 0x400000:
                off -= 0x800000
            t = i * 2 + 4 + off
            if 0 <= t < limit and (hw[t // 2] & 0xFE00) == 0xB400:  # push {..}
                out.add(t)
    return sorted(out)


def fingerprint(d, a, b):
    blob = bytearray(d[a:min(b, a + 0x2000)])
    i = 0
    while i + 3 < len(blob):
        h1 = blob[i] | blob[i + 1] << 8
        h2 = blob[i + 2] | blob[i + 3] << 8
        if (h1 & 0xF800) == 0xF000 and (h2 & 0xF800) == 0xF800:
            blob[i:i + 4] = bytes(4)
            i += 4
        else:
            i += 2
    for j in range((4 - a % 4) % 4, len(blob) - 3, 4):
        if blob[j + 3] in (0x02, 0x03, 0x08, 0x09):  # EWRAM/IWRAM/ROM pointers
            blob[j:j + 4] = bytes(4)
    return hashlib.sha1(bytes(blob)).hexdigest()


def index(d):
    starts = bl_targets(d)
    idx = {}
    for a, b in zip(starts, starts[1:] + [starts[-1] + 0x100]):
        idx.setdefault(fingerprint(d, a, b), []).append(a)
    return starts, {h: v[0] for h, v in idx.items() if len(v) == 1}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--csv")
    args = ap.parse_args()
    sa, ia = index(load(args.a))
    sb, ib = index(load(args.b))
    pairs = sorted((ia[h], ib[h]) for h in ia if h in ib)
    print("%s: %d functions, %s: %d functions, %d unique matches"
          % (args.a, len(sa), args.b, len(sb), len(pairs)))
    prev = None
    for x, y in pairs:
        if y - x != prev:
            print("  %s 0x%08X -> %s 0x%08X  (shift %+#x)" % (args.a, ROM_BASE + x, args.b, ROM_BASE + y, y - x))
            prev = y - x
    if args.csv:
        with open(args.csv, "w") as f:
            f.write("%s,%s\n" % (args.a, args.b))
            for x, y in pairs:
                f.write("0x%08X,0x%08X\n" % (ROM_BASE + x, ROM_BASE + y))


if __name__ == "__main__":
    main()
