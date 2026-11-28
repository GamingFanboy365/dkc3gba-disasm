#!/usr/bin/env python3
"""Dump the level/screen descriptor table.

Each entry is 0x9C bytes; +0x00 is a pointer to an internal (developer)
name string, +0x04 and +0x06 are u16 fields (see docs/notes.md).
The table is located by searching for the record that points at
"Trev's Test Level" and walking outwards.

Usage: tools/levels.py us|eu|jp|rom.gba
"""
import sys

from common import ROM_BASE, cstr, load, u16, u32

REC_SIZE = 0x9C


def find_table(d):
    name = d.find(b"Trev's Test Level\0")
    if name < 0:
        raise SystemExit("anchor string not found")
    anchor = d.find((ROM_BASE + name).to_bytes(4, "little"))

    def is_rec(a):
        p = u32(d, a)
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


def main(arg):
    d = load(arg)
    start, end = find_table(d)
    n = (end - start) // REC_SIZE
    print("# table @ 0x%08X, %d entries of 0x%X bytes" % (ROM_BASE + start, n, REC_SIZE))
    print("# idx  rom_addr    +04   +06   name")
    for i in range(n):
        r = start + i * REC_SIZE
        print("%4d  0x%08X  %04X  %04X  %s"
              % (i, ROM_BASE + r, u16(d, r + 4), u16(d, r + 6), cstr(d, u32(d, r) - ROM_BASE)))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "us")
