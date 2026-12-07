#!/usr/bin/env python3
"""Export the game's data tables named in symbols/<ver>.sym (ROM data symbols) as JSON.

Every ROM symbol whose .sym comment starts with "data" is exported: decoded where the format is documented
(docs/notes.md, docs/subsystems.md, the .sym comments), otherwise as raw bytes (hex in the JSON plus a .bin).
A few unnamed tables that code reaches through a named function are added (trade items, hut NPC classes,
level slots, Funky challenge rooms), found by reading that function's literal pool / switch in the ROM.

Output (outdir = <root>/<ver>/tables/): <symbol>.json (+ <symbol>.bin raw bytes), index.json.
Usage: extract_tables.py <ver> [-o outdir]
"""
import json
import os
import re
import struct
import sys


def _find_tools():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.environ.get("DKC3_TOOLS", ""), os.path.join(os.path.dirname(here), "tools")):
        if p and os.path.exists(os.path.join(p, "common.py")) and os.path.exists(os.path.join(p, "actors.py")):
            if p not in sys.path:
                sys.path.insert(0, p)
            return p
    raise SystemExit("cannot find the repo tools/ directory (set DKC3_TOOLS)")


_find_tools()
from common import REPO_ROOT, ROM_BASE, cstr, load, u16, u32  # noqa: E402
from actors import CLASS_REC, class_table  # noqa: E402
from levels import REC_SIZE, find_table  # noqa: E402

KIND = "tables"
RAW_HEX_LIMIT = 4096          # bytes shown as hex inside the JSON
RAW_BIN_LIMIT = 1 << 20       # larger regions are not dumped (e.g. the resource archive: see the raw kind)
UNDECODED_CAP = 0x10000       # size cap for undecoded symbols (size = distance to the next symbol)

# symbols decoded or fully exported by another extractor kind
COVERED = {"gResourceDirectory": "raw (and every archive-based kind)", "gResourceArchive": "raw",
           "gLevelTable": "levels (decoded per room); here: every record with its fields",
           "gBananaLayouts": "levels (banana_layouts.json, per room)",
           "gSnowTileAnim": "backgrounds (tile graphics)", "gWorldMapTileAnim": "backgrounds (tile graphics)",
           "gUnusedTileAnim": "backgrounds (tile graphics)", "gRipcurlReefTileAnim": "backgrounds (tile graphics)",
           "gKonveyorTileAnim": "backgrounds (tile graphics)", "gInstrumentTable": "audio",
           "gSongHeaderPtrs": "audio", "gSongHeaders": "audio", "gSongTrackPtrs": "audio"}
HUT_NAMES = ["Bazaar", "Blue", "Blunder", "Boomer", "Benny", "Bjorn", "Bazooka", "Brash", "Blizzard", "Baffle",
             "Funky", "Cranky", "Wrinkly", "Swanky", "Bachelor", "Barnacle", "Barter", "Bramble", "Banana Queen"]


def load_syms(ver):
    """[(addr, name, comment)] in file order."""
    out = []
    path = os.path.join(REPO_ROOT, "symbols", "%s.sym" % ver)
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        body, _, comment = line.partition(";")
        p = body.split()
        if len(p) < 2:
            continue
        try:
            out.append((int(p[0], 16), p[1], comment.strip()))
        except ValueError:
            pass
    return out


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


class Ctx:
    def __init__(self, ver):
        self.ver = ver
        self.d = load(ver)
        self.syms = load_syms(ver)
        self.by_name = {n: a for a, n, _ in self.syms}
        self.by_addr = {}
        for a, n, _ in self.syms:
            self.by_addr.setdefault(a, n)
        self.rom_addrs = sorted(a for a in self.by_addr if ROM_BASE <= a < ROM_BASE + len(self.d))

    def o(self, addr):
        return addr - ROM_BASE

    def fn(self, ptr):
        """name of a code pointer (Thumb bit ignored)."""
        if not ptr:
            return None
        return self.by_addr.get(ptr & ~1, "0x%08X" % ptr)

    def next_sym(self, addr):
        import bisect
        k = bisect.bisect_right(self.rom_addrs, addr)
        return self.rom_addrs[k] if k < len(self.rom_addrs) else None

    def is_code_ptr(self, v):
        return ROM_BASE <= v < ROM_BASE + 0x100000 and v & 1

    def is_rom(self, v):
        return ROM_BASE <= v < ROM_BASE + len(self.d)


# ----------------------------------------------------------------------------------------------- decoders
# each: (ctx, addr) -> (decoded, size in bytes, format description)

def dec_cheats(c, a):
    out, o = [], c.o(a)
    while len(out) < 32:
        name = c.d[o:o + 8].split(b"\0")[0]
        if not name or not all(0x20 <= x < 0x7F for x in name):
            break
        out.append({"code": name.decode(), "bit": "0x%X" % u32(c.d, o + 8)})
        o += 12
    return out, 12 * len(out), "{char code[8], u32 bit ORed into gGameState+4}"


def dec_frontend(c, a):
    out, o = [], c.o(a)
    try:
        s, _ = find_table(c.d)
        names = lambda r: cstr(c.d, u32(c.d, s + r * REC_SIZE + 4) - ROM_BASE)  # noqa: E731
    except Exception:
        names = lambda r: None  # noqa: E731
    while len(out) < 100:
        ptrs = [u32(c.d, o + k) for k in range(8, 28, 4)]
        if not all(p == 0 or c.is_code_ptr(p) for p in ptrs) or not any(ptrs):
            break
        room = u16(c.d, o)
        out.append({"screen": len(out), "room": room if room != 0xFFFF else None,
                    "room_name": names(room) if room != 0xFFFF else None,
                    "unk_02": "0x%04X" % u16(c.d, o + 2), "flags": "0x%X" % u32(c.d, o + 4),
                    "init": c.fn(ptrs[0]), "draw": c.fn(ptrs[1]), "update": c.fn(ptrs[2]),
                    "vblank": c.fn(ptrs[3]), "exit": c.fn(ptrs[4])})
        o += 28
    return out, 28 * len(out), "28 bytes {u16 room, u16 ?, u32 flags, Init, Draw, Update, VBlank, Exit}"


def dec_actor_classes(c, a):
    try:
        from actor_names import CLASSES
    except Exception:
        CLASSES = {}
    ct, n = class_table(c.d)
    if ct != c.o(a):
        raise ValueError("class table found at 0x%08X, symbol at 0x%08X" % (ct + ROM_BASE, a))
    out = []
    for k in range(n):
        r = ct + k * CLASS_REC
        rec = {"class": k, "id": u32(c.d, r), "default_anim_bank": s32(u32(c.d, r + 4)),
               "hitbox_def": s32(u32(c.d, r + 8)),
               "init": c.fn(u32(c.d, r + 12)), "update": c.fn(u32(c.d, r + 16)), "destroy": c.fn(u32(c.d, r + 20)),
               "placement_size": u16(c.d, r + 0x18), "alloc_size": u16(c.d, r + 0x1A)}
        if c.ver != "e3" and k in CLASSES:
            rec["name"], rec["name_source"] = CLASSES[k]
        out.append(rec)
    fmt = ("28 bytes {u32 id, s32 default anim bank (0xFFFF = set by Init), s32 hitbox def (gHitboxDefs), init, "
           "update, destroy, u16 placement-entry size, u16 allocation size}"
           + ("; names: tools/actor_names.py (US numbering)" if c.ver != "e3" else
              "; prototype numbering differs from retail, names: see the levels kind (class matching)"))
    return out, n * CLASS_REC, fmt


def dec_level_table(c, a):
    s, e = find_table(c.d)
    out = []
    for i in range((e - s) // REC_SIZE):
        r = s + i * REC_SIZE
        rec = {"room": i, "name": cstr(c.d, u32(c.d, r + 4) - ROM_BASE),
               "words": ["0x%08X" % u32(c.d, r + k) for k in range(8, REC_SIZE, 4)]}
        out.append(rec)
    return out, e - s, "0x9C-byte records (decoded field by field in the levels kind); words = +0x08..+0x98"


def dec_box_shapes(c, a):
    hb = c.by_name.get("gHitboxDefs")
    n = (hb - a) // 4 if hb and 0 < hb - a < 0x100 else 17
    out = []
    for k in range(n):
        out.append({"shape": k, "placement_test": c.fn(u32(c.d, c.o(a) - 8 * n + 4 * k)),
                    "actor_test": c.fn(u32(c.d, c.o(a) - 4 * n + 4 * k)),
                    "cell_bounds": c.fn(u32(c.d, c.o(a) + 4 * k))})
    return out, 4 * n, ("%d shapes; the placement-test and actor-test tables are the %d-word arrays right before "
                        "this one (BoxShapeN_PlacementInRange / BoxShapeN_ActorInRange)" % (n, n))


def dec_hitboxes(c, a):
    ct, n = class_table(c.d)
    mx = max((u32(c.d, ct + k * CLASS_REC + 8) for k in range(n) if u32(c.d, ct + k * CLASS_REC + 8) < 0x10000),
             default=0)
    out = [dict(zip(("index", "x0", "x1", "y0", "y1"), (k,) + struct.unpack_from("<4h", c.d, c.o(a) + 8 * k)))
           for k in range(mx + 1)]
    return out, 8 * (mx + 1), "8 bytes {s16 x0, x1, y0, y1}; count = highest index used by gActorClasses +8, plus 1"


def dec_object_types(c, a):
    out, k = [], 0
    while u32(c.d, c.o(a) + 16 * k) == k and k < 64:
        r = c.o(a) + 16 * k
        out.append({"type": k, "count_fn": c.fn(u32(c.d, r + 4)), "build_fn": c.fn(u32(c.d, r + 8)),
                    "entry_size": c.d[r + 12], "point_size": c.d[r + 13]})
        k += 1
    return out, 16 * k, "16 bytes {u32 id, count fn, build fn, u8 entry size, u8 per-point size, u16 pad}"


def dec_object_groups(c, a):
    names = ["empty", "terrain", "camera lines", "zones", "type-2 segments", "walls"]
    out = []
    for k in range(6):
        r = c.o(a) + 0x14 * k
        out.append({"group": u32(c.d, r), "meaning": names[k], "reset": c.fn(u32(c.d, r + 4)),
                    "alloc": c.fn(u32(c.d, r + 8)), "finalize": c.fn(u32(c.d, r + 12)),
                    "free": c.fn(u32(c.d, r + 16))})
    return out, 0x14 * 6, "0x14 bytes {id, reset, alloc, finalize, free}"


def dec_map_types(c, a):
    out, k = [], 0
    while s16(u16(c.d, c.o(a) + 8 * k)) == k and k < 32:
        r = c.o(a) + 8 * k
        out.append({"type": k, "field_2": s16(u16(c.d, r + 2)), "entry_size": s16(u16(c.d, r + 4))})
        k += 1
    return out, 8 * k, "8 bytes {s16 type, s16 ?, s16 entry size, pad}"


def dec_keyboard(c, a):
    out = []
    for k in range(30):
        r = c.o(a) + 0x18 * k
        ch = u16(c.d, r)
        out.append({"key": k, "char": chr(ch) if 0x20 <= ch < 0x7F else "0x%X" % ch,
                    "text_id": s16(u16(c.d, r + 2)),
                    "up": s32(u32(c.d, r + 4)), "down": s32(u32(c.d, r + 8)), "left": s32(u32(c.d, r + 12)),
                    "right": s32(u32(c.d, r + 16)), "unk_14": "0x%08X" % u32(c.d, r + 20)})
    return out, 0x18 * 30, "0x18 bytes {u16 char, s16 text id (-1 = draw the char), s32 key for Up/Down/Left/Right}"


def s32_list(n=None, term=None, maxn=256):
    def dec(c, a):
        out = []
        while len(out) < (n or maxn):
            v = s32(u32(c.d, c.o(a) + 4 * len(out)))
            out.append(v)
            if term is not None and v == term:
                break
        return out, 4 * len(out), "s32[%s]" % (n if n else "...] ended by %d" % term)
    return dec


def s16_list(n=None, term=None, maxn=512):
    def dec(c, a):
        out = []
        while len(out) < (n or maxn):
            v = s16(u16(c.d, c.o(a) + 2 * len(out)))
            out.append(v)
            if term is not None and v == term:
                break
        return out, 2 * len(out), "s16[%s]" % (n if n else "...] ended by %d" % term)
    return dec


def u_list(n, size, signed=False):
    fmt = {1: "b", 2: "h", 4: "i"}[size]
    fmt = fmt if signed else fmt.upper()

    def dec(c, a):
        return list(struct.unpack_from("<%d%s" % (n, fmt), c.d, c.o(a))), n * size, \
            "%s%d[%d]" % ("s" if signed else "u", 8 * size, n)
    return dec


def dec_cranky_prizes(c, a):
    out = [{"icon": u32(c.d, c.o(a) + 8 * k), "min_score": c.d[c.o(a) + 8 * k + 4]} for k in range(6)]
    return out, 48, "8 bytes {u32 icon, u8 minimum score, pad}"


def dec_tour_events(c, a):
    out = [{"map_room": u32(c.d, c.o(a) + 8 * k), "event": u32(c.d, c.o(a) + 8 * k + 4)} for k in range(13)]
    return out, 13 * 8, "{u32 map room, u32 event id} x 13"


def dec_strings(count=None):
    def dec(c, a):
        o, out = c.o(a), []
        end = c.next_sym(a)
        lim = (end - ROM_BASE) if end else o + 0x2000
        while o < lim and (count is None or len(out) < count):
            e = c.d.find(b"\0", o, lim)
            if e < 0:
                break
            s = c.d[o:e]
            if s and not all(0x09 <= x < 0x7F for x in s):
                break
            if s:
                out.append(s.decode("latin1"))
            o = e + 1
        return out, o - c.o(a), "NUL-terminated strings"
    return dec


def dec_tile_anim(c, a):
    o = c.o(a)
    n = u32(c.d, o)
    ents = []
    for k in range(n):
        p = u32(c.d, o + 4 + 4 * k) - ROM_BASE
        first, ntiles, nframes = u16(c.d, p), c.d[p + 2], c.d[p + 3]
        frames = ["0x%08X" % u32(c.d, p + 4 + 4 * f) for f in range(nframes)]
        ents.append({"first_tile": first, "tiles": ntiles, "frames": nframes, "frame_graphics": frames})
    return {"entries": ents}, 4 + 4 * n, ("BgTileAnim set {u32 n, ptr entry[n]}; entry {u16 first tile, u8 tiles, "
                                          "u8 frames, ptr frame[frames]}, frame = tiles x 32 bytes 4bpp")


def dec_song_headers(c, a):
    out, o = [], c.o(a)
    while u32(c.d, o + 4) == 0x1E0 and len(out) < 64:
        out.append({"song": len(out), "tracks": u32(c.d, o), "ppqn": 480,
                    "track_list": "0x%08X" % u32(c.d, o + 8), "channel_map": "0x%08X" % u32(c.d, o + 12),
                    "instruments": "0x%08X" % u32(c.d, o + 16)})
        o += 0x14
    return out, 0x14 * len(out), "0x14 bytes {u32 tracks, u32 480, ptr tracks, ptr channel map, ptr instruments}"


def dec_ptr_list(term_check):
    def dec(c, a):
        out, o = [], c.o(a)
        while len(out) < 512 and term_check(c, u32(c.d, o)):
            out.append("0x%08X" % u32(c.d, o))
            o += 4
        return out, 4 * len(out), "pointer list"
    return dec


def dec_fonts(c, a):
    ptrs, o = [], c.o(a)
    while len(ptrs) < 16:
        p = u32(c.d, o + 4 * len(ptrs))
        if not (c.is_rom(p) and abs(p - a) < 0x1000):
            break
        ptrs.append(p)
    fonts = []
    maps = sorted(set(u32(c.d, p - ROM_BASE + 0x14) for p in ptrs))
    for k, p in enumerate(ptrs):
        r = p - ROM_BASE
        mp = u32(c.d, r + 0x14)
        nxt = [m for m in maps if m > mp]
        n = min(224, ((nxt[0] - mp) // 4) if nxt else 224)
        cmap = {}
        if c.is_rom(mp):
            for i in range(n):
                g, acc, w, z = c.d[mp - ROM_BASE + 4 * i:mp - ROM_BASE + 4 * i + 4]
                cmap["0x%02X" % (0x20 + i)] = {"glyph": g, "accent": acc, "width": w}
        fonts.append({"font": k, "descriptor": "0x%08X" % p, "glyph_w": u16(c.d, r), "line_h": u16(c.d, r + 2),
                      "cell_h": u16(c.d, r + 4), "words_06_0c": [u16(c.d, r + x) for x in (6, 8, 10, 12)],
                      "tiles_per_glyph": u16(c.d, r + 0xE), "chars_resource": u16(c.d, r + 0x10),
                      "unk_12": u16(c.d, r + 0x12), "char_map": "0x%08X" % mp, "char_map_entries": cmap})
    return fonts, 4 * len(ptrs), ("ptr[n] to 0x18-byte descriptors {u16 glyph w, line h, cell h, ..., +0xE tiles/glyph, "
                                  "+0x10 chars resource (archive type 4), +0x14 char map}; char map = 4 bytes per code "
                                  "from 0x20 {u8 glyph, u8 accent glyph, u8 width, 0}")


def dec_rom_header(c, a):
    d = c.d
    return {"title": d[0xA0:0xAC].decode("latin1").rstrip("\0"), "game_code": d[0xAC:0xB0].decode("latin1"),
            "maker": d[0xB0:0xB2].decode("latin1"), "fixed_96h": "0x%02X" % d[0xB2], "unit": d[0xB3],
            "device": d[0xB4], "version": d[0xBC], "complement": "0x%02X" % d[0xBD],
            "complement_valid": (-sum(d[0xA0:0xBD]) - 0x19) & 0xFF == d[0xBD],
            "logo_sha_prefix": __import__("hashlib").sha1(d[4:0xA0]).hexdigest()[:16]}, 0xBC, "GBA cartridge header"


def dec_eeprom(c, a):
    return {"hex": c.d[c.o(a):c.o(a) + 12].hex(), "size_u32": u32(c.d, c.o(a))}, 12, "EEPROM_V124 descriptor"


DECODERS = {
    "gCheatCodes": dec_cheats, "gFrontendScreens": dec_frontend, "gActorClasses": dec_actor_classes,
    "gLevelTable": dec_level_table, "gBoxShapeTable": dec_box_shapes, "gHitboxDefs": dec_hitboxes,
    "gObjectTypeSizes": dec_object_types, "gObjectListGroups": dec_object_groups, "gMapDataTypeInfo": dec_map_types,
    "gKeyboardKeys": dec_keyboard, "gBoomerGateFlags": s32_list(5), "gCrankyPrizeIcons": dec_cranky_prizes,
    "gFunkyDestroyCheckpoints": s32_list(term=-1), "gFunkyRaceCheckpoints": s32_list(term=-1),
    "gUnusedTourRooms": s16_list(term=-1), "gUnusedTourMapEvents": dec_tour_events,
    "gSineTable": s16_list(256), "gUnusedArcTanTable": u_list(257, 2),
    "gSndEnvPhaseTable": u_list(7, 4, True), "gSndSongEventTable": u_list(13, 4, True),
    "gSndPitchTable": u_list(128, 4), "gSndEnvRateTable": u_list(100, 1), "gSndVibratoTable": u_list(257, 4, True),
    "gSndErrorStrings": dec_strings(33), "gSongEventLengths": u_list(16, 1), "gTimeFormatStrings": dec_strings(3),
    "gPowersOfTen": u_list(4, 4), "gFramesPerTimeUnit": u_list(3, 4), "gNibbleBitReverse": u_list(16, 1),
    "gObjShapeWidths": u_list(12, 1), "gObjShapeHeights": u_list(12, 1),
    "gSnowTileAnim": dec_tile_anim, "gWorldMapTileAnim": dec_tile_anim, "gUnusedTileAnim": dec_tile_anim,
    "gRipcurlReefTileAnim": dec_tile_anim, "gKonveyorTileAnim": dec_tile_anim,
    "gSongHeaders": dec_song_headers, "gFontTable": dec_fonts, "gRomHeader": dec_rom_header,
    "gEepromType4K": dec_eeprom, "gEepromType64K": dec_eeprom,
    "gSongHeaderPtrs": dec_ptr_list(lambda c, v: c.is_rom(v) and v > 0x08600000),
    "gSongTrackPtrs": dec_ptr_list(lambda c, v: c.is_rom(v) and v > 0x08E00000),
}
FIXED_SIZES = {"gInstrumentTable": None}


def dec_archive(c, a):
    return {"note": "the whole resource archive; every entry is exported by the raw kind (type_<t>/<i>.bin)"}, 0, \
        "archive base (GetResource: base + dir[type] -> u32 count, u32 offsets)"


DECODERS["gResourceDirectory"] = u_list(10, 4)
DECODERS["gResourceArchive"] = dec_archive


# ----------------------------------------------------------------------------------------------- code-reached tables

def _thumb_eval_r0(d, addr, limit=12):
    """Run a few straight-line Thumb instructions from addr; return r0 at the first call/branch/return."""
    r0 = None
    for k in range(limit):
        h = u16(d, addr - ROM_BASE + 2 * k)
        pc = addr + 2 * k
        if h & 0xF800 == 0x2000:                       # movs r0, #imm
            r0 = h & 0xFF if (h >> 8) & 7 == 0 else r0
        elif h & 0xF800 == 0x4800 and (h >> 8) & 7 == 0:   # ldr r0, [pc, #]
            r0 = u32(d, ((pc + 4) & ~3) + (h & 0xFF) * 4 - ROM_BASE)
        elif h & 0xF800 == 0x0000 and h & 7 == 0 and (h >> 3) & 7 == 0 and r0 is not None:   # lsls r0, r0, #n
            r0 = (r0 << ((h >> 6) & 31)) & 0xFFFFFFFF
        elif h & 0xFF00 == 0x3000 and r0 is not None:   # adds r0, #imm
            r0 = (r0 + (h & 0xFF)) & 0xFFFFFFFF
        elif h & 0xFF00 == 0x4200 and h & 0xC0 == 0x40 and h & 7 == 0 and (h >> 3) & 7 == 0 and r0 is not None:
            r0 = (-r0) & 0xFFFFFFFF                     # rsbs r0, r0
        elif h & 0xF000 in (0xD000, 0xE000, 0xF000) or h & 0xFF00 in (0xBD00, 0x4700):
            break
    return r0


def _switch(d, func):
    bias, ncase, table = 0, None, None
    for a in range(func, func + 0x40, 2):
        h = u16(d, a - ROM_BASE)
        if h & 0xFE00 == 0x1E00:
            bias = (h >> 6) & 7
        elif h & 0xF800 == 0x3800 and ncase is None:
            bias = h & 0xFF
        elif h & 0xF800 == 0x2800 and ncase is None:
            ncase = (h & 0xFF) + 1
        elif h & 0xF800 == 0x4800 and table is None and ncase is not None:
            table = u32(d, ((a + 4) & ~3) + (h & 0xFF) * 4 - ROM_BASE)
        elif h == 0x4687:
            break
    if table is None or ncase is None:
        raise ValueError("no switch table in 0x%08X" % func)
    return bias, [u32(d, table - ROM_BASE + 4 * k) for k in range(ncase)]


def _cmp_chain(d, func, reg, limit=0x60):
    """`cmp r0, #k; beq L` chains: {k: value moved into r<reg> (movs #imm) at L}."""
    out, last_k = {}, None
    for a in range(func, func + limit, 2):
        h = u16(d, a - ROM_BASE)
        if h & 0xFF00 == 0x2800:                    # cmp r0, #k
            last_k = h & 0xFF
        elif h & 0xFF00 == 0xD000 and last_k is not None:   # beq
            off = h & 0xFF
            tgt = a + 4 + 2 * (off - 0x100 if off & 0x80 else off)
            v = u16(d, tgt - ROM_BASE)
            if v & 0xF800 == 0x2000 and (v >> 8) & 7 == reg:
                out[last_k] = v & 0xFF
            last_k = None
        elif h & 0xFF00 == 0xBD00 or h & 0xFF80 == 0x4700:
            break
        else:
            if h & 0xF000 != 0xD000:
                last_k = None if h & 0xFF00 != 0x2800 else last_k
    return out


def _first_data_literal(c, func, limit=0x60):
    for a in range(func, func + limit, 2):
        h = u16(c.d, a - ROM_BASE)
        if h & 0xF800 == 0x4800:
            v = u32(c.d, ((a + 4) & ~3) + (h & 0xFF) * 4 - ROM_BASE)
            if c.is_rom(v) and v >= ROM_BASE + 0x100000 and (v not in c.by_addr or c.by_addr[v].startswith("g")):
                return v
    return None


def code_tables(c):
    out = {}
    d = c.d
    if "TradeItem_GetAnimBank" in c.by_name:
        try:
            _, cases = _switch(d, c.by_name["TradeItem_GetAnimBank"])
            banks = [_thumb_eval_r0(d, ca & ~1) for ca in cases]
            flags = []
            if "TradeItem_IsCollected" in c.by_name:
                _, fc = _switch(d, c.by_name["TradeItem_IsCollected"])
                flags = [_thumb_eval_r0(d, ca & ~1) for ca in fc]
            out["TradeItems"] = {
                "source": "switches in TradeItem_GetAnimBank / TradeItem_IsCollected (item index 0-%d)" % (len(cases) - 1),
                "items": [{"item": k, "anim_bank": banks[k],
                           "collected_flag": flags[k] if k < len(flags) else None} for k in range(len(cases))],
                "note": "item identities (from rendered sprites, tentative, docs/subsystems.md): 0 placeholder, "
                        "1-3 skis, 4 shell, 5 mirror, 6 bowling ball, 7 present, 8 wrench, 9 red flower, "
                        "10 purple flower, 11 orange item; item 3 also needs a second flag"}
        except Exception as e:
            out["TradeItems"] = {"error": str(e)}
    if "FunkyChallenge_GetRoom" in c.by_name:
        try:
            ch = _cmp_chain(d, c.by_name["FunkyChallenge_GetRoom"], 1)
            if not ch:      # the prototype compiles it as a jump table: each case starts with `movs r1, #room`
                _, cases = _switch(d, c.by_name["FunkyChallenge_GetRoom"])
                for k, ca in enumerate(cases):
                    v = u16(d, (ca & ~1) - ROM_BASE)
                    if v & 0xF800 == 0x2000 and (v >> 8) & 7 == 1:
                        ch[k] = v & 0xFF
            if not ch:
                raise ValueError("no compare chain in FunkyChallenge_GetRoom")
            try:
                s0, e0 = find_table(d)
                nm = lambda r: cstr(d, u32(d, s0 + r * REC_SIZE + 4) - ROM_BASE)  # noqa: E731
            except Exception:
                nm = lambda r: None  # noqa: E731
            out["FunkyChallengeRooms"] = {"source": "compare chain / switch in FunkyChallenge_GetRoom",
                                          "challenges": [{"challenge": k, "room": r, "room_name": nm(r)}
                                                         for k, r in sorted(ch.items())]}
        except Exception as e:
            out["FunkyChallengeRooms"] = {"error": str(e)}
    if "Hut_GetNpcActor" in c.by_name:
        try:
            t = _first_data_literal(c, c.by_name["Hut_GetNpcActor"])
            ct, ncls = class_table(d)
            vals = []
            while len(vals) < 64:
                v = s32(u32(d, t - ROM_BASE + 4 * len(vals)))
                if not (-1 <= v < ncls):
                    break
                vals.append(v)
            out["HutNpcClasses"] = {"source": "table read by Hut_GetNpcActor", "address": "0x%08X" % t,
                                    "huts": [{"hut": k, "name": HUT_NAMES[k] if k < len(HUT_NAMES) else None,
                                              "npc_class": v} for k, v in enumerate(vals)]}
        except Exception as e:
            out["HutNpcClasses"] = {"error": str(e)}
    if "Room_GetLevelSlot" in c.by_name:
        try:
            t = _first_data_literal(c, c.by_name["Room_GetLevelSlot"])
            vals = []
            while len(vals) < 128:
                v = s16(u16(d, t - ROM_BASE + 2 * len(vals)))
                vals.append(v)
                if v == 999:
                    break
            out["LevelSlots"] = {"source": "table read by Room_GetLevelSlot (slot = position; -1 first, 999 ends)",
                                 "address": "0x%08X" % t, "rooms": vals}
        except Exception as e:
            out["LevelSlots"] = {"error": str(e)}
    return out


# ----------------------------------------------------------------------------------------------- main

def extract(ver, outdir, log=print):
    os.makedirs(outdir, exist_ok=True)
    c = Ctx(ver)
    index = {"version": ver, "kind": KIND, "tables": [], "code_reached_tables": []}
    files = errors = 0
    seen = set()
    for a, name, comment in sorted(c.syms):
        if not comment.startswith("data") or not c.is_rom(a) or name in seen:
            continue
        seen.add(name)
        rec = {"symbol": name, "address": "0x%08X" % a, "comment": comment}
        if name in COVERED:
            rec["also_covered_by"] = COVERED[name]
        decoded = None
        try:
            if name in DECODERS:
                decoded, size, fmt = DECODERS[name](c, a)
                rec["format"] = fmt
                rec["decoded"] = True
            else:
                nxt = c.next_sym(a)
                size = FIXED_SIZES.get(name) or min((nxt - a) if nxt else 0x100, UNDECODED_CAP)
                if name == "gInstrumentTable":
                    m = re.search(r"(\d+) x 0x([0-9A-Fa-f]+)", comment)
                    size = int(m.group(1)) * int(m.group(2), 16) if m else size
                rec["format"] = "not decoded: raw bytes up to the next symbol" + (" (capped)" if size == UNDECODED_CAP else "")
                rec["decoded"] = False
        except Exception as e:
            rec["error"] = str(e)
            errors += 1
            log("  %s: %s" % (name, e))
            nxt = c.next_sym(a)
            size = min((nxt - a) if nxt else 0x100, UNDECODED_CAP)
        rec["size"] = size
        out = dict(rec, version=ver)
        if decoded is not None:
            out["data"] = decoded
        if size <= RAW_HEX_LIMIT and (decoded is None or size <= 256):
            out["raw_hex"] = c.d[c.o(a):c.o(a) + size].hex()
        if 0 < size <= RAW_BIN_LIMIT:
            with open(os.path.join(outdir, name + ".bin"), "wb") as f:
                f.write(c.d[c.o(a):c.o(a) + size])
            files += 1
            rec["bin"] = name + ".bin"
        _write_json(os.path.join(outdir, name + ".json"), out)
        files += 1
        rec["json"] = name + ".json"
        index["tables"].append(rec)
    for name, obj in code_tables(c).items():
        if "error" in obj:
            errors += 1
            log("  %s: %s" % (name, obj["error"]))
        _write_json(os.path.join(outdir, name + ".json"), dict(obj, version=ver, name=name))
        files += 1
        index["code_reached_tables"].append({"name": name, "json": name + ".json", "source": obj.get("source"),
                                             "error": obj.get("error")})
    index["counts"] = {"symbols": len(index["tables"]),
                       "decoded": sum(1 for t in index["tables"] if t.get("decoded")),
                       "raw_only": sum(1 for t in index["tables"] if t.get("decoded") is False),
                       "code_reached": len(index["code_reached_tables"]), "errors": errors}
    index["gaps"] = ("Only ROM symbols whose .sym comment starts with 'data' are exported. Tables named only in "
                     "docs (hut Init/Update/Draw tables, inline icon table, text-sprite size table, iris wipe "
                     "table, gObjPal RAM tables) have no symbol and are not exported.")
    _write_json(os.path.join(outdir, "index.json"), index)
    log("%s tables: %s" % (ver, index["counts"]))
    return dict(index["counts"], files=files + 1)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ver")
    ap.add_argument("-o", "--outdir")
    a = ap.parse_args()
    out = a.outdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extracted", a.ver, KIND)
    print(extract(a.ver, out))
