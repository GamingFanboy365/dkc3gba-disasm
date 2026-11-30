#!/usr/bin/env python3
"""Build the IPS patches in patches/ from the descriptions below (no ROM data is stored).

proto_poisonous_pipeline_fix.ips  (prototype A5NE only)
    Poisonous Pipeline crashes the prototype on load: CellList_Query0/1/2 keep a 64-entry
    cell list on the stack (sub sp,#0x104) but seven type-6 entries in that room cover
    72 grid cells; the overflow overwrites the saved LR and the game jumps into EWRAM.
    Retail uses 0x124-byte (72-entry) buffers. This patch applies the retail sizes.
"""
import os
import struct

from common import REPO_ROOT, ROM_BASE, identify, load

PATCHES = {
    "proto_poisonous_pipeline_fix.ips": ("e3", [
        # (address, old halfword, new halfword)
        (0x0800631E, 0xB0C1, 0xB0C9), (0x0800632A, 0xB041, 0xB049),   # CellList_Query0 sub/add sp
        (0x08006332, 0xB0C1, 0xB0C9), (0x0800635C, 0xB041, 0xB049),   # CellList_Query1
        (0x08006366, 0xB0C1, 0xB0C9), (0x08006390, 0xB041, 0xB049),   # CellList_Query2
    ]),
}


def ips(records):
    out = bytearray(b"PATCH")
    for off, data in records:
        out += struct.pack(">I", off)[1:] + struct.pack(">H", len(data)) + data
    return bytes(out + b"EOF")


def main():
    os.makedirs(os.path.join(REPO_ROOT, "patches"), exist_ok=True)
    for name, (ver, edits) in PATCHES.items():
        d = load(ver)
        recs = []
        for addr, old, new in edits:
            off = addr - ROM_BASE
            cur = d[off] | d[off + 1] << 8
            if cur != old:
                raise SystemExit("%s: 0x%08X is %04X, expected %04X" % (name, addr, cur, old))
            recs.append((off, bytes([new & 0xFF, new >> 8])))
        open(os.path.join(REPO_ROOT, "patches", name), "wb").write(ips(recs))
        print("wrote patches/%s (%d edits for %s)" % (name, len(recs), identify(d)[1]))


if __name__ == "__main__":
    main()
