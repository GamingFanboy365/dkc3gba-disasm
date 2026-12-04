#!/usr/bin/env python3
"""Animation banks (archive type 1): list them and render frames as assembled metasprites.

Bank (unpacked, see decompress.py):
  +0  u16 default palette (archive type 0 index; Sprite_Create uses it when given palette -1)
  +2  u8 animation count, u8 ?; +4 u16 OBJ VRAM tiles to reserve (passed to the tile allocator), u16 pad
  +8  u32 offset[count]                 offset of each animation inside the bank
Animation (frame pointer used by the draw code, US 0x0800A188 etc. = animation +4 + 8*frame):
  +0  u8 frame count, u8 ?, u16 total tiles (all frames)
  +4  frame[count + 1]: {u16 graphics offset, u16 piece list offset, u16 piece count, u16 tile bytes}
      offsets are from the animation start; the extra record after the last frame gives the end offsets.
      If a frame's graphics span is shorter than "tile bytes", it is an archive blob (compression header,
      e.g. 0x30 RLE, see decompress.py).
  piece: {s8 dx, s8 dy, u8 tiles, u8 OAM shape << 2 | size}. dx/dy are relative to the previous piece (the first to
      the sprite origin; flipped sprites subtract dx). Each piece's tiles follow the previous piece's in the frame
      graphics (4bpp, 1D order).
  Frame timing is not stored here (it comes from the caller / actor code).

Usage:
  anims.py <ver> list                      banks with animation and frame counts
  anims.py <ver> show <bank>               animations and frames of one bank
  anims.py <ver> render <bank> [-o dir] [--pal N] [--grey]
                                           one PNG sheet per animation (needs Pillow), in the bank's default palette
"""
import argparse
import os
import struct

from common import load, u16, u32
from decompress import Archive, decompress

OAM_SIZES = {  # (shape, size) -> (w, h) in pixels
    (0, 0): (8, 8), (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
    (1, 0): (16, 8), (1, 1): (32, 8), (1, 2): (32, 16), (1, 3): (64, 32),
    (2, 0): (8, 16), (2, 1): (8, 32), (2, 2): (16, 32), (2, 3): (32, 64),
}


def parse_bank(raw):
    anims = []
    for a in range(raw[2]):
        base = u32(raw, 8 + 4 * a)
        recs = [struct.unpack_from("<4H", raw, base + 4 + 8 * f) for f in range(raw[base] + 1)]
        frames = []
        for (goff, poff, npieces, size), (gend, pend, _, _) in zip(recs, recs[1:]):
            span = raw[base + goff:base + gend]
            if len(span) != size:
                span = decompress(raw, base + goff)[:size]
            pieces = [struct.unpack_from("<bbBB", raw, base + p) for p in range(poff, pend, 4)]
            if len(pieces) != npieces:
                raise ValueError("anim %d: piece count %d != %d" % (a, len(pieces), npieces))
            frames.append({"tiles": span, "pieces": pieces})
        anims.append(frames)
    return anims


def bank(ver, index):
    d = load(ver)
    ar = Archive(d)
    return parse_bank(decompress(d, ar.types[1][index]))


def palette(d, ar, index):
    """Archive type 0 entry -> 16 RGBA colours (colour 0 transparent). Entries are plain BGR555 colours or
    references into a packed palette set (see render_bg.PaletteBank)."""
    from render_bg import PaletteBank
    return [(0, 0, 0, 0)] + [c + (255,) for c in PaletteBank(d, ar).bg_palette(index)[1:16]]


def frame_image(frame, palette=None):
    from PIL import Image
    pal = palette or [(0, 0, 0, 0)] + [(16 * i + 15, 16 * i + 15, 16 * i + 15, 255) for i in range(1, 16)]
    boxes = []
    x = y = 0
    for dx, dy, n, attr in frame["pieces"]:
        x += dx   # piece offsets are relative to the previous piece (sprite draw code accumulates them)
        y += dy
        w, h = OAM_SIZES[(attr >> 2) & 3, attr & 3]
        boxes.append((x, y, w, h, n))
    if not boxes:
        return Image.new("RGBA", (1, 1)), (0, 0)
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    im = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    px = im.load()
    t = 0
    data = frame["tiles"]
    for x, y, w, h, n in boxes:
        for ty in range(h // 8):
            for tx in range(w // 8):
                off = 32 * t
                t += 1
                if off + 32 > len(data):
                    continue
                for yy in range(8):
                    for xx in range(8):
                        b = data[off + yy * 4 + xx // 2]
                        v = (b >> 4) if xx & 1 else (b & 15)
                        if v:
                            px[x - x0 + tx * 8 + xx, y - y0 + ty * 8 + yy] = pal[v]
    return im, (-x0, -y0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ver")
    ap.add_argument("cmd", choices=["list", "show", "render"])
    ap.add_argument("bank", nargs="?", type=lambda s: int(s, 0))
    ap.add_argument("-o", default="anim_out")
    ap.add_argument("--pal", type=lambda s: int(s, 0), help="palette (archive type 0 index) instead of the bank's")
    ap.add_argument("--grey", action="store_true")
    a = ap.parse_args()
    d = load(a.ver)
    ar = Archive(d)
    if a.cmd == "list":
        for i, off in enumerate(ar.types[1]):
            try:
                raw = decompress(d, off)
                anims = parse_bank(raw)
                print("%3d  pal %3d  %3d anims  %4d frames" % (i, u16(raw, 0), len(anims), sum(len(x) for x in anims)))
            except Exception as e:
                print("%3d  error: %s" % (i, e))
        return
    anims = bank(a.ver, a.bank)
    if a.cmd == "show":
        for i, frames in enumerate(anims):
            print("anim %d: %d frames" % (i, len(frames)))
            for f in frames:
                print("   %3d tiles  pieces %s" % (len(f["tiles"]) // 32, f["pieces"]))
        return
    from PIL import Image
    os.makedirs(a.o, exist_ok=True)
    pal = None
    if not a.grey:
        pal = palette(d, ar, a.pal if a.pal is not None else u16(decompress(d, ar.types[1][a.bank]), 0))
    for i, frames in enumerate(anims):
        ims = [frame_image(f, pal) for f in frames]
        if not ims:
            continue
        left = max(o[0] for _, o in ims)
        top = max(o[1] for _, o in ims)
        w = max(left + im.width - o[0] for im, o in ims)
        h = max(top + im.height - o[1] for im, o in ims)
        sheet = Image.new("RGBA", ((w + 2) * len(ims), h + 2), (255, 0, 255, 255))
        for k, (im, o) in enumerate(ims):
            cell = Image.new("RGBA", (w, h), (64, 96, 128, 255))
            cell.alpha_composite(im, (left - o[0], top - o[1]))
            sheet.paste(cell, (k * (w + 2) + 1, 1))
        sheet.save(os.path.join(a.o, "%s_bank%03d_anim%02d.png" % (a.ver, a.bank, i)))
    print("%d animations -> %s" % (len(anims), a.o))


if __name__ == "__main__":
    main()
