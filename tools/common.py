"""Shared helpers for the DKC3 GBA tools."""
import hashlib
import os
import struct

ROM_BASE = 0x08000000

# sha1 -> (short id, description)
KNOWN_ROMS = {
    "c50982b4c26e25ba3538be97b585d95737d7ade7": ("us", "Donkey Kong Country 3 (USA)            BDQE"),
    "aa4eaf41d1339451ae42ef99d0c931fe624bd6fa": ("eu", "Donkey Kong Country 3 (Europe, 5 lang) BDQP"),
    "4657c3070bd7ad8ce89f0491fc0f19a4f14ada88": ("jp", "Super Donkey Kong 3 (Japan)            BDQJ"),
    "6e4855197b7deffd089dfde46875bebdc4739fa2": ("e3", "DKC3 prototype, cart dated 2005-05-06 A5NE"),
}

VERSIONS = ("us", "eu", "jp", "e3")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def baserom_path(ver):
    return os.path.join(REPO_ROOT, "baserom_%s.gba" % ver)


def load(ver_or_path):
    """Load a ROM by version id ('us'/'eu'/'jp') or by file path."""
    path = ver_or_path
    if ver_or_path in VERSIONS:
        path = baserom_path(ver_or_path)
    with open(path, "rb") as f:
        return f.read()


def identify(data):
    return KNOWN_ROMS.get(hashlib.sha1(data).hexdigest())


def u16(d, off):
    return struct.unpack_from("<H", d, off)[0]


def u32(d, off):
    return struct.unpack_from("<I", d, off)[0]


def cstr(d, off):
    end = d.find(b"\0", off)
    return d[off:end].decode("latin1")


def is_rom_ptr(v):
    return ROM_BASE <= v < ROM_BASE + 0x1000000
