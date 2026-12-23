#!/usr/bin/env python3
"""Extract background graphics: rooms, tile sets, metatile sets, BG tile animations,
world-map path data, frontend screens, fonts and the Swanky's Dash mode-4 floor.

Output (outdir = <root>/<ver>/backgrounds/):
  rooms/        <rec>_<name>_L<n>.png per BG layer, <rec>_<name>.png composite, index.json
  tilesets/     chars_<id>.png (type 4, 16 tiles per row, in the palette of a room that uses it)
  metatiles/    fours_<id>.png (type 2, assembled 3x3-tile metatiles, 16 per row)
  tile_anims/   <set>/ entry GIFs + frame strips, a room-area GIF; index.json with timing
  mapdata/      type-7 path/node data as JSON, plus overlays on the rooms that load it
  unused/       maps and tiles that no level record uses
  frontend/     gFrontendScreens table + a copy of each screen's background
  fonts/        glyph sheets (gFontTable) and char-map previews
  swanky_dash/  type-9 256x256 8bpp floor textures and the projected mode-4 floor

Usage: extract_backgrounds.py <ver> [-o outdir]

Rendering reuses tools/render_bg.py (PaletteBank, parse_fours, the layer/composite rules).
Layers are drawn with a numpy version of render_bg.render_layer (same output, ~50x faster);
without numpy it falls back to render_bg.render_layer.
"""
import argparse
import json
import math
import os
import shutil
import struct
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, "..", "tools")):
    if os.path.exists(os.path.join(_p, "render_bg.py")) and _p not in sys.path:
        sys.path.insert(0, _p)
        break

from PIL import Image, ImageDraw  # noqa: E402

from common import ROM_BASE, cstr, is_rom_ptr, load, u16, u32  # noqa: E402
from decompress import Archive  # noqa: E402
from levels import REC_SIZE, find_table  # noqa: E402
import render_bg  # noqa: E402
from render_bg import PaletteBank, gray_palette, parse_fours  # noqa: E402
from symbols import read_syms  # noqa: E402

try:
    import numpy as np
except ImportError:      # pragma: no cover
    np = None

KIND = "backgrounds"
LAYER_OFFS = (0x4C, 0x60, 0x74, 0x88)
FPS = 60


def safe_name(s):
    return "".join(c if c.isalnum() else "_" for c in s).strip("_") or "unnamed"


def wjson(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


# ---------------------------------------------------------------------------
# fast layer rendering (same rules as render_bg.render_layer)


class Chars:
    """4bpp tiles as an (N, 8, 8) index array; copy-on-write patching for tile animations."""

    def __init__(self, data):
        self.raw = data
        n = len(data) // 32
        a = np.frombuffer(data[:n * 32], np.uint8).reshape(n, 8, 4)
        t = np.empty((n, 8, 8), np.uint8)
        t[:, :, 0::2] = a & 15
        t[:, :, 1::2] = a >> 4
        self.tiles = t

    def patched(self, patches):
        """patches: {tile index: 32 bytes}. Returns a new Chars-like object."""
        c = Chars.__new__(Chars)
        c.raw = self.raw
        c.tiles = self.tiles.copy()
        for t, b in patches.items():
            if 0 <= t < len(c.tiles):
                a = np.frombuffer(b, np.uint8).reshape(8, 4)
                c.tiles[t, :, 0::2] = a & 15
                c.tiles[t, :, 1::2] = a >> 4
        return c


class LayerCells:
    """Per 8x8 cell: tile, hflip, vflip, bank, valid. Built from fours + map."""

    def __init__(self, F, M):
        metas, wide, bytemap = parse_fours(F)
        self.nmeta, self.wide, self.bytemap = len(metas), wide, bytemap
        self.w, self.h = u16(M, 0), u16(M, 2)
        nm = max(1, len(metas))
        mt = np.zeros((nm, 9), np.int32)
        mh = np.zeros((nm, 9), bool)
        mv = np.zeros((nm, 9), bool)
        mb = np.zeros((nm, 9), np.int32)
        for m, row in enumerate(metas):
            for k, e in enumerate(row):
                if wide:
                    t, a = e
                    mt[m, k], mh[m, k], mv[m, k], mb[m, k] = t, a & 4, a & 8, a >> 4
                else:
                    mt[m, k], mh[m, k], mv[m, k], mb[m, k] = e & 0x3FF, e & 0x400, e & 0x800, e >> 12
        self.metas = (mt, mh, mv, mb)
        n = self.w * self.h
        if bytemap:
            idx = np.frombuffer(M[4:4 + n], np.uint8).astype(np.int32)
        else:
            idx = np.frombuffer(M[4:4 + 2 * n], "<u2").astype(np.int32)
        if len(idx) < n:
            idx = np.concatenate([idx, np.full(n - len(idx), 0x7FFFFFFF, np.int32)])
        idx = idx.reshape(self.h, self.w)
        valid_m = idx < len(metas)
        mi = np.where(valid_m, idx, 0)

        def expand(arr):
            x = arr[mi].reshape(self.h, self.w, 3, 3)
            return x.transpose(0, 2, 1, 3).reshape(self.h * 3, self.w * 3)
        self.tile = expand(mt)
        self.hf = expand(mh)
        self.vf = expand(mv)
        self.bank = expand(mb)
        self.valid = np.repeat(np.repeat(valid_m, 3, 0), 3, 1)
        self.meta_idx = idx

    def index_image(self, chars, y0=0, x0=0, ch=None, cw=None):
        """Colour-index image (uint16; 0xFFFF = transparent) of a cell window."""
        ch = self.tile.shape[0] - y0 if ch is None else ch
        cw = self.tile.shape[1] - x0 if cw is None else cw
        sl = (slice(y0, y0 + ch), slice(x0, x0 + cw))
        tile, hf, vf, bank = self.tile[sl], self.hf[sl], self.vf[sl], self.bank[sl]
        nt = len(chars.tiles)
        ok = self.valid[sl] & (tile < nt)
        T = chars.tiles[np.where(ok, tile, 0)] if nt else np.zeros(tile.shape + (8, 8), np.uint8)
        T = np.where(hf[..., None, None], T[..., :, ::-1], T)
        T = np.where(vf[..., None, None], T[..., ::-1, :], T)
        col = T.astype(np.uint16) + (bank.astype(np.uint16) * 16)[..., None, None]
        col = np.where((T == 0) | ~ok[..., None, None], np.uint16(0xFFFF), col)
        h, w = tile.shape
        return col.transpose(0, 2, 1, 3).reshape(h * 8, w * 8)


def pal_array(pal):
    return np.array(pal, np.uint8).reshape(256, 3)


def index_to_rgba(ix, pal):
    P = pal_array(pal)
    out = np.zeros(ix.shape + (4,), np.uint8)
    m = ix != 0xFFFF
    out[m, :3] = P[ix[m] & 0xFF]
    out[m, 3] = 255
    return Image.fromarray(out, "RGBA")


def save_indexed(ix, pal, path):
    """Palette PNG (the GBA colour indices are kept); 0xFFFF -> index 0, written as transparent."""
    img = p_image(np.where(ix == 0xFFFF, 0, ix), pal)
    img.save(path, transparency=0)


def wrap_period(size):
    """A 264-px layer (11 metatiles = 33 tiles) lives in a 256-px hardware BG: column/row 33 lands on 0."""
    return 256 if size == 264 else size


def composite_index(layers, shape, wrap=False):
    """layers: [((priority, n), index image[, layer flags])], drawn back to front like the GBA does
    (higher priority value behind; same priority: higher BG number behind). render_bg.render_record
    only orders by n.
    wrap: repeat layers that are at most 2/3 of the composite in a direction (BG maps wrap); not
    vertically for layers with flag 0x40 (scroll set by the room effect: parallax backdrops)."""
    H, W = shape
    out = np.zeros((H, W), np.uint16)   # colour 0 = backdrop
    for item in sorted(layers, key=lambda x: x[0], reverse=True):
        ix = item[1]
        flags = item[2] if len(item) > 2 else 0
        h, w = ix.shape
        if wrap and h and w:
            ry = h * 3 <= H * 2 and not flags & 0x40
            rx = w * 3 <= W * 2
            if ry or rx:
                ph = wrap_period(h) if ry else h
                pw = wrap_period(w) if rx else w
                ix = ix[:ph, :pw]
                ix = np.tile(ix, (-(-H // ph) if ry else 1, -(-W // pw) if rx else 1))[:H, :W]
                h, w = ix.shape
        sub = out[:h, :w]
        m = ix != 0xFFFF
        sub[m] = ix[m]
    return out


# Layer scroll (layer block +0x0A/+0x0C/+0x10 -> gBackground layer +0x30/+0x34/+0x38). Camera_Update (US
# 0x08000510) sets each layer's scroll every frame to
#   x = (camera_x * ratio >> 8) + xoff + (layer +0x3C >> 8),  y = (camera_y * ratio >> 8) + yoff + (layer +0x40 >> 8)
# (camera in pixels; ratio 8.8, 0x100 = moves with the level, 0 = fixed to the screen; +0x3C/+0x40 are offsets set
# by room effects, 0 here). The camera is clamped to [0, room - screen], room = layer 0 map size (gBackground
# +0xC/+0x10), and follows the player at screen (120, 80).
SCREEN_W, SCREEN_H, VIEW_X, VIEW_Y = 240, 160, 120, 80
# How composites place parallax layers (no single still image matches every camera position):
#   "anchor": native scale, repeated, phase = what the screen shows with the camera at the room's top-left
#             (layer pixel = world pixel + offset); exact there and for every layer that moves with the level;
#   "view":   each pixel shows what the screen shows there with the camera centred on it (clamped to the room):
#             exact per point, but a layer with ratio r is stretched by 0x100/r across the room;
#   "tile":   the old placement (no offsets; small layers repeated at native scale).
PARALLAX_MODES = ("anchor", "view", "tile")
PARALLAX = "anchor"


def layer_scroll(d, rec, n):
    """(ratio, xoff, yoff) of layer block n of the record at file offset rec."""
    b = rec + LAYER_OFFS[n]
    return u16(d, b + 0xA), struct.unpack_from("<i", d, b + 0xC)[0], struct.unpack_from("<i", d, b + 0x10)[0]


def scroll_axis(size, room, screen, view, ratio, off, period, mode):
    """Layer coordinate drawn at each world coordinate 0..size-1."""
    w = np.arange(size, dtype=np.int64)
    if mode == "view":
        cam = np.clip(w - view, 0, max(0, room - screen))
        return (w - cam + ((cam * ratio) >> 8) + off) % period
    return (w + off) % period          # anchor: camera at 0 -> scroll = offset


def place_scrolled(ix, shape, room, scroll, mode):
    """Resample a layer image into world space (see PARALLAX). BG maps wrap, so the layer repeats with
    wrap_period (BgLayer_StreamColumns/Rows wrap the map index)."""
    H, W = shape
    h, w = ix.shape
    ratio, xo, yo = scroll
    lx = scroll_axis(W, room[1], SCREEN_W, VIEW_X, ratio, xo, wrap_period(w), mode)
    ly = scroll_axis(H, room[0], SCREEN_H, VIEW_Y, ratio, yo, wrap_period(h), mode)
    return ix[np.ix_(ly, lx)]


def composite_scrolled(layers, shape, room, mode=None):
    """layers: [((priority, n), index image, layer flags, (ratio, xoff, yoff))]. Layers whose scroll registers
    the room effect writes (flag 0x40, Background_Update skips them) keep the plain composite_index placement;
    the others are placed with place_scrolled."""
    mode = mode or PARALLAX
    if mode == "tile":
        return composite_index([x[:3] for x in layers], shape, wrap=True)
    plain = []
    for key, ix, flags, scroll in layers:
        if flags & 0x40:
            plain.append((key, ix[:shape[0], :shape[1]], flags))
        else:
            plain.append((key, place_scrolled(ix, shape, room, scroll, mode), 0))
    return composite_index(plain, shape, wrap=True)


def p_image(ix, pal):
    img = Image.fromarray((ix & 0xFF).astype(np.uint8), "P")
    flat = []
    for c in pal:
        flat += list(c)
    img.putpalette(flat)
    return img


# ---------------------------------------------------------------------------
# context


class Ctx:
    def __init__(self, ver, log):
        self.ver, self.log = ver, log
        self.d = load(ver)
        self.ar = Archive(self.d)
        self.pals = PaletteBank(self.d, self.ar)
        self.syms = {}
        self.symlist = sorted((a, n) for a, n, c in read_syms(ver))
        for a, n, c in read_syms(ver):
            self.syms.setdefault(n, a)
        s, e = find_table(self.d)
        self.tab = s
        self.nrec = (e - s) // REC_SIZE
        self._cache = {}

    def rec(self, i):
        return self.tab + i * REC_SIZE

    def name(self, i):
        return cstr(self.d, u32(self.d, self.rec(i) + 4) - ROM_BASE)

    def fname(self, i):
        return "%03d_%s" % (i, safe_name(self.name(i)))

    def layers(self, i):
        r = self.rec(i)
        out = []
        for n, L in enumerate(LAYER_OFFS):
            fid, cid, mid, x6 = (u16(self.d, r + L + k) for k in (0, 2, 4, 6))
            if fid != 0xFFFF and not x6 & 0x200:
                out.append((n, fid, cid, mid, x6))
        return out

    def prio(self, i, n):
        """Layer block +0x08 (u8): BG priority (LoadBackground -> Background_Init -> gBackground layer +0x2D)."""
        return self.d[self.rec(i) + LAYER_OFFS[n] + 8]

    def palette(self, palid):
        if palid == 0xFFFF:
            return gray_palette(), False
        try:
            return self.pals.bg_palette(palid), True
        except Exception:
            return gray_palette(), False

    def load(self, t, i):
        k = (t, i)
        if k not in self._cache:
            self._cache[k] = self.ar.load(t, i)
        return self._cache[k]

    def chars(self, cid):
        k = ("C", cid)
        if k not in self._cache:
            self._cache[k] = Chars(self.load(4, cid))
        return self._cache[k]

    def cells(self, fid, mid):
        k = ("L", fid, mid)
        if k not in self._cache:
            self._cache[k] = LayerCells(self.load(2, fid), self.load(3, mid))
        return self._cache[k]

    def func_range(self, name):
        a = self.syms.get(name)
        if a is None:
            return None
        nxt = [x for x, n in self.symlist if x > a]
        return a, (min(nxt) if nxt else a + 0x200)


# ---------------------------------------------------------------------------
# Thumb helpers (just enough to read immediates around calls)


def bl_target(d, off):
    h1, h2 = u16(d, off), u16(d, off + 2)
    if (h1 & 0xF800) == 0xF000 and (h2 & 0xF800) == 0xF800:
        hi = h1 & 0x7FF
        if hi & 0x400:
            hi -= 0x800
        return ROM_BASE + off + 4 + (hi << 12) + ((h2 & 0x7FF) << 1)
    return None


def advance_calls(c, func, callee):
    """[(r0, r1, r2)] immediates set by movs before each BL callee inside func (None = not an immediate)."""
    rng = c.func_range(func)
    tgt = c.syms.get(callee)
    if rng is None or tgt is None:
        return []
    a, b = rng[0] - ROM_BASE, rng[1] - ROM_BASE
    regs = {}
    out = []
    p = a
    while p < b:
        h = u16(c.d, p)
        t = bl_target(c.d, p)
        if t is not None:
            if t == tgt:
                out.append((regs.get(0), regs.get(1), regs.get(2)))
            regs = {}
            p += 4
            continue
        if h >> 11 == 4:                 # movs rd, #imm
            regs[(h >> 8) & 7] = h & 0xFF
        elif (h >> 11) == 0 and (h & 7) in regs:      # lsls rd, rm, #imm (rd == rm)
            rd, rm, sh = h & 7, (h >> 3) & 7, (h >> 6) & 31
            if rd == rm and regs[rd] is not None:
                regs[rd] <<= sh
        else:
            rd = None
            if h >> 11 in (9,):          # ldr rd, [pc, #]
                rd = (h >> 8) & 7
            elif (h & 0xFFC0) == 0x1C00 or (h >> 13) == 0 or (h >> 10) == 0x11:
                rd = h & 7
            if rd is not None:
                regs[rd] = None
        p += 2
    return out


# ---------------------------------------------------------------------------
# BG tile animation sets


SHAPE_NAMES = {  # fallback names by shape when this version's .sym has no symbol at the set
    (16, 9, 8): "gSnowTileAnim", (16, 9, 16): "gWorldMapTileAnim", (4, 9, 16): "gUnusedTileAnim",
    (8, 1, 4): "gKonveyorTileAnim", (7, 4, 8): "gRipcurlReefTileAnim",
}
# Which code registers/advances each set (US names; same functions in every version):
#   layer: BgTileAnim_Register(set, layer) in the init routine
#   advancers: functions calling BgTileAnim_Advance(entry, speed 8.8 per call, layer) once per frame
#   seeds: rooms the init routine runs for (RoomFx_Init cases); rooms that use the same chars on any
#          layer get the animation too (e.g. Funky's Cobra Track rooms use the world-map water on BG2)
SET_INFO = {
    "gSnowTileAnim": dict(layer=1, init="RoomFxSnow_Init", advancers=["RoomFxSnow_AnimateBg1Tiles"],
                          seed=lambda c, i: u32(c.d, c.rec(i) + 0x14) & 0x40 and c.name(i).find("BR") != 0),
    "gWorldMapTileAnim": dict(layer=3, init="RoomFxWorldMap_Init / FunkyGame_InitBgTileAnims (layer 2)",
                              advancers=["RoomFxWorldMap_AnimateTiles", "FunkyGame_AdvanceBgTileAnims"],
                              init_pos="entry i starts at position i << 4 (RoomFxWorldMap_Init)",
                              seed=lambda c, i: u32(c.d, c.rec(i) + 0x14) & 0x10),
    "gRipcurlReefTileAnim": dict(layer=3, init="RoomFxRipcurlReef_Init", advancers=["RoomFxRipcurlReef_VBlank"],
                                 seed=lambda c, i: c.name(i) == "Ripcurl Reef"),
    "gKonveyorTileAnim": dict(layer=3, init="RoomFx_Init (Konveyor case)", advancers=["RoomFxKonveyor_VBlank"],
                              seed=lambda c, i: c.name(i) in ("Konveyor Rope Klash", "Koindozer Klamber"),
                              variable="speed = s16 gLevelState+0x50 (entries 0-3) / +0x52 (entries 4-7), "
                                       "set by the conveyor actors; 0x40 used for the GIFs"),
    "gUnusedTileAnim": dict(layer=None, init="none (unreferenced)", advancers=[], seed=lambda c, i: False),
}


def find_tile_anim_sets(c):
    """Structural scan of the code/data area before the archive for BgTileAnim sets:
    {u32 n, ptr entry[n]} with entry[0] right after the pointer array, each entry
    {u16 tile, u8 tiles, u8 frames, ptr frame[frames]} with frame[0] right after it."""
    d = c.d

    def entry_ok(e):
        if e < 0 or e + 8 > len(d):
            return False
        nt, nf = d[e + 2], d[e + 3]
        return 1 <= nt <= 64 and 1 <= nf <= 64 and u32(d, e + 4) == ROM_BASE + e + 4 + 4 * nf

    out = []
    for o in range(0, c.ar.dir, 4):
        n = u32(d, o)
        if not 1 <= n <= 64 or u32(d, o + 4) != ROM_BASE + o + 4 + 4 * n:
            continue
        if all(entry_ok(u32(d, o + 4 + 4 * i) - ROM_BASE) for i in range(n)):
            ents = []
            for i in range(n):
                e = u32(d, o + 4 + 4 * i) - ROM_BASE
                t, nt, nf = u16(d, e), d[e + 2], d[e + 3]
                frames = [bytes(d[u32(d, e + 4 + 4 * k) - ROM_BASE:u32(d, e + 4 + 4 * k) - ROM_BASE + 32 * nt])
                          for k in range(nf)]
                ents.append(dict(tile=t, tiles=nt, frames=frames, addr=ROM_BASE + e))
            byaddr = {a: n_ for a, n_ in c.symlist}
            name = byaddr.get(ROM_BASE + o)
            if not name or "TileAnim" not in name:
                shapes = sorted(set((e["tiles"], len(e["frames"])) for e in ents))
                key = (n,) + shapes[0] if len(shapes) == 1 else (n, 4, 8)
                name = SHAPE_NAMES.get(key, "TileAnim_%08X" % (ROM_BASE + o))
            out.append(dict(name=name, addr=ROM_BASE + o, entries=ents))
    return out


def set_speeds(c, s):
    """Per-entry speed (8.8 frames per tick) decoded from the advancing functions."""
    info = SET_INFO.get(s["name"], {})
    per_func = {}
    for f in info.get("advancers", []):
        calls = advance_calls(c, f, "BgTileAnim_Advance")
        if calls:
            per_func[f] = [dict(entry=r0, speed=r1, layer=r2) for r0, r1, r2 in calls]
    speeds = [None] * len(s["entries"])
    for f, calls in per_func.items():
        for k in calls:
            if k["entry"] is not None and k["entry"] < len(speeds) and speeds[k["entry"]] is None:
                speeds[k["entry"]] = k["speed"]
    return speeds, per_func


def simulate(nframes, speeds, init, ticks):
    """Yield (tick, state tuple) whenever the state changes; BgTileAnim_Advance semantics."""
    pos = list(init)
    states = []
    for t in range(ticks):
        st = tuple(p >> 8 for p in pos)
        if t % 2 == 0 and (not states or states[-1][1] != st):   # sampled at 30 Hz (GIF delays are 1/100 s)
            states.append((t, st))
        for i, sp in enumerate(speeds):
            pos[i] = (pos[i] + sp) % (nframes[i] << 8)
    return states


def gif_durations(starts, total):
    """Tick boundaries -> GIF durations in ms (10 ms units, cumulative rounding)."""
    bounds = list(starts) + [total]
    cs = [round(b * 100 / FPS) for b in bounds]
    return [max(2, cs[i + 1] - cs[i]) * 10 for i in range(len(starts))]


def anim_period(nframes, speeds, cap):
    per = 1
    for n, sp in zip(nframes, speeds):
        if sp <= 0:
            continue
        p = (n * 256) // math.gcd(n * 256, sp)       # ticks until this entry repeats
        per = per * p // math.gcd(per, p)
        if per > cap:
            return cap
    return per


# ---------------------------------------------------------------------------
# extraction parts


def tile_banks(c, users, ntiles):
    """Palette bank per tile, from the metatiles of the layers that use the chars."""
    banks = np.full(ntiles, -1, np.int32)
    for (room, n, fid, cid, mid) in users:
        try:
            cl = c.cells(fid, mid)
        except Exception:
            continue
        mt, mh, mv, mb = cl.metas
        t = mt.ravel()
        b = mb.ravel()
        ok = (t < ntiles) & (banks[np.minimum(t, ntiles - 1)] < 0) if ntiles else t < 0
        banks[t[ok]] = b[ok]
    if (banks >= 0).any():
        vals, cnt = np.unique(banks[banks >= 0], return_counts=True)
        banks[banks < 0] = vals[cnt.argmax()]
    else:
        banks[:] = 0
    return banks


def sheet_from_tiles(tiles, banks, pal, per_row=16, scale=1, bg=None):
    n = len(tiles)
    rows = max(1, (n + per_row - 1) // per_row)
    ix = np.full((rows * 8, per_row * 8), 0xFFFF, np.uint16)
    for i in range(n):
        y, x = (i // per_row) * 8, (i % per_row) * 8
        t = tiles[i].astype(np.uint16)
        ix[y:y + 8, x:x + 8] = np.where(t == 0, 0xFFFF, t + 16 * int(banks[i]))
    img = index_to_rgba(ix, pal)
    if bg is not None:
        b = Image.new("RGBA", img.size, bg + (255,))
        b.alpha_composite(img)
        img = b
    if scale != 1:
        img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    return img


def extract_rooms(c, out, anim_patch):
    os.makedirs(out, exist_ok=True)
    index = []
    files = 0
    for i in range(c.nrec):
        r = c.rec(i)
        ent = dict(record=i, name=c.name(i), palette=u16(c.d, r + 8), mapdata=u16(c.d, r + 0xE),
                   flags=u32(c.d, r + 0x14), layers=[])
        try:
            pal, ok = c.palette(ent["palette"])
            if not ok:
                ent["palette_note"] = "no palette (0xFFFF) or unreadable: gray ramp"
            imgs = []
            for (n, fid, cid, mid, x6) in c.layers(i):
                L = dict(layer=n, fours=fid, chars=cid, map=mid, flags_06="0x%X" % x6, priority=c.prio(i, n))
                try:
                    cl = c.cells(fid, mid)
                    ch = c.chars(cid)
                    patch = anim_patch.get((i, n))
                    if patch:
                        ch = ch.patched(patch[1])
                        L["tile_anim"] = patch[0] + " frame 0"
                    ix = cl.index_image(ch)
                    fn = "%s_L%d.png" % (c.fname(i), n)
                    save_indexed(ix, pal, os.path.join(out, fn))
                    files += 1
                    L.update(file=fn, width_metatiles=cl.w, height_metatiles=cl.h, width_px=cl.w * 24,
                             height_px=cl.h * 24, metatiles=cl.nmeta, tiles=len(ch.tiles),
                             wide_fours=cl.wide, byte_map=cl.bytemap)
                    sc = layer_scroll(c.d, r, n)
                    L.update(scroll_ratio="0x%X" % sc[0], scroll_x=sc[1], scroll_y=sc[2])
                    imgs.append(((c.prio(i, n), n), ix, x6, sc))
                except Exception as e:  # noqa: BLE001
                    L["error"] = repr(e)
                    c.log("  room %d layer %d: %r" % (i, n, e))
                ent["layers"].append(L)
            if imgs:
                # composite size: the layers that move with the level (ratio 0x100, no offset, not effect-driven)
                world = [x for x in imgs if x[3] == (0x100, 0, 0) and not x[2] & 0x40] or imgs
                if PARALLAX == "tile":
                    world = imgs
                H = max(x[1].shape[0] for x in world)
                W = max(x[1].shape[1] for x in world)
                # camera range: layer 0 map size (Background_Init -> gBackground +0xC/+0x10)
                l0 = [x for x in imgs if x[0][1] == 0]
                room = l0[0][1].shape if l0 else (H, W)
                comp = composite_scrolled(imgs, (H, W), room)
                fn = c.fname(i) + ".png"
                p_image(comp, pal).save(os.path.join(out, fn))
                files += 1
                ent.update(composite=fn, width=W, height=H)
        except Exception as e:  # noqa: BLE001
            ent["error"] = repr(e)
            c.log("  room %d: %r" % (i, e))
        index.append(ent)
    wjson(os.path.join(out, "index.json"), dict(
        description="Every level/screen record (level table, 0x9C-byte records): each BG layer "
                    "(fours type 2 + chars type 4 + map type 3) and the composite (layer 3 at the back, "
                    "colour 0 of the palette as backdrop; layers at most 2/3 of the composite's width or height, usually parallax "
                    "backdrops and the world-map water, are repeated in that direction since BG maps wrap (264-px "
                    "layers with a 256-px period; never vertically for layers with flag 0x40, whose scroll the room "
                    "effect sets); layers are ordered by their priority byte, layer block +0x08). All PNGs are indexed: their 256-entry palette is "
                    "the room's BG palette, so pixel values are the GBA colour numbers (bank*16 + colour); in "
                    "layer PNGs index 0 is transparent (tRNS). "
                    "Layers that have a BG tile animation show its frame 0 (the ROM chars hold placeholders there).",
        table_addr="0x%08X" % (ROM_BASE + c.tab), records=index))
    return files, index


def chars_users(c):
    users = {}
    fusers = {}
    for i in range(c.nrec):
        for (n, fid, cid, mid, x6) in c.layers(i):
            users.setdefault(cid, []).append((i, n, fid, cid, mid))
            fusers.setdefault(fid, []).append((i, n, fid, cid, mid))
    return users, fusers


def extract_tilesets(c, out, users, fonts_chars, anim_chars=None):
    os.makedirs(out, exist_ok=True)
    idx = []
    files = 0
    for cid in range(len(c.ar.types[4])):
        e = dict(id=cid, offset="0x%08X" % (ROM_BASE + c.ar.offset(4, cid)))
        try:
            ch = c.chars(cid)
            e["tiles"] = len(ch.tiles)
            us = users.get(cid, [])
            if us:
                room = us[0][0]
                pal, ok = c.palette(u16(c.d, c.rec(room) + 8))
                banks = tile_banks(c, us, len(ch.tiles))
                e["palette_from"] = dict(record=room, name=c.name(room), palette=u16(c.d, c.rec(room) + 8))
                e["used_by"] = sorted(set("%d:%s L%d" % (u[0], c.name(u[0]), u[1]) for u in us))
            else:
                pal = gray_palette()
                banks = np.zeros(len(ch.tiles), np.int32)
                e["palette_from"] = "gray ramp (no room uses these chars)"
                if cid in fonts_chars:
                    e["used_by"] = ["font %s (see fonts/)" % ", ".join(str(x) for x in fonts_chars[cid])]
            if anim_chars and cid in anim_chars:
                e["tile_anim"] = ("%s overwrites its first tiles at run time (the ROM holds placeholders; "
                                  "see tile_anims/)" % anim_chars[cid])
            fn = "chars_%03d.png" % cid
            sheet_from_tiles(ch.tiles, banks, pal).save(os.path.join(out, fn))
            files += 1
            e["file"] = fn
        except Exception as ex:  # noqa: BLE001
            e["error"] = repr(ex)
            c.log("  chars %d: %r" % (cid, ex))
        idx.append(e)
    wjson(os.path.join(out, "index.json"), dict(
        description="Archive type 4 (BG chars, 4bpp): 16 tiles per row, RGBA, colour 0 transparent. Each tile "
                    "uses the palette bank that the metatiles of the first room using it give it (unreferenced "
                    "tiles: the most common bank); palette = that room's BG palette.",
        sets=idx))
    return files


def extract_metatiles(c, out, fusers):
    os.makedirs(out, exist_ok=True)
    idx = []
    files = 0
    for fid in range(len(c.ar.types[2])):
        e = dict(id=fid, offset="0x%08X" % (ROM_BASE + c.ar.offset(2, fid)))
        try:
            F = c.load(2, fid)
            metas, wide, bytemap = parse_fours(F)
            e.update(metatiles=len(metas), wide=wide, byte_map=bytemap)
            us = fusers.get(fid)
            if not us:
                e["note"] = "not used by any room: not rendered"
                idx.append(e)
                continue
            room, n, _, cid, mid = us[0]
            pal, ok = c.palette(u16(c.d, c.rec(room) + 8))
            ch = c.chars(cid)
            cols = 16
            rows = max(1, (len(metas) + cols - 1) // cols)
            cl = c.cells(fid, mid)
            mt, mh, mv, mb = cl.metas
            # lay the metatiles out as a fake map: one cell grid of rows*3 x cols*3
            n_m = len(metas)
            ids = np.arange(rows * cols)
            okm = ids < n_m
            sel = np.where(okm, ids, 0)

            def expand(a):
                x = a[sel].reshape(rows, cols, 3, 3)
                return x.transpose(0, 2, 1, 3).reshape(rows * 3, cols * 3)
            fake = LayerCells.__new__(LayerCells)
            fake.tile, fake.hf, fake.vf, fake.bank = expand(mt), expand(mh), expand(mv), expand(mb)
            fake.valid = np.repeat(np.repeat(okm.reshape(rows, cols), 3, 0), 3, 1)
            ix = fake.index_image(ch)
            fn = "fours_%03d.png" % fid
            save_indexed(ix, pal, os.path.join(out, fn))
            files += 1
            e.update(file=fn, chars=cid, palette_from=dict(record=room, name=c.name(room)),
                     used_by=sorted(set("%d:%s L%d" % (u[0], c.name(u[0]), u[1]) for u in us)))
        except Exception as ex:  # noqa: BLE001
            e["error"] = repr(ex)
            c.log("  fours %d: %r" % (fid, ex))
        idx.append(e)
    wjson(os.path.join(out, "index.json"), dict(
        description="Archive type 2 (fours): 3x3-tile (24x24) metatiles, 16 per row, numbered left to right, "
                    "drawn with the chars and palette of the first room layer that uses them. Indexed PNG "
                    "(room palette), index 0 transparent.", sets=idx))
    return files


def tile_anim_users(c, sets):
    """{set name: [(room, layer, chars)]}; plus the per-(room, layer) frame-0 patches for rendering."""
    users, patches = {}, {}
    for s in sets:
        info = SET_INFO.get(s["name"])
        if not info or info["layer"] is None:
            users[s["name"]] = []
            continue
        seeds = [i for i in range(c.nrec) if info["seed"](c, i)]
        cids = set()
        for i in seeds:
            for (n, fid, cid, mid, x6) in c.layers(i):
                if n == info["layer"]:
                    cids.add(cid)
        lst = []
        for i in range(c.nrec):
            for (n, fid, cid, mid, x6) in c.layers(i):
                if cid in cids:
                    lst.append((i, n, fid, cid, mid, i in seeds and n == info["layer"]))
                    p = {}
                    for e in s["entries"]:
                        for k in range(e["tiles"]):
                            p[e["tile"] + k] = e["frames"][0][32 * k:32 * k + 32]
                    patches[(i, n)] = (s["name"], p)
        users[s["name"]] = sorted(lst, key=lambda u: (not u[5], u[0], u[1]))
    return users, patches


def extract_tile_anims(c, out, sets, users):
    os.makedirs(out, exist_ok=True)
    idx = []
    files = 0
    for s in sets:
        name = s["name"]
        info = SET_INFO.get(name, {})
        sd = os.path.join(out, safe_name(name))
        os.makedirs(sd, exist_ok=True)
        speeds, per_func = set_speeds(c, s)
        variable = info.get("variable")
        default_speed = 0x40 if variable else 0x20
        sp = [x if x is not None else default_speed for x in speeds]
        nfr = [len(e["frames"]) for e in s["entries"]]
        if "init_pos" in info:
            init = [(i << 4) % (nfr[i] << 8) for i in range(len(nfr))]
        else:
            init = [0] * len(nfr)
        us = users.get(name, [])
        ent = dict(name=name, addr="0x%08X" % s["addr"], layer=info.get("layer"), registered_by=info.get("init"),
                   advanced_by=per_func, entries=[],
                   animated_in=["%d:%s L%d (chars %d)" % (u[0], c.name(u[0]), u[1], u[3]) for u in us if u[5]],
                   shares_chars=["%d:%s L%d (chars %d)" % (u[0], c.name(u[0]), u[1], u[3])
                                 for u in us if not u[5]],
                   timing="BgTileAnim_Advance(entry, speed, layer) is called once per frame (60 Hz); the 8.8 "
                          "position advances by speed and wraps at frames << 8, so one animation frame lasts "
                          "256/speed video frames. The set data has no timing; speeds come from the advancing "
                          "code.")
        if variable:
            ent["speed_note"] = variable
        if "init_pos" in info:
            ent["initial_position"] = info["init_pos"]
        # palette / banks from the first user
        if us:
            room, n, fid, cid, mid = us[0][:5]
            pal, ok = c.palette(u16(c.d, c.rec(room) + 8))
            ntiles = max(e["tile"] + e["tiles"] for e in s["entries"])
            banks = tile_banks(c, [u[:5] for u in us if u[0] == room and u[1] == n], max(ntiles, len(c.chars(cid).tiles)))
            ent["palette_from"] = dict(record=room, name=c.name(room), palette=u16(c.d, c.rec(room) + 8))
        else:
            pal = gray_palette()
            banks = np.zeros(4096, np.int32)
            ent["palette_from"] = "gray ramp (no room known to use this set)"
        try:
            # per-entry frame strips (PNG) and one GIF of all entries animating together
            def entry_tiles(e, f):
                b = e["frames"][f]
                return Chars(b).tiles
            cols = [int(math.ceil(math.sqrt(e["tiles"]))) for e in s["entries"]]
            for k, e in enumerate(s["entries"]):
                strip = []
                for f in range(len(e["frames"])):
                    t = entry_tiles(e, f)
                    strip.append(sheet_from_tiles(t, banks[e["tile"]:e["tile"] + e["tiles"]], pal,
                                                  per_row=cols[k], bg=pal[0]))
                W = sum(x.width for x in strip) + 2 * (len(strip) - 1)
                img = Image.new("RGBA", (W, strip[0].height), (0, 0, 0, 0))
                x = 0
                for st in strip:
                    img.paste(st, (x, 0))
                    x += st.width + 2
                img = img.resize((img.width * 2, img.height * 2), Image.NEAREST)
                fn = "entry_%02d_frames.png" % k
                img.save(os.path.join(sd, fn))
                files += 1
                ent["entries"].append(dict(entry=k, first_tile=e["tile"], tiles=e["tiles"], frames=len(e["frames"]),
                                           speed=speeds[k], ticks_per_frame=(256 / sp[k]) if sp[k] else None,
                                           strip=fn, addr="0x%08X" % e["addr"]))
            # all-entries GIF
            cap = 600
            per = anim_period(nfr, sp, cap)
            states = simulate(nfr, sp, init, per)
            cell = max(cols) * 8
            n = len(s["entries"])
            per_row = min(n, 8)
            rows = (n + per_row - 1) // per_row
            frames = []
            for t0, st in states:
                ix = np.zeros((rows * (cell + 2), per_row * (cell + 2)), np.uint16)
                for k, e in enumerate(s["entries"]):
                    T = entry_tiles(e, st[k])
                    cc = cols[k]
                    for j in range(e["tiles"]):
                        y = (k // per_row) * (cell + 2) + (j // cc) * 8
                        x = (k % per_row) * (cell + 2) + (j % cc) * 8
                        ix[y:y + 8, x:x + 8] = T[j].astype(np.uint16) + 16 * int(banks[e["tile"] + j])
                ix[(ix & 15) == 0] = 0
                im = p_image(ix, pal).resize((ix.shape[1] * 3, ix.shape[0] * 3), Image.NEAREST)
                frames.append(im)
            durs = gif_durations([t for t, _ in states], per)
            fn = "all_entries.gif"
            frames[0].save(os.path.join(sd, fn), save_all=True, append_images=frames[1:], duration=durs,
                           loop=0, disposal=1)
            files += 1
            ent["all_entries_gif"] = dict(file=fn, scale=3, loop_ticks=per, gif_frames=len(frames),
                                          note="entries left to right, top to bottom; colour 0 shown as the "
                                               "palette backdrop")
            # room-area GIF
            if us:
                files += room_area_gif(c, s, us, sp, init, nfr, sd, ent)
        except Exception as ex:  # noqa: BLE001
            ent["error"] = repr(ex)
            c.log("  tile anim %s: %r" % (name, ex))
            import traceback
            traceback.print_exc()
        idx.append(ent)
        c.log("  tile anim %s: %d entries" % (name, len(s["entries"])))
    wjson(os.path.join(out, "index.json"), dict(
        description="BG tile animation sets (BgTileAnim_Register/SetFrame/Advance): set = {u32 n, ptr entry[n]}, "
                    "entry = {u16 first tile (relative to the layer's chars), u8 tile count, u8 frame count, "
                    "ptr frame[frames]} with 32 bytes of 4bpp per tile per frame. Found by a structural scan of "
                    "the ROM before the archive; names from symbols/<ver>.sym.",
        sets=idx))
    return files


def room_area_gif(c, s, us, sp, init, nfr, sd, ent):
    room = us[0][0]
    layer = us[0][1]
    pal, ok = c.palette(u16(c.d, c.rec(room) + 8))
    lays = c.layers(room)
    anim_tiles = {}
    for k, e in enumerate(s["entries"]):
        for j in range(e["tiles"]):
            anim_tiles[e["tile"] + j] = (k, j)
    al = [L for L in lays if L[0] == layer]
    if not al:
        return 0
    n, fid, cid, mid, x6 = al[0]
    cl = c.cells(fid, mid)
    # find the 240x160 window (30x20 cells) with the most animated cells
    hit = np.isin(cl.tile, np.array(sorted(anim_tiles))) & cl.valid
    H, W = hit.shape
    wh, ww = 20, 30          # one GBA screen (240x160); small layers wrap
    if H < wh or W < ww:
        best, by, bx = int(hit.sum()), 0, 0
    else:
        best = None
    cs = np.pad(hit.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    if best is None:
        best, by, bx = -1, 0, 0
    for y in range(0, (H - wh + 1) if best == -1 else 0):
        row = cs[y + wh, ww:] - cs[y, ww:] - cs[y + wh, :W - ww + 1] + cs[y, :W - ww + 1]
        x = int(row.argmax())
        if row[x] > best:
            best, by, bx = int(row[x]), y, x
    if best <= 0:
        ent["room_area_gif"] = "animated tiles not placed in %s" % c.name(room)
        return 0
    def window(cl2, ch2):
        full = cl2.index_image(ch2)
        h2, w2 = full.shape
        reps = (-(-(by + wh) * 8 // h2), -(-(bx + ww) * 8 // w2))
        if reps != (1, 1):
            full = np.tile(full, reps)
        return full[by * 8:(by + wh) * 8, bx * 8:(bx + ww) * 8]
    static, animated = [], []
    for (ln, f2, c2, m2, _) in lays:
        if c2 == cid:
            animated.append(((c.prio(room, ln), ln), c.cells(f2, m2)))
        else:
            static.append(((c.prio(room, ln), ln), window(c.cells(f2, m2), c.chars(c2))))
    base_ch = c.chars(cid)
    cap = 600
    per = anim_period(nfr, sp, cap)
    states = simulate(nfr, sp, init, per)
    frames = []
    for t0, st in states:
        p = {}
        for k, e in enumerate(s["entries"]):
            fr = e["frames"][st[k]]
            for j in range(e["tiles"]):
                p[e["tile"] + j] = fr[32 * j:32 * j + 32]
        pch = base_ch.patched(p)
        comp = composite_index(static + [(k, window(cl2, pch)) for k, cl2 in animated], (wh * 8, ww * 8))
        frames.append(p_image(comp, pal))
    durs = gif_durations([t for t, _ in states], per)
    fn = "room_%s_L%d.gif" % (c.fname(room), layer)
    frames[0].save(os.path.join(sd, fn), save_all=True, append_images=frames[1:], duration=durs, loop=0)
    ent["room_area_gif"] = dict(file=fn, record=room, name=c.name(room), layer=layer,
                                window_px=[bx * 8, by * 8, ww * 8, wh * 8], loop_ticks=per, gif_frames=len(frames))
    return 1


# ---------------------------------------------------------------------------
# type 7 map data


def extract_mapdata(c, out, rooms_dir):
    os.makedirs(out, exist_ok=True)
    ti = c.syms.get("gMapDataTypeInfo")
    sizes = []
    if ti is not None:
        o = ti - ROM_BASE
        while u16(c.d, o + 8 * len(sizes)) == len(sizes) and len(sizes) < 16:
            sizes.append((u16(c.d, o + 8 * len(sizes) + 2), u32(c.d, o + 8 * len(sizes) + 4)))
    owners = {}
    for i in range(c.nrec):
        m = u16(c.d, c.rec(i) + 0xE)
        if m != 0xFFFF:
            owners.setdefault(m, []).append(i)
    idx = []
    files = 0
    colors = [(255, 255, 0), (0, 255, 255), (255, 128, 0), (255, 0, 255), (0, 255, 0), (255, 255, 255)]
    for k in range(len(c.ar.types[7])):
        e = dict(id=k, offset="0x%08X" % (ROM_BASE + c.ar.offset(7, k)),
                 rooms=["%d:%s" % (r, c.name(r)) for r in owners.get(k, [])])
        try:
            D = c.load(7, k)
            n = struct.unpack_from("<h", D, 0)[0]
            p = 2
            ents = []
            for j in range(n):
                t = struct.unpack_from("<h", D, p)[0]
                if not 0 <= t < len(sizes):
                    raise ValueError("entry %d: unknown type %d" % (j, t))
                nl, sz = sizes[t]
                words = [struct.unpack_from("<h", D, p + 2 * w)[0] for w in range(sz // 2)]
                rec = dict(index=j, type=t)
                for nm, v in zip(("x", "y", "id"), words[1:4]):
                    rec[nm] = v
                if len(words) > 4:
                    rec["links"] = words[4:4 + nl]
                ents.append(rec)
                p += sz
            e["entries"] = len(ents)
            fn = "mapdata_%02d.json" % k
            wjson(os.path.join(out, fn), dict(id=k, rooms=e["rooms"], entries=ents))
            files += 1
            e["file"] = fn
            # overlay on each owning room's composite
            for r in owners.get(k, []):
                src = os.path.join(rooms_dir, c.fname(r) + ".png")
                if not os.path.exists(src):
                    continue
                img = Image.open(src).convert("RGB")
                dr = ImageDraw.Draw(img)
                bytype = {}
                for a in ents:   # links index entries of the same type (MapData_GetLink)
                    bytype.setdefault(a["type"], []).append(a)
                for a in ents:
                    same = bytype[a["type"]]
                    for li in a.get("links", []):
                        if 0 <= li < len(same) and "y" in same[li] and "y" in a:
                            b = same[li]
                            dr.line([(a["x"], a["y"]), (b["x"], b["y"])], fill=colors[a["type"] % 6], width=2)
                for a in ents:
                    if "y" in a:
                        col = colors[a["type"] % 6]
                        dr.ellipse([a["x"] - 4, a["y"] - 4, a["x"] + 4, a["y"] + 4], outline=col, width=2)
                        dr.text((a["x"] + 5, a["y"] - 5), str(a["index"]), fill=col)
                fn2 = "overlay_%02d_%s.png" % (k, c.fname(r))
                img.save(os.path.join(out, fn2))
                files += 1
                e.setdefault("overlays", []).append(fn2)
        except Exception as ex:  # noqa: BLE001
            e["error"] = repr(ex)
            c.log("  mapdata %d: %r" % (k, ex))
        idx.append(e)
    wjson(os.path.join(out, "index.json"), dict(
        description="Archive type 7 (map data; loaded by Room_LoadType7 from level record +0x0E): s16 count, then "
                    "entries sorted by type, each {s16 type, x, y, id, links...}; entry size and link count per type "
                    "from gMapDataTypeInfo {u16 type, u16 links, u32 size}. World maps use type 0 (path nodes, 4 "
                    "links); vehicle levels and Cobra Track use them for paths. Overlays draw the entries on the "
                    "rooms' composites (circle = entry, line = link, colour by type: yellow 0, cyan 1, orange 2, "
                    "magenta 3, green 4, white 5).",
        type_info=[dict(type=t, links=l_, size=s_) for t, (l_, s_) in enumerate(sizes)], sets=idx))
    return files


# ---------------------------------------------------------------------------
# frontend


def extract_frontend(c, out, rooms_dir):
    os.makedirs(out, exist_ok=True)
    a = c.syms.get("gFrontendScreens")
    if a is None:
        return 0
    o = a - ROM_BASE
    recs = []
    i = 0
    while True:
        r = o + 28 * i
        fp = [u32(c.d, r + 8 + 4 * k) for k in range(5)]
        room = u16(c.d, r)
        if not all(p == 0 or (is_rom_ptr(p) and p & 1) for p in fp) or (room >= c.nrec and room != 0xFFFF):
            break
        byaddr = {x: n for x, n in c.symlist}
        e = dict(screen=i, room=room, room_name=c.name(room) if room != 0xFFFF else None,
                 field_02=u16(c.d, r + 2), flags="0x%X" % u32(c.d, r + 4),
                 callbacks={k: byaddr.get(p & ~1, "0x%08X" % p) for k, p in
                            zip(("init", "draw", "update", "vblank", "exit"), fp)})
        if room != 0xFFFF:
            src = os.path.join(rooms_dir, c.fname(room) + ".png")
            if os.path.exists(src):
                fn = "screen_%02d_%s.png" % (i, c.fname(room))
                shutil.copyfile(src, os.path.join(out, fn))
                e["file"] = fn
        recs.append(e)
        i += 1
    wjson(os.path.join(out, "index.json"), dict(
        description="gFrontendScreens (EnterFrontend): 28-byte records {u16 room, u16 ?, u32 flags, Init, Draw, "
                    "Update, VBlank, Exit}; each screen's BG is the composite of its level-table room (copied from "
                    "rooms/). Menu text, logos and the title logo are sprites, not part of the BG.",
        table_addr="0x%08X" % a, screens=recs))
    return sum(1 for e in recs if "file" in e)


# ---------------------------------------------------------------------------
# fonts

FONT_PAL = [(0, 0, 0)] + [(255, 255, 255), (40, 40, 40), (128, 128, 128), (200, 200, 200)] + \
           [(min(255, 16 * k + 15),) * 3 for k in range(5, 16)]


def extract_fonts(c, out):
    os.makedirs(out, exist_ok=True)
    a = c.syms.get("gFontTable")
    if a is None:
        return 0, {}
    o = a - ROM_BASE
    fonts = []
    files = 0
    used = {}
    i = 0
    while is_rom_ptr(u32(c.d, o + 4 * i)) and i < 16:
        p = u32(c.d, o + 4 * i) - ROM_BASE
        h = struct.unpack_from("<8h", c.d, p)
        gw, cellh, tpg = h[0], h[2], h[7]
        cid = struct.unpack_from("<h", c.d, p + 0x10)[0]
        cmap = u32(c.d, p + 0x14)
        e = dict(font=i, addr="0x%08X" % (ROM_BASE + p), glyph_width=gw, line_height=h[1], cell_height=cellh,
                 accent_rows=h[3], accent_y_lower=h[4], accent_y_upper=h[5], accent_src_row=h[6],
                 tiles_per_glyph=tpg, chars=cid, sprite_palette=u16(c.d, p + 0x12), charmap="0x%08X" % cmap)
        used.setdefault(cid, []).append(i)
        try:
            ch = c.chars(cid)
            tw, th = gw // 8, max(1, (cellh + 7) // 8)
            if tw * th != tpg:
                th = max(1, tpg // max(1, tw))
            ng = len(ch.tiles) // tpg
            e["glyphs"] = ng
            per = 16
            rows = (ng + per - 1) // per
            gw8, gh8 = tw * 8, th * 8
            ix = np.zeros((rows * (gh8 + 1), per * (gw8 + 1)), np.uint8)
            glyph_img = []
            for g in range(ng):
                gi = np.zeros((gh8, gw8), np.uint8)
                for j in range(tpg):
                    ty, tx = j // tw, j % tw
                    gi[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8] = ch.tiles[g * tpg + j]
                glyph_img.append(gi)
                y, x = (g // per) * (gh8 + 1), (g % per) * (gw8 + 1)
                ix[y:y + gh8, x:x + gw8] = gi
            P = np.array(FONT_PAL, np.uint8)
            rgba = np.zeros(ix.shape + (4,), np.uint8)
            rgba[..., :3] = P[ix]
            rgba[..., 3] = np.where(ix == 0, 0, 255)
            img = Image.fromarray(rgba, "RGBA")
            fn = "font_%d_glyphs.png" % i
            img.resize((img.width * 2, img.height * 2), Image.NEAREST).save(os.path.join(out, fn))
            files += 1
            e["glyph_sheet"] = dict(file=fn, scale=2, per_row=16, cell=[gw8 + 1, gh8 + 1])
            # char map: codes 0x20..0xFF {u8 glyph, u8 accent, s8 width, 0}
            if is_rom_ptr(cmap):
                mo = cmap - ROM_BASE
                cm = []
                for code in range(0x20, 0x100):
                    q = mo + (code - 0x20) * 4
                    gl, ac, wd = c.d[q], c.d[q + 1], struct.unpack_from("<b", c.d, q + 2)[0]
                    cm.append(dict(code=code, char=bytes([code]).decode("latin1"), glyph=gl, accent=ac, width=wd))
                e["charmap_entries"] = cm
                # preview: each code drawn as Text_DrawGlyph does: the base glyph accent_rows px down; the accent
                # = rows [accent_src_row, accent_src_row + accent_rows) of the accent glyph, drawn at y =
                # accent_y_lower (CharIsLower: a-z or code > 0xDC) or accent_y_upper (CharIsUpper: A-Z, 0xC0-0xDC)
                ar_ = max(0, h[3])
                prow = 16
                prows = (len(cm) + prow - 1) // prow
                ch_ = gh8 + ar_
                pv = np.zeros((prows * (ch_ + 2), prow * (gw8 + 2)), np.uint8)
                for k2, m in enumerate(cm):
                    if m["glyph"] >= ng:
                        continue
                    cell = np.zeros((ch_, gw8), np.uint8)
                    cell[ar_:ar_ + gh8] = glyph_img[m["glyph"]]
                    if m["accent"] and m["accent"] < ng and ar_ > 0:
                        code = m["code"]
                        if 0x61 <= code <= 0x7A or code > 0xDC:
                            ay = h[4]
                        elif 0x41 <= code <= 0x5A or 0xC0 <= code <= 0xDC:
                            ay = h[5]
                        else:
                            ay = 0
                        src = glyph_img[m["accent"]][h[6]:h[6] + ar_]
                        y0 = max(0, ay)
                        src = src[:max(0, min(len(src), ch_ - y0))]
                        dst = cell[y0:y0 + len(src)]
                        cell[y0:y0 + len(src)] = np.where(src != 0, src, dst)
                    y, x = (k2 // prow) * (ch_ + 2), (k2 % prow) * (gw8 + 2)
                    pv[y:y + ch_, x:x + gw8] = cell
                rgb = np.array([(24, 40, 88)] + FONT_PAL[1:], np.uint8)[pv]
                img = Image.fromarray(rgb, "RGB")
                fn = "font_%d_charmap.png" % i
                img.resize((img.width * 2, img.height * 2), Image.NEAREST).save(os.path.join(out, fn))
                files += 1
                e["charmap_preview"] = dict(file=fn, scale=2, first_code=0x20, per_row=16, cell=[gw8 + 2, ch_ + 2],
                                            note="base glyph drawn accent_rows px down, accent placed as "
                                                 "Text_DrawGlyph does")
        except Exception as ex:  # noqa: BLE001
            e["error"] = repr(ex)
            c.log("  font %d: %r" % (i, ex))
        fonts.append(e)
        i += 1
    wjson(os.path.join(out, "index.json"), dict(
        description="Text fonts from gFontTable (GetFont): descriptor {s16 glyph w, line h, cell h, accent rows, "
                    "accent y over lower-case, accent y over capitals, first row of the accent inside its glyph, "
                    "tiles/glyph; +0x10 chars (type 4) id; +0x12 palette (type 0) of the text sprite; +0x14 char "
                    "map} (Text_DrawGlyph, TextSprite_DrawChar, TextSprite_Render). Glyph g = tiles "
                    "[g*tpg, (g+1)*tpg) of the chars, row-major (glyph width/8 tiles per row), as read by "
                    "TextSprite_DrawChar. Colours are a stand-in ramp (index 1 white, 2 dark, 3 mid gray): text is "
                    "drawn into sprites whose palette is chosen at run time. Glyph sheets are RGBA with colour 0 "
                    "transparent; char-map previews are opaque.",
        table_addr="0x%08X" % a, fonts=fonts))
    return files, used


# ---------------------------------------------------------------------------
# Swanky's Dash (mode 4)


def decode_swanky_cases(c):
    """Parse SwankyDash_LoadGraphics' switch: room -> (type-9 texture, BG palette id)."""
    rng = c.func_range("SwankyDash_LoadGraphics")
    if rng is None:
        return None, None
    d = c.d
    a, b = rng[0] - ROM_BASE, rng[1] - ROM_BASE
    first = ncase = table = None
    p = a
    while p < b and table is None:
        h = u16(d, p)
        if (h & 0xFF00) == 0x3800 and first is None:        # subs r0, #imm
            first = h & 0xFF
        elif (h & 0xFF00) == 0x2800 and ncase is None:      # cmp r0, #imm
            ncase = (h & 0xFF) + 1
        elif (h & 0xF800) == 0x4800 and ncase is not None:  # ldr rX, [pc, #]
            lit = ((ROM_BASE + p + 4) & ~3) + (h & 0xFF) * 4
            table = u32(d, lit - ROM_BASE)
        p += 2
    if None in (first, ncase, table):
        return None, None

    def run(q):
        regs = {}
        for _ in range(16):
            h = u16(d, q)
            if (h >> 11) == 4:
                regs[(h >> 8) & 7] = h & 0xFF
            elif (h >> 11) == 9:
                lit = ((ROM_BASE + q + 4) & ~3) + (h & 0xFF) * 4
                regs[(h >> 8) & 7] = u32(d, lit - ROM_BASE)
            elif (h >> 11) == 0 and (h & 7) == ((h >> 3) & 7) and regs.get(h & 7) is not None:
                regs[h & 7] <<= (h >> 6) & 31
            elif (h >> 11) == 0x1C:          # b
                break
            q += 2
        return regs.get(1), regs.get(6)
    cases = {}
    for k in range(ncase):
        tgt = u32(d, table - ROM_BASE + 4 * k) & ~1
        cases[first + k] = run(tgt - ROM_BASE)
    common = None
    rc = c.func_range("SwankyDash_LoadCommonData")
    if rc:
        q = rc[0] - ROM_BASE
        regs = {}
        while q < rc[1] - ROM_BASE:
            h = u16(d, q)
            if (h >> 11) == 4:
                regs[(h >> 8) & 7] = h & 0xFF
            if bl_target(d, q):
                break
            q += 2
        if regs.get(0) == 9:
            common = regs.get(1)
    return cases, common


def extract_swanky(c, out):
    os.makedirs(out, exist_ok=True)
    cases, common = decode_swanky_cases(c)
    files = 0
    idx = dict(description="Swanky's Dash (game mode 7) draws its floor in BG mode 4 (240x160, 8bpp bitmap) with "
                           "SwankyDashArm_DrawFloor(table, distance, rotation, texture): for each screen pixel the "
                           "76800-byte table (archive type 9, common entry) holds a byte pair {depth, angle}; the "
                           "pixel is texture[((depth + distance) & 255) * 256 + ((angle + rotation) & 255)]. "
                           "Textures are archive type 9 entries (256x256 8bpp) chosen per Swanky World room by the "
                           "switch in SwankyDash_LoadGraphics, together with a 256-colour BG palette (type 0).",
               common_table=common, worlds=[], textures=[])
    table = None
    if common is not None:
        try:
            table = np.frombuffer(c.load(9, common), np.uint8)
        except Exception as ex:  # noqa: BLE001
            c.log("  swanky table: %r" % ex)
    tex_pal = {}
    for room, (tex, palid) in sorted((cases or {}).items()):
        if tex is None or palid is None or tex >= len(c.ar.types[9]) or room >= c.nrec:
            continue
        tex_pal.setdefault(tex, palid)
        w = dict(record=room, name=c.name(room), texture=tex, palette=palid)
        try:
            T = np.frombuffer(c.load(9, tex), np.uint8)
            pal, ok = c.palette(palid)
            P = pal_array(pal)
            if table is not None and len(table) >= 240 * 160 * 2:
                tb = table[:240 * 160 * 2].reshape(160, 240, 2).astype(np.int32)
                fl = T[(tb[..., 0] & 255) * 256 + (tb[..., 1] & 255)]
                fn = "floor_%s.png" % c.fname(room)
                Image.fromarray(P[fl], "RGB").save(os.path.join(out, fn))
                files += 1
                w["floor"] = fn
        except Exception as ex:  # noqa: BLE001
            w["error"] = repr(ex)
        idx["worlds"].append(w)
    for k in range(len(c.ar.types[9])):
        h = c.ar.header(9, k)
        e = dict(id=k, size=h[1], offset="0x%08X" % (ROM_BASE + c.ar.offset(9, k)))
        if k == common:
            e["kind"] = "projection table (240x160 x {depth, angle})"
            try:
                tb = np.frombuffer(c.load(9, k), np.uint8)[:76800].reshape(160, 240, 2)
                for ch_, nm in ((0, "depth"), (1, "angle")):
                    fn = "table_%s.png" % nm
                    Image.fromarray(tb[..., ch_], "L").save(os.path.join(out, fn))
                    files += 1
                    e.setdefault("files", []).append(fn)
            except Exception as ex:  # noqa: BLE001
                e["error"] = repr(ex)
        elif h[1] == 65536:
            palid = tex_pal.get(k)
            e["kind"] = "floor texture 256x256 8bpp"
            try:
                T = np.frombuffer(c.load(9, k), np.uint8).reshape(256, 256)
                pal, ok = c.palette(palid) if palid is not None else (gray_palette(), False)
                fn = "texture_%02d.png" % k
                Image.fromarray(pal_array(pal)[T], "RGB").save(os.path.join(out, fn))
                files += 1
                e.update(file=fn, palette=palid if palid is not None else "gray (no room uses it)")
            except Exception as ex:  # noqa: BLE001
                e["error"] = repr(ex)
        idx["textures"].append(e)
    wjson(os.path.join(out, "index.json"), idx)
    return files


# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# art no level record uses

# Leftover byte-map sets by number of metatiles: what they show, and a room whose palette suits them
UNUSED_SETS = {20: ("snowy_treeline", "Bleak's House"), 63: ("light_on_water", "Surf's Up"),
               61: ("snowfall", "Skidda's Row"), 4: ("water_2x2", "Cobra Track 0")}


def extract_unused(d, out):
    """Type 2/3/4 entries that no record names. Only Background_Init/_LoadLayer* load those types, and only with ids
    from the level record, so they can never be shown. A byte map is paired with the leftover metatile set it uses
    completely; maps of normal rooms are drawn with the tiles and palette of the room that uses the map before them."""
    from decompress import decompress
    from render_bg import render_layer
    ar = Archive(d)
    if not hasattr(ar, "load"):
        ar.load = lambda t, i: decompress(d, ar.types[t][i])
    pals = PaletteBank(d, ar)
    start, end = find_table(d)
    recs = [start + i * REC_SIZE for i in range((end - start) // REC_SIZE)]
    names = [cstr(d, u32(d, r + 4) - ROM_BASE) for r in recs]
    used = {2: set(), 3: set(), 4: set()}
    mapuser = {}
    for i, r in enumerate(recs):
        for k in range(4):
            f, ch, m = (u16(d, r + 0x4C + k * 0x14 + o) for o in (0, 2, 4))
            if f == 0xFFFF:
                continue
            used[2].add(f), used[4].add(ch), used[3].add(m)
            mapuser.setdefault(m, (i, f, ch))
    left = {t: [i for i in range(len(ar.types[t])) if i not in used[t]] for t in used}
    pal = lambda i: pals.bg_palette(u16(d, recs[i] + 8))
    sets = {}
    for f in left[2]:       # a leftover metatile set and the leftover chars with exactly the tiles it needs
        metas, wide, bytemap = parse_fours(ar.load(2, f))
        need = 1 + max((e[0] & 0x3FF if wide else e & 0x3FF) for m in metas for e in m)
        fit = [ch for ch in left[4] if len(ar.load(4, ch)) // 32 == need]
        if fit and bytemap:
            sets[len(metas)] = (f, fit[0])
    index = []
    os.makedirs(out, exist_ok=True)
    for m in left[3]:
        M = ar.load(3, m)
        w, h = u16(M, 0), u16(M, 2)
        e = dict(map=m, width=w * 24, height=h * 24, blank=not any(M[4:]))
        index.append(e)
        n = 1 + max(M[4:4 + w * h])
        if len(M) < 4 + 2 * w * h + (w * h < 5) and n in sets and n in UNUSED_SETS:   # byte map using the whole set
            (f, ch), (what, room) = sets[n], UNUSED_SETS[n]
            i, note = names.index(room), room + " (chosen by eye)"
        elif not e["blank"] and m - 1 in mapuser:
            i, f, ch = mapuser[m - 1]
            what, note = "after_" + safe_name(names[i]), names[i]
        else:
            continue
        e.update(file="map_%03d_%s.png" % (m, what), metatiles=f, chars=ch, palette_from=note)
        render_layer(ar, (f, ch, m), pal(i))[0].save(os.path.join(out, e["file"]))
    wjson(os.path.join(out, "index.json"), dict(
        description="Background data no level record uses. Nothing else loads these archive types.",
        unused_metatiles=left[2], unused_maps=left[3], unused_chars_incl_fonts=left[4], images=index))
    return sum(1 for e in index if "file" in e)


def extract(ver, outdir, log=print):
    t0 = time.time()
    if np is None:
        raise SystemExit("extract_backgrounds needs numpy")
    os.makedirs(outdir, exist_ok=True)
    c = Ctx(ver, log)
    summary = {}
    log("%s: %d level records" % (ver, c.nrec))
    sets = find_tile_anim_sets(c)
    anim_users, patches = tile_anim_users(c, sets)
    rooms_dir = os.path.join(outdir, "rooms")
    n, room_index = extract_rooms(c, rooms_dir, patches)
    summary["room_files"] = n
    summary["rooms"] = c.nrec
    summary["room_errors"] = sum(1 for r in room_index if "error" in r or any("error" in L for L in r["layers"]))
    log("  rooms: %d files (%.0fs)" % (n, time.time() - t0))
    n_fonts, font_chars = extract_fonts(c, os.path.join(outdir, "fonts"))
    summary["font_files"] = n_fonts
    users, fusers = chars_users(c)
    summary["tileset_files"] = extract_tilesets(c, os.path.join(outdir, "tilesets"), users, font_chars,
                                                {u[3]: k for k, lst in anim_users.items() for u in lst})
    log("  tilesets: %d (%.0fs)" % (summary["tileset_files"], time.time() - t0))
    summary["metatile_files"] = extract_metatiles(c, os.path.join(outdir, "metatiles"), fusers)
    log("  metatiles: %d (%.0fs)" % (summary["metatile_files"], time.time() - t0))
    summary["tile_anim_sets"] = len(sets)
    summary["tile_anim_files"] = extract_tile_anims(c, os.path.join(outdir, "tile_anims"), sets, anim_users)
    summary["mapdata_files"] = extract_mapdata(c, os.path.join(outdir, "mapdata"), rooms_dir)
    summary["frontend_files"] = extract_frontend(c, os.path.join(outdir, "frontend"), rooms_dir)
    summary["swanky_files"] = extract_swanky(c, os.path.join(outdir, "swanky_dash"))
    summary["unused_files"] = extract_unused(c.d, os.path.join(outdir, "unused"))
    used_maps = set(L[3] for i in range(c.nrec) for L in c.layers(i))
    used_fours = set(fusers)
    used_chars = set(users) | set(font_chars)
    summary["unused_maps"] = sorted(set(range(len(c.ar.types[3]))) - used_maps)
    summary["unused_fours"] = sorted(set(range(len(c.ar.types[2]))) - used_fours)
    summary["unused_chars"] = sorted(set(range(len(c.ar.types[4]))) - used_chars)
    wjson(os.path.join(outdir, "index.json"), dict(
        kind=KIND, version=ver,
        folders=dict(rooms="level/screen records: layers + composites", tilesets="type 4 chars sheets",
                     metatiles="type 2 fours sheets", tile_anims="BG tile animation sets (GIF)",
                     mapdata="type 7 path/node data + overlays", frontend="frontend screens (gFrontendScreens)",
                     fonts="text fonts (gFontTable)", unused="maps and tiles no level record uses", swanky_dash="Swanky's Dash mode-4 floor (type 9)"),
        summary=summary))
    summary["files"] = sum(v for k, v in summary.items() if k.endswith("_files"))
    summary["seconds"] = round(time.time() - t0, 1)
    log("%s: done %s" % (ver, {k: (len(v) if isinstance(v, list) else v) for k, v in summary.items()}))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ver")
    ap.add_argument("-o", default=None)
    ap.add_argument("--parallax", choices=PARALLAX_MODES, default=PARALLAX,
                    help="how room composites place parallax layers (default: %(default)s)")
    a = ap.parse_args()
    globals()["PARALLAX"] = a.parallax
    out = a.o or os.path.join(os.path.dirname(_HERE), "extracted", a.ver, KIND)
    extract(a.ver, out, print)


if __name__ == "__main__":
    main()
