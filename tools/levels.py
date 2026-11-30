#!/usr/bin/env python3
"""Dump the level/screen descriptor table (0x9C-byte records).

Record layout (see docs/notes.md, "?" = unconfirmed):
  +0x00 u32  record index (0..N-1)
  +0x04 ptr  internal developer name
  +0x08 u16  ? id shared by a level and its bonus rooms (0x16F-0x1DA)
  +0x0A u16  ? (0xFFFF on non-gameplay screens; checked by code)
  +0x0C u16  ?
  +0x0E u16  world-map number (0x11-0x1A) or 0xFFFF
  +0x1C u32  level number incl. bosses (0xFFFFFFFF = none)
  +0x28 u32  level number excl. bosses
  +0x34 u32  ?
  +0x38 u32  music: index into the 31-song table
  +0x40 u32  bonus-room type (BR rooms only)
  +0x44 u32  bonus-room time limit (seconds)
  +0x48 u32  bonus-room target count
  +0x4C 4 x 0x14-byte background-layer blocks

The table is located by searching for the record that points at
"Trev's Test Level" and walking outwards.

Usage: tools/levels.py us|eu|jp|rom.gba
"""
import sys

from common import ROM_BASE, cstr, load, u16, u32

REC_SIZE = 0x9C


def find_table(d):
    """Return (start, end) file offsets of the record array."""
    name = d.find(b"Trev's Test Level\0")
    if name < 0:
        raise SystemExit("anchor string not found")
    anchor = d.find((ROM_BASE + name).to_bytes(4, "little")) - 4

    def is_rec(a):
        p = u32(d, a + 4)
        # all names live in one string pool next to the anchor string
        if not (ROM_BASE + name - 0x4000 <= p < ROM_BASE + name + 0x4000):
            return False
        o = p - ROM_BASE
        end = d.find(b"\0", o, o + 64)
        return end > o and all(0x20 <= c < 0x7F for c in d[o:end])

    start = anchor
    while is_rec(start - REC_SIZE):
        start -= REC_SIZE
    end = anchor
    while is_rec(end):
        end += REC_SIZE
    return start, end


def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


def main(arg):
    d = load(arg)
    start, end = find_table(d)
    n = (end - start) // REC_SIZE
    print("# table @ 0x%08X, %d entries of 0x%X bytes" % (ROM_BASE + start, n, REC_SIZE))
    print("# idx  rom_addr    +08   +0A   +0C   map  lvl  lvl2 music bonus(type,time,count)  name")
    for i in range(n):
        r = start + i * REC_SIZE
        world = u16(d, r + 0xE)
        bonus = ""
        if u32(d, r + 0x40):
            bonus = "%d,%d,%d" % (u32(d, r + 0x40), u32(d, r + 0x44), u32(d, r + 0x48))
        print("%4d  0x%08X  %04X  %04X  %04X  %4s %4d %4d %5d  %-22s %s"
              % (u32(d, r), ROM_BASE + r, u16(d, r + 8), u16(d, r + 0xA), u16(d, r + 0xC),
                 "%02X" % world if world != 0xFFFF else "-",
                 s32(u32(d, r + 0x1C)), s32(u32(d, r + 0x28)), s32(u32(d, r + 0x38)),
                 bonus, cstr(d, u32(d, r + 4) - ROM_BASE)))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "us")
