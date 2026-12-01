#!/usr/bin/env python3
"""Dump the game text (archive type 8 text banks).

Bank layout (GetText @ US 0x08002E60, TextCache_LoadGroup @ 0x08002C94):
  u32 group_count
  group_count x {u16 first_id, u16 last_id, u32 offset}   offsets are relative to the index table below
  u16 index[]  per string id: offset/4 of the string record inside its unpacked group
  groups: each a normal archive blob (compression header + data, see decompress.py)
String record (in the unpacked group, at index*4): u32 ?, then the text (NUL-terminated).
Bank 0..n-2 = main text per language (EU: 5 languages), the last bank = secondary text, ids >= 10000.

Usage: text.py <ver> [bank]
"""
import sys

from common import load, u16, u32
from decompress import Archive, decompress


def bank_strings(d, off):
    n = u32(d, off)
    groups = [(u16(d, off + 4 + 8 * g), u16(d, off + 6 + 8 * g), u32(d, off + 8 + 8 * g)) for g in range(n)]
    base = off + 4 + 8 * n
    out = {}
    for first, last, goff in groups:
        try:
            data = decompress(d, base + goff)
        except Exception as e:
            for i in range(first, last + 1):
                out[i] = (None, "<group unpack failed: %s>" % e)
            continue
        for i in range(first, last + 1):
            rec = u16(d, base + 2 * (i - 10000 if i >= 10000 else i)) * 4   # index is per bank (GetText subtracts 10000)
            if rec + 4 > len(data):
                out[i] = (None, "<bad offset>")
                continue
            head = u32(data, rec)
            end = data.find(b"\0", rec + 4)
            out[i] = (head, data[rec + 4:end if end >= 0 else len(data)].decode("latin1"))
    return out


def main():
    ver = sys.argv[1]
    d = load(ver)
    ar = Archive(d)
    banks = range(len(ar.types[8])) if len(sys.argv) < 3 else [int(sys.argv[2])]
    for b in banks:
        strings = bank_strings(d, ar.types[8][b])
        print("# %s text bank %d: %d strings" % (ver, b, len(strings)))
        for i, (h, s) in sorted(strings.items()):
            print("%5d  %s  %r" % (i, ("%08X" % h) if h is not None else "--------", s))


if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)   # allow `text.py us | head`
    main()
