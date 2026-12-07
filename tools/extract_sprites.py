#!/usr/bin/env python3
"""Extract every animation bank (archive type 1) as assembled metasprites.

Output (<outdir> = <root>/<ver>/sprites/):
  index.json                               all banks: names, users, palettes, counts; unassigned scripts
  bank_<id>_<Name>/index.json              bank header, archive entry, classes/code users, palettes, animations,
                                           multi-animation scripts
  bank_<id>_<Name>/anim_<NN>/frame_<FF>.png  one RGBA PNG per frame (colour 0 transparent); all frames of an
                                           animation share one canvas and origin, so they line up
  .../anim_<NN>/sheet.png                  frames side by side (1 px transparent gap)
  .../anim_<NN>/anim.gif                   animated, timed by the animation's main script (else a fixed delay)
  .../anim_<NN>/script_<addr>.gif          one more GIF per further script that plays this animation
  .../anim_<NN>/sheet_pal<P>.png, anim_pal<P>.gif   the same in alternate palettes used by the code
  .../anim_<NN>/index.json                 canvas/origin, per-frame piece layout (OAM shape/size, offsets, tiles),
                                           the scripts and their call sites (speed, loop mode), GIF timing used
  bank_<id>_<Name>/script_<addr>.gif       multi-animation scripts (AnimChannel_PlayScript[Looped])

Formats (see extract_sprites.md for the evidence):
  * bank / animation / frame / piece: tools/anims.py. Pieces carry no flip bits (attr byte = shape << 2 | size,
    upper bits unused in every bank); a whole sprite is flipped by sprite flags bit 0 (H) / bit 1 (V)
    (Sprite_BuildOam mirrors each piece: x -= dx, OBJ x = x - width, attr1 bit 12/13).
  * animation script (AnimChannel_SetScript / AnimChannel_SetScriptKeepTime): 8 bytes
        {u16 anim, s16 length, u8 *frames}       frames[length]: frame index for each script step
    the channel's script time (+0x20, 8.8) advances by speed * channel speed (+0x10, default 0x100) >> 8 per call,
    i.e. per game frame; step = time >> 8. So one step lasts 256 / speed game frames; the speed is the call's third
    argument, not part of the script. SetScript stops at the end (returns 1), SetScriptKeepTime wraps (loops).
  * multi-animation script (AnimChannel_PlayScript / AnimChannel_PlayScriptLooped): 12 bytes
        {s16 length, s16 length, u8 *frames, u8 *anims}   per step a frame and an animation index.
"""
import argparse
import bisect
import collections
import json
import os
import re
import struct
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from common import REPO_ROOT, ROM_BASE, load, u16, u32  # noqa: E402
from decompress import Archive, decompress  # noqa: E402
from anims import OAM_SIZES, parse_bank  # noqa: E402
from render_bg import PaletteBank  # noqa: E402
from actors import class_table  # noqa: E402
from actor_names import CLASSES  # noqa: E402

KIND = "sprites"

GBA_FPS = 16777216 / 280896           # 59.7275 frames per second
FALLBACK_FRAMES = 4                   # game frames per animation frame when no script is known
DEFAULT_SPEED = 0x40                  # assumed script speed when no call site gives a constant
CLASS_REC = 28

# functions that take an animation bank id, and which argument register holds it
BANK_ARGS = {
    "Sprite_CreateDefault": 0, "Sprite_Create": 0, "Effect_Spawn": 0, "AnimChannel_New": 1,
    "AnimChannel_InitAppend": 2, "AnimChannel_Init": 1, "AnimBank_SetShared": 0, "AnimBank_Load": 0,
    "GetAnimBank": 0, "SharedTiles_Acquire": 0, "AnimBank_GetFrameCount": 0, "AnimBank_GetAnimCount": 0,
}
# functions that take an OBJ palette id (archive type 0 index)
PAL_ARGS = {"Sprite_Create": 1, "Sprite_SetPalette": 1, "ObjPalette_Acquire": 0}
SCRIPT8 = {"AnimChannel_SetScript": "once", "AnimChannel_SetScriptKeepTime": "loop"}
# frame-time advance without a script: (sprite or channel, speed 8.8 frames per call)
ADVANCE = {"AnimChannel_Advance": "once", "AnimChannel_AdvanceLooped": "loop", "AnimChannel_AdvancePingPong": "pingpong",
           "AnimChannel_AdvanceRange": "range", "AnimChannel_AdvanceClampRange": "once range",
           "AnimChannel_AdvanceLoopRange": "loop range", "Sprite_AdvanceFrame": "once",
           "Sprite_AdvanceFrameLooped": "loop", "Sprite_AdvanceFramePingPong": "pingpong"}
SCRIPT12 = {"AnimChannel_PlayScript": "once", "AnimChannel_PlayScriptLooped": "loop"}


# =====================================================================================================
# code scan

def read_syms(ver):
    out = []
    for line in open(os.path.join(REPO_ROOT, "symbols", ver + ".sym"), encoding="utf-8"):
        if line.startswith("#"):
            continue
        m = re.match(r"\s*([0-9A-Fa-f]{8})\s+(\S+)\s*(;.*)?$", line.rstrip("\n"))
        if m:
            out.append((int(m.group(1), 16), m.group(2), (m.group(3) or "").lstrip("; ")))
    return out


class Event:
    __slots__ = ("kind", "addr", "target", "regs")

    def __init__(self, kind, addr, target=None, regs=None):
        self.kind, self.addr, self.target, self.regs = kind, addr, target, regs


def _s32(v):
    return v - (1 << 32) if v is not None and v & 0x80000000 else v


class Code:
    """Straight-line Thumb scan of every named function (symbols/<ver>.sym).

    Tracks registers holding constants (movs/adds/subs/shifts/neg/orr/mov, literal-pool loads) and registers
    loaded from [rX, #0x1C] (actor -> AnimChannel). Records calls with constant r0-r3, `strh const,
    [channel, #0x1A/#0x1C]` (bank / palette) and literal-pool words. Branches are ignored."""

    def __init__(self, ver, d):
        self.d = d
        self.by_name, self.name_of = {}, {}
        bounds, funcs = set(), set()
        for a, n, c in read_syms(ver):
            if not (ROM_BASE <= a < ROM_BASE + len(d)):
                continue
            bounds.add(a)
            if c.startswith("data") or c.startswith("local"):
                continue
            self.by_name.setdefault(n, a)
            self.name_of[a] = n
            if not re.match(r"arm\b", c):
                funcs.add(a)
        self.funcs = sorted(funcs)
        bounds = sorted(bounds)
        self.events = {}
        for f in self.funcs:
            i = bisect.bisect_right(bounds, f)
            end = min(bounds[i] if i < len(bounds) else f + 0x1000, f + 0x4000)
            try:
                self.events[f] = self._scan(f, end)
            except Exception:
                self.events[f] = []

    def addr(self, name):
        return self.by_name.get(name)

    def owner(self, a):
        i = bisect.bisect_right(self.funcs, a) - 1
        return self.funcs[i] if i >= 0 else None

    def _scan(self, start, end):
        d = self.d
        regs = [None] * 16
        chan = [False] * 16
        pool = set()
        ev = []
        a = start
        while a < end and a - ROM_BASE + 2 <= len(d):
            if a in pool:
                a += 4
                continue
            o = a - ROM_BASE
            h = u16(d, o)
            if h >> 11 == 0x1E and a + 2 < end and u16(d, o + 2) >> 11 == 0x1F:     # BL
                off = ((h & 0x7FF) << 12) | ((u16(d, o + 2) & 0x7FF) << 1)
                if off & 0x400000:
                    off -= 0x800000
                ev.append(Event("call", a, a + 4 + off, tuple(regs[:4])))
                for r in (0, 1, 2, 3, 12):
                    regs[r], chan[r] = None, False
                a += 4
                continue
            rd = val = None
            ch = False
            top = h >> 13
            if top == 0:
                op = (h >> 11) & 3
                if op == 3:                                     # add/sub reg or imm3
                    imm_f, sub, rn, rs, rd = (h >> 10) & 1, (h >> 9) & 1, (h >> 6) & 7, (h >> 3) & 7, h & 7
                    x, y = regs[rs], (rn if imm_f else regs[rn])
                    if x is not None and y is not None:
                        val = (x - y if sub else x + y) & 0xFFFFFFFF
                    elif imm_f and rn == 0:
                        ch = chan[rs]
                else:                                           # lsl/lsr/asr imm
                    imm, rs, rd = (h >> 6) & 31, (h >> 3) & 7, h & 7
                    x = regs[rs]
                    if x is not None:
                        if op == 0:
                            val = (x << imm) & 0xFFFFFFFF
                        elif op == 1:
                            val = x >> (imm or 32)
                        else:
                            val = (_s32(x) >> (imm or 32)) & 0xFFFFFFFF
            elif top == 1:                                      # mov/cmp/add/sub imm8
                op, r, imm = (h >> 11) & 3, (h >> 8) & 7, h & 0xFF
                if op == 0:
                    rd, val = r, imm
                elif op in (2, 3):
                    rd = r
                    if regs[r] is not None:
                        val = (regs[r] + imm if op == 2 else regs[r] - imm) & 0xFFFFFFFF
            elif h >> 10 == 0x10:                               # ALU
                op, rs, r = (h >> 6) & 15, (h >> 3) & 7, h & 7
                if op not in (8, 10, 11):
                    rd = r
                    x, y = regs[r], regs[rs]
                    if op == 9 and y is not None:
                        val = (-y) & 0xFFFFFFFF
                    elif op == 15 and y is not None:
                        val = (~y) & 0xFFFFFFFF
                    elif x is not None and y is not None:
                        val = {0: x & y, 1: x ^ y, 12: x | y, 13: (x * y) & 0xFFFFFFFF, 14: x & ~y}.get(op)
            elif h >> 10 == 0x11:                               # hi-register ops
                op, r, rs = (h >> 8) & 3, (h & 7) | ((h >> 4) & 8), (h >> 3) & 15
                if op == 2:
                    rd, val, ch = r, regs[rs], chan[rs]
                elif op == 0:
                    rd = r
                    if regs[r] is not None and regs[rs] is not None:
                        val = (regs[r] + regs[rs]) & 0xFFFFFFFF
            elif h >> 11 == 9:                                  # ldr rd, [pc, #imm]
                rd = (h >> 8) & 7
                la = ((a + 4) & ~3) + (h & 0xFF) * 4
                if la - ROM_BASE + 4 <= len(d):
                    val = u32(d, la - ROM_BASE)
                    pool.add(la)
                    ev.append(Event("lit", a, val))
            elif h >> 12 == 5:                                  # load/store register offset
                if (h >> 9) & 7 not in (0, 1, 2):
                    rd = h & 7
            elif top == 3:                                      # ldr/str/ldrb/strb imm
                if (h >> 11) & 1:
                    rd = h & 7
                    ch = not (h >> 12) & 1 and ((h >> 6) & 31) * 4 == 0x1C
            elif h >> 12 == 8:                                  # ldrh/strh imm
                imm, rb, r = ((h >> 6) & 31) * 2, (h >> 3) & 7, h & 7
                if (h >> 11) & 1:
                    rd = r
                elif chan[rb] and imm in (0x1A, 0x1C) and regs[r] is not None:
                    ev.append(Event("chan_bank" if imm == 0x1A else "chan_pal", a, regs[r] & 0xFFFF))
            elif h >> 12 == 9:                                  # sp-relative
                if (h >> 11) & 1:
                    rd = (h >> 8) & 7
            elif h >> 12 == 10:                                 # add rd, pc/sp
                rd = (h >> 8) & 7
            elif h >> 12 == 11 and (h >> 9) & 3 == 2 and (h >> 11) & 1:     # pop
                for r in range(8):
                    if h & (1 << r):
                        regs[r], chan[r] = None, False
            elif h >> 12 == 12:                                 # ldmia/stmia
                regs[(h >> 8) & 7] = None
                if (h >> 11) & 1:
                    for r in range(8):
                        if h & (1 << r):
                            regs[r], chan[r] = None, False
            if rd is not None:
                regs[rd], chan[rd] = val, ch
            a += 2
        return ev

    def calls(self, name):
        tgt = self.addr(name)
        if tgt is None:
            return []
        return [(f, e) for f, evs in self.events.items() for e in evs if e.kind == "call" and e.target == tgt]


# =====================================================================================================
# helpers

def safe(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_") or "unknown"


def base_of(fname):
    """Function name -> owner prefix ("Klasp96_Init" -> "Klasp96")."""
    return fname.split("_")[0]


def strip_digits(b):
    return re.sub(r"\d+$", "", b)


def hexa(v):
    return "0x%08X" % v


class Ctx:
    pass


# =====================================================================================================
# analysis

def class_info(ver, d, code):
    """Per class: animation bank (+4), callbacks, display name (US numbering via actor_names.CLASSES)."""
    ct, n = class_table(d)
    cls = []
    for k in range(n):
        r = ct + CLASS_REC * k
        cbs = [u32(d, r + o) & ~1 for o in (12, 16, 20)]
        cls.append({"id": k, "bank": u16(d, r + 4), "callbacks": cbs,
                    "cb_names": [code.name_of.get(x) if x else None for x in cbs]})
    us_n = None
    if ver != "us":
        dus = load("us")
        cus = Code.__new__(Code)
        cus.name_of = {}
        for a, nm, c in read_syms("us"):
            if not (c.startswith("data") or c.startswith("local")):
                cus.name_of.setdefault(a, nm)
        ctu, us_n = class_table(dus)
        us_keys = collections.defaultdict(set)
        for k in range(us_n):
            r = ctu + CLASS_REC * k
            key = tuple(cus.name_of.get(u32(dus, r + o) & ~1) for o in (12, 16, 20))
            us_keys[key].add(k)
    for c in cls:
        k = c["id"]
        if ver == "us" or n == us_n:
            usk = k
        else:
            m = us_keys.get(tuple(c["cb_names"]), set())
            names = {CLASSES[x][0] for x in m if x in CLASSES}
            usk = min(m) if m and len(names) <= 1 else None
        c["us_class"] = usk
        if usk is not None and usk in CLASSES:
            c["name"] = CLASSES[usk][0]
        else:
            nm = next((x for x in c["cb_names"] if x), None)
            c["name"] = strip_digits(base_of(nm)) if nm else "Class%d" % k
    return cls


def script8_at(d, a):
    o = a - ROM_BASE
    if not (0 <= o and o + 8 <= len(d)) or a & 3:
        return None
    anim, ln, p = struct.unpack_from("<HhI", d, o)
    if not (anim < 0x80 and 0 < ln <= 0x800 and ROM_BASE <= p < ROM_BASE + len(d) - ln):
        return None
    fr = d[p - ROM_BASE:p - ROM_BASE + ln]
    if max(fr) >= 0x80:
        return None
    return {"anim": anim, "length": ln, "frames_ptr": p, "frames": list(fr)}


def script12_at(d, a):
    o = a - ROM_BASE
    if not (0 <= o and o + 12 <= len(d)) or a & 3:
        return None
    ln, ln2, pf, pa = struct.unpack_from("<hhII", d, o)
    if not (0 < ln <= 0x800 and ln2 == ln):
        return None
    for p in (pf, pa):
        if not ROM_BASE <= p < ROM_BASE + len(d) - ln:
            return None
    fr, an = d[pf - ROM_BASE:pf - ROM_BASE + ln], d[pa - ROM_BASE:pa - ROM_BASE + ln]
    if max(fr) >= 0x80 or max(an) >= 0x80:
        return None
    return {"length": ln, "frames_ptr": pf, "anims_ptr": pa, "frames": list(fr), "anims": list(an)}


def analyse(ver, d, ar, banks, defpal, log):
    """Static code scan: bank users, palettes and scripts, each tied to banks where possible."""
    code = Code(ver, d)
    nbanks, npals = len(ar.types[1]), len(ar.types[0])
    classes = class_info(ver, d, code)
    fname = code.name_of

    # ---- bank users -----------------------------------------------------------------------------
    func_banks = collections.defaultdict(list)          # function -> [(addr, bank)] in address order
    users = collections.defaultdict(list)               # bank -> [{function, how, address}]
    for callee, reg in BANK_ARGS.items():
        for f, e in code.calls(callee):
            v = e.regs[reg]
            if v is not None and v < nbanks:
                func_banks[f].append((e.addr, v))
                users[v].append({"function": fname[f], "how": "%s(r%d=%d)" % (callee, reg, v),
                                 "address": hexa(e.addr)})
    for f, evs in code.events.items():
        for e in evs:
            if e.kind == "chan_bank" and e.target < nbanks:
                func_banks[f].append((e.addr, e.target))
                users[e.target].append({"function": fname[f], "how": "AnimChannel +0x1A = %d" % e.target,
                                        "address": hexa(e.addr)})
    for f in func_banks:
        func_banks[f].sort()

    # text sprites: TextSprite_PickSize picks one of the empty "canvas" banks from a table of 16-byte entries
    # (bank id at +6); the glyphs are drawn into the sprite's tiles at run time
    tsp = code.addr("TextSprite_PickSize")
    for e in code.events.get(tsp, []):
        if e.kind != "lit" or not ROM_BASE <= e.target < ROM_BASE + len(d):
            continue
        t = e.target - ROM_BASE
        for k in range(64):
            b = u16(d, t + 16 * k + 6)
            if b >= nbanks or b not in banks or any(fr["tiles"] for an_ in banks[b] for fr in an_):
                break
            users[b].append({"function": "TextSprite_PickSize", "how": "size table %s entry %d"
                             % (hexa(e.target), k), "address": hexa(e.target + 16 * k)})

    # constant palettes set by each function (AnimChannel +0x1C stores, Sprite_Create/SetPalette/ObjPalette_Acquire)
    func_pals = collections.defaultdict(list)           # function -> [(addr, palette, how)]
    for callee, reg in PAL_ARGS.items():
        for f, e in code.calls(callee):
            v = e.regs[reg]
            if v is not None and v < npals:
                func_pals[f].append((e.addr, v, "%s(r%d=%d)" % (callee, reg, v)))
    for f, evs in code.events.items():
        for e in evs:
            if e.kind == "chan_pal" and e.target < npals:
                func_pals[f].append((e.addr, e.target, "AnimChannel +0x1C = %d" % e.target))
    prefix_pals = collections.defaultdict(set)
    for f, lst in func_pals.items():
        for _, v, _ in lst:
            prefix_pals[base_of(fname[f])].add(v)
            prefix_pals[strip_digits(base_of(fname[f]))].add(v)
    banks_by_defpal = collections.defaultdict(set)
    for b, v in defpal.items():
        banks_by_defpal[v].add(b)

    # ---- owner prefixes -> banks --------------------------------------------------------------------
    prefix_banks = collections.defaultdict(set)
    prefix_classes = collections.defaultdict(set)
    for c in classes:
        for nm in c["cb_names"]:
            if nm:
                prefix_classes[base_of(nm)].add(c["id"])
        if c["name"]:
            prefix_classes[c["name"]].add(c["id"])
        if c["bank"] < nbanks:
            for nm in c["cb_names"]:
                if nm:
                    prefix_banks[base_of(nm)].add(c["bank"])
            prefix_banks[c["name"]].add(c["bank"])
    for f, lst in func_banks.items():
        for _, b in lst:
            prefix_banks[base_of(fname[f])].add(b)
    for p in list(prefix_banks):
        sp = strip_digits(p)
        if sp != p:
            prefix_banks.setdefault(sp, set())
            prefix_banks[sp] |= prefix_banks[p]

    # call graph reachability from class callbacks (for functions whose prefix is not a class)
    fset = set(code.funcs)
    edges = collections.defaultdict(set)
    for f, evs in code.events.items():
        for e in evs:
            if e.kind == "call" and e.target in fset:
                edges[f].add(e.target)
            elif e.kind == "lit" and e.target & 1 and (e.target & ~1) in fset:
                edges[f].add(e.target & ~1)
    reach = collections.defaultdict(set)
    for c in classes:
        seen, st = set(), [x for x in c["callbacks"] if x in fset]
        while st:
            x = st.pop()
            if x not in seen:
                seen.add(x)
                st.extend(edges[x])
        for x in seen:
            reach[x].add(c["id"])

    def evidence_banks(f):
        """Banks the scripts / palettes of function f may belong to (best first)."""
        nm = fname.get(f, "")
        own = [b for _, b in func_banks.get(f, [])]
        p = base_of(nm)
        pre = prefix_banks.get(p) or prefix_banks.get(strip_digits(p)) or set()
        rc = reach.get(f, set())
        via_reach = set()
        for k in rc:
            c = classes[k]
            if c["bank"] < nbanks:
                via_reach.add(c["bank"])
            for cb in c["callbacks"]:
                via_reach |= {b for _, b in func_banks.get(cb, [])}
                if cb in fname:
                    via_reach |= prefix_banks.get(base_of(fname[cb]), set())
        # reached from many classes: only banks whose default palette the function's owner also sets
        by_pal = set()
        for v in prefix_pals.get(p, set()) | prefix_pals.get(strip_digits(p), set()):
            by_pal |= banks_by_defpal.get(v, set())
        return [set(own), set(pre), via_reach if len(rc) <= 8 else set(), via_reach & by_pal]

    def prefer_pal(f, cand):
        """Among candidate banks, keep those whose default palette the function's owner sets, if any."""
        p = base_of(fname.get(f, ""))
        pals = prefix_pals.get(p, set()) | prefix_pals.get(strip_digits(p), set())
        k = {b for b in cand if defpal.get(b) in pals}
        return k or cand

    # ---- bank names --------------------------------------------------------------------------------
    bank_classes = collections.defaultdict(list)
    for c in classes:
        if c["bank"] < nbanks:
            bank_classes[c["bank"]].append(c)
    for f, lst in func_banks.items():
        p = base_of(fname[f])
        for k in prefix_classes.get(p, ()):
            c = classes[k]
            for _, b in lst:
                if c not in bank_classes[b] and c["bank"] >= nbanks:      # classes whose Init sets the bank
                    bank_classes[b].append(c)
    def class_name(lst):
        cnt = collections.Counter(c["name"] for c in lst if not c["name"].startswith("Class"))
        if not cnt:
            return lst[0]["name"]
        names = [n for n, _ in cnt.most_common()]
        return names[0] if len(names) == 1 else names[0] + "_" + names[1]

    def name_banks(script_prefix):
        out = {}
        for b in range(nbanks):
            direct = [c for c in bank_classes.get(b, []) if c["bank"] == b]
            top = script_prefix[b].most_common(1)[0] if script_prefix.get(b) else (None, 0)
            indirect = [c for c in bank_classes.get(b, []) if c["bank"] != b]
            if direct and not indirect:
                out[b] = class_name(direct)
            elif top[0] and (top[1] >= 3 or not bank_classes.get(b)):
                out[b] = top[0]         # the functions that play most of its scripts
            elif direct:
                out[b] = class_name(direct)
            elif bank_classes.get(b):
                out[b] = class_name(bank_classes[b])
            elif users.get(b):
                out[b] = collections.Counter(strip_digits(base_of(u["function"])) for u in users[b]).most_common(1)[0][0]
            else:
                out[b] = "unknown"
        return out

    bank_name = name_banks({})
    name_words = {b: [w.lower() for w in re.findall(r"[A-Z][a-z]+|[a-z]+", bank_name[b]) if len(w) > 2]
                  for b in range(nbanks)}

    # ---- validity of a script against a bank --------------------------------------------------------
    def valid8(s, b):
        an = banks.get(b)
        if an is None or s["anim"] >= len(an):
            return False
        return max(s["frames"]) < len(an[s["anim"]])

    def valid12(s, b):
        an = banks.get(b)
        if an is None:
            return False
        for fr, a in zip(s["frames"], s["anims"]):
            if a >= len(an) or fr >= len(an[a]):
                return False
        return True

    # ---- scripts -----------------------------------------------------------------------------------
    scripts = {}                         # addr -> script dict

    def get_script(a, kind):
        if a in scripts:
            return scripts[a]
        s = script8_at(d, a) if kind == 8 else script12_at(d, a)
        if s is None:
            return None
        s.update({"address": a, "kind": kind, "call_sites": [], "referenced_by": set()})
        scripts[a] = s
        return s

    fn_speeds = collections.defaultdict(list)          # function -> constant speeds of its script calls
    for table, kind in ((SCRIPT8, 8), (SCRIPT12, 12)):
        for callee, mode in table.items():
            for f, e in code.calls(callee):
                sp = _s32(e.regs[2])
                if sp is not None:
                    fn_speeds[f].append(sp)
                if e.regs[1] is None:
                    continue
                s = get_script(e.regs[1], kind)
                if s is None:
                    continue
                s["call_sites"].append({"function": fname[f], "address": hexa(e.addr), "call": callee,
                                        "speed": sp, "mode": mode})
                s["referenced_by"].add(f)
    lo = min(scripts) - 0x400 if scripts else 0
    hi = max(scripts) + 0x400 if scripts else 0
    for f, evs in code.events.items():
        for e in evs:
            if e.kind != "lit" or not lo <= e.target <= hi or e.target & 3:
                continue
            s = scripts.get(e.target)
            if s is None:
                s = get_script(e.target, 12) if script12_at(d, e.target) else get_script(e.target, 8)
            if s is not None:
                s["referenced_by"].add(f)

    # assign banks
    for s in scripts.values():
        ok = valid8 if s["kind"] == 8 else valid12
        found, how = set(), None
        for f in sorted(s["referenced_by"]):
            for level, cand in zip(("function", "owner", "class reach", "owner palette"), evidence_banks(f)):
                v = prefer_pal(f, {b for b in cand if ok(s, b)})
                if v:
                    # prefer banks whose name appears in the function name (e.g. Dixie_* vs Kiddy_*)
                    nm = fname.get(f, "").lower()
                    pick = {b for b in v if any(w in nm for w in name_words[b])}
                    found |= pick or v
                    how = how or level
                    break
        s["banks"], s["assigned_by"] = found, how

    # neighbours: unresolved scripts take a bank of the nearest resolved script before/after them in ROM
    order = sorted(scripts)
    for i, a in enumerate(order):
        s = scripts[a]
        if s["banks"]:
            continue
        ok = valid8 if s["kind"] == 8 else valid12
        for step in (-1, 1):
            j = i + step
            while 0 <= j < len(order) and not scripts[order[j]]["banks"] and abs(order[j] - a) < 0x200:
                j += step
            if 0 <= j < len(order) and abs(order[j] - a) < 0x200:
                v = {b for b in scripts[order[j]]["banks"] if ok(s, b)}
                if v:
                    s["banks"], s["assigned_by"] = v, "ROM neighbour %s" % hexa(order[j])
                    break

    # speed used for timing
    for s in scripts.values():
        sp = [c["speed"] for c in s["call_sites"] if c["speed"]]
        src = "call site"
        if not sp:
            sp = [x for f in s["referenced_by"] for x in fn_speeds.get(f, []) if x]
            src = "other script calls in the referencing functions"
        if sp:
            s["speed"] = collections.Counter(sp).most_common(1)[0][0]
            s["speed_source"] = src
        else:
            s["speed"], s["speed_source"] = DEFAULT_SPEED, "assumed (no constant speed found)"
        modes = {c["mode"] for c in s["call_sites"]}
        s["mode"] = "/".join(sorted(modes)) if modes else "unknown"

    # ---- palettes ---------------------------------------------------------------------------------
    pal_uses = collections.defaultdict(list)            # bank -> [{palette, function, how, address}]
    unassigned_pals = []

    def add_pal(f, addr, pal, how):
        if pal >= npals:
            return
        fb = [(a, b) for a, b in func_banks.get(f, []) if a < addr]
        ev = evidence_banks(f)
        near = {b for _, b in func_banks.get(f, [])} | ev[0] | ev[1] | ev[2]
        own_default = {b for b in near if defpal.get(b) == pal}
        if own_default:                 # the palette is the default of one of the function's banks
            targets = own_default
        elif fb:                        # else: the last bank stored / created before it (address order)
            targets = {fb[-1][1]}
        else:
            targets = ev[0] or ev[1] or ev[2]
            if len(targets) > 1:
                targets = {b for b in targets if defpal.get(b) == pal} or targets
        rec = {"palette": pal, "function": fname[f], "how": how, "address": hexa(addr)}
        if not targets:
            unassigned_pals.append(rec)
        for b in targets:
            pal_uses[b].append(rec)

    for f, lst in func_pals.items():
        for a, v, how in lst:
            add_pal(f, a, v, how)

    # final names: a bank with no class record of its own is named after the functions playing its scripts
    script_prefix = collections.defaultdict(collections.Counter)
    for s in scripts.values():
        for b in s["banks"]:
            for f in s["referenced_by"]:
                script_prefix[b][strip_digits(base_of(fname[f]))] += 1
    bank_name = name_banks(script_prefix)

    out = Ctx()
    # plain frame advances with a constant speed: tied to banks like palettes (function, owner, class reach)
    advances = collections.defaultdict(list)
    for callee, mode in ADVANCE.items():
        for f, e in code.calls(callee):
            sp = _s32(e.regs[1])
            if not sp:
                continue
            ev = evidence_banks(f)
            for b in ev[0] or ev[1] or ev[2]:
                advances[b].append({"function": fname[f], "address": hexa(e.addr), "call": callee,
                                    "speed": sp, "mode": mode})
    out.code, out.classes, out.users, out.bank_classes = code, classes, users, bank_classes
    out.advances = advances
    out.bank_name, out.scripts, out.pal_uses, out.unassigned_pals = bank_name, scripts, pal_uses, unassigned_pals
    return out


# =====================================================================================================
# rendering

def piece_layout(frame):
    """Pieces with absolute offsets from the sprite origin (unflipped)."""
    x = y = 0
    t = 0
    out = []
    for dx, dy, n, attr in frame["pieces"]:
        x += dx
        y += dy
        shape, size = (attr >> 2) & 3, attr & 3
        w, h = OAM_SIZES[shape, size]
        out.append({"dx": dx, "dy": dy, "x": x, "y": y, "w": w, "h": h, "shape": shape, "size": size,
                    "attr": attr, "tiles": n, "first_tile": t})
        t += n
    return out


def frame_indices(frame, layout, w, h, ox, oy):
    """4bpp colour indices on a w x h canvas with the sprite origin at (ox, oy). Each piece reads
    width*height/64 consecutive 4bpp tiles (1D mapping) from its first tile."""
    buf = bytearray(w * h)
    data = frame["tiles"]
    for p in layout:
        tw = p["w"] // 8
        for k in range(p["w"] * p["h"] // 64):
            off = 32 * (p["first_tile"] + k)
            if off + 32 > len(data):
                continue
            bx = ox + p["x"] + (k % tw) * 8
            by = oy + p["y"] + (k // tw) * 8
            for yy in range(8):
                row = (by + yy) * w + bx
                for xx in range(4):
                    b = data[off + yy * 4 + xx]
                    lo, hi = b & 15, b >> 4
                    if lo:
                        buf[row + 2 * xx] = lo
                    if hi:
                        buf[row + 2 * xx + 1] = hi
    return bytes(buf)


def make_p(Image, idx, w, h, pal):
    im = Image.frombytes("P", (w, h), idx)
    flat = []
    for c in pal:
        flat += list(c[:3])
    im.putpalette(flat + [0] * (768 - len(flat)))
    return im


ALPHA = bytes([0] + [255] * 255)


def to_rgba(im, w, h):
    """P image -> RGBA with colour 0 transparent."""
    rgba = im.convert("RGB").convert("RGBA")
    rgba.putalpha(_l_image(im.tobytes().translate(ALPHA), w, h))
    return rgba


def _l_image(data, w, h):
    from PIL import Image
    return Image.frombytes("L", (w, h), data)


def gif_delays(frames_game):
    """Game-frame counts -> GIF delays in ms (10 ms units, error diffusion, min 20 ms)."""
    out, acc, t = [], 0.0, 0
    for n in frames_game:
        acc += n * 1000.0 / GBA_FPS
        cs = max(2, int(round((acc - t) / 10.0)))
        out.append(cs * 10)
        t += cs * 10
    return out


def save_gif(path, ims, delays):
    if len(ims) == 1:
        ims[0].save(path, transparency=0)
        return
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=delays, loop=0, transparency=0,
                disposal=2, optimize=False)


def runs(seq):
    out = []
    for v in seq:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return out


def script_timeline(s, nframes=None):
    """Script -> [(frame or (anim, frame), game frames)] at its speed (one step = 256/speed game frames)."""
    sp = abs(s["speed"]) or DEFAULT_SPEED
    per = 256.0 / sp
    seq = s["frames"] if s["kind"] == 8 else list(zip(s["anims"], s["frames"]))
    if s["speed"] < 0:
        seq = seq[::-1]
    out, acc, t = [], 0.0, 0
    for v, n in runs(seq):
        acc += n * per
        g = max(1, int(round(acc - t)))
        t += g
        out.append((v, g))
    return out


def script_json(s):
    j = {"address": hexa(s["address"]), "format": "anim8" if s["kind"] == 8 else "multi12",
         "length": s["length"], "frames_ptr": hexa(s["frames_ptr"]), "frames": s["frames"]}
    if s["kind"] == 8:
        j["anim"] = s["anim"]
        j["runs"] = runs(s["frames"])
    else:
        j["anims_ptr"] = hexa(s["anims_ptr"])
        j["anims"] = s["anims"]
        j["runs"] = [[list(v), n] for v, n in runs(list(zip(s["anims"], s["frames"])))]
    j.update({"speed": s["speed"], "speed_source": s["speed_source"],
              "game_frames_per_step": round(256.0 / (abs(s["speed"]) or DEFAULT_SPEED), 3),
              "mode": s["mode"], "banks": sorted(s["banks"]), "bank_assigned_by": s["assigned_by"],
              "call_sites": s["call_sites"], "referenced_by": sorted(s["_refnames"])})
    return j


# =====================================================================================================
# main

def extract(ver, outdir, log=print):
    from PIL import Image
    os.makedirs(outdir, exist_ok=True)
    d = load(ver)
    ar = Archive(d)
    pb = PaletteBank(d, ar)
    npals = len(ar.types[0])
    pal_cache = {}

    def palette(i):
        if i not in pal_cache:
            try:
                pal_cache[i] = [(0, 0, 0, 0)] + [c + (255,) for c in pb.bg_palette(i)[1:16]]
            except Exception:
                pal_cache[i] = None
        return pal_cache[i]

    grey = [(0, 0, 0, 0)] + [(16 * i + 15,) * 3 + (255,) for i in range(1, 16)]

    # parse every bank
    banks, raws, errors = {}, {}, []
    for b, off in enumerate(ar.types[1]):
        try:
            raws[b] = decompress(d, off)
            banks[b] = parse_bank(raws[b])
        except Exception as e:
            errors.append({"bank": b, "error": str(e)})
            log("bank %d: parse error: %s" % (b, e))
    log("%s: %d banks parsed, %d errors" % (ver, len(banks), len(errors)))

    an = analyse(ver, d, ar, banks, {b: u16(r, 0) for b, r in raws.items()}, log)
    an.name_source = {}
    if ver != "us" and any(an.bank_name[b] == "unknown" for b in banks):
        # banks this version's code does not name: take the name of the US bank with identical data
        # (header palette id excluded: palette numbering differs between versions)
        try:
            du = load("us")
            aru = Archive(du)
            rawu, banku = {}, {}
            for b, off in enumerate(aru.types[1]):
                try:
                    rawu[b] = decompress(du, off)
                    banku[b] = parse_bank(rawu[b])
                except Exception:
                    pass
            anu = analyse("us", du, aru, banku, {b: u16(r, 0) for b, r in rawu.items()}, log)
            by_data = {}
            for b, r in rawu.items():
                by_data.setdefault(r[2:], b)
            for b in banks:
                if an.bank_name[b] == "unknown":
                    ub = by_data.get(raws[b][2:])
                    if ub is not None and anu.bank_name[ub] != "unknown":
                        an.bank_name[b] = anu.bank_name[ub]
                        an.name_source[b] = "name of US bank %d (identical data)" % ub
        except Exception as e:
            log("US name lookup failed: %s" % e)
    for s in an.scripts.values():
        s["_refnames"] = {an.code.name_of[f] for f in s["referenced_by"]}
    by_bank_anim = collections.defaultdict(list)
    multi_by_bank = collections.defaultdict(list)
    for a in sorted(an.scripts):
        s = an.scripts[a]
        for b in s["banks"]:
            if s["kind"] == 8:
                by_bank_anim[(b, s["anim"])].append(s)
            else:
                multi_by_bank[b].append(s)
    log("%s: %d scripts found (%d tied to banks)" % (ver, len(an.scripts),
                                                     sum(1 for s in an.scripts.values() if s["banks"])))

    counts = collections.Counter()
    top = []
    for b in range(len(ar.types[1])):
        if b not in banks:
            continue
        try:
            entry = render_bank(ver, d, ar, b, banks[b], raws[b], an, by_bank_anim, multi_by_bank, palette, grey,
                                npals, outdir, Image, counts)
            top.append(entry)
        except Exception as e:
            errors.append({"bank": b, "error": "%s: %s" % (type(e).__name__, e)})
            log("bank %d: %s" % (b, traceback.format_exc()))

    unassigned = [script_json(s) for a, s in sorted(an.scripts.items()) if not s["banks"]]
    index = {
        "version": ver, "kind": KIND,
        "source": "archive type 1 (animation banks); palettes archive type 0",
        "counts": {"banks": len(top), "animations": counts["anims"], "frames": counts["frames"],
                   "png": counts["png"], "gif": counts["gif"], "scripts": len(an.scripts),
                   "scripts_tied_to_banks": len(an.scripts) - len(unassigned),
                   "animations_timed_by_script": counts["timed"],
                   "animations_timed_by_advance_speed": counts["timed_advance"],
                   "animations_fixed_delay": counts["anims"] - counts["timed"] - counts["timed_advance"],
                   "alternate_palette_renders": counts["altpal"], "errors": len(errors)},
        "timing": {
            "script_format": "{u16 anim, s16 length, u8 *frames} (AnimChannel_SetScript / SetScriptKeepTime); "
                             "{s16 length, s16 length, u8 *frames, u8 *anims} (AnimChannel_PlayScript / "
                             "PlayScriptLooped)",
            "step_duration": "256 / speed game frames (speed = 3rd argument of the call, times channel +0x10 "
                             "/ 0x100, default 0x100); GBA frame = 1/59.7275 s",
            "advance": "animations with no script but whose bank's code advances frames at a constant speed "
                       "(AnimChannel_Advance*, Sprite_AdvanceFrame*: frame 8.8 += speed per game frame): frames "
                       "in order at that speed (ping-pong if that is the mode)",
            "fallback": "animations with neither: %d game frames per frame (%.1f ms), in frame order"
                        % (FALLBACK_FRAMES, FALLBACK_FRAMES * 1000 / GBA_FPS),
            "gif_min_delay": "GIF delays are rounded to 10 ms with error diffusion and at least 20 ms",
        },
        "flip": "pieces carry no flip bits; the whole sprite is flipped (sprite flags bit 0 = H, bit 1 = V): "
                "Sprite_BuildOam mirrors piece offsets (x -= dx; OBJ x = x - piece width) and sets OBJ attr1 "
                "bit 12/13. Frames are exported unflipped (facing as stored).",
        "banks": top,
        "unassigned_scripts": unassigned,
        "unassigned_palette_uses": an.unassigned_pals,
        "errors": errors,
    }
    with open(os.path.join(outdir, "index.json"), "w") as f:
        json.dump(index, f, indent=1)
    summary = dict(index["counts"])
    log("%s: %s" % (ver, summary))
    return summary


def render_bank(ver, d, ar, b, anims, raw, an, by_bank_anim, multi_by_bank, palette, grey, npals, outdir, Image,
                counts):
    name = an.bank_name[b]
    folder = "bank_%03d_%s" % (b, safe(name))
    bdir = os.path.join(outdir, folder)
    os.makedirs(bdir, exist_ok=True)
    off = ar.types[1][b]
    hdr = u32(d, off)
    default_pal = u16(raw, 0)

    # palettes: default + alternates used by the code for this bank
    uses = an.pal_uses.get(b, [])
    alt = []
    for u in uses:
        p = u["palette"]
        if p != default_pal and p not in alt and p < npals and palette(p):
            alt.append(p)
    main_pal = default_pal if default_pal < npals and palette(default_pal) else None
    if main_pal is None and alt:
        main_pal = alt.pop(0)
    pal = palette(main_pal) if main_pal is not None else grey

    anim_entries = []
    for ai, frames in enumerate(anims):
        adir = os.path.join(bdir, "anim_%02d" % ai)
        os.makedirs(adir, exist_ok=True)
        layouts = [piece_layout(f) for f in frames]
        boxes = [(p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"]) for lay in layouts for p in lay]
        if boxes:
            x0, y0 = min(x[0] for x in boxes), min(x[1] for x in boxes)
            x1, y1 = max(x[2] for x in boxes), max(x[3] for x in boxes)
        else:
            x0 = y0 = 0
            x1 = y1 = 1
        w, h, ox, oy = x1 - x0, y1 - y0, -x0, -y0
        idxs = [frame_indices(f, lay, w, h, ox, oy) for f, lay in zip(frames, layouts)]
        frame_json = []
        for fi, (f, lay, ix) in enumerate(zip(frames, layouts, idxs)):
            im = make_p(Image, ix, w, h, pal)
            to_rgba(im, w, h).save(os.path.join(adir, "frame_%02d.png" % fi))
            counts["png"] += 1
            fb = [(p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"]) for p in lay]
            frame_json.append({
                "index": fi, "file": "frame_%02d.png" % fi, "pieces": lay,
                "tiles": len(f["tiles"]) // 32, "tile_bytes": len(f["tiles"]),
                "graphics_present": len(f["tiles"]) >= 32 * sum(p["tiles"] for p in lay),
                "bbox": [min(x[0] for x in fb), min(x[1] for x in fb), max(x[2] for x in fb),
                         max(x[3] for x in fb)] if fb else None})
        counts["frames"] += len(frames)
        counts["anims"] += 1

        def sheet(p):
            sh = Image.new("RGBA", (max(1, (w + 1) * len(idxs) - 1), h), (0, 0, 0, 0))
            for k, ix in enumerate(idxs):
                sh.paste(to_rgba(make_p(Image, ix, w, h, p), w, h), (k * (w + 1), 0))
            return sh

        if idxs:
            sheet(pal).save(os.path.join(adir, "sheet.png"))
            counts["png"] += 1

        # timing
        scr = by_bank_anim.get((b, ai), [])
        gifs = []
        if scr and idxs:
            main = max(scr, key=lambda s: (len(s["call_sites"]), len(s["referenced_by"]), -s["address"]))
            ordered = [main] + [s for s in scr if s is not main]
            for k, s in enumerate(ordered):
                tl = [(v, g) for v, g in script_timeline(s) if v < len(idxs)]
                if not tl:
                    continue
                fname = "anim.gif" if k == 0 else "script_%08X.gif" % s["address"]
                delays = gif_delays([g for _, g in tl])
                save_gif(os.path.join(adir, fname), [make_p(Image, idxs[v], w, h, pal) for v, _ in tl], delays)
                counts["gif"] += 1
                gifs.append({"file": fname, "script": hexa(s["address"]), "speed": s["speed"],
                             "speed_source": s["speed_source"], "frames": [v for v, _ in tl],
                             "game_frames": [g for _, g in tl], "delays_ms": delays})
            counts["timed"] += 1
        if idxs and not gifs:
            adv = an.advances.get(b, [])
            seq = list(range(len(idxs)))
            if adv:
                sp = collections.Counter(abs(x["speed"]) for x in adv).most_common(1)[0][0]
                modes = sorted({x["mode"] for x in adv if abs(x["speed"]) == sp})
                if "pingpong" in modes and len(seq) > 2:
                    seq = seq + seq[-2:0:-1]
                gf, acc, t = [], 0.0, 0
                for _ in seq:
                    acc += 256.0 / sp
                    g = max(1, int(round(acc - t)))
                    t += g
                    gf.append(g)
                note = ("no script for this animation; frames in order at the constant frame-advance speed 0x%X "
                        "(%.2f game frames per frame) used by the bank's code (%s); which animation that code "
                        "plays is not tracked" % (sp, 256.0 / sp, ", ".join(sorted({x["function"] for x in adv
                                                                                   if abs(x["speed"]) == sp})[:4])))
                counts["timed_advance"] += 1
            else:
                gf = [FALLBACK_FRAMES] * len(seq)
                note = "no script or frame-advance speed known: fixed delay, frames in order"
            delays = gif_delays(gf)
            save_gif(os.path.join(adir, "anim.gif"), [make_p(Image, idxs[v], w, h, pal) for v in seq], delays)
            counts["gif"] += 1
            gifs.append({"file": "anim.gif", "script": None, "frames": seq, "game_frames": gf, "delays_ms": delays,
                         "advance_calls": [x for x in adv][:20], "note": note})
        # alternate palettes
        alt_files = []
        for p in alt:
            pp = palette(p)
            if not idxs:
                break
            sheet(pp).save(os.path.join(adir, "sheet_pal%03d.png" % p))
            g0 = gifs[0]
            save_gif(os.path.join(adir, "anim_pal%03d.gif" % p), [make_p(Image, idxs[v], w, h, pp)
                                                                  for v in g0["frames"]], g0["delays_ms"])
            counts["png"] += 1
            counts["gif"] += 1
            counts["altpal"] += 1
            alt_files.append({"palette": p, "sheet": "sheet_pal%03d.png" % p, "gif": "anim_pal%03d.gif" % p})

        aj = {"bank": b, "anim": ai, "frame_count": len(frames), "canvas": {"w": w, "h": h},
              "origin": {"x": ox, "y": oy},
              "origin_note": "sprite origin (actor position) inside the canvas; piece x/y are relative to it",
              "palette": main_pal, "frames": frame_json, "sheet": "sheet.png" if idxs else None,
              "gifs": gifs, "alternate_palettes": alt_files,
              "scripts": [script_json(s) for s in scr]}
        with open(os.path.join(adir, "index.json"), "w") as f:
            json.dump(aj, f, indent=1)
        anim_entries.append({"index": ai, "folder": "anim_%02d" % ai, "frames": len(frames),
                             "canvas": [w, h], "origin": [ox, oy],
                             "scripts": [hexa(s["address"]) for s in scr],
                             "timing": "script" if any(g["script"] for g in gifs) else
                             ("frame-advance speed" if gifs and gifs[0].get("advance_calls") else "fixed delay")})

    # multi-animation scripts: one GIF each at bank level
    multi = []
    for s in multi_by_bank.get(b, []):
        try:
            tl = script_timeline(s)
            parts = {}
            for (a_, f_), _ in tl:
                parts[(a_, f_)] = anims[a_][f_]
            lays = {k: piece_layout(v) for k, v in parts.items()}
            boxes = [(p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"]) for lay in lays.values() for p in lay]
            if not boxes:
                continue
            x0, y0 = min(x[0] for x in boxes), min(x[1] for x in boxes)
            w, h = max(x[2] for x in boxes) - x0, max(x[3] for x in boxes) - y0
            ims = [make_p(Image, frame_indices(parts[k], lays[k], w, h, -x0, -y0), w, h, pal) for k, _ in tl]
            fn = "script_%08X.gif" % s["address"]
            delays = gif_delays([g for _, g in tl])
            save_gif(os.path.join(bdir, fn), ims, delays)
            counts["gif"] += 1
            j = script_json(s)
            j.update({"gif": fn, "canvas": [w, h], "origin": [-x0, -y0], "delays_ms": delays})
            multi.append(j)
        except Exception as e:
            multi.append({"address": hexa(s["address"]), "error": str(e)})

    classes = [{"id": c["id"], "name": c["name"], "us_class": c["us_class"],
                "init": c["cb_names"][0], "via": "class record +4" if c["bank"] == b else "Init/code stores"}
               for c in an.bank_classes.get(b, [])]
    entry = {
        "id": b, "name": name, "name_source": an.name_source.get(b, "this version's code / class table"),
        "folder": folder,
        "archive": {"type": 1, "index": b, "offset": hexa(ROM_BASE + off), "method": "0x%02X" % (hdr & 0xF0),
                    "unpacked_size": len(raw)},
        "header": {"default_palette": default_pal, "anim_count": raw[2], "byte3": raw[3],
                   "obj_vram_tiles": u16(raw, 4)},
        "classes": classes,
        "code_users": an.users.get(b, []),
        "palettes": {"used_for_render": main_pal, "default": default_pal, "alternates": alt,
                     "code_uses": uses},
        "animations": len(anims), "frames": sum(len(x) for x in anims),
        "timed_animations": sum(1 for e in anim_entries if e["timing"] == "script"),
        "multi_scripts": len(multi),
    }
    if all(len(fr) == 1 and not fr[0]["tiles"] for fr in anims) and anims:
        entry["note"] = "no graphics in the bank (tiles are drawn at run time, e.g. text sprites)"
    bj = dict(entry)
    bj["animation_list"] = anim_entries
    bj["multi_scripts"] = multi
    with open(os.path.join(bdir, "index.json"), "w") as f:
        json.dump(bj, f, indent=1)
    return entry


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ver", choices=["us", "eu", "jp", "e3"])
    ap.add_argument("-o", "--outdir")
    a = ap.parse_args()
    out = a.outdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extracted", a.ver, KIND)
    print(json.dumps(extract(a.ver, out, print), indent=1))


if __name__ == "__main__":
    main()
