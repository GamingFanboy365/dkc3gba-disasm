#!/usr/bin/env python3
"""Swanky's Dash courses (game mode 7): per-world object lists as JSON, plus a PNG map of each course.

The course data is not in the resource archive: archive type 9 only holds the floor textures and the projection
table (see the backgrounds kind, swanky_dash/). The courses are a ROM table read by SwankyDash_GetTimeLimit /
SwankyDash_GetTrackObjects (US 0x086F10C0): 8 records {s32 time limit, ptr object list}, one per Swanky World room
(219-226, Swanky_GetWorld). An object list is a run of 8-byte records {s16 class, u16 a, u16 b, u16 delta}
ended by class -1:
  * class SwankyStar (US 329): a = angle around the tunnel (256 = full turn, only a & 255 is used); lies on the
    floor (radius 256).
  * class SwankySpikeBall (US 330): a = angle, b = radius from the tunnel axis (256 = floor, 0 = axis).
  * class SwankyDashPillar (US 327): a = angle (no course uses it).
  * delta = distance from the previous object (the first one: from the start). Distance units are floor-texture
    rows: the floor texel row of an object is distance & 255 (SwankyDashArm_DrawFloor), and the texel column under
    an object at angle a is (a + 128) & 255.
Everything is located through symbols/<ver>.sym and the code, so all four versions work.

Output (outdir = <root>/<ver>/swanky/):
  course_<room>_<name>.json   world, room, time limit, floor texture, objects with cumulative distance
  course_<room>_<name>.png    the unrolled tunnel: x = angle (Dixie's left/right, start position in the middle),
                              y = distance (upwards, in strips), on the world's floor texture
  index.json                  format description, per-world summary, game rules and Swanky's prizes

Usage: extract_swanky.py <ver> [-o outdir]
"""
import argparse
import json
import os
import re
import sys
import time


def _find_tools():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.environ.get("DKC3_TOOLS", ""), os.path.join(os.path.dirname(here), "tools")):
        if p and os.path.exists(os.path.join(p, "common.py")) and os.path.exists(os.path.join(p, "levels.py")):
            if p not in sys.path:
                sys.path.insert(0, p)
            return p
    raise SystemExit("cannot find the repo tools/ directory (set DKC3_TOOLS)")


_find_tools()
from PIL import Image, ImageDraw  # noqa: E402

from common import REPO_ROOT, ROM_BASE, cstr, load, u16, u32  # noqa: E402
from decompress import Archive  # noqa: E402
from levels import REC_SIZE, find_table  # noqa: E402
from render_bg import PaletteBank, gray_palette  # noqa: E402
from symbols import read_syms  # noqa: E402
from text import bank_strings  # noqa: E402
import extract_backgrounds  # noqa: E402

KIND = "swanky"

# FlyingIcon_Deliver (US 0x080AB434): what each icon kind gives when it reaches the Kong
ICON_KINDS = {1: "banana", 2: "banana bunch (10 bananas)", 3: "red balloon (1 life, class 4)",
              4: "green balloon (2 lives, class 5)", 5: "blue balloon (3 lives, class 6)", 10: "Banana Bird",
              15: "Bear Coin"}
# 6-9 and 11-14 are trade items (HudItems_Collect); the item number per kind differs between versions
for _k in (6, 7, 8, 9, 11, 12, 13, 14):
    ICON_KINDS[_k] = "trade item (HudItems_Collect)"

# Constants read from the code (US addresses); the same in all four versions
RULES = {
    "logic_rate": "the mode-7 loop runs one game frame per 3 video frames (20 Hz): the floor redraw takes that "
                  "long (checked in the emulator: time -3 every 3rd VBlank)",
    "time": "the time limit is in 1/60 s; SwankyDash_SubtractTime(1) removes 3 per game frame, so the HUD timer "
            "(TimerDisplay, min:sec:hundredths) runs in real time; it blinks below 600 (10 s) "
            "(SwankyDash_DrawHud 0x080963C0)",
    "speed": "Dixie accelerates by 0x90 per game frame while time remains, friction 0x18, max 0xC00 = 12 distance "
             "units per game frame (SwankyDixie_StateRun 0x08096C78, SwankyDixie_ApplyMotion 0x08097180)",
    "steering": "Left/Right add +0xC0/-0xC0 to the turn rate (+-0x600 max, friction 0x60); the rotation "
                "(gSwankyDash +0x18) is 0x10000 per full turn, so the turn rate is at most 6 angle units per game "
                "frame",
    "position": "Dixie stays at the bottom of the screen = angle (rotation >> 8) + 128; an object is shown at "
                "screen angle (a - rotation >> 8): 0 = top, 64 = right, 128 = bottom",
    "spawn": "an object is spawned when its distance is at most 0x3FF (1023) units ahead "
             "(SwankyDash_SpawnTrackObjects 0x08096930)",
    "contact": "stars and spike balls can touch Dixie while 0x78..0x95 units ahead (she stands about 0x87 ahead of "
               "the camera; sprites are drawn behind her when less than 0x87 ahead) and are removed when less "
               "than 0x44 ahead",
    "score": "a star adds 1 to gSwankyDash +0x2C; touching a spike ball sets it back to 0 and makes Dixie stumble "
             "(SwankyDixie_HandleContacts 0x08097204). The final value is the score (gGameState +0x170)",
    "quit": "Start pauses; Select in the pause quits and the score becomes 0 (SwankyDash_Exit 0x08095E0C)",
    "prize": "Swanky_IsPrizeScore (0x080A925C): win when (score * 256 / stars) * 100 >> 8 > 89, i.e. about 90% "
             "of the course's stars without touching a spike ball after them",
    "cost": "2 Bear Coins per game in Swanky's hut (HutSwanky_Update 0x080A08B4, gGameState +0xA4)",
    "banana_bird": "the first win also gives the hut's Banana Bird (flag 0x4D) before the prizes",
}


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


def safe_name(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


class Rom:
    def __init__(self, ver):
        self.ver = ver
        self.d = load(ver)
        self.ar = Archive(self.d)
        self.symlist = sorted((a, n) for a, n, c in read_syms(ver))
        self.syms = {n: a for a, n in self.symlist}

    def func_range(self, name):
        a = self.syms.get(name)
        if a is None:
            return None
        nxt = [x for x, n in self.symlist if x > a]
        return a, (min(nxt) if nxt else a + 0x200)

    def need(self, name):
        r = self.func_range(name)
        if r is None:
            raise KeyError("symbol %s missing in symbols/%s.sym" % (name, self.ver))
        return r


def thumb_eval(d, start, end, stop_bl=1):
    """Tiny Thumb evaluator: register constants at the stop_bl-th BL (movs/lsls/ldr =lit/adds/subs/neg).
    Returns (regs, list of every ldr-literal value seen)."""
    regs, lits, nbl = {}, [], 0
    p = start - ROM_BASE
    while p < end - ROM_BASE:
        h = u16(d, p)
        top5 = h >> 11
        if extract_backgrounds.bl_target(d, p):
            nbl += 1
            if nbl >= stop_bl:
                return regs, lits
            for r in range(4):
                regs.pop(r, None)
            p += 4
            continue
        if top5 == 4:                                    # movs rd, #imm
            regs[(h >> 8) & 7] = h & 0xFF
        elif top5 == 9:                                  # ldr rd, [pc, #imm]
            lit = ((ROM_BASE + p + 4) & ~3) + (h & 0xFF) * 4
            v = u32(d, lit - ROM_BASE)
            regs[(h >> 8) & 7] = v
            lits.append(v)
        elif top5 == 0:                                  # lsls rd, rs, #imm
            rs, rd = (h >> 3) & 7, h & 7
            regs[rd] = (regs[rs] << ((h >> 6) & 31)) & 0xFFFFFFFF if regs.get(rs) is not None else None
        elif top5 == 6:                                  # adds rd, #imm8
            r = (h >> 8) & 7
            regs[r] = (regs[r] + (h & 0xFF)) & 0xFFFFFFFF if regs.get(r) is not None else None
        elif top5 == 7:                                  # subs rd, #imm8
            r = (h >> 8) & 7
            regs[r] = (regs[r] - (h & 0xFF)) & 0xFFFFFFFF if regs.get(r) is not None else None
        elif (h & 0xFC00) == 0x1C00:                     # adds/subs rd, rn, #imm3
            rn, rd, imm = (h >> 3) & 7, h & 7, (h >> 6) & 7
            v = regs.get(rn)
            regs[rd] = None if v is None else (v - imm if h & 0x200 else v + imm) & 0xFFFFFFFF
        elif (h & 0xFFC0) == 0x4240:                     # negs rd, rs
            v = regs.get((h >> 3) & 7)
            regs[h & 7] = None if v is None else (-v) & 0xFFFFFFFF
        elif (h & 0xE000) == 0x0000 or (h & 0xF800) == 0x1800:
            regs[h & 7] = None
        p += 2
    return regs, lits


def switch_cases(rom, name, reg_cmp=None):
    """(first, {k: case target}, default target) of the first `subs rX,#n; cmp rX,#m; bhi; ...; ldr; mov pc` switch."""
    a, b = rom.need(name)
    d = rom.d
    first = 0
    ncase = table = dflt = None
    p = a - ROM_BASE
    while p < b - ROM_BASE and table is None:
        h = u16(d, p)
        nx = u16(d, p + 2)
        if ncase is None and (h & 0xF800) == 0x2800 and (nx & 0xFF00) == 0xD800:   # cmp rX, #m; bhi
            ncase = (h & 0xFF) + 1
            pv = u16(d, p - 2)
            if (pv & 0xF800) == 0x3800 and ((pv >> 8) & 7) == ((h >> 8) & 7):    # subs rX, #first
                first = pv & 0xFF
            off = nx & 0xFF
            off = off - 0x100 if off & 0x80 else off
            dflt = ROM_BASE + p + 2 + 4 + off * 2
        elif (h & 0xF800) == 0x4800 and ncase is not None:
            lit = ((ROM_BASE + p + 4) & ~3) + (h & 0xFF) * 4
            table = u32(d, lit - ROM_BASE)
        p += 2
    if table is None:
        raise ValueError("no switch in %s" % name)
    cases = {first + k: u32(d, table - ROM_BASE + 4 * k) & ~1 for k in range(ncase)}
    return first, cases, dflt


def first_literal(rom, start, end):
    return thumb_eval(rom.d, start, end, stop_bl=99)[1][0]


def spawn_class(rom, name):
    a, b = rom.need(name)
    regs, _ = thumb_eval(rom.d, a, b, stop_bl=1)
    return regs.get(0)


def icon_list(d, ptr):
    out = []
    p = ptr - ROM_BASE
    while len(out) < 32:
        k = u32(d, p)
        if k == 0:
            break
        out.append({"kind": k, "gives": ICON_KINDS.get(k, "?")})
        p += 4
    return out


def decode(rom, log=print):
    d = rom.d
    info = {}
    # rooms: Swanky_GetWorld's switch (room - first, 8 cases)
    first_room, wcases, _ = switch_cases(rom, "Swanky_GetWorld")
    nworld = len(wcases)
    # track table: literal of SwankyDash_GetTimeLimit (base + 8 * world)
    tl = rom.need("SwankyDash_GetTimeLimit")
    table = first_literal(rom, *tl)
    classes = {"star": spawn_class(rom, "SwankyStar_Spawn"), "spike_ball": spawn_class(rom, "SwankySpikeBall_Spawn"),
               "pillar": spawn_class(rom, "SwankyDashPillar_Spawn")}
    kind_of = {v: k for k, v in classes.items()}
    # prize threshold: `cmp r1, #imm` in Swanky_IsPrizeScore
    a, b = rom.need("Swanky_IsPrizeScore")
    thr = None
    for p in range(a - ROM_BASE, b - ROM_BASE, 2):
        h = u16(d, p)
        if (h & 0xF800) == 0x2800:
            thr = h & 0xFF
    info.update(first_room=first_room, worlds=nworld, track_table=table, classes=classes, prize_percent_gt=thr)
    # floor texture / palette per room (same parser as the backgrounds kind)
    tex_cases, common = extract_backgrounds.decode_swanky_cases(rom)
    info["floor"] = {"common_table_entry": common, "rooms": tex_cases}
    # room names
    start, _ = find_table(d)
    try:
        strings = bank_strings(d, rom.ar.types[8][0])
    except Exception:  # noqa: BLE001
        strings = {}
    worlds = []
    lists = {}
    for w in range(nworld):
        room = first_room + w
        rec = table - ROM_BASE + 8 * w
        tlim = s32(u32(d, rec))
        ptr = u32(d, rec + 4)
        objs = []
        p = ptr - ROM_BASE
        dist = 0
        while len(objs) < 4096:
            cls = s16(u16(d, p))
            if cls == -1:
                break
            a_, b_, delta = u16(d, p + 2), u16(d, p + 4), u16(d, p + 6)
            dist += delta
            kind = kind_of.get(cls, "unknown")
            o = {"index": len(objs), "class": cls, "kind": kind, "a": a_, "b": b_, "delta": delta,
                 "distance": dist, "angle": a_ & 255}
            if kind == "star":
                o["radius"] = 256
            elif kind == "spike_ball":
                o["radius"] = b_
            o["floor_column"] = (a_ + 128) & 255
            o["floor_row"] = dist & 255
            objs.append(o)
            p += 8
        raw = bytes(d[ptr - ROM_BASE:p + 8])
        lists.setdefault(raw, []).append(w)
        r = start + room * REC_SIZE
        tid, line = s32(u32(d, r + 0x30)), s32(u32(d, r + 0x34))
        try:
            disp = strings[tid][1].split("\n")[line]
        except Exception:  # noqa: BLE001
            disp = None
        nstar = sum(1 for o in objs if o["kind"] == "star")
        win = None
        if thr is not None and nstar:
            win = next((s for s in range(nstar + 1) if (((s << 8) // nstar) * 100) >> 8 > thr), None)
        tex, pal = (tex_cases or {}).get(room, (None, None))
        worlds.append({
            "world": w, "room": room, "room_name": cstr(d, u32(d, r + 4) - ROM_BASE), "display_name": disp,
            "track_record": "0x%08X" % (table + 8 * w), "objects_addr": "0x%08X" % ptr,
            "time_limit": tlim, "time_limit_seconds": tlim / 60.0, "game_frames": tlim // 3,
            "max_distance_at_top_speed": (tlim // 3) * 12,
            "floor_texture": tex, "bg_palette": pal,
            "stars": nstar, "spike_balls": sum(1 for o in objs if o["kind"] == "spike_ball"),
            "pillars": sum(1 for o in objs if o["kind"] == "pillar"),
            "prize_min_score": win, "length": dist, "objects": objs, "_raw": raw})
    # course ids: worlds with byte-identical lists share a course
    for w in worlds:
        same = lists[w.pop("_raw")]
        w["course"] = "course_%d" % same[0]
        w["same_course_as"] = [x for x in same if x != w["world"]]
    # Swanky's prizes: HutSwanky_InitPrizeIcons (data, map location, alt)
    prizes = {}
    try:
        a, b = rom.need("HutSwanky_InitPrizeIcons")
        alt = first_literal(rom, a, b)
        _, pc, dflt = switch_cases(rom, "HutSwanky_InitPrizeIcons")
        per = {}
        for loc, tgt in sorted(pc.items()):
            per[loc] = first_literal(rom, tgt, b)
        dl = first_literal(rom, dflt, b) if dflt else None
        prizes = {"description": "FlyingIconSeq lists (u32 icon kinds, 0-terminated) given by Swanky after a game "
                                 "started from his hut, one every 45 frames. 'win' is chosen by world-map location "
                                 "(gGameState +0xE4: 1-7, anything else uses the default); 'consolation' after a "
                                 "loss. Icon kinds as in FlyingIcon_Deliver.",
                  "win": {str(loc): {"list": "0x%08X" % ptr, "icons": icon_list(d, ptr)} for loc, ptr in per.items()
                          if ptr != dl},
                  "win_default": {"list": "0x%08X" % dl, "icons": icon_list(d, dl)} if dl else None,
                  "consolation": {"list": "0x%08X" % alt, "icons": icon_list(d, alt)}}
    except Exception as ex:  # noqa: BLE001
        log("  prizes: %r" % ex)
        prizes = {"error": repr(ex)}
    return info, worlds, prizes


# --------------------------------------------------------------------------- plot

STRIP = 1536          # distance units per strip
YS = 2                # distance units per pixel
GAP = 44              # left margin per strip (labels)


def course_png(rom, w, path):
    d = rom.d
    tex = pal = None
    if w["floor_texture"] is not None:
        try:
            tex = rom.ar.load(9, w["floor_texture"])
        except Exception:  # noqa: BLE001
            tex = None
    if w["bg_palette"] is not None:
        try:
            pal = PaletteBank(d, rom.ar).bg_palette(w["bg_palette"])
        except Exception:  # noqa: BLE001
            pal = None
    pal = pal or gray_palette()
    length = max(w["length"], w["max_distance_at_top_speed"]) + 64
    nstrip = (length + STRIP - 1) // STRIP
    sw, sh = 256, STRIP // YS
    img = Image.new("RGB", (nstrip * (sw + GAP) + 8, sh + 40), (20, 20, 28))
    dr = ImageDraw.Draw(img)
    dim = [(r * 9 // 20, g * 9 // 20, b * 9 // 20) for r, g, b in pal]

    def xy(dist, a):
        k = int(dist) // STRIP
        x0 = 8 + k * (sw + GAP) + GAP - 8
        x = x0 + ((256 - a) & 255)           # Dixie's right = decreasing angle; start (a = 128) in the middle
        y = 20 + sh - (int(dist) - k * STRIP) // YS
        return x, y, k

    # floor
    for k in range(nstrip):
        x0 = 8 + k * (sw + GAP) + GAP - 8
        band = Image.new("RGB", (sw, sh))
        px = band.load()
        for yy in range(sh):
            dist = k * STRIP + (sh - 1 - yy) * YS
            row = dist & 255
            for xx in range(sw):
                col = (128 - xx) & 255                # column of angle a = (256 - x): (a + 128) & 255
                c = tex[row * 256 + col] if tex else ((row ^ col) & 16) * 4
                px[xx, yy] = dim[c] if tex else (c, c, c)
        img.paste(band, (x0, 20))
        for t in range(0, STRIP + 1, 256):
            dist = k * STRIP + t
            y = 20 + sh - t // YS
            dr.line([(x0 - 4, y), (x0 - 1, y)], fill=(200, 200, 200))
            if t % 512 == 0 and t < STRIP:
                dr.text((x0 - GAP + 6, y - 10), str(dist), fill=(200, 200, 200))
        # angle guides: top (0), sides (64/192), bottom (128)
        for a, col in ((128, (90, 160, 90)), (0, (160, 90, 90)), (64, (70, 70, 110)), (192, (70, 70, 110))):
            x = x0 + ((256 - a) & 255)
            for yy in range(20, 20 + sh, 4):
                dr.point((x, yy), fill=col)
    # end of course line and max distance at top speed
    for dist, col in ((w["length"], (240, 240, 240)), (w["max_distance_at_top_speed"], (90, 200, 255))):
        if dist < nstrip * STRIP:
            x, y, k = xy(dist, 0)
            x0 = 8 + k * (sw + GAP) + GAP - 8
            dr.line([(x0, y), (x0 + sw - 1, y)], fill=col)
    # objects
    for o in w["objects"]:
        x, y, _ = xy(o["distance"], o["angle"])
        if o["kind"] == "star":
            dr.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 220, 40), outline=(90, 60, 0))
        elif o["kind"] == "spike_ball":
            r = 4 + (256 - min(o["radius"], 256)) // 64
            dr.ellipse([x - r, y - r, x + r, y + r], fill=(220, 40, 40), outline=(255, 255, 255))
        else:
            dr.rectangle([x - 3, y - 6, x + 3, y + 6], fill=(255, 140, 0))
    title = "%s  room %d  %s  time %ds  stars %d  spike balls %d  length %d" % (
        w["display_name"] or "", w["room"], w["course"], w["time_limit"] // 60, w["stars"], w["spike_balls"],
        w["length"])
    dr.text((8, 4), title, fill=(255, 255, 255))
    img.save(path)


def extract(ver, outdir, log=print):
    t0 = time.time()
    os.makedirs(outdir, exist_ok=True)
    rom = Rom(ver)
    info, worlds, prizes = decode(rom, log)
    files = 0
    summary = []
    for w in worlds:
        base = "course_%d_%s" % (w["room"], safe_name(w["room_name"]))
        with open(os.path.join(outdir, base + ".json"), "w", encoding="utf-8") as f:
            json.dump(dict(version=ver, **w), f, indent=1, ensure_ascii=False)
        files += 1
        try:
            course_png(rom, w, os.path.join(outdir, base + ".png"))
            files += 1
            png = base + ".png"
        except Exception as ex:  # noqa: BLE001
            log("  plot %s: %r" % (base, ex))
            png = None
        summary.append({k: w[k] for k in ("world", "room", "room_name", "display_name", "course", "same_course_as",
                                          "time_limit", "stars", "spike_balls", "pillars", "prize_min_score",
                                          "length", "floor_texture", "bg_palette", "objects_addr")}
                       | {"json": base + ".json", "png": png})
    idx = {
        "version": ver, "kind": KIND,
        "description": __doc__.split("Output")[0].strip(),
        "track_table": "0x%08X" % info["track_table"], "first_room": info["first_room"],
        "object_classes": info["classes"],
        "prize_rule": "win when ((score << 8) / stars * 100) >> 8 > %s" % info["prize_percent_gt"],
        "rules": RULES,
        "png_legend": "x: angle, drawn as Dixie sees it (her right = decreasing angle; dotted guides: green = angle "
                      "128, where Dixie starts, red = 0, blue = 64/192); y: distance, upwards, %d units per pixel, "
                      "strips of %d; yellow dots = stars, red circles = spike balls (bigger = nearer the tunnel axis), "
                      "white line = last object, cyan line = 900 game frames at top speed; background = the "
                      "world's floor texture, darkened" % (YS, STRIP),
        "worlds": summary, "prizes": prizes,
    }
    with open(os.path.join(outdir, "index.json"), "w", encoding="utf-8") as f:
        json.dump(idx, f, indent=1, ensure_ascii=False)
    files += 1
    return {"files": files, "worlds": len(worlds), "courses": len({w["course"] for w in worlds}),
            "objects": sum(len(w["objects"]) for w in worlds), "seconds": round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ver")
    ap.add_argument("-o", default=None)
    a = ap.parse_args()
    out = a.o or os.path.join(REPO_ROOT, "extracted", a.ver, KIND)
    print(json.dumps(extract(a.ver, out)))


if __name__ == "__main__":
    main()
