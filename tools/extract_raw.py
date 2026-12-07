#!/usr/bin/env python3
"""Dump every resource-archive entry (all 10 types) to .bin, so nothing in the archive is left unexported.

Layout (outdir = <root>/<ver>/raw/):
  index.json                 archive location, per-type counts, which extractor kind covers each type
  type_<t>/index.json        one record per entry: ROM address, method, header size, packed span, file name
  type_<t>/<i>.bin           the entry decompressed (decompress.py; every method of LoadResource)
  type_0/<i>.bin             palettes: plain entries as stored (32 bytes = 16 colours; one 512-byte entry),
                             packed palette sets decompressed; "0x80000000 | set << 8 | n" references get no file
  type_8/<i>.bin             text banks have no compression header: the bank as stored (index + packed groups),
  type_8/<i>_group_<g>.bin   plus each string group decompressed (see tools/text.py)

Usage: extract_raw.py <ver> [-o outdir]
"""
import json
import os
import sys


def _find_tools():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.environ.get("DKC3_TOOLS", ""), os.path.join(os.path.dirname(here), "tools")):
        if p and os.path.exists(os.path.join(p, "common.py")) and os.path.exists(os.path.join(p, "decompress.py")):
            if p not in sys.path:
                sys.path.insert(0, p)
            return p
    raise SystemExit("cannot find the repo tools/ directory (set DKC3_TOOLS)")


_find_tools()
from common import ROM_BASE, load, u16, u32  # noqa: E402
from decompress import Archive, decompress  # noqa: E402

KIND = "raw"

METHODS = {0x00: "stored", 0x10: "lz77", 0x20: "huffman", 0x30: "rle", 0x40: "stored_in_place",
           0x50: "static_huffman", 0x60: "adaptive_huffman"}

# which extractor kind decodes each archive type (types without one are listed in index.json "no_dedicated_extractor")
TYPE_INFO = {
    0: ("palettes", "palettes (16-colour banks, packed 256-colour sets, references into sets)"),
    1: ("sprites", "animation banks (metasprite frames; tools/anims.py)"),
    2: ("backgrounds", "BG 'fours': 3x3-tile metatile definitions (tools/render_bg.py)"),
    3: ("backgrounds", "BG maps (tools/render_bg.py)"),
    4: ("backgrounds", "BG chars: 4bpp tiles, also the font glyphs (tools/render_bg.py)"),
    5: ("levels", "per-room object list: terrain, camera lines, zones, walls (level record +0x0A)"),
    6: ("levels", "per-room actor placement list (level record +0x0C; tools/actors.py)"),
    7: ("levels", "world-map / path data (level record +0x0E)"),
    8: ("text", "text banks (tools/text.py)"),
    9: ("backgrounds", "Swanky's Dash graphics: 256x256 8bpp floor textures (SwankyDash_LoadGraphics -> gSwankyDash "
                       "+0xD4), the last entry is the projection table (SwankyDash_LoadCommonData -> +0xD0; US 8, "
                       "prototype 7); rendered under backgrounds/swanky_dash/"),
}


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def _span(ar, off):
    nxt = ar.next_offset(off)
    return None if nxt is None else nxt - off


def _dump_type0(d, ar, tdir, log):
    sub = ar.base + u32(d, ar.dir)
    n = u32(d, sub)
    vals = [u32(d, sub + 4 + 4 * i) for i in range(n)]
    first = {}
    recs, files, bad = [], 0, 0
    for i, v in enumerate(vals):
        rec = {"index": i, "value": "0x%08X" % v}
        try:
            if v & 0x80000000:
                rec.update(kind="reference", set_entry=(v >> 8) & 0x7FFFFF, sub_palette=v & 0xFF,
                           note="256 colours = 512 bytes at sub_palette * 512 of the unpacked set_entry")
                recs.append(rec)
                continue
            off = ar.base + v
            rec["rom_address"] = "0x%08X" % (ROM_BASE + off)
            if v in first:
                rec["alias_of"] = first[v]
            else:
                first[v] = i
            h = u32(d, off)
            span = _span(ar, off)
            if h & 0x0F == 0 and h & 0xF0 in (0x10, 0x30, 0x50, 0x60) and (h >> 8) % 512 == 0 and h >> 8:
                data = decompress(d, off)
                rec.update(kind="packed_set", method=METHODS.get(h & 0xF0), unpacked_size=h >> 8,
                           palettes=(h >> 8) // 512, packed_span=span)
            else:
                size = span if span is not None and span <= 512 else 32
                data = bytes(d[off:off + size])
                rec.update(kind="plain", size=size, colours=size // 2)
            fn = "%d.bin" % i
            with open(os.path.join(tdir, fn), "wb") as f:
                f.write(data)
            rec["file"] = fn
            files += 1
        except Exception as e:  # keep going
            rec["error"] = str(e)
            bad += 1
            log("  type 0 #%d: %s" % (i, e))
        recs.append(rec)
    return recs, files, bad


def _dump_text(d, ar, t, tdir, log):
    recs, files, bad = [], 0, 0
    for i, off in enumerate(ar.types[t]):
        rec = {"index": i, "rom_address": "0x%08X" % (ROM_BASE + off), "kind": "text_bank"}
        try:
            span = _span(ar, off)
            ng = u32(d, off)
            groups = [(u16(d, off + 4 + 8 * g), u16(d, off + 6 + 8 * g), u32(d, off + 8 + 8 * g)) for g in range(ng)]
            base = off + 4 + 8 * ng
            end = off + span if span else max(base + go + 4 + (u32(d, base + go) >> 8) for _, _, go in groups)
            fn = "%d.bin" % i
            with open(os.path.join(tdir, fn), "wb") as f:
                f.write(d[off:end])
            files += 1
            rec.update(file=fn, size=end - off, groups=[])
            for g, (first, last, go) in enumerate(groups):
                h = u32(d, base + go)
                g_rec = {"group": g, "first_id": first, "last_id": last,
                         "rom_address": "0x%08X" % (ROM_BASE + base + go), "method": METHODS.get(h & 0xF0, "0x%02X" % (h & 0xFF)),
                         "unpacked_size": h >> 8}
                try:
                    data = decompress(d, base + go)
                    gfn = "%d_group_%d.bin" % (i, g)
                    with open(os.path.join(tdir, gfn), "wb") as f:
                        f.write(data)
                    files += 1
                    g_rec["file"] = gfn
                except Exception as e:
                    g_rec["error"] = str(e)
                    bad += 1
                rec["groups"].append(g_rec)
        except Exception as e:
            rec["error"] = str(e)
            bad += 1
            log("  type %d #%d: %s" % (t, i, e))
        recs.append(rec)
    return recs, files, bad


def _dump_generic(d, ar, t, tdir, log):
    recs, files, bad = [], 0, 0
    for i, off in enumerate(ar.types[t]):
        rec = {"index": i, "rom_address": "0x%08X" % (ROM_BASE + off)}
        try:
            h = u32(d, off)
            rec.update(method=METHODS.get(h & 0xF0, "0x%02X" % (h & 0xFF)), header="0x%08X" % h,
                       unpacked_size=h >> 8, packed_span=_span(ar, off))
            data = decompress(d, off)
            if len(data) != h >> 8:
                rec["warning"] = "unpacked %d bytes, header says %d" % (len(data), h >> 8)
            fn = "%d.bin" % i
            with open(os.path.join(tdir, fn), "wb") as f:
                f.write(data)
            rec["file"] = fn
            files += 1
        except Exception as e:
            rec["error"] = str(e)
            bad += 1
            log("  type %d #%d: %s" % (t, i, e))
        recs.append(rec)
    return recs, files, bad


def extract(ver, outdir, log=print):
    os.makedirs(outdir, exist_ok=True)
    d = load(ver)
    ar = Archive(d)
    top = {"version": ver, "archive_directory": "0x%08X" % (ROM_BASE + ar.dir),
           "archive_base": "0x%08X" % (ROM_BASE + ar.base),
           "format": "GetResource(type, index): sub = base + dir[type]; entry = base + u32(sub + 4 + 4*index); "
                     "u32(sub) = count. Types 1-7, 9: u32 header = size << 8 | method << 4.",
           "types": [], "no_dedicated_extractor": []}
    total_files = total_bad = 0
    for t in range(Archive.NTYPES):
        tdir = os.path.join(outdir, "type_%d" % t)
        os.makedirs(tdir, exist_ok=True)
        if t == 0:
            recs, files, bad = _dump_type0(d, ar, tdir, log)
        elif t == 8:
            recs, files, bad = _dump_text(d, ar, t, tdir, log)
        else:
            recs, files, bad = _dump_generic(d, ar, t, tdir, log)
        kind, desc = TYPE_INFO.get(t, (None, "unknown"))
        _write_json(os.path.join(tdir, "index.json"),
                    {"version": ver, "archive_type": t, "contents": desc, "decoded_by_kind": kind,
                     "count": len(ar.types[t]), "entries": recs})
        top["types"].append({"type": t, "count": len(ar.types[t]), "files": files, "errors": bad,
                             "contents": desc, "decoded_by_kind": kind, "folder": "type_%d" % t})
        if kind is None:
            top["no_dedicated_extractor"].append({"type": t, "contents": desc})
        total_files += files
        total_bad += bad
        log("%s raw type %d: %d entries, %d files, %d errors" % (ver, t, len(ar.types[t]), files, bad))
    _write_json(os.path.join(outdir, "index.json"), top)
    return {"files": total_files, "errors": total_bad,
            "entries": sum(len(x) for x in ar.types), "per_type": [len(x) for x in ar.types]}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ver")
    ap.add_argument("-o", "--outdir")
    a = ap.parse_args()
    out = a.outdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extracted", a.ver, KIND)
    print(extract(a.ver, out))
