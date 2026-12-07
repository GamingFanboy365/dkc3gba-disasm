#!/usr/bin/env python3
"""Export every level/screen record with its object list, actor placements, map data and banana layout as JSON.

Sources (docs/notes.md, docs/subsystems.md; addresses US):
  level table      gLevelTable, 0x9C-byte records (tools/levels.py find_table)
  object list      archive type 5, record +0x0A (Room_LoadObjectList 0x08002EF4 -> ObjectList_Build 0x0808433C):
                   s16 count, `count` entries {u16 type, s16 x, s16 y, s16 points, ...} sized by gObjectTypeSizes
                   (+0xC entry size, +0xD per-point size), then, 4-byte aligned, the points of each entry in order.
                   Entry layouts from the build callbacks: TerrainList_Build / ObjGroup4_Build (+8 flags),
                   ZoneList_Build (+8..+0xE bounds, +0x10 id), CameraLines_Build, WallList_Build (+8 flags,
                   +0xA..+0x10 bounds, +0x12/+0x14/+0x16 depth values). Point = s8 dx, s8 dy (x2 px) [, extras].
  actor list       archive type 6, record +0x0C (tools/actors.py): u16 count, {u16 flags, u16 class, s16 x, s16 y, ...}
                   sized by the class record +0x18. Class names: tools/actor_names.py (US numbering; prototype
                   classes are matched to US ones through their callback symbols).
  map data         archive type 7, record +0x0E (Room_LoadType7 0x080057E0): s16 count, entries grouped by type
                   {s16 type, s16 x, s16 y, s16 id, s16 links[]}, size per type from gMapDataTypeInfo (+4).
  banana layouts   gBananaLayouts, selected per room by Bananas_InitForRoom's switch (case = room - 1):
                   {u16 cells, u16 bananas, ptr cell[]}; cell {s16 x0, x1, y0, y1, n} + n x {u8 dx, u8 dy, u16 i<<1|f}.
  world-map nodes  the 10 per-area 0x20-byte node tables of WorldMapNode_Find ({id, up, right, down, left, room,
                   auto-walk node, unlock list ptr}), id -1 ends a table.
Output (outdir = <root>/<ver>/levels/): levels.json (overview), room_<id>_<name>.json, banana_layouts.json,
world_map_nodes.json, object_types.json, index.json.

Usage: extract_levels.py <ver> [-o outdir]
"""
import json
import os
import re
import struct
import sys


def _find_tools():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.environ.get("DKC3_TOOLS", ""), os.path.join(os.path.dirname(here), "tools")):
        if p and os.path.exists(os.path.join(p, "common.py")) and os.path.exists(os.path.join(p, "levels.py")):
            if p not in sys.path:
                sys.path.insert(0, p)
            return p
    raise SystemExit("cannot find the repo tools/ directory (set DKC3_TOOLS)")


_find_tools()
from common import REPO_ROOT, ROM_BASE, cstr, load, u16, u32  # noqa: E402
from decompress import Archive  # noqa: E402
from levels import REC_SIZE, find_table  # noqa: E402
from actors import CLASS_REC, actor_lists, class_table  # noqa: E402
import text as textmod  # noqa: E402

KIND = "levels"

RECORD_FLAGS = {0x1: "bonus room", 0x2: "boss", 0x4: "level (GameMode_GoToRoom -> mode 1)", 0x8: "water",
                0x10: "world map", 0x20: "?", 0x40: "snow (with 0x20000)", 0x80: "toboggan rooms (Room_TestFlag80)",
                0x100: "?", 0x200: "hut / backdrop", 0x400: "barrel/vehicle levels (actor plane code)",
                0x800: "Bleak's House", 0x1000: "cave (Banana Bird / Brothers Bear caves)", 0x2000: "?",
                0x4000: "?", 0x8000: "End Sequence", 0x10000: "pipe levels", 0x20000: "snow", 0x40000: "?",
                0x80000: "credits", 0x100000: "hero page"}
BONUS_TYPES = {1: "collect bananas", 2: "bash the baddies", 3: "find the coin", 4: "collect stars"}
PLACEMENT_FLAGS = {"0x0007": "movement type (Motion_InitFromPlacement)", "0x0008": "done, no respawn "
                   "(Actor_MarkPlacementDone)", "0x0010": "spawned", "0x0020": "group (id at +8) leaves together",
                   "0xF800": "box shape = flags >> 11 (gBoxShapeTable)"}
ZONE_TYPES = {5: "hang grip (Zones_GetHangGrip)", 6: "climb grip (Zones_IsClimbGripAt)",
              7: "climbing rope (Zones_HasTypeAt 7, Dixie climb states)", 8: "rope/web stop (SquitterWebPlatform)",
              0xA: "camera zone (camera code)", 0xB: "camera zone (camera code)", 0xE: "world-map hop",
              0x12: "safe/disarm zone (Funky's challenges)", 0x13: "water splash (KrocCrosshair)",
              0x17: "world-map actor layer", 0x19: "world-map zone 0x19 (WorldMap_CheckZone19)"}
GROUP_OF_PREFIX = {"TerrainList": "terrain", "ObjGroup4": "group4_segments", "ZoneList": "zone",
                   "CameraLines": "camera_lines", "WallList": "wall"}
GROUP_NOTES = {"terrain": "group 1: floor/ceiling polylines -> gTerrain grid (Mover/Terrain_Sweep)",
               "group4_segments": "group 4: 0x20-byte segments + grid, no reader found (purpose unknown)",
               "zone": "group 3: polygon zones (Zones_*), type = object type",
               "camera_lines": "group 2: lines in grid gCameraBoundGrid read by Camera_SweepPoint [tentative]",
               "wall": "group 5: wall / map-surface records (WallList_*, MapSurface_*), with depth values"}
# kinds whose record +0x30/+0x34 names the room (other records hold 0 / line 0 there)
NAMED_KINDS = ("level", "boss", "exit_room", "world_map", "hut", "cave")
EXIT_CLASSES = {3: "entry marker (+8 id: 0 start, 1/2 bonus returns, 9/99 warp returns)",
                16: "bonus barrel (+8 = bonus room)", 21: "return barrel", 28: "warp barrel (+8 = target marker id)",
                48: "exit-room warp (sets the warp room to an Exit room)", 50: "level flagpole (end of level)"}


def load_syms(ver, by_addr=False):
    out = {}
    path = os.path.join(REPO_ROOT, "symbols", "%s.sym" % ver)
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        p = line.split()
        if len(p) >= 2 and not line.startswith("#"):
            try:
                a = int(p[0], 16)
            except ValueError:
                continue
            if by_addr:
                out.setdefault(a, p[1])
            else:
                out[p[1]] = a
    return out


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def _safe(s):
    return re.sub(r"_+", "_", "".join(c if c.isalnum() else "_" for c in s)).strip("_")[:40]


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


# ---------------------------------------------------------------------------------------------- actor class names

def class_names(ver, d):
    """class -> (name, US class number or None, source). US/EU/JP use tools/actor_names.py directly; the prototype's
    classes are matched to US classes through the symbol names of their Init/Update/Destroy callbacks."""
    try:
        from actor_names import CLASSES
    except Exception:
        CLASSES = {}
    ct, n = class_table(d)
    if ver != "e3":
        return {c: (CLASSES.get(c, ("Class%d" % c, None))[0], c, CLASSES.get(c, (None, "unidentified"))[1])
                for c in range(n)}

    def sigs(v, dd):
        S = load_syms(v, by_addr=True)
        cct, nn = class_table(dd)
        out = []
        for c in range(nn):
            r = cct + c * CLASS_REC
            names = tuple(S.get(u32(dd, r + o) & ~1) if u32(dd, r + o) else None for o in (12, 16, 20))
            out.append((names, u16(dd, r + 0x18), u16(dd, r + 0x1A)))
        return out
    us = sigs("us", load("us"))
    mine = sigs(ver, d)
    out = {}
    for c, (names, psz, asz) in enumerate(mine):
        cands = [k for k, s in enumerate(us) if names[0] and s[0][0] == names[0]]
        if not cands:
            cands = [k for k, s in enumerate(us) if s[0] == names and s[1:] == (psz, asz) and any(names)]
        if len(cands) > 1:
            cands = [k for k in cands if us[k][1:] == (psz, asz)] or cands
        if len(cands) > 1:
            cands = [k for k in cands if us[k][0] == names] or cands
        if not cands and names[1]:
            cands = [k for k, s in enumerate(us) if s[0][1:] == names[1:] and s[1:] == (psz, asz)]
        if len(cands) == 1:
            k = cands[0]
            out[c] = (CLASSES.get(k, ("Class%d" % k, None))[0], k, "matched US class %d by callbacks" % k)
        elif cands:
            # same callbacks in several US classes: the prototype numbering is US minus 0-8, take the nearest
            k = min(cands, key=lambda k: (k < c, abs(k - c)))
            out[c] = (CLASSES.get(k, ("Class%d" % k, None))[0], k,
                      "ambiguous: US classes %s share the callbacks; nearest taken" % cands)
        elif c < 14 and c in CLASSES:
            out[c] = (CLASSES[c][0], c, "no callback match; classes below 14 are assumed to keep their US number")
        else:
            base = re.sub(r"\d*_Init\w*$", "", names[0] or "") or "Class%d" % c
            out[c] = (base if not base.startswith("0x") else "Class%d" % c, None, "prototype-only / from Init symbol")
    return out


# ---------------------------------------------------------------------------------------------- object list (type 5)

def object_type_table(ver, d):
    syms = load_syms(ver)
    S = load_syms(ver, by_addr=True)
    a = syms["gObjectTypeSizes"] - ROM_BASE
    types = []
    t = 0
    while u32(d, a + 16 * t) == t and t < 64:
        r = a + 16 * t
        cnt, bld = u32(d, r + 4) & ~1, u32(d, r + 8) & ~1
        fname = S.get(cnt) or S.get(bld) or ""
        group = next((g for p, g in GROUP_OF_PREFIX.items() if fname.startswith(p)), None)
        types.append({"type": t, "entry_size": d[r + 12], "point_size": d[r + 13], "group": group,
                      "count_fn": S.get(cnt, "0x%08X" % cnt) if cnt else None,
                      "build_fn": S.get(bld, "0x%08X" % bld) if bld else None,
                      "zone_meaning": ZONE_TYPES.get(t) if group == "zone" else None})
        t += 1
    return types


def _polyline(x, y, pts):
    verts = [[x, y]]
    for p in pts:
        x += 2 * p["dx"]
        y += 2 * p["dy"]
        verts.append([x, y])
    return verts


def parse_objects(x, otypes):
    n = struct.unpack_from("<h", x, 0)[0]
    p = 2
    ents = []
    for k in range(n):
        t = u16(x, p)
        if t >= len(otypes) or not otypes[t]["entry_size"]:
            raise ValueError("entry %d: bad object type %d at +0x%X" % (k, t, p))
        ents.append((p, t))
        p += otypes[t]["entry_size"]
    q = (p + 3) & ~3
    out = []
    for k, (p, t) in enumerate(ents):
        ot = otypes[t]
        es, ps = ot["entry_size"], ot["point_size"]
        e = x[p:p + es]
        npts = struct.unpack_from("<h", e, 6)[0]
        rec = {"index": k, "type": t, "group": ot["group"], "x": s16(u16(e, 2)), "y": s16(u16(e, 4)),
               "points": npts}
        g = ot["group"]
        pts_raw = [x[q + i * ps:q + (i + 1) * ps] for i in range(max(npts, 0))]
        q += max(npts, 0) * ps
        pts = []
        for pr in pts_raw:
            pt = {"dx": struct.unpack_from("<b", pr, 0)[0], "dy": struct.unpack_from("<b", pr, 1)[0]}
            if ps == 6:
                pt["a"], pt["b"] = struct.unpack_from("<hh", pr, 2)
            elif ps == 8:
                pt["dz"] = struct.unpack_from("<b", pr, 2)[0]
                pt["pad"] = pr[3]
                pt["a"], pt["b"] = struct.unpack_from("<hh", pr, 4)
            elif ps > 2:
                pt["extra"] = pr[2:].hex()
            pts.append(pt)
        if g in ("terrain", "group4_segments") and es == 10:
            rec["flags"] = "0x%04X" % u16(e, 8)
            rec["flags_note"] = "direction-class mask (Terrain_DirMatchesMask) | 0x2C00 bits copied to the segments"
        elif g == "zone" and es == 18:
            rec["bounds"] = [s16(u16(e, o)) for o in (8, 10, 12, 14)]
            rec["id"] = u16(e, 16)
            rec["zone_type"] = t
            if t in ZONE_TYPES:
                rec["zone_meaning"] = ZONE_TYPES[t]
        elif g == "wall" and es == 24:
            rec["flags"] = "0x%04X" % u16(e, 8)
            rec["bounds"] = [s16(u16(e, o)) for o in (10, 12, 14, 16)]
            rec["depth"] = {"base_negated": s16(u16(e, 18)), "d1": s16(u16(e, 20)), "d2": s16(u16(e, 22))}
        elif es > 8:
            rec["extra_hex"] = e[8:].hex()
        rec["vertices"] = _polyline(rec["x"], rec["y"], pts)
        rec["point_data"] = pts
        out.append(rec)
    return out, len(x) - q


# ---------------------------------------------------------------------------------------------- map data (type 7)

def map_type_table(ver, d):
    syms = load_syms(ver)
    a = syms["gMapDataTypeInfo"] - ROM_BASE
    sizes = {}
    t = 0
    while s16(u16(d, a + 8 * t)) == t and t < 32:
        sizes[t] = {"links_field": s16(u16(d, a + 8 * t + 2)), "entry_size": s16(u16(d, a + 8 * t + 4))}
        t += 1
    return sizes


def parse_mapdata(x, mtypes):
    n = s16(u16(x, 0))
    p = 2
    out = []
    per_type = {}
    for k in range(n):
        t = s16(u16(x, p))
        if t not in mtypes:
            raise ValueError("entry %d: bad map-data type %d" % (k, t))
        size = mtypes[t]["entry_size"]
        e = x[p:p + size]
        rec = {"type": t, "index_in_type": per_type.get(t, 0)}
        per_type[t] = per_type.get(t, 0) + 1
        vals = [s16(u16(e, o)) for o in range(2, size, 2)]
        if size >= 8:
            rec.update(x=vals[0], y=vals[1], id=vals[2], links=vals[3:])
        else:
            rec["values"] = vals
        out.append(rec)
        p += size
    return out


# ---------------------------------------------------------------------------------------------- code helpers

def _thumb_ldr_lit(d, addr):
    """Value loaded by `ldr rX, [pc, #imm]` at addr, else None."""
    h = u16(d, addr - ROM_BASE)
    if h & 0xF800 != 0x4800:
        return None, None
    lit = ((addr + 4) & ~3) + (h & 0xFF) * 4
    return (h >> 8) & 7, u32(d, lit - ROM_BASE)


def _switch_cases(d, func, max_scan=0x40):
    """Thumb switch at the start of func: returns (bias, [case code address]) for
    `subs r0, rX, #bias; cmp r0, #max; bls/bhi; lsls; ldr r1, =table; ...; mov pc, r0`."""
    bias, ncase, table = 0, None, None
    for a in range(func, func + max_scan, 2):
        h = u16(d, a - ROM_BASE)
        if h & 0xFE00 == 0x1E00:            # subs rd, rn, #imm3
            bias = (h >> 6) & 7
        elif h & 0xF800 == 0x3800 and ncase is None:   # subs rd, #imm8
            bias = h & 0xFF
        elif h & 0xF800 == 0x2800 and ncase is None:   # cmp rn, #imm8
            ncase = (h & 0xFF) + 1
        elif h & 0xF800 == 0x4800 and table is None and ncase is not None:
            _, table = _thumb_ldr_lit(d, a)
        elif h == 0x4687:                   # mov pc, r0
            break
    if table is None or ncase is None:
        raise ValueError("no switch table found at 0x%08X" % func)
    return bias, [u32(d, table - ROM_BASE + 4 * k) for k in range(ncase)]


def banana_layouts(ver, d):
    """room -> layout dict, plus {address: layout} of every layout reached."""
    syms = load_syms(ver)
    f = syms["Bananas_InitForRoom"]
    bias, cases = _switch_cases(d, f)
    per_room, layouts = {}, {}
    for k, ca in enumerate(cases):
        ptr = None
        for a in range(ca & ~1, (ca & ~1) + 8, 2):
            reg, v = _thumb_ldr_lit(d, a)
            if reg is None:          # `movs r0, #0` (no layout) or anything else: stop
                break
            if reg == 0:
                ptr = v
                break
        room = k + bias
        if not ptr:
            continue
        if ptr not in layouts:
            o = ptr - ROM_BASE
            ncell, total = u16(d, o), u16(d, o + 2)
            cells = []
            for c in range(ncell):
                cp = u32(d, o + 4 + 4 * c) - ROM_BASE
                x0, x1, y0, y1, n = struct.unpack_from("<5h", d, cp)
                items = []
                for i in range(n):
                    dx, dy, w = struct.unpack_from("<BBH", d, cp + 10 + 4 * i)
                    items.append({"x": x0 + dx, "y": y0 + dy, "index": w >> 1, "flag": w & 1})
                cells.append({"rom_address": "0x%08X" % (cp + ROM_BASE), "box": [x0, x1, y0, y1],
                              "bananas": items})
            layouts[ptr] = {"rom_address": "0x%08X" % ptr, "cells": ncell, "banana_total": total,
                            "banana_count": sum(len(c["bananas"]) for c in cells), "cell_list": cells}
        per_room[room] = ptr
    return per_room, layouts, {"function": "Bananas_InitForRoom", "address": "0x%08X" % f, "cases": len(cases),
                               "case_bias": bias}


def world_map_nodes(ver, d):
    """area -> list of 0x20-byte node records."""
    syms = load_syms(ver)
    f = syms["WorldMapNode_Find"]
    _, cases = _switch_cases(d, f)
    areas = []
    for k, ca in enumerate(cases):
        tab = None
        for a in range(ca & ~1, (ca & ~1) + 8, 2):
            reg, v = _thumb_ldr_lit(d, a)
            if reg is not None:
                tab = v
                break
        nodes = []
        if tab:
            o = tab - ROM_BASE
            while len(nodes) < 200:
                f8 = struct.unpack_from("<7iI", d, o)
                if f8[0] == -1:
                    break
                ul = []
                if f8[7] and ROM_BASE <= f8[7] < ROM_BASE + len(d):
                    for j in range(4):
                        v = struct.unpack_from("<i", d, f8[7] - ROM_BASE + 4 * j)[0]
                        if v == -1:
                            break
                        ul.append(v)
                nodes.append({"id": f8[0], "up": f8[1], "right": f8[2], "down": f8[3], "left": f8[4],
                              "room": f8[5], "auto_walk_node": f8[6], "unlocks": ul,
                              "rom_address": "0x%08X" % (o + ROM_BASE)})
                o += 0x20
        areas.append({"area": k, "table": "0x%08X" % tab if tab else None, "nodes": nodes})
    return areas


# ---------------------------------------------------------------------------------------------- records

def parse_record(d, r):
    f = {}
    f["index"] = u32(d, r)
    f["name"] = cstr(d, u32(d, r + 4) - ROM_BASE)
    f["bg_palette"] = u16(d, r + 8)
    f["object_list"] = u16(d, r + 0xA)
    f["actor_list"] = u16(d, r + 0xC)
    f["map_data"] = u16(d, r + 0xE)
    f["unk_10"] = u32(d, r + 0x10)
    f["flags"] = u32(d, r + 0x14)
    f["unk_18"] = s32(u32(d, r + 0x18))
    f["level_number"] = s32(u32(d, r + 0x1C))
    f["group_20"] = s32(u32(d, r + 0x20))
    f["unk_24"] = s32(u32(d, r + 0x24))
    f["level_number_no_boss"] = s32(u32(d, r + 0x28))
    f["bonus_coin_bit"] = s32(u32(d, r + 0x2C))
    f["name_text"] = s32(u32(d, r + 0x30))
    f["name_line"] = s32(u32(d, r + 0x34))
    f["music"] = s32(u32(d, r + 0x38))
    f["unk_3c"] = s32(u32(d, r + 0x3C))
    f["bonus_type"] = u32(d, r + 0x40)
    f["bonus_time"] = u32(d, r + 0x44)
    f["bonus_target"] = u32(d, r + 0x48)
    layers = []
    for n, L in enumerate((0x4C, 0x60, 0x74, 0x88)):
        fid, cid, mid, w6 = (u16(d, r + L + k) for k in (0, 2, 4, 6))
        layers.append({"layer": n, "used": fid != 0xFFFF, "fours": fid, "chars": cid, "map": mid,
                       "unk_06": "0x%04X" % w6, "unk_08_hex": d[r + L + 8:r + L + 0x14].hex()})
    f["layers"] = layers
    return f


def room_kind(f):
    fl = f["flags"]
    if fl & 0x10:
        return "world_map"
    if fl & 0x1:
        return "bonus_room"
    if fl & 0x2:
        return "boss"
    if fl & 0x4:
        return "exit_room" if f["name"].startswith("Exit") else "level"
    if fl & 0x1000:
        return "cave"
    if fl & 0x200:
        return "hut"
    if fl & 0x8000:
        return "end_sequence"
    if fl & 0x80000:
        return "credits"
    if fl & 0x100000:
        return "hero_page"
    if f["object_list"] == 0xFFFF and f["actor_list"] == 0xFFFF:
        return "screen"
    return "other"


def _line(strings, tid, line):
    try:
        return strings[tid][1].split("\n")[line]
    except Exception:
        return None


def extract(ver, outdir, log=print):
    os.makedirs(outdir, exist_ok=True)
    d = load(ver)
    ar = Archive(d)
    start, end = find_table(d)
    nrec = (end - start) // REC_SIZE
    errors = []

    def err(msg):
        errors.append(msg)
        log("  " + msg)
    try:
        strings = textmod.bank_strings(d, ar.types[8][0])
    except Exception as e:
        strings = {}
        err("text bank 0: %s" % e)
    # official song names: the bank-0 string with one line per song (Music Player list; retail only)
    song_names = None
    try:
        from songs import find_songs
        nsongs = find_songs(d)[1]
        for i in sorted(strings):
            if strings[i][1] and strings[i][1].count("\n") == nsongs - 1:
                song_names = strings[i][1].split("\n")
                break
    except Exception as e:
        err("song names: %s" % e)
    otypes, mtypes, cnames, alists = [], {}, {}, []
    for what, fn in (("object types", lambda: object_type_table(ver, d)), ("map-data types", lambda: map_type_table(ver, d)),
                     ("class names", lambda: class_names(ver, d)), ("actor lists", lambda: actor_lists(ver)[3])):
        try:
            val = fn()
        except Exception as e:
            err("%s: %s" % (what, e))
            continue
        if what == "object types":
            otypes = val
        elif what == "map-data types":
            mtypes = val
        elif what == "class names":
            cnames = val
        else:
            alists = val
    try:
        banana_room, banana_lay, banana_info = banana_layouts(ver, d)
    except Exception as e:
        banana_room, banana_lay, banana_info = {}, {}, {"error": str(e)}
        err("banana layouts: %s" % e)
    try:
        areas = world_map_nodes(ver, d)
    except Exception as e:
        areas = []
        err("world-map nodes: %s" % e)
    recs = [parse_record(d, start + i * REC_SIZE) for i in range(nrec)]
    # world-map area -> room: maps carry map number +0x0E; the main map (lowest number) is area 9 (gs+0xE4 = 9)
    maps = sorted((f["map_data"], i) for i, f in enumerate(recs) if f["flags"] & 0x10 and f["map_data"] != 0xFFFF)
    area_room = {}
    if maps:
        area_room[len(maps) - 1] = maps[0][1]
        for k, (_, i) in enumerate(maps[1:]):
            area_room[k] = i
    for a in areas:
        a["room"] = area_room.get(a["area"])
        if a["room"] is not None:
            a["room_name"] = recs[a["room"]]["name"]
    entered_from = {}
    for a in areas:
        for nd in a["nodes"]:
            if nd["room"] >= 0:
                entered_from.setdefault(nd["room"], []).append({"map_room": a.get("room"), "area": a["area"],
                                                                "node": nd["id"]})
    overview = []
    nfiles = 0
    counts = {"objects": 0, "actors": 0, "map_entries": 0, "rooms_with_bananas": 0}
    for i, f in enumerate(recs):
        try:
            kind = room_kind(f)
            fl = f["flags"]
            # world: levels carry 0x99 + world at +0x20; bonus rooms carry their parent room there
            world = None
            parent = None
            if fl & 0x1 and 0 <= f["group_20"] < nrec:
                parent = f["group_20"]
                g = recs[parent]["group_20"]
                world = g - 0x99 if 0x99 <= g < 0x99 + 16 else None
            elif 0x99 <= f["group_20"] < 0x99 + 16:
                world = f["group_20"] - 0x99
            elif kind == "world_map":
                world = f["name_line"] - 1 if f["name_line"] > 0 else None
            room = {"version": ver, "room": i, "rom_address": "0x%08X" % (ROM_BASE + start + i * REC_SIZE),
                    "name": f["name"], "kind": kind,
                    "display_name": _line(strings, f["name_text"], f["name_line"])
                    if f["name_text"] >= 0 and kind in NAMED_KINDS else None,
                    "world": world, "world_name": _line(strings, 0, world + 1) if world is not None else None,
                    "record": f,
                    "flag_names": [v for b, v in RECORD_FLAGS.items() if fl & b],
                    "music_name": song_names[f["music"]] if song_names and 0 <= f["music"] < len(song_names)
                    else None}
            if fl & 0x1 and parent is not None:
                pf = recs[parent]
                room["display_name"] = _line(strings, pf["name_text"], pf["name_line"])
                room["display_name_note"] = "name of the parent room (+0x20); bonus rooms carry no own name line"
            if fl & 0x1:
                room["bonus"] = {"type": f["bonus_type"], "type_name": BONUS_TYPES.get(f["bonus_type"]),
                                 "time_limit_s": f["bonus_time"], "target": f["bonus_target"]}
            # object list
            if f["object_list"] != 0xFFFF:
                try:
                    objs, trailing = parse_objects(ar.load(5, f["object_list"]), otypes)
                    groups = {}
                    for o in objs:
                        groups[o["group"]] = groups.get(o["group"], 0) + 1
                    room["objects"] = {"archive_entry": f["object_list"], "count": len(objs), "by_group": groups,
                                       "unparsed_trailing_bytes": trailing, "entries": objs}
                    counts["objects"] += len(objs)
                except Exception as e:
                    room["objects"] = {"archive_entry": f["object_list"], "error": str(e)}
                    err("room %d object list %d: %s" % (i, f["object_list"], e))
            # actor placements
            ents = alists[i][2] if i < len(alists) else None
            if f["actor_list"] != 0xFFFF:
                if ents is None:
                    room["actors"] = {"archive_entry": f["actor_list"], "error": "no list / parse error"}
                    err("room %d actor list %d: parse error" % (i, f["actor_list"]))
                else:
                    al = []
                    for k, (cls, flags, raw) in enumerate(ents):
                        nm, usc, src = cnames.get(cls, ("Class%d" % cls, None, None))
                        extra = raw[8:]
                        a = {"index": k, "class": cls, "class_name": nm, "flags": "0x%04X" % flags,
                             "box_shape": flags >> 11, "x": s16(u16(raw, 4)), "y": s16(u16(raw, 6)),
                             "extra_hex": extra.hex(),
                             "extra_s16": [s16(u16(extra, o)) for o in range(0, len(extra) - 1, 2)]}
                        if ver == "e3":
                            a["us_class"] = usc
                            a["class_match"] = src
                        al.append(a)
                    room["actors"] = {"archive_entry": f["actor_list"], "count": len(al), "entries": al}
                    counts["actors"] += len(al)
            # map data
            if f["map_data"] != 0xFFFF:
                try:
                    md = parse_mapdata(ar.load(7, f["map_data"]), mtypes)
                    room["map_data"] = {"archive_entry": f["map_data"], "count": len(md), "entries": md}
                    counts["map_entries"] += len(md)
                except Exception as e:
                    room["map_data"] = {"archive_entry": f["map_data"], "error": str(e)}
                    err("room %d map data %d: %s" % (i, f["map_data"], e))
            # bananas
            if i in banana_room:
                lay = banana_lay[banana_room[i]]
                room["banana_layout"] = dict(lay)
                counts["rooms_with_bananas"] += 1
            # world-map nodes of this map room
            for a in areas:
                if a.get("room") == i:
                    room["world_map_nodes"] = {"area": a["area"], "table": a["table"], "nodes": a["nodes"]}
            # exits / connections
            ex = {}
            if parent is not None:
                ex["parent_room"] = {"room": parent, "name": recs[parent]["name"]}
            if i in entered_from:
                ex["entered_from_map_nodes"] = entered_from[i]
            us_of = (lambda c: cnames.get(c, (None, None))[1]) if ver == "e3" else (lambda c: c)
            trans = []
            for a in room.get("actors", {}).get("entries", []):
                uc = us_of(a["class"])
                if uc in EXIT_CLASSES:
                    t = {"class": a["class"], "what": EXIT_CLASSES[uc], "x": a["x"], "y": a["y"]}
                    if a["extra_s16"]:
                        t["param_08"] = a["extra_s16"][0]
                        if uc == 16 and 0 <= t["param_08"] < nrec:
                            t["target_room"] = {"room": t["param_08"], "name": recs[t["param_08"]]["name"]}
                    trans.append(t)
            if trans:
                ex["placements"] = trans
            if kind == "world_map" and "world_map_nodes" in room:
                ex["node_rooms"] = [{"node": n["id"], "room": n["room"], "name": recs[n["room"]]["name"]}
                                    for n in room["world_map_nodes"]["nodes"] if 0 <= n["room"] < nrec]
            room["exits"] = ex
            fn = "room_%03d_%s.json" % (i, _safe(f["name"]))
            _write_json(os.path.join(outdir, fn), room)
            nfiles += 1
            overview.append({"room": i, "name": f["name"], "display_name": room["display_name"], "kind": kind,
                             "world": world, "world_name": room["world_name"], "music": f["music"],
                             "music_name": room["music_name"], "flags": "0x%X" % fl,
                             "object_list": f["object_list"], "actor_list": f["actor_list"],
                             "map_data": f["map_data"], "actors": room.get("actors", {}).get("count"),
                             "objects": room.get("objects", {}).get("count"),
                             "bananas": room.get("banana_layout", {}).get("banana_count"), "file": fn})
        except Exception as e:
            err("room %d: %s" % (i, e))
    _write_json(os.path.join(outdir, "levels.json"), {"version": ver, "count": nrec,
                                                      "table": "0x%08X" % (ROM_BASE + start), "rooms": overview})
    _write_json(os.path.join(outdir, "banana_layouts.json"),
                {"version": ver, "source": banana_info,
                 "rooms": {str(r): {"room_name": recs[r]["name"] if r < nrec else None, "layout": "0x%08X" % p}
                           for r, p in sorted(banana_room.items())},
                 "layouts": {("0x%08X" % p): v for p, v in sorted(banana_lay.items())}})
    _write_json(os.path.join(outdir, "world_map_nodes.json"),
                {"version": ver, "record": "0x20 bytes {id, up, right, down, left, room (-1 none), auto-walk node, "
                                           "unlock list ptr (up to 4 node ids)}; area 0-8 = lettered worlds, 9 = main",
                 "areas": areas})
    _write_json(os.path.join(outdir, "object_types.json"),
                {"version": ver, "object_types": otypes, "groups": GROUP_NOTES, "zone_types": ZONE_TYPES,
                 "map_data_types": mtypes, "placement_flags": PLACEMENT_FLAGS})
    _write_json(os.path.join(outdir, "index.json"),
                {"version": ver, "kind": KIND,
                 "files": {"levels.json": "overview: room id, name, world, kind, music, list ids",
                           "room_<id>_<name>.json": "one per level-table record: record fields, objects (type 5), "
                                                    "actors (type 6), map data (type 7), banana layout, world-map "
                                                    "nodes, exits",
                           "banana_layouts.json": "every layout reached from Bananas_InitForRoom, by room",
                           "world_map_nodes.json": "WorldMapNode_Find tables per area",
                           "object_types.json": "gObjectTypeSizes / gMapDataTypeInfo decoded, zone meanings"},
                 "rooms": nrec, "counts": counts, "errors": errors,
                 "coordinates": "pixels; object-list points are s8 steps of 2 px; 'vertices' are absolute"})
    log("%s levels: %d rooms, %d objects, %d actors, %d map entries, %d rooms with bananas, %d errors"
        % (ver, nrec, counts["objects"], counts["actors"], counts["map_entries"], counts["rooms_with_bananas"],
           len(errors)))
    return dict(rooms=nrec, files=nfiles + 5, errors=len(errors), **counts)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ver")
    ap.add_argument("-o", "--outdir")
    a = ap.parse_args()
    out = a.outdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extracted", a.ver, KIND)
    print(extract(a.ver, out))
