#!/usr/bin/env python3
"""List the music song headers.

Each song header is 0x14 bytes:
  +0x00 u32  number of tracks
  +0x04 u32  timebase, always 480 (0x1E0) ticks per quarter note
  +0x08 ptr  -> list of per-track pointers (byte-aligned sequence streams)
  +0x0C ptr  -> channel map (bytes 00 01 02 ...)
  +0x10 ptr  -> shared table of 0x44-byte records (instruments?)

A list of pointers to the headers sits directly before the header array.
Level records refer to songs by index (level +0x38).

Usage: tools/songs.py us|eu|jp
"""
import sys

from common import ROM_BASE, is_rom_ptr, load, u32

HDR = 0x14


def find_songs(d):
    for x in range(0x600000, 0x800000, 4):
        if (u32(d, x + 4) == 0x1E0 and 1 <= u32(d, x) <= 16
                and is_rom_ptr(u32(d, x + 8)) and is_rom_ptr(u32(d, x + 16))):
            start = x
            break
    else:
        raise SystemExit("no song headers found")
    end = start
    while u32(d, end + 4) == 0x1E0:
        end += HDR
    return start, (end - start) // HDR


def main(ver):
    d = load(ver)
    start, n = find_songs(d)
    print("# %d song headers @ 0x%08X (pointer list @ 0x%08X)"
          % (n, ROM_BASE + start, ROM_BASE + start - 4 * n))
    print("# id  header      tracks  first track stream")
    total = 0
    for i in range(n):
        h = start + i * HDR
        tracks = u32(d, h)
        total += tracks
        first = u32(d, u32(d, h + 8) - ROM_BASE)
        print("%3d  0x%08X  %6d  0x%08X" % (i, ROM_BASE + h, tracks, first))
    print("# total tracks: %d" % total)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "us")
