#!/usr/bin/env python3
"""Identified actor classes (US numbering; EU/JP share it, the prototype has 365 classes).

Source of each identification: 'emu' = seen on screen with tools/mgba_harness/spawn_actor.py
(spawned next to the player, diffed against a control run); 'dist' = room distribution only.
`python3 tools/actor_names.py` prints the callback symbols to add to symbols/us.sym: a callback is named only
when every class that uses it is identified with the same base name."""
import collections
import sys

from common import load, u32
from actors import class_table

CLASSES = {
    1: ("PlayerKong", "emu"), 2: ("PlayerKong", "emu"),
    4: ("ExtraLifeBalloonRed", "emu"), 9: ("ExtraLifeBalloonBlue", "emu"),
    10: ("KongLetterK", "emu"), 11: ("KongLetterO", "emu"), 12: ("KongLetterN", "emu"), 13: ("KongLetterG", "emu"),
    14: ("StarBarrel", "emu"), 15: ("TntBarrel", "emu"), 16: ("BonusBarrel", "emu"), 17: ("SteelBarrel", "emu"),
    20: ("Barrel", "emu"), 32: ("Barrel", "emu"), 37: ("EllieCrate", "emu"), 38: ("ParryCrate", "emu"),
    43: ("NoAnimalSign", "emu"), 45: ("EnguardeBarrel", "emu"), 50: ("LevelFlagpole", "emu"), 69: ("BearCoin", "emu"),
    74: ("Bristles", "emu"), 75: ("Bristles", "emu"), 76: ("Bristles", "emu"),
    77: ("Buzz", "emu"), 78: ("Buzz", "emu"), 79: ("Buzz", "emu"), 81: ("Buzz", "emu"),
    86: ("Skidda", "emu"), 87: ("Sneek", "emu"), 88: ("Sneek", "emu"), 89: ("Sneek", "emu"),
    95: ("Krumple", "emu"), 96: ("Klasp", "emu"), 97: ("Klasp", "emu"), 98: ("Bazuka", "emu"),
    103: ("SwitchBarrel", "emu"), 105: ("Bazza", "emu"),
    111: ("ReKoil", "emu"), 112: ("ReKoil", "emu"), 113: ("ReKoil", "emu"), 114: ("ReKoil", "emu"),
    115: ("Koin", "emu"), 117: ("SneekWheel", "emu"), 123: ("Nid", "emu"), 124: ("Nid", "emu"),
    125: ("BootyBird", "emu"), 126: ("BootyBird", "emu"),
    127: ("Platform", "emu"), 128: ("Platform", "emu"), 129: ("Platform", "emu"), 130: ("Platform", "emu"),
    131: ("Platform", "emu"), 134: ("KocoGreen", "emu"),
    137: ("KnikKnak", "emu"), 138: ("KnikKnak", "emu"), 139: ("KnikKnak", "emu"), 140: ("KnikKnakYellow", "emu"),
    142: ("KocoRed", "emu"), 144: ("GleaminBream", "emu"), 145: ("GleaminBream", "emu"),
    154: ("KuffNKlout", "emu"), 156: ("KuffNKlout", "emu"), 161: ("Knocka", "emu"), 162: ("Kracka", "emu"),
    163: ("Karbine", "emu"), 164: ("Karbine", "emu"), 169: ("KillerBees", "emu"),
    174: ("WarningSign", "emu"), 175: ("KrocCrosshair", "emu"), 176: ("NoKrocSign", "emu"),
    179: ("FuseFlame", "emu"), 180: ("GhostBarrel", "emu"), 184: ("NoNibblaSign", "emu"), 185: ("RocketBarrel", "emu"),
    202: ("Arich", "dist"), 244: ("Belcha", "emu"), 249: ("Kaos", "dist"), 258: ("KRoolenstein", "emu"),
    267: ("Barbos", "emu"), 294: ("Kroctopus", "dist"), 342: ("RocketRushRocket", "emu"), 343: ("FuelBarrel", "emu"),
    # hut / NPC actors: spawning them opens that hut's scene and dialogue
    195: ("NpcBoomer", "emu"), 207: ("NpcBoomer", "emu"), 204: ("NpcBazaar", "emu"),
    205: ("NpcBlue", "emu"), 228: ("NpcBlue", "emu"), 206: ("NpcBlunder", "emu"), 209: ("NpcBjorn", "emu"),
    210: ("NpcBazooka", "emu"), 211: ("NpcBrash", "emu"), 227: ("NpcBrash", "emu"), 212: ("NpcBlizzard", "emu"),
    213: ("NpcFunky", "emu"), 223: ("NpcFunky", "emu"), 224: ("NpcFunky", "emu"), 225: ("NpcFunky", "emu"),
    226: ("NpcFunky", "emu"), 214: ("NpcCranky", "emu"), 216: ("NpcWrinkly", "emu"), 283: ("NpcWrinkly", "emu"),
    217: ("NpcSwanky", "emu"), 218: ("NpcBachelor", "emu"), 219: ("NpcBarnacle", "emu"), 220: ("NpcBramble", "emu"),
    221: ("NpcBarter", "emu"), 222: ("NpcBaffle", "emu"), 290: ("NpcBananaQueen", "emu"), 293: ("NpcBananaQueen", "emu"),
}

SLOTS = ((0x0C, "Init"), (0x10, "Update"), (0x14, "Destroy"))


def callback_names(ver="us"):
    d = load(ver)
    ct, n = class_table(d)
    users = collections.defaultdict(set)
    for c in range(n):
        for off, slot in SLOTS:
            f = u32(d, ct + c * 28 + off) & ~1
            if f:
                users[(f, slot)].add(c)
    # candidate (function, slot) -> base name
    named = {}
    for (f, slot), cls in users.items():
        bases = {CLASSES[c][0] if c in CLASSES else None for c in cls}
        if None in bases or len(bases) != 1:
            continue
        named[(f, slot)] = (bases.pop(), sorted(cls))
    # make names unique per (base, slot)
    count = collections.Counter((b, s) for (f, s), (b, _) in named.items())
    out = {}
    for (f, slot), (base, cls) in named.items():
        name = "%s_%s" % (base, slot) if count[(base, slot)] == 1 else "%s%d_%s" % (base, cls[0], slot)
        src = sorted({CLASSES[c][1] for c in cls})
        out[f] = (name, "class%s %s [%s]" % ("es" if len(cls) > 1 else "", ",".join(map(str, cls)), "/".join(src)))
    return out


if __name__ == "__main__":
    for f, (name, comment) in sorted(callback_names().items()):
        print("%08X %-32s; %s" % (f, name, comment))
