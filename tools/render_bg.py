#!/usr/bin/env python3
"""Render level/screen backgrounds to PNG (needs Pillow).

Pipeline (see docs/notes.md "Backgrounds"):
  level record +0x08     -> BG palette: type-0 ref -> LZ77 palette set, 512 bytes each
  layer block +0x00      -> "fours" (type 2): 3x3-tile metatiles
  layer block +0x02      -> "chars" (type 4): 4bpp tiles
  layer block +0x04      -> map (type 3): u16 width, u16 height, metatile indices

Fours header u16 = flags << 14 | count (the two flag bits are independent):
  0x8000 clear: count x 9 GBA tile entries (u16)
  0x8000 set  : u16 tile[count*9] then u8 attr[count*9] (attr = high byte of a GBA tile entry)
  0x4000 set  : map entries are bytes (else u16)

Usage:
  render_bg.py <ver> <record index or name> [-o dir]
  render_bg.py <ver> --all [-o dir]
"""
import argparse
import os

from PIL import Image

from common import ROM_BASE, cstr, load, u16, u32
from decompress import Archive, decompress
from levels import REC_SIZE, find_table


class PaletteBank:
    def __init__(self, d, ar):
        self.d, self.ar = d, ar
        sub = ar.base + u32(d, ar.dir)
        n = u32(d, sub)
        self.vals = [u32(d, sub + 4 + 4 * i) for i in range(n)]
        self.cache = {}

    def raw(self, entry):
        """Bytes of a direct type-0 entry (LZ77-unpacked if it is a packed set)."""
        if entry not in self.cache:
            off = self.ar.base + self.vals[entry]
            h = u32(self.d, off)
            if h & 0x0F == 0 and h & 0xF0 in (0x10, 0x30, 0x50, 0x60) and (h >> 8) % 512 == 0:
                self.cache[entry] = decompress(self.d, off)     # packed palette set
            else:
                self.cache[entry] = bytes(self.d[off:off + 512])  # plain colours
        return self.cache[entry]

    def bg_palette(self, idx):
        """256 RGB triplets for type-0 index idx."""
        v = self.vals[idx]
        if v & 0x80000000:
            base, sub = (v >> 8) & 0x7FFFFF, v & 0xFF
        else:
            base, sub = idx, 0
        data = self.raw(base)[sub * 512:sub * 512 + 512]
        data = data + bytes(512 - len(data))
        pal = []
        for i in range(256):
            c = u16(data, 2 * i)
            r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
            pal.append((r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2))
        return pal


def gray_palette():
    return [((i & 15) * 17,) * 3 for i in range(256)]


def parse_fours(F):
    """Return (metatiles, wide, bytemap)."""
    h = u16(F, 0)
    n, wide, bytemap = h & 0x3FFF, bool(h & 0x8000), bool(h & 0x4000)
    if not wide:
        return [[u16(F, 2 + 18 * m + 2 * k) for k in range(9)] for m in range(n)], wide, bytemap
    else:
        tiles = 2
        attrs = 2 + n * 18
        out = []
        for m in range(n):
            row = []
            for k in range(9):
                t = u16(F, tiles + 2 * (m * 9 + k))
                a = F[attrs + m * 9 + k]
                row.append((t, a))
            out.append(row)
        return out, wide, bytemap


def draw_tile(img, chars, x, y, tile, hflip, vflip, bank, pal):
    base = tile * 32
    if base + 32 > len(chars):
        return
    px = img.load()
    for ty in range(8):
        for tx in range(8):
            b = chars[base + ty * 4 + tx // 2]
            c = (b >> 4) if tx & 1 else (b & 15)
            if c == 0:
                continue
            sx = 7 - tx if hflip else tx
            sy = 7 - ty if vflip else ty
            px[x + sx, y + sy] = pal[bank * 16 + c] + (255,)


def render_layer(ar, block, pal):
    fid, cid, mid = block
    F = ar.load(2, fid)
    metas, wide, bytemap = parse_fours(F)
    chars = ar.load(4, cid)
    M = ar.load(3, mid)
    w, h = u16(M, 0), u16(M, 2)
    img = Image.new("RGBA", (w * 24, h * 24), (0, 0, 0, 0))
    for my in range(h):
        for mx in range(w):
            i = my * w + mx
            m = M[4 + i] if bytemap else u16(M, 4 + 2 * i)
            if m >= len(metas):
                continue
            for k, e in enumerate(metas[m]):
                if wide:
                    t, a = e
                    hf, vf, bank = a & 4, a & 8, a >> 4
                else:
                    t, hf, vf, bank = e & 0x3FF, e & 0x400, e & 0x800, e >> 12
                draw_tile(img, chars, mx * 24 + (k % 3) * 8, my * 24 + (k // 3) * 8,
                          t, hf, vf, bank, pal)
    return img, "fours #%d (%d metatiles%s%s), chars #%d (%d tiles), map #%d %dx%d" % (
        fid, len(metas), ", wide" if wide else "", ", byte map" if bytemap else "",
        cid, len(chars) // 32, mid, w, h)


def render_record(ver, d, ar, pals, rec, idx, outdir):
    name = cstr(d, u32(d, rec + 4) - ROM_BASE)
    palid = u16(d, rec + 8)
    try:
        pal = pals.bg_palette(palid) if palid != 0xFFFF else gray_palette()
    except Exception:
        pal = gray_palette()
    safe = "".join(c if c.isalnum() else "_" for c in name).strip("_")
    layers = []
    print("%s #%d %s (palette 0x%X)" % (ver, idx, name, palid))
    for n, L in enumerate((0x4C, 0x60, 0x74, 0x88)):
        fid, cid, mid = (u16(d, rec + L + k) for k in (0, 2, 4))
        if fid == 0xFFFF:
            continue
        img, info = render_layer(ar, (fid, cid, mid), pal)
        print("   layer %d: %s" % (n, info))
        if img is None:
            continue
        path = os.path.join(outdir, "%s_%03d_%s_L%d.png" % (ver, idx, safe, n))
        img.save(path)
        layers.append((n, img))
    if layers:
        W = max(i.width for _, i in layers)
        H = max(i.height for _, i in layers)
        comp = Image.new("RGBA", (W, H), pal[0] + (255,))
        for n, img in sorted(layers, reverse=True):     # layer 3 at the back
            comp.alpha_composite(img)
        comp.save(os.path.join(outdir, "%s_%03d_%s.png" % (ver, idx, safe)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ver")
    ap.add_argument("record", nargs="?")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("-o", default="bg_out")
    a = ap.parse_args()
    d = load(a.ver)
    ar = Archive(d)
    pals = PaletteBank(d, ar)
    start, end = find_table(d)
    n = (end - start) // REC_SIZE
    names = [cstr(d, u32(d, start + i * REC_SIZE + 4) - ROM_BASE) for i in range(n)]
    os.makedirs(a.o, exist_ok=True)
    if a.all:
        todo = range(n)
    elif a.record.isdigit():
        todo = [int(a.record)]
    else:
        todo = [i for i, x in enumerate(names) if x.lower() == a.record.lower()]
    for i in todo:
        render_record(a.ver, d, ar, pals, start + i * REC_SIZE, i, a.o)


if __name__ == "__main__":
    main()
