#!/usr/bin/env python3
"""Symbol files and disassembly progress.

  symbols.py port <from> <to>     carry symbols over by matching code bytes, then via the call graph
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

from common import REPO_ROOT, ROM_BASE, VERSIONS, load, u32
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
        f.write('# A comment starting with "data" makes a data symbol; one starting with "local" a label inside a function.\n')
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
    syms = [x for x in read_syms(src) if not x[2].startswith("data")]
    found = {}
    try:
        import bisect
        fs = load_funcs(src)
    except OSError:
        fs = []
    for a, n, c in syms:
        size = 32
        if fs:
            k = bisect.bisect_right(fs, a)
            if k < len(fs):
                size = max(12, min(32, fs[k] - a))     # do not run into the next function
        p, m = pattern(ds, a - ROM_BASE, size)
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
    fuzzy = set()
    # fuzzy fallback: predict from the nearest ported neighbour, search +-0x80 for the best partial
    # match (>= 80% of unmasked bytes, clearly better than the runner-up)
    for a, n, c in syms:
        if a in found:
            continue
        p, m = pattern(ds, a - ROM_BASE, 24)
        refs = sorted(found, key=lambda r: abs(r - a))[:3]
        best = []
        for ref in refs:
            if abs(ref - a) > 0x2000:
                continue
            guess = found[ref] + (a - ref)
            for cand in range(guess - 0x80, guess + 0x82, 2):
                if cand < 0 or cand + 24 > len(dd):
                    continue
                tot = sum(1 for k in range(24) if m[k])
                ok = sum(1 for k in range(24) if m[k] and dd[cand + k] == p[k])
                best.append((ok / max(tot, 1), cand))
        best = sorted(set(best), reverse=True)
        if best and best[0][0] >= 0.8 and (len(best) < 2 or best[0][0] - best[1][0] >= 0.15):
            found[a] = best[0][1]
            fuzzy.add(a)
    # a fuzzy match that lands on an address another symbol also got is ambiguous: drop it
    taken = {}
    for a, v in found.items():
        taken.setdefault(v, []).append(a)
    for v, srcs in taken.items():
        if len(srcs) > 1:
            for a in srcs:
                if a in fuzzy:
                    del found[a]
    for a, n, c in syms:
        if a in found:
            out.append((ROM_BASE + found[a], n, c))
        else:
            miss.append(n)
    # merge: keep names already in the target file (hand-added or version-specific)
    existing = read_syms(dst)
    have_names = {n for _, n, _ in existing}
    have_addrs = {a for a, _, _ in existing}
    out = existing + [x for x in out if x[1] not in have_names and x[0] not in have_addrs]
    write_syms(dst, out, "# %s symbols, ported from %s by tools/symbols.py (edit freely).\n"
               "# Format: <address> <name> [; comment]\n" % (LABELS[dst], src))
    print("%s -> %s: %d ported, %d not found%s" % (src, dst, len(out), len(miss),
          (": " + ", ".join(miss)) if miss else ""))


def bl_list(d, start, funcs_sorted):
    """BL targets of the Thumb function at start, in order (up to the next known function)."""
    import bisect
    from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs
    k = bisect.bisect_right(funcs_sorted, start)
    end = funcs_sorted[k] if k < len(funcs_sorted) else start + 0x400
    end = min(end, start + 0x2000)
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.skipdata = True
    out = []
    for i in md.disasm(d[start - ROM_BASE:end - ROM_BASE], start):
        if i.mnemonic == "bl":
            out.append(int(i.op_str.lstrip("#"), 0))
    return out


def load_funcs(ver):
    path = os.path.join(REPO_ROOT, "asm", ver, "functions.txt")
    return sorted(int(l.split()[0], 16) for l in open(path) if not l.startswith("#"))


def propagate(src, dst):
    """Name dst functions through the call graph: if a function is named in both versions and its
    BL target lists have the same length, pair the callees position by position."""
    ds, dd = load(src), load(dst)
    fs, fd = load_funcs(src), load_funcs(dst)
    s_syms = {a: (n, c) for a, n, c in read_syms(src)}
    d_syms = read_syms(dst)
    d_by_name = {n: a for a, n, _ in d_syms}
    d_addrs = {a for a, _, _ in d_syms}
    added = []
    changed = True
    while changed:
        changed = False
        for a_src, (name, _) in list(s_syms.items()):
            a_dst = d_by_name.get(name)
            if a_dst is None:
                continue
            ls, ld = bl_list(ds, a_src, fs), bl_list(dd, a_dst, fd)
            if len(ls) != len(ld) or not ls:
                continue
            for ts, td in zip(ls, ld):
                if ts in s_syms and s_syms[ts][0] not in d_by_name and td not in d_addrs:
                    n2, c2 = s_syms[ts]
                    d_by_name[n2] = td
                    d_addrs.add(td)
                    added.append((td, n2, c2))
                    changed = True
    write_syms(dst, d_syms + added, "# %s symbols, ported from %s by tools/symbols.py (edit freely).\n"
               "# Format: <address> <name> [; comment]\n" % (LABELS[dst], src))
    print("%s -> %s: %d names added via the call graph" % (src, dst, len(added)))


def literal_lists(ver):
    """function label -> ordered list of literal values used by its PC-relative loads (from asm/<ver>)."""
    import glob
    out, cur = {}, None
    for f in sorted(glob.glob(os.path.join(REPO_ROOT, "asm", ver, "code_*.s"))):
        for line in open(f):
            m = re.match(r"\t(?:thumb|arm)_func_start (\w+)", line)
            if m:
                cur = m.group(1)
                out[cur] = []
                continue
            m = re.search(r"@ =(\S+)", line)
            if m and cur:
                out[cur].append(m.group(1))
    return out


def port_data(src, dst):
    """Port data symbols: for every function named in both versions with literal lists of equal length,
    pair the literals; a src data symbol used there gets the dst literal at the same position."""
    s_data = {n: (a, c) for a, n, c in read_syms(src) if c.startswith("data")}
    if not s_data:
        return
    ls, ld = literal_lists(src), literal_lists(dst)
    d_syms = read_syms(dst)
    have = {n for _, n, _ in d_syms}
    votes = {}
    for fn, lits in ls.items():
        if fn.startswith(("sub_", "arm_")) or fn not in ld or len(ld[fn]) != len(lits):
            continue
        for a, b in zip(lits, ld[fn]):
            if a in s_data and b.startswith("0x"):
                votes.setdefault(a, {}).setdefault(int(b, 16), 0)
                votes[a][int(b, 16)] += 1
            elif a in s_data and b == a:        # dst already uses the name
                pass
    added = []
    for n, (a, c) in s_data.items():
        if n in have:
            continue
        if src != dst and (a >> 24) == 0x08 and n not in votes:
            continue
        if n in votes:
            best = sorted(votes[n].items(), key=lambda kv: -kv[1])
            if len(best) == 1 or best[0][1] > best[1][1]:
                added.append((best[0][0], n, c))
    write_syms(dst, d_syms + added, "# %s symbols, ported from %s by tools/symbols.py (edit freely).\n"
               "# Format: <address> <name> [; comment]\n" % (LABELS[dst], src))
    print("%s -> %s: %d data symbols added via literal pools" % (src, dst, len(added)))


def port_classes(src, dst):
    """Port actor callbacks through gActorClasses: class N slot (init/update/destroy) in src -> same in dst.
    Only when both tables have the same number of classes."""
    from actors import class_table
    ds, dd = load(src), load(dst)
    cs, ns = class_table(ds)
    cd, nd = class_table(dd)
    if ns != nd:
        print("%s -> %s: class tables differ (%d vs %d classes), skipped" % (src, dst, ns, nd))
        return
    s_syms = {a: (n, c) for a, n, c in read_syms(src)}
    d_syms = read_syms(dst)
    have_n = {n for _, n, _ in d_syms}
    have_a = {a for a, _, _ in d_syms}
    added = []
    for i in range(ns):
        for k in (0x0C, 0x10, 0x14):
            fs = u32(ds, cs + i * 28 + k) & ~1
            fd = u32(dd, cd + i * 28 + k) & ~1
            if fs in s_syms and fd and s_syms[fs][0] not in have_n and fd not in have_a:
                added.append((fd, s_syms[fs][0], s_syms[fs][1]))
                have_n.add(s_syms[fs][0])
                have_a.add(fd)
    write_syms(dst, d_syms + added, "# %s symbols, ported from %s by tools/symbols.py (edit freely).\n"
               "# Format: <address> <name> [; comment]\n" % (LABELS[dst], src))
    print("%s -> %s: %d actor callbacks added via gActorClasses" % (src, dst, len(added)))


def screen_table(ver):
    """gFrontendScreens: (offset, records) from the data symbol, or None."""
    for a, n, _ in read_syms(ver):
        if n == "gFrontendScreens":
            d, off, i = load(ver), a - ROM_BASE, 0
            while all(ROM_BASE <= u32(d, off + 28 * i + k) < ROM_BASE + 0x100000 for k in range(8, 28, 4)):
                i += 1
            return off, i
    return None


def port_screens(src, dst):
    """Port frontend screen callbacks (Init/Draw/Update/VBlank/Exit) through gFrontendScreens.
    Records are aligned on their room ids (difflib), since the prototype lacks some screens."""
    import difflib
    ts, td = screen_table(src), screen_table(dst)
    if not ts or not td:
        print("%s -> %s: gFrontendScreens not named in both, skipped" % (src, dst))
        return
    ds, dd = load(src), load(dst)
    rs = [u32(ds, ts[0] + 28 * i) & 0xFFFF for i in range(ts[1])]
    rd = [u32(dd, td[0] + 28 * i) & 0xFFFF for i in range(td[1])]
    s_syms = {a: (n, c) for a, n, c in read_syms(src)}
    d_syms = read_syms(dst)
    have_n = {n for _, n, _ in d_syms}
    have_a = {a for a, _, _ in d_syms}
    added = []
    for blk in difflib.SequenceMatcher(None, rs, rd, autojunk=False).get_matching_blocks():
        for j in range(blk.size):
            i_s, i_d = blk.a + j, blk.b + j
            for k in range(8, 28, 4):
                fs = u32(ds, ts[0] + 28 * i_s + k) & ~1
                fd = u32(dd, td[0] + 28 * i_d + k) & ~1
                if fs in s_syms and s_syms[fs][0] not in have_n and fd not in have_a:
                    added.append((fd, s_syms[fs][0], s_syms[fs][1]))
                    have_n.add(s_syms[fs][0])
                    have_a.add(fd)
    write_syms(dst, d_syms + added, "# %s symbols, ported from %s by tools/symbols.py (edit freely).\n"
               "# Format: <address> <name> [; comment]\n" % (LABELS[dst], src))
    print("%s -> %s: %d screen callbacks added via gFrontendScreens" % (src, dst, len(added)))


def classified_bytes(v, syms):
    """Raw (.incbin) bytes of the code area that lie inside a ROM data symbol's range (from the data symbol up to the
    next symbol of any kind)."""
    import bisect
    import glob
    rom_data = {a for a, _, c in syms if c.startswith("data") and ROM_BASE <= a < ROM_BASE + 0x100000}
    marks = sorted({a for a, _, _ in syms if ROM_BASE <= a < ROM_BASE + 0x100000})
    total = 0
    for f in glob.glob(os.path.join(REPO_ROOT, "asm", v, "code_*.s")):
        for line in open(f):
            m = re.match(r'\s*\.incbin "baserom_\w+\.gba", (0x[0-9A-Fa-f]+), (0x[0-9A-Fa-f]+)', line)
            if not m:
                continue
            start, n = ROM_BASE + int(m.group(1), 16), int(m.group(2), 16)
            k = bisect.bisect_right(marks, start) - 1
            pos = start
            while pos < start + n:
                nxt = marks[k + 1] if k + 1 < len(marks) else 1 << 32
                seg_end = min(nxt, start + n)
                if k >= 0 and marks[k] in rom_data:
                    total += seg_end - pos
                pos = seg_end
                k += 1
    return total


def progress():
    """Code area as instructions: share of the code area the generated asm decodes as instructions, literal pools
    and jump tables (asm/<ver>/stats.json). Code area identified: that plus the bytes covered by ROM data symbols
    (tables and graphics kept as .incbin so the source holds no ROM data).
    Functions named: symbols/<ver>.sym out of all functions gen_asm found (local labels and data excluded)."""
    import json
    print("| Version | Builds byte-identical | Code area as instructions | Code area identified | Functions named "
          "| Progress (named) |")
    print("|---------|-----------------------|---------------------------|----------------------|-----------------"
          "|------------------|")
    for v in VERSIONS:
        syms = read_syms(v)
        named = {a for a, _, c in syms if not c.startswith(("data", "local"))}
        st_path = os.path.join(REPO_ROOT, "asm", v, "stats.json")
        if os.path.exists(st_path):
            st = json.load(open(st_path))
            funcs = set()
            for line in open(os.path.join(REPO_ROOT, "asm", v, "functions.txt")):
                if not line.startswith("#"):
                    funcs.add(int(line.split()[0], 16))
            total = len(funcs | named)
            decoded = "%.1f%%" % (100.0 * st["decoded_bytes"] / st["code_area"])
            explained = "%.1f%%" % (100.0 * (st["decoded_bytes"] + classified_bytes(v, syms)) / st["code_area"])
            match = "yes" if st["match"] else "NO"
        else:
            try:
                d = load(v)
            except OSError:
                continue
            total = len({ROM_BASE + t for t in bl_targets(d)} | named)
            decoded = explained = match = "-"
        print("| %s | %s | %s | %s | %d / %d | %.2f%% |" % (LABELS[v], match, decoded, explained, len(named), total,
                                                          100.0 * len(named) / total))

if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "port":
        port(sys.argv[2], sys.argv[3])
        propagate(sys.argv[2], sys.argv[3])
        port_classes(sys.argv[2], sys.argv[3])
        port_screens(sys.argv[2], sys.argv[3])
        port_data(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 2 and sys.argv[1] == "progress":
        progress()
    else:
        print(__doc__)
