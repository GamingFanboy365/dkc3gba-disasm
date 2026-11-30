#!/usr/bin/env python3
"""Resource archive reader and decompressors for DKC3 GBA.

Resource archive (US: dir 0x080E3A10, base 0x080E3A38; found automatically):
  GetResource(type, index) @ US 0x080028E8:
      sub  = base + dir[type]                     (dir = 10 x u32)
      ent  = base + u32(sub + 4 + index*4)        (u32(sub) = entry count)
  Each entry (types 1-9) begins with a u32 header in GBA-BIOS style:
      bits 0-7   method << 4   (0x00, 0x10, 0x20, 0x30, 0x40, 0x50, 0x60)
      bits 8-31  decompressed size in bytes
  LoadResource @ US 0x08002908 / 0x080029F8 dispatches on the method:
      0x00, 0x40  stored (BIOS CpuSet). 0x40 entries are type-1 animation banks that
                  the sprite code also reads in place from ROM.
      0x10        LZ77            (BIOS SWI 0x11/0x12)
      0x20        Huffman         (BIOS SWI 0x13; unused)
      0x30        run-length      (BIOS SWI 0x14/0x15)
      0x50        static Huffman, Mark Nelson HUFF.C style (ARM @ US 0x08015970)
      0x60        adaptive Huffman, no LZ                         (ARM @ US 0x080155E0)

Usage:
  decompress.py <ver> --list                 summary of all types
  decompress.py <ver> --test                 decompress everything, check sizes
  decompress.py <ver> <type> <index> [-o out.bin]
"""
import argparse
import collections
import struct

from common import ROM_BASE, load, u32

# ---------------------------------------------------------------------------
# archive


def find_archive(d):
    """Locate the archive via GetResource's literal pool (dir, base pair)."""
    # GetResource: ldr r3,=dir ; lsls r0,r0,#2 ; adds r0,r0,r3 ; ldr r0,[r0] ; ldr r2,=base
    for a in range(0, 0x10000, 2):
        if d[a:a + 2] == b"\x05\x4b" and d[a + 2:a + 8] == bytes.fromhex("8000c0180068"):
            lit = (a + 4 + 0x14) & ~3
            dirp, base = u32(d, lit), u32(d, lit + 4)
            if base - dirp == 0x28:
                return dirp - ROM_BASE, base - ROM_BASE
    raise SystemExit("resource archive not found")


class Archive:
    NTYPES = 10

    def __init__(self, d):
        self.d = d
        self.dir, self.base = find_archive(d)
        self.types = []
        for t in range(self.NTYPES):
            sub = self.base + u32(d, self.dir + 4 * t)
            n = u32(d, sub)
            self.types.append([self.base + u32(d, sub + 4 + 4 * i) for i in range(n)])

    def next_offset(self, off):
        if not hasattr(self, "_sorted"):
            offs = set(o for t in range(1, self.NTYPES) for o in self.types[t])
            offs |= set(o for o in self.types[0] if o < len(self.d))   # type 0 direct entries
            offs |= {self.base + u32(self.d, self.dir + 4 * t) for t in range(self.NTYPES)}  # directories
            self._sorted = sorted(offs)
        import bisect
        k = bisect.bisect_right(self._sorted, off)
        return self._sorted[k] if k < len(self._sorted) else None

    def offset(self, t, i):
        return self.types[t][i]

    def header(self, t, i):
        h = u32(self.d, self.types[t][i])
        return h & 0xFF, h >> 8

    def load(self, t, i):
        return decompress(self.d, self.types[t][i])


# ---------------------------------------------------------------------------
# decompressors


def decompress(d, off):
    h = u32(d, off)
    method, size = h & 0xF0, h >> 8
    if method in (0x00, 0x40):
        return bytes(d[off + 4:off + 4 + size])
    if method == 0x50:
        return static_huffman(d, off + 4, size)
    if method == 0x10:
        return lz77(d, off, size)
    if method == 0x30:
        return rle(d, off, size)
    if method == 0x60:
        return adaptive_huffman(d, off + 4, size)
    raise ValueError("unsupported method 0x%02X at 0x%X" % (h & 0xFF, off))


def lz77(d, off, size):
    out = bytearray()
    p = off + 4
    while len(out) < size:
        flags = d[p]
        p += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & (0x80 >> bit):
                b1, b2 = d[p], d[p + 1]
                p += 2
                length = (b1 >> 4) + 3
                disp = ((b1 & 0xF) << 8 | b2) + 1
                for _ in range(length):
                    out.append(out[-disp])
            else:
                out.append(d[p])
                p += 1
    return bytes(out[:size])


def rle(d, off, size):
    out = bytearray()
    p = off + 4
    while len(out) < size:
        flag = d[p]
        p += 1
        if flag & 0x80:
            out += bytes([d[p]]) * ((flag & 0x7F) + 3)
            p += 1
        else:
            n = (flag & 0x7F) + 1
            out += d[p:p + n]
            p += n
    return bytes(out[:size])


class _Bits:
    """LSB-first bit reader over little-endian 32-bit words (as the ARM code)."""

    def __init__(self, d, p):
        self.d, self.p, self.n, self.w = d, p, 0, 0

    def bit(self):
        if self.n == 0:
            self.w = u32(self.d, self.p)
            self.p += 4
            self.n = 32
        b = self.w & 1
        self.w >>= 1
        self.n -= 1
        return b


def static_huffman(d, p, size):
    """Method 0x50: Nelson HUFF.C layout. Count table, tree build, LSB-first bits."""
    counts = [0] * 0x202
    first, last = d[p], d[p + 1]
    p += 2
    while True:
        for i in range(first, last + 1):
            counts[i] = d[p]
            p += 1
        first, last = d[p], d[p + 1]
        p += 2
        if first == 0:
            break
    p -= 1
    p = (p + 3) & ~3
    counts[0x100] = 1          # END_OF_STREAM
    counts[0x201] = 0xFFFF     # sentinel
    child = [(0, 0)] * 0x202
    nxt = 0x101
    while True:
        m1 = m2 = 0x201
        for i in range(nxt):
            c = counts[i]
            if c:
                if c < counts[m1]:
                    m2, m1 = m1, i
                elif c < counts[m2]:
                    m2 = i
        if m2 == 0x201:
            break
        counts[nxt] = (counts[m1] + counts[m2]) & 0xFFFF
        counts[m1] = counts[m2] = 0
        child[nxt] = (m1, m2)
        nxt += 1
    root = nxt - 1
    bits = _Bits(d, p)
    out = bytearray()
    while True:
        n = root
        while n > 0x100:
            n = child[n][bits.bit()]
        if n == 0x100:
            break
        out.append(n)
    return bytes(out)


def adaptive_huffman(d, p, size):
    """Method 0x60: adaptive Huffman (ARM @ US 0x080155E0), transcribed 1:1.

    Node = [weight, parent, child]; child bit15 set => leaf (symbol in low bits),
    else internal node with children child (bit 0) and child+1 (bit 1).
    Symbols: 0-255 bytes, 0x100 end, 0x101 escape (followed by 8 raw bits, MSB first).
    """
    LEAF = 0x8000
    node = [[0, 0, 0] for _ in range(0x203)]
    sym2node = [-1] * 0x102
    node[0] = [2, -1, 1]
    node[1] = [1, 0, LEAF | 0x100]
    node[2] = [1, 0, LEAF | 0x101]
    sym2node[0x100], sym2node[0x101] = 1, 2
    free = 3
    bits = _Bits(d, p)

    def swap(a, b):
        for x, y in ((a, b), (b, a)):
            c = node[x][2]
            if c & LEAF:
                sym2node[c & 0x7FFF] = y
            else:
                node[c][1] = y
                node[c + 1][1] = y
        node[a][0], node[b][0] = node[b][0], node[a][0]
        node[a][2], node[b][2] = node[b][2], node[a][2]

    def rescale():
        n = free
        j = n - 1
        for i in range(n - 1, -1, -1):
            if node[i][2] & LEAF:
                node[j] = list(node[i])
                node[j][0] = (node[j][0] + 1) >> 1
                j -= 1
        r5, k = n - 2, j
        while k >= 0:
            w = node[r5][0] + node[r5 + 1][0]
            node[k][0] = w
            node[k][2] &= 0x7FFF
            r4 = k + 1
            while w < node[r4][0]:
                r4 += 1
            r4 -= 1
            for r3 in range(k, r4):
                node[r3] = list(node[r3 + 1])
            node[r4][0] = w
            node[r4][2] = r5
            r5 -= 2
            k -= 1
        for i in range(n - 1, -1, -1):
            c = node[i][2]
            if c & LEAF:
                sym2node[c & 0x7FFF] = i
            else:
                node[c][1] = i
                node[c + 1][1] = i

    def update(sym):
        if node[0][0] >= 0x8000:
            rescale()
        n = sym2node[sym]
        while True:
            w = node[n][0] + 1
            node[n][0] = w
            r1 = n - 1
            while r1 >= 0 and node[r1][0] < w:
                r1 -= 1
            r1 += 1
            if r1 != n:
                swap(n, r1)
            par = node[r1][1]
            if par == -1:
                return
            n = par

    def add(sym):
        nonlocal free
        r2 = free
        free += 2
        r3, r4 = r2 + 1, r2 - 1
        sym2node[sym] = r3
        node[r3] = [0, r4, LEAF | sym]
        node[r2] = [node[r4][0], r4, node[r4][2]]
        node[r4][2] = r2
        sym2node[node[r2][2] & 0x7FFF] = r2

    out = bytearray()
    while True:
        n = 0
        while not node[n][2] & LEAF:
            n = node[n][2] + bits.bit()
        sym = node[n][2] & 0x7FFF
        if sym > 0x100:
            sym = 0
            for _ in range(8):
                sym = sym << 1 | bits.bit()
            add(sym)
        if sym == 0x100:
            break
        out.append(sym)
        update(sym)
    return bytes(out)


# ---------------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ver")
    ap.add_argument("type", nargs="?", type=int)
    ap.add_argument("index", nargs="?", type=lambda s: int(s, 0))
    ap.add_argument("-o")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    d = load(a.ver)
    ar = Archive(d)
    if a.list or a.test:
        print("archive dir 0x%08X base 0x%08X" % (ROM_BASE + ar.dir, ROM_BASE + ar.base))
        for t, ents in enumerate(ar.types):
            if t == 0:
                print("type 0: %d entries (no compression header; format unknown)" % len(ents))
                continue
            meth = collections.Counter("%02X" % ar.header(t, i)[0] for i in range(len(ents)))
            line = "type %d: %4d entries  methods %s" % (t, len(ents), dict(sorted(meth.items())))
            if a.test:
                ok = bad = 0
                for i in range(len(ents)):
                    try:
                        m, size = ar.header(t, i)
                        good = len(ar.load(t, i)) == size
                        if good and m & 0xF0 in (0x00, 0x40) and size:
                            nxt = ar.next_offset(ents[i])
                            good = nxt is None or 0 <= nxt - ents[i] - 4 - size < 4
                    except Exception:
                        good = False
                    ok += good
                    bad += not good
                line += "  -> %d ok, %d bad" % (ok, bad)
            print(line)
        return
    data = ar.load(a.type, a.index)
    m, size = ar.header(a.type, a.index)
    print("type %d #%d @0x%08X method 0x%02X size %d -> %d bytes"
          % (a.type, a.index, ROM_BASE + ar.offset(a.type, a.index), m, size, len(data)))
    if a.o:
        open(a.o, "wb").write(data)


if __name__ == "__main__":
    main()
