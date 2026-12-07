#!/usr/bin/env python3
"""Generate a byte-matching, re-assemblable disassembly of a DKC3 GBA ROM.

    tools/gen_asm.py <ver>          writes asm/<ver>/*.s and builds build/<ver>.gba,
                                    iterating until the build matches the baserom

Method
  * Recursive descent over Thumb and ARM code from known entry points: crt0 (ARM, 0x08000000),
    every symbol in symbols/<ver>.sym, Thumb function pointers found anywhere in the ROM that
    land on a PUSH, and everything reachable from those (B/BL/Bcc, BX PC veneers,
    `add rX, pc, #1; bx rX` ARM->Thumb switches, odd ROM pointers loaded from literal pools).
  * Literal pools referenced by PC-relative LDR become `.word`; jump tables of the form
    `cmp rN,#K ... ldr rM,=T ... mov pc,rX` become `.word label` tables and are followed.
  * Everything not proven to be code is `.incbin` from the baserom (no ROM data in the source).
  * Validation loop: anything the assembler rejects (arm7tdmi) or encodes differently is
    replaced by raw `.hword`/`.word` and the build repeats until it is byte-identical.

The output is meant to be regenerated as analysis improves (more symbols -> more names and
more code found). Hand edits belong in symbols/ and docs/, not in asm/.
"""
import hashlib
import os
import re
import subprocess
import sys

from capstone import CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, Cs

from common import REPO_ROOT, ROM_BASE, load, u16, u32
from symbols import read_syms

CODE_LIMIT = 0x100000           # all game code lives in the first 1 MiB
CHUNK = 0x10000                 # one .s file per 64 KiB of the code area

THUMB_BAD = {"blx", "cbz", "cbnz", "cpsid", "cpsie", "rev", "rev16", "revsh", "sxth", "sxtb", "uxth",
             "uxtb", "setend", "bkpt", "udf", "yield", "wfe", "wfi", "sev", "nop", "hlt"}
ARM_BAD_PREFIX = ("movw", "movt", "ldrd", "strd", "blx", "clz", "q", "pld", "bkpt", "ldrex", "strex",
                  "v", "mcr", "mrc", "ldc", "stc", "cdp", "udf", "sxt", "uxt", "rev", "smla", "smul",
                  "smla", "smlal", "usat", "ssat", "sel", "pkh", "bfi", "bfc", "ubfx", "sbfx", "rbit",
                  "dmb", "dsb", "isb", "wfi", "wfe", "sev", "yield", "nop", "cps", "srs", "rfe", "setend",
                  "uadd", "usub", "sadd", "ssub", "uqadd", "smmul", "smmla", "usad", "hvc", "smc", "eret",
                  "lda", "stl", "crc", "aes", "sha", "it")
# the sound code's asserts are the permanently undefined ARM instruction 0xE7FFFFFF
ARM_TRAP = 0xE7FFFFFF
THUMB_TRAP = 0xEFFF     # undefined in Thumb (ARMv4T); capstone reads it as the first half of a 32-bit instruction
# SMULL/SMLAL (ARMv4 long multiplies, valid on the ARM7TDMI) share the "smul"/"smla" prefixes of the v5TE forms
ARM_LONG_MUL = re.compile(r"^(smull|smlal)s?(eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le)?$")
CONDS = ("eq", "ne", "cs", "hs", "cc", "lo", "mi", "pl", "vs", "vc", "hi", "ls", "ge", "lt", "gt", "le", "al")


def is_branch(mn):
    return mn == "b" or (mn.startswith("b") and mn[1:] in CONDS)


class Disasm:
    def __init__(self, ver):
        self.ver = ver
        self.d = load(ver)
        self.th = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        self.arm = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        self.insn = {}          # offset -> (size, mode, mnemonic, op_str)
        self.words = {}         # offset -> ("lit"|"table"|"trap", value)
        self.labels = {}        # offset -> name
        self.funcs = set()      # offsets of function entries
        self.lit_labels = set() # literal words referenced by PC-relative loads
        self.forced_raw = set() # offsets that must be emitted raw
        self.thumb_traps = set() # offsets of Thumb 0xEFFF assert traps
        allsyms = read_syms(ver)
        self.data_syms = {a: n for a, n, c in allsyms if c.startswith("data")}   # absolute value -> name
        # 'local.' symbols name an address inside a function (an epilogue or label reached by a long bl used
        # as a goto): emitted as a plain label, never as a function entry
        self.local_syms = {a - ROM_BASE: n for a, n, c in allsyms if c.startswith("local")}
        self.syms = {a - ROM_BASE: n for a, n, c in allsyms
                     if not c.startswith("data") and not c.startswith("local")}
        self.arm_syms = {a - ROM_BASE for a, n, c in allsyms if c.startswith("arm")}
        # a 'local. arm.' symbol is ARM code; local symbols are decoded too (code reached only by a computed jump
        # or a return address), but stay plain labels
        # A local without 'arm' or 'Thumb' in its comment takes the mode of the function it sits in.
        self.local_arm = set()
        owner_arm = False
        for a, n, c in sorted(allsyms):
            if c.startswith("data"):
                continue
            if not c.startswith("local"):
                owner_arm = c.startswith("arm")
                continue
            if " arm" in c[:12] or (owner_arm and "thumb" not in c.lower()):
                self.local_arm.add(a - ROM_BASE)

    # ---------------------------------------------------------------- decoding
    def decode(self, off, mode):
        md = self.th if mode == "t" else self.arm
        size = 2 if mode == "t" else 4
        if off < 0 or off + size > CODE_LIMIT:
            return None
        for i in md.disasm(self.d[off:off + (4 if mode == "t" else 4)], ROM_BASE + off, count=1):
            if mode == "t":
                if i.size == 4 and i.mnemonic != "bl":
                    return None
                if i.mnemonic in THUMB_BAD or i.mnemonic.startswith("it"):
                    return None
            else:
                if i.mnemonic.startswith(ARM_BAD_PREFIX) and not i.mnemonic.startswith(("ldrsb", "ldrsh")) \
                        and not ARM_LONG_MUL.match(i.mnemonic):
                    return None
            return (i.size, mode, i.mnemonic, i.op_str)
        return None

    def explore(self, entries):
        work = list(entries)
        while work:
            off, mode = work.pop()
            while True:
                if off in self.insn or off in self.words:
                    break
                r = self.decode(off, mode)
                if r is None:
                    if mode == "a" and off % 4 == 0 and u32(self.d, off) == ARM_TRAP:
                        self.words[off] = ("trap", ARM_TRAP)          # assert: undefined instruction, no fall-through
                    elif mode == "t" and u16(self.d, off) == THUMB_TRAP:
                        self.thumb_traps.add(off)                     # Thumb assert trap
                    break
                size, _, mn, ops = r
                self.insn[off] = r
                nxt = off + size
                stop = False
                if mode == "t":
                    stop = self.flow_thumb(off, mn, ops, work)
                else:
                    stop = self.flow_arm(off, mn, ops, work)
                if stop:
                    break
                off = nxt

    def target(self, ops):
        m = re.match(r"#(0x[0-9a-f]+|\d+)$", ops.strip())
        return int(m.group(1), 0) - ROM_BASE if m else None

    def add_literal(self, lit, work, mode_hint):
        if lit + 4 > len(self.d) or lit < 0:
            return
        if lit not in self.words:
            self.words[lit] = ("lit", u32(self.d, lit))
        self.lit_labels.add(lit)
        v = u32(self.d, lit)
        if ROM_BASE <= v < ROM_BASE + CODE_LIMIT and v & 1:
            t = (v & ~1) - ROM_BASE
            if (u16(self.d, t) & 0xFF00) == 0xB500:          # odd pointer to PUSH {..,lr}: Thumb function
                self.funcs.add(t)
                work.append((t, "t"))

    def flow_thumb(self, off, mn, ops, work):
        if mn == "bl":
            t = self.target(ops)
            if t is not None:
                self.funcs.add(t)
                work.append((t, "t"))
            return False
        if is_branch(mn):
            t = self.target(ops)
            if t is not None:
                self.labels.setdefault(t, None)
                work.append((t, "t"))
            return mn == "b"
        if mn == "ldr" and "[pc, #" in ops:
            imm = int(ops.split("#")[1].rstrip("]"), 0)
            self.add_literal(((off + 4) & ~3) + imm, work, "t")
            return False
        if mn == "bx":
            ret = self.thumb_return_addr(off)
            if ret is not None:
                self.labels.setdefault(ret, None)
                work.append((ret, "t"))
            self.literal_jump(off - 2, ops.strip(), work)          # ldr rA, =target ; bx rA
            if ops.strip() == "pc":                          # Thumb -> ARM veneer
                a = (off + 4) & ~3
                self.funcs.add(a)
                self.arm_syms.add(a)
                work.append((a, "a"))
            return True
        if mn == "pop" and "pc" in ops:
            return True
        if mn in ("mov", "add") and ops.startswith("pc"):
            self.jump_table(off, work)
            return True
        return False

    def literal_jump(self, at, reg, work):
        """the instruction at 'at' is 'ldr reg, [pc, #n]' and a bx reg follows: the literal is a jump target
        (odd: Thumb, 4-aligned: ARM) and is decoded as a label."""
        p = self.insn.get(at)
        if not p or p[2] != "ldr" or not p[3].startswith(reg + ", [pc, #"):
            return
        imm = int(p[3].split("#")[1].rstrip("]"), 0)
        lit = ((at + 4) & ~3) + imm if p[1] == "t" else at + 8 + imm
        if not 0 <= lit < len(self.d) - 3:
            return
        v = u32(self.d, lit)
        if not ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
            return
        if v & 1:
            self.labels.setdefault((v & ~1) - ROM_BASE, None)
            work.append(((v & ~1) - ROM_BASE, "t"))
        elif not v & 3:
            self.labels.setdefault(v - ROM_BASE, None)
            work.append((v - ROM_BASE, "a"))

    def thumb_return_addr(self, off):
        """bx at off preceded by 'mov rA, pc; adds rA, #k; mov lr, rA' or 'ldr rA, =ret; mov lr, rA' (other
        instructions may sit between mov lr and the bx): the call returns there (Thumb)."""
        for back in range(2, 10, 2):
            r = self.insn.get(off - back)
            if r and r[2] == "mov" and re.match(r"lr, r\d+$", r[3]):
                ra = r[3].split(", ")[1]
                a = self.insn.get(off - back - 2)
                m = self.insn.get(off - back - 4)
                if a and m and a[2] == "adds" and re.match(ra + r", #", a[3]) and m[2] == "mov" and m[3] == ra + ", pc":
                    k = int(a[3].split("#")[1], 0)
                    return ((off - back - 4) + 4 + k) & ~1
                if a and a[2] == "ldr" and a[3].startswith(ra + ", [pc, #"):          # ldr rA, =ret ; mov lr, rA
                    lit = ((off - back - 2 + 4) & ~3) + int(a[3].split("#")[1].rstrip("]"), 0)
                    v = u32(self.d, lit)
                    if ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
                        return (v & ~1) - ROM_BASE
                return None
        return None

    def jump_table(self, off, work):
        """cmp rN,#K ... ldr rM,[pc,#] (=T) ... mov pc, rX  ->  K+1 words at T."""
        k = table = None
        for back in range(2, 34, 2):
            r = self.insn.get(off - back)
            if not r:
                continue
            _, _, mn, ops = r
            if table is None and mn == "ldr" and "[pc, #" in ops:
                imm = int(ops.split("#")[1].rstrip("]"), 0)
                v = u32(self.d, ((off - back + 4) & ~3) + imm)
                if ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
                    table = v - ROM_BASE
            if k is None and mn == "cmp" and re.match(r"r\d+, #", ops):
                k = int(ops.split("#")[1], 0)
        if table is None or k is None or k > 256:
            return
        for i in range(k + 1):
            w = table + 4 * i
            v = u32(self.d, w)
            if not ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
                break
            self.words[w] = ("table", v)
            t = (v & ~1) - ROM_BASE
            self.labels.setdefault(t, None)
            work.append((t, "t"))

    def flow_arm(self, off, mn, ops, work):
        base = mn
        cond_always = not any(mn.endswith(c) for c in CONDS[:-1]) or mn in ("bls",)  # 'bls' etc handled below
        if base in ("bl",) or (base.startswith("bl") and base[2:] in CONDS):
            t = self.target(ops)
            if t is not None:
                self.funcs.add(t)
                self.arm_syms.add(t)
                work.append((t, "a"))
            return False
        if is_branch(base):
            t = self.target(ops)
            if t is not None:
                self.labels.setdefault(t, None)
                work.append((t, "a"))
            return base == "b"
        if base.startswith("ldr") and "[pc, #" in ops:
            m = re.search(r"\[pc, #(-?0x[0-9a-f]+|-?\d+)\]", ops)
            if m:
                self.add_literal(off + 8 + int(m.group(1), 0), work, "a")
            if ops.startswith("pc"):
                if m:
                    v = u32(self.d, off + 8 + int(m.group(1), 0)) if 0 <= off + 8 + int(m.group(1), 0) < len(self.d) - 3 else 0
                    if ROM_BASE <= v < ROM_BASE + CODE_LIMIT and not v & 3:     # ARM jump target (ldr pc, =label)
                        self.labels.setdefault(v - ROM_BASE, None)
                        work.append((v - ROM_BASE, "a"))
                return base == "ldr"
            return False
        if base.startswith("bx"):
            for back in (4, 8):                                       # add lr, pc, #n / mov lr, pc before the call
                p = self.insn.get(off - back)
                if p and p[1] == "a" and p[2] == "add" and p[3].startswith("lr, pc, #"):
                    ret = off - back + 8 + int(p[3].split("#")[1], 0)
                    self.labels.setdefault(ret, None)
                    work.append((ret, "a"))
                    break
                if p and p[1] == "a" and p[2] == "mov" and p[3] == "lr, pc":
                    ret = off - back + 8
                    self.labels.setdefault(ret, None)
                    work.append((ret, "a"))
                    break
            prev = self.insn.get(off - 4)
            reg = ops.strip()
            self.literal_jump(off - 4, reg, work)                   # ldr rA, =target ; bx rA
            if prev and prev[2] == "add" and prev[3].startswith(reg + ", pc, #"):
                imm = int(prev[3].split("#")[1], 0)
                dst = off - 4 + 8 + imm
                if dst & 1:
                    self.funcs.add(dst & ~1)
                    work.append((dst & ~1, "t"))
            return base == "bx"
        if (base in ("pop", "ldm", "ldmia", "ldmfd") or base.startswith(("pop", "ldm"))) and "pc" in ops:
            return base in ("pop", "ldm", "ldmia", "ldmfd")
        if base in ("mov", "movs", "add", "sub") and ops.startswith("pc,"):
            m = re.match(r"pc, pc, #(0x[0-9a-f]+|\d+)$", ops)
            if m and base in ("add", "sub"):                          # add/sub pc, pc, #n: a plain jump
                t = off + 8 + (1 if base == "add" else -1) * int(m.group(1), 0)
                self.labels.setdefault(t, None)
                work.append((t, "a"))
            return True
        return False

    def run(self):
        d = self.d
        entries = [(0, "a")]
        for off in self.syms:
            if off < CODE_LIMIT:
                entries.append((off, "a" if off in self.arm_syms else "t"))
                self.funcs.add(off)
        # a ROM data symbol inside the code area covers everything up to the next symbol: pointer-like words found
        # by the scan below that land there are chance matches, not functions
        import bisect
        rom_data = {a - ROM_BASE for a in self.data_syms if ROM_BASE <= a < ROM_BASE + CODE_LIMIT}
        marks = sorted(set(self.syms) | set(self.local_syms) | rom_data)

        def in_data(t):
            k = bisect.bisect_right(marks, t) - 1
            return k >= 0 and marks[k] in rom_data

        for w in range(0, len(d) - 3, 4):                    # Thumb function pointers in data
            v = u32(d, w)
            if v & 1 and ROM_BASE <= v < ROM_BASE + CODE_LIMIT:
                t = (v & ~1) - ROM_BASE
                if (u16(d, t) & 0xFF00) == 0xB500 and not in_data(t):   # PUSH {.., lr}
                    entries.append((t, "t"))
                    self.funcs.add(t)
        # locals go first in the list, so they are decoded last: code that flow reaches keeps its own mode
        entries[:0] = [(off, "a" if off in self.local_arm else "t") for off in sorted(self.local_syms)
                       if off < CODE_LIMIT]
        self.explore(entries)
        self.funcs -= set(self.local_syms)
        for off, name in self.local_syms.items():
            self.labels[off] = name

    # ---------------------------------------------------------------- emission
    def label_name(self, off):
        if off in self.syms:
            return self.syms[off]
        if off in self.local_syms:
            return self.local_syms[off]
        if off in self.funcs:
            return ("arm_" if off in self.arm_syms else "sub_") + "%08X" % (ROM_BASE + off)
        return "_%08X" % (ROM_BASE + off)

    def is_pad(self, off):
        """a zero (or nop 0x46C0) halfword that 4-aligns what follows a Thumb jump/return: alignment padding"""
        if off % 4 != 2 or off in self.insn or off in self.forced_raw or u16(self.d, off) not in (0, 0x46C0):
            return False
        p = self.insn.get(off - 2)
        if not p or p[1] != "t" or off - 2 in self.forced_raw:
            return False
        mn, ops = p[2], p[3]
        if not (mn in ("bx", "b") or (mn == "pop" and "pc" in ops) or (mn in ("mov", "add") and ops.startswith("pc"))):
            return False
        nxt = off + 2
        return nxt in self.words or nxt in self.insn or nxt in self.funcs or nxt in self.syms

    def layout(self):
        """Walk the code area; return list of items (off, kind, size, payload)."""
        items = []
        off = 0
        end = max([o + r[0] for o, r in self.insn.items()] + [w + 4 for w in self.words])
        end = (end + 3) & ~3
        self.code_end = end
        raw_start = None
        while off < end:
            if off in self.insn and off not in self.forced_raw:
                size = self.insn[off][0]
                if all((off + k) not in self.words for k in range(size)):
                    if raw_start is not None:
                        items.append((raw_start, "raw", off - raw_start, None))
                        raw_start = None
                    items.append((off, "insn", size, self.insn[off]))
                    off += size
                    continue
            if off in self.words and off % 4 == 0 and off not in self.forced_raw:
                if raw_start is not None:
                    items.append((raw_start, "raw", off - raw_start, None))
                    raw_start = None
                items.append((off, "word", 4, self.words[off]))
                off += 4
                continue
            if self.is_pad(off) or (off in self.thumb_traps and off not in self.insn):
                if raw_start is not None:
                    items.append((raw_start, "raw", off - raw_start, None))
                    raw_start = None
                items.append((off, "pad", 2, u16(self.d, off)))
                off += 2
                continue
            if off in self.forced_raw and off in self.insn:
                if raw_start is not None:
                    items.append((raw_start, "raw", off - raw_start, None))
                    raw_start = None
                items.append((off, "forced", self.insn[off][0], self.insn[off]))
                off += self.insn[off][0]
                continue
            if raw_start is None:
                raw_start = off
            off += 1
        if raw_start is not None:
            items.append((raw_start, "raw", end - raw_start, None))
        # split raw runs at label positions
        wanted = set(self.labels) | self.funcs | self.lit_labels
        out = []
        for it in items:
            if it[1] != "raw":
                out.append(it)
                continue
            s, n = it[0], it[2]
            cuts = sorted(x for x in wanted if s < x < s + n)
            prev = s
            for c in cuts + [s + n]:
                if c > prev:
                    out.append((prev, "raw", c - prev, None))
                prev = c
        self.items = out
        self.boundaries = {it[0] for it in out}

    def fmt_insn(self, off, size, mode, mn, ops):
        if mn in ("bl",) or is_branch(mn) or (mode == "a" and mn.startswith("bl") and mn[2:] in CONDS):
            t = self.target(ops)
            if t is None or t not in self.boundaries:
                return None
            return "%s %s" % (mn, self.label_name(t))
        if mn == "ldr" and "[pc, #" in ops:
            m = re.match(r"(\w+), \[pc, #(-?0x[0-9a-f]+|-?\d+)\]$", ops)
            if m:
                imm = int(m.group(2), 0)
                lit = (((off + 4) & ~3) + imm) if mode == "t" else off + 8 + imm
                if lit in self.boundaries and lit in self.words and lit % 4 == 0 and (mode == "a" or lit > off):
                    v = u32(self.d, lit)
                    shown = self.data_syms.get(v, "0x%08X" % v)
                    return "ldr %s, _%08X @ =%s" % (m.group(1), ROM_BASE + lit, shown)
        if mode == "t" and mn == "add":
            m = re.match(r"(r\d+), sp, \1$", ops)
            if m:
                return "add %s, sp" % m.group(1)
        if mn == "adr":
            m = re.match(r"(\w+), #(-?0x[0-9a-f]+|-?\d+)", ops)
            if not m:
                return None
            imm = int(m.group(2), 0)
            return ("add %s, pc, #%d" % (m.group(1), imm)) if imm >= 0 else ("sub %s, pc, #%d" % (m.group(1), -imm))
        ops = ops.replace("apsr", "cpsr")
        return ("%s %s" % (mn, ops)).strip()

    def emit(self):
        ver = self.ver
        outdir = os.path.join(REPO_ROOT, "asm", ver)
        os.makedirs(outdir, exist_ok=True)
        for f in os.listdir(outdir):
            if f.endswith((".s", ".inc")):
                os.remove(os.path.join(outdir, f))
        baserom = "baserom_%s.gba" % ver
        files = {}
        self.line_map = {}
        mode = None
        for off, kind, size, payload in self.items:
            ch = off // CHUNK
            fname = "code_%02X.s" % ch
            lines = files.setdefault(fname, ["@ %s code area 0x%08X-0x%08X (generated by tools/gen_asm.py)" % (
                ver, ROM_BASE + ch * CHUNK, ROM_BASE + min((ch + 1) * CHUNK, self.code_end))])
            if kind == "word" and off in self.lit_labels and not (off in self.labels or off in self.funcs or off in self.syms):
                lines.append("_%08X:" % (ROM_BASE + off))
            if off in self.labels or off in self.funcs or off in self.syms:
                name = self.label_name(off)
                if off in self.funcs or off in self.syms:
                    lines.append("")
                    if kind in ("insn", "forced") and payload[1] == "t":
                        lines.append("\tthumb_func_start %s" % name)
                        mode = "t"
                    elif kind in ("insn", "forced"):
                        lines.append("\tarm_func_start %s" % name)
                        mode = "a"
                lines.append("%s:" % name)
                if off in self.labels and name != "_%08X" % (ROM_BASE + off):
                    lines.append("_%08X:" % (ROM_BASE + off))      # plain alias (no Thumb bit) for tables
            if kind == "insn":
                m = payload[1]
                if m != mode:
                    lines.append("\t.%s" % ("thumb" if m == "t" else "arm"))
                    mode = m
                text = self.fmt_insn(off, size, m, payload[2], payload[3])
                if text is None:
                    kind = "forced"
                else:
                    self.line_map[(fname, len(lines) + 1)] = off
                    lines.append("\t%s" % text)
                    continue
            if kind == "pad":
                if payload == THUMB_TRAP:
                    lines.append("\t.hword 0x%04X @ undefined instruction (assert trap)" % payload)
                else:
                    lines.append("\t.hword 0x%04X @ alignment padding" % payload)
                continue
            if kind == "forced":
                if size == 2:
                    lines.append("\t.hword 0x%04X" % u16(self.d, off))
                else:
                    if payload[1] == "t":
                        lines.append("\t.hword 0x%04X, 0x%04X" % (u16(self.d, off), u16(self.d, off + 2)))
                    else:
                        lines.append("\t.word 0x%08X" % u32(self.d, off))
                continue
            if kind == "word":
                v = payload[1]
                t = (v & ~1) - ROM_BASE
                if payload[0] == "trap":
                    lines.append("\t.word 0x%08X @ undefined instruction (assert trap)" % v)
                elif payload[0] == "table" and 0 <= t < CODE_LIMIT and t in self.boundaries and not v & 1:
                    lines.append("\t.word _%08X" % (ROM_BASE + t))
                elif v & 1 and 0 <= t < CODE_LIMIT and t in self.boundaries and t in self.funcs:
                    lines.append("\t.word %s+1" % self.label_name(t))
                elif v in self.data_syms:
                    lines.append("\t.word %s" % self.data_syms[v])
                else:
                    lines.append("\t.word 0x%08X" % v)
                continue
            if kind == "raw":
                lines.append('\t.incbin "%s", 0x%X, 0x%X' % (baserom, off, size))
        for fname, lines in files.items():
            open(os.path.join(outdir, fname), "w").write("\n".join(lines) + "\n")
        with open(os.path.join(outdir, "data_syms.inc"), "w") as f:
            f.write("@ data symbols for %s (from symbols/%s.sym)\n" % (ver, ver))
            for v, n in sorted(self.data_syms.items()):
                f.write("\t.set %s, 0x%08X\n" % (n, v))
        rom = [
            "@ %s ROM (generated by tools/gen_asm.py)" % ver,
            '\t.include "asm/macros.inc"',
            '\t.include "asm/%s/data_syms.inc"' % ver,
            "\t.syntax unified",
            "\t.section .text",
            "\t.arm",
        ]
        for fname in sorted(files):
            rom.append('\t.include "asm/%s/%s"' % (ver, fname))
        rom.append('\t.incbin "%s", 0x%X' % (baserom, self.code_end))
        open(os.path.join(outdir, "rom.s"), "w").write("\n".join(rom) + "\n")

    # ---------------------------------------------------------------- build / verify
    def build(self):
        os.makedirs(os.path.join(REPO_ROOT, "build"), exist_ok=True)
        obj = os.path.join(REPO_ROOT, "build", self.ver + ".o")
        elf = os.path.join(REPO_ROOT, "build", self.ver + ".elf")
        out = os.path.join(REPO_ROOT, "build", self.ver + ".gba")
        r = subprocess.run(["arm-none-eabi-as", "-mcpu=arm7tdmi", "-I", REPO_ROOT, "-o", obj,
                            os.path.join("asm", self.ver, "rom.s")], cwd=REPO_ROOT, capture_output=True, text=True)
        errs = []
        for line in r.stderr.splitlines():
            m = re.match(r"asm/\w+/(code_\w+\.s):(\d+): Error: (.*)", line)
            if m:
                errs.append((m.group(1), int(m.group(2)), m.group(3)))
        if r.returncode != 0:
            return errs, None
        subprocess.run(["arm-none-eabi-ld", "-Ttext=0x08000000", "-o", elf, obj], check=True, cwd=REPO_ROOT)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", elf, out], check=True, cwd=REPO_ROOT)
        return [], open(out, "rb").read()


def main():
    ver = sys.argv[1]
    g = Disasm(ver)
    g.run()
    for it in range(12):
        g.layout()
        g.emit()
        errs, data = g.build()
        if errs:
            n = 0
            # an instruction gas rejects emits nothing, so later label offsets shift and error too:
            # fix root causes first, offset errors only when nothing else is left
            root = [e for e in errs if "invalid offset" not in e[2] and "out of range" not in e[2]]
            for e in (root or errs):
                key = (e[0], e[1])
                off = g.line_map.get(key)
                if off is not None:
                    g.forced_raw.add(off)
                    n += 1
            print("pass %d: %d assembler errors -> %d instructions made raw" % (it, len(errs), n))
            if n == 0:
                print("unmapped errors, giving up"); return 1
            continue
        if data == g.d:
            break
        bad = set()
        for off, kind, size, payload in g.items:
            if g.d[off:off + size] != data[off:off + size]:
                bad.add(off)
        print("pass %d: %d items mismatch -> raw" % (it, len(bad)))
        if len(data) != len(g.d) and not bad:
            print("size mismatch %d vs %d" % (len(data), len(g.d))); return 1
        g.forced_raw |= bad
    else:
        print("did not converge"); return 1
    ok = hashlib.sha1(data).hexdigest() == hashlib.sha1(g.d).hexdigest()
    ninsn = sum(1 for it in g.items if it[1] == "insn")
    nraw_insn = sum(1 for it in g.items if it[1] == "forced")
    code_bytes = sum(it[2] for it in g.items if it[1] in ("insn", "word", "forced", "pad"))
    print("%s: %s  sha1 %s" % (ver, "MATCH" if ok else "MISMATCH", hashlib.sha1(data).hexdigest()))
    import json
    outdir = os.path.join(REPO_ROOT, "asm", ver)
    with open(os.path.join(outdir, "functions.txt"), "w") as f:
        f.write("# functions found by tools/gen_asm.py (address, mode, label)\n")
        for off in sorted(g.funcs):
            if off in g.boundaries:
                f.write("%08X %s %s\n" % (ROM_BASE + off, "arm" if off in g.arm_syms else "thumb", g.label_name(off)))
    json.dump({"match": ok, "code_area": g.code_end, "instructions": ninsn, "raw_instructions": nraw_insn,
               "functions": len([o for o in g.funcs if o in g.boundaries]),
               "decoded_bytes": code_bytes}, open(os.path.join(outdir, "stats.json"), "w"), indent=1)
    print("  code area 0x%X bytes: %d instructions (+%d emitted raw), %d literal/table words, "
          "%d functions; %.1f%% of the code area decoded" % (
              g.code_end, ninsn, nraw_insn, sum(1 for it in g.items if it[1] == "word"),
              len(g.funcs), 100.0 * code_bytes / g.code_end))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
