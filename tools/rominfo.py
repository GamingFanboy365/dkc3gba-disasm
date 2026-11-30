#!/usr/bin/env python3
"""Identify DKC3 GBA ROMs and print header / layout information.

Usage: tools/rominfo.py [rom.gba ...]   (defaults to baserom_{us,eu,jp}.gba)
"""
import hashlib
import os
import sys
import zlib

from common import VERSIONS, baserom_path, identify, u32


def header_checksum(d):
    c = 0
    for b in d[0xA0:0xBD]:
        c = (c - b) & 0xFF
    return (c - 0x19) & 0xFF


def layout(d, block=0x10000):
    runs = []
    for i in range(0, len(d), block):
        blk = d[i:i + block]
        t = "FF-pad" if blk.count(0xFF) == block else ("00-pad" if blk.count(0) == block else "data")
        if runs and runs[-1][0] == t:
            runs[-1][2] = i + block
        else:
            runs.append([t, i, i + block])
    return runs


def main(paths):
    for p in paths:
        if not os.path.exists(p):
            print("%s: missing" % p)
            continue
        d = open(p, "rb").read()
        ident = identify(d)
        print("== %s" % p)
        print("  identified : %s" % (ident[1] if ident else "UNKNOWN (bad dump or hack?)"))
        print("  size       : 0x%X" % len(d))
        print("  sha1       : %s" % hashlib.sha1(d).hexdigest())
        print("  crc32      : %08x" % zlib.crc32(d))
        print("  title/code : %s / %s  maker %s  version %d"
              % (d[0xA0:0xAC].rstrip(b"\0").decode(), d[0xAC:0xB0].decode(), d[0xB0:0xB2].decode(), d[0xBC]))
        ok = header_checksum(d) == d[0xBD]
        print("  hdr chksum : 0x%02X (%s)" % (d[0xBD], "ok" if ok else "BAD"))
        for tag in (b"EEPROM_V", b"SRAM_V", b"FLASH_V", b"FLASH512_V", b"FLASH1M_V"):
            i = d.find(tag)
            if i >= 0:
                print("  save lib   : %s @ 0x%X" % (d[i:i + 11].decode(), i))
        print("  crt0 main  : 0x%08X  (sp_irq 0x%X, sp_sys 0x%X)"
              % (u32(d, 0x254), u32(d, 0xF4), u32(d, 0xF8)))
        print("  layout     : " + ", ".join("%s 0x%X-0x%X" % tuple(r) for r in layout(d)))


if __name__ == "__main__":
    args = sys.argv[1:] or [baserom_path(v) for v in VERSIONS]
    main(args)
