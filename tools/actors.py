#!/usr/bin/env python3
"""Actor placement lists (archive type 6, level record +0x0C).

Format: u16 count, then `count` entries. Entry: u16 flags (bits 11-15 = box shape index into
gBoxShapeTable), u16 class (index into gActorClasses), class-specific fields; the entry size is the
class table's u16 at +0x18.

Usage: actors.py <ver> [--by-class]      per-level class lists / where each class appears
"""
import collections
import sys

from common import ROM_BASE, cstr, load, u16, u32
from decompress import Archive
from levels import REC_SIZE, find_table

CLASS_REC = 28


def class_table(d):
    """Locate gActorClasses: 28-byte records {u32 id == index, ...} ending at the level table."""
    lt, _ = find_table(d)
    n = 0
    # walk backwards from the level table while ids decrease to 0
    a = lt - CLASS_REC
    while a >= 0 and u32(d, a) == (lt - a) // CLASS_REC - 1 + 0 and False:
        pass
    # search start: id 0 entry such that ids increase up to the level table
    best = None
    for start in range(lt - 400 * CLASS_REC, lt, 4):
        if u32(d, start) != 0 or u32(d, start + CLASS_REC) != 1:
            continue
        k = 0
        while start + (k + 1) * CLASS_REC <= lt and u32(d, start + k * CLASS_REC) == k:
            k += 1
        if start + k * CLASS_REC >= lt - CLASS_REC:
            best = (start, k)
            break
    return best


def actor_lists(ver):
    d = load(ver)
    ar = Archive(d)
    ct, ncls = class_table(d)
    s, e = find_table(d)
    out = []
    for i in range((e - s) // REC_SIZE):
        r = s + i * REC_SIZE
        name = cstr(d, u32(d, r + 4) - ROM_BASE)
        t6 = u16(d, r + 0xC)
        if t6 >= len(ar.types[6]):
            out.append((i, name, None))
            continue
        x = ar.load(6, t6)
        n = u16(x, 0)
        p, ents = 2, []
        for _ in range(n):
            cls = u16(x, p + 2)
            if cls >= ncls:
                ents = None
                break
            ents.append((cls, u16(x, p), x[p:p + u16(d, ct + cls * CLASS_REC + 0x18)]))
            p += u16(d, ct + cls * CLASS_REC + 0x18)
        out.append((i, name, ents))
    return d, ct, ncls, out


if __name__ == "__main__":
    ver = sys.argv[1]
    d, ct, ncls, lists = actor_lists(ver)
    print("# gActorClasses @ 0x%08X, %d classes" % (ROM_BASE + ct, ncls))
    if "--by-class" in sys.argv:
        where = collections.defaultdict(list)
        for i, name, ents in lists:
            for c in sorted(set(e[0] for e in ents or [])):
                where[c].append(name)
        for c in sorted(where):
            print("%3d (%2d rooms): %s" % (c, len(where[c]), "; ".join(where[c])[:200]))
    else:
        for i, name, ents in lists:
            if ents is None:
                print("%3d %-26s (no list / parse error)" % (i, name))
            else:
                print("%3d %-26s %3d actors, classes %s" % (i, name, len(ents), sorted(set(e[0] for e in ents))))
