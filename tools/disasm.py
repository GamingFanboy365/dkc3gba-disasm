#!/usr/bin/env python3
"""Quick Thumb/ARM disassembler for a ROM address range (needs `pip install capstone`).

Annotates PC-relative literal loads with the loaded value, and BL targets.

Usage: tools/disasm.py <ver> <addr> [length=0x100] [--arm]
"""
import argparse

from capstone import CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, Cs

from common import ROM_BASE, load, u32


def disasm(d, addr, length, arm=False, labels=None):
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM if arm else CS_MODE_THUMB)
    md.skipdata = True
    off = addr - ROM_BASE
    out = []
    for ins in md.disasm(d[off:off + length], addr):
        txt = "%08X: %-8s %s" % (ins.address, ins.mnemonic, ins.op_str)
        note = ""
        if ins.mnemonic.startswith("ldr") and "[pc, #" in ins.op_str:
            imm = int(ins.op_str.split("#")[1].rstrip("]"), 0)
            base = ((ins.address + (8 if arm else 4)) & ~3)
            lit = base + imm
            val = u32(d, lit - ROM_BASE)
            note = "=0x%08X  @0x%08X" % (val, lit)
            if labels and val in labels:
                note += " " + labels[val]
        elif ins.mnemonic in ("bl", "blx", "b") or ins.mnemonic.startswith("b"):
            pass
        out.append(txt + ("    ; " + note if note else ""))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ver")
    ap.add_argument("addr", type=lambda s: int(s, 0))
    ap.add_argument("length", nargs="?", default=0x100, type=lambda s: int(s, 0))
    ap.add_argument("--arm", action="store_true")
    a = ap.parse_args()
    addr = a.addr if a.addr >= ROM_BASE else a.addr + ROM_BASE
    print("\n".join(disasm(load(a.ver), addr & ~1, a.length, a.arm)))


if __name__ == "__main__":
    main()
