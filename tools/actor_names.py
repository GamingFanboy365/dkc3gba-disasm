#!/usr/bin/env python3
"""Identified actor classes (US numbering; EU/JP share it, the prototype has 365 classes).

Source of each identification: 'emu' = seen on screen with tools/mgba_harness/spawn_actor.py
(spawned next to the player, diffed against a control run); 'anim' = its animation bank rendered with
tools/anims.py; 'code' = behaviour read from its callbacks (text ids, sounds, messages); 'dist' = room distribution only.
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
    103: ("SwitchBarrel", "emu"), 105: ("BazzaSpawner", "code"),
    111: ("ReKoil", "emu"), 112: ("ReKoil", "emu"), 113: ("ReKoil", "emu"), 114: ("ReKoil", "emu"),
    115: ("Koin", "emu"), 117: ("SneekWheel", "emu"), 123: ("Nid", "emu"), 124: ("Nid", "emu"),
    125: ("BootyBird", "emu"), 126: ("BootyBird", "emu"),
    127: ("Platform", "emu"), 128: ("Platform", "emu"), 129: ("Platform", "emu"), 130: ("Platform", "emu"),
    131: ("Platform", "emu"), 134: ("Koco", "emu"),
    137: ("KnikKnak", "emu"), 138: ("KnikKnak", "emu"), 139: ("KnikKnak", "emu"), 140: ("KnikKnakYellow", "emu"),
    142: ("BountyBass", "emu"), 144: ("GleaminBream", "emu"), 145: ("GleaminBream", "emu"),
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
    # identified later (sources: emu = spawned on screen, anim = animation bank render, dist = rooms, code)
    0: ("NullActor", "code"), 3: ("EntryMarker", "code"), 5: ("ExtraLifeBalloonGreen", "code"),
    6: ("ExtraLifeBalloonBlue", "code"), 7: ("ExtraLifeBalloonRed", "code"), 8: ("ExtraLifeBalloonGreen", "code"),
    21: ("ReturnBarrel", "code"), 22: ("Ellie", "anim"), 23: ("Enguarde", "anim"), 24: ("Squawks", "anim"),
    25: ("Squawks", "code"), 26: ("Squitter", "anim"), 27: ("Parry", "anim"), 28: ("WarpBarrel", "anim"),
    33: ("AutoFireBarrel", "anim"), 34: ("ArrowBarrel", "anim"), 36: ("WaterLevelTrigger", "code"),
    39: ("SquitterWeb", "code"), 40: ("SquitterWebPlatform", "code"), 41: ("EllieWaterSquirt", "code"),
    42: ("SquawksEgg", "code"), 44: ("NoAnimalSignPrize", "code"), 46: ("InvincibilityBarrel", "anim"),
    47: ("PlayerExtraHitbox", "code"), 48: ("ExitRoomWarp", "code"), 49: ("BananaBunch", "code"),
    51: ("BreakablePlank", "anim"), 52: ("BreakableWall", "emu"), 53: ("BreakableWall", "code"),
    54: ("ConveyorRope", "code"), 55: ("Toboggan", "emu"), 56: ("WaterCurrent", "code"),
    63: ("MapCableCar", "anim"), 64: ("MapCablePylon", "anim"), 65: ("MapCablePylon", "anim"),
    66: ("KremwoodMapLog", "anim"), 67: ("MapWindmill", "anim"), 68: ("BonusCoin", "emu"), 71: ("Cog", "anim"),
    72: ("Krimp", "emu"), 73: ("Krimp", "emu"), 80: ("Buzz", "emu"), 82: ("Buzz", "emu"), 83: ("Kobble", "emu"),
    84: ("Kobble", "emu"), 85: ("Skidda", "code"), 90: ("Kopter", "emu"), 91: ("Kopter", "anim"),
    92: ("Kopter", "anim"), 93: ("Kopter", "emu"), 94: ("Krumple", "code"), 104: ("Explosion", "anim"),
    107: ("Minkey", "anim"), 108: ("MinkeyAcorn", "anim"), 109: ("BarrelShield", "emu"),
    110: ("BarrelShield", "emu"), 116: ("Koindozer", "emu"), 118: ("SneekWheelGate", "emu"),
    119: ("SneekWheelMeter", "emu"), 121: ("GreenBanana", "emu"), 122: ("GreenBanana", "code"),
    132: ("KocoRed", "anim"), 133: ("KocoGreen", "anim"), 135: ("DoorHandle", "code"), 136: ("Door", "emu"),
    141: ("KnikKnakYellow", "code"), 146: ("Lurchin", "emu"), 147: ("Lurchin", "anim"),
    148: ("LemguinSpawner", "emu"), 149: ("Lemguin", "anim"), 150: ("KuffNKlout", "code"),
    151: ("KuffNKlout", "code"), 152: ("KuffNKlout", "emu"), 153: ("KuffNKlout", "code"),
    155: ("KuffNKlout", "code"), 157: ("KuffNKlout", "code"), 158: ("Swoopy", "emu"),
    159: ("SwoopySpawner", "code"), 160: ("Swoopy", "code"), 165: ("KarbineFireball", "code"),
    166: ("KarbineFireball", "code"), 168: ("KuchukaBomb", "code"), 170: ("DropBarrelSpawner", "code"),
    171: ("DropBarrel", "anim"), 172: ("MurkyMillFxAnchor", "code"), 173: ("TrackerBarrel", "emu"),
    177: ("CrosshairShot", "code"), 178: ("LightningStrike", "code"), 181: ("Nibbla", "anim"),
    182: ("Nibbla", "emu"), 183: ("Nibbla", "code"), 186: ("BarrelSpawner", "emu"), 187: ("BarrelSpawner", "emu"),
    188: ("BarrelSpawner", "emu"), 189: ("TradeItem", "code"), 190: ("Trapdoor", "emu"),
    191: ("RoomFxTrigger", "code"), 192: ("DrainpipeDecor", "anim"), 193: ("Ripsaw", "emu"),
    194: ("RipsawStop", "code"), 196: ("LightningSafeZone", "code"), 197: ("FlameBurst", "anim"),
    198: ("FlameBurst", "anim"), 199: ("KongFusedScrollStop", "code"), 200: ("PlayerCrosshair", "code"),
    215: ("NpcCranky215", "anim"), 233: ("FunkyMine", "anim"), 234: ("FunkyEnemyBoat", "anim"),
    235: ("FunkyThiefBoat", "anim"), 236: ("FunkyShot", "code"), 237: ("FunkyKong", "anim"),
    238: ("FunkyRaiderBoat", "anim"), 239: ("FunkyEnemyBoat", "anim"), 241: ("AmbientFish", "anim"),
    242: ("AmbientFish", "anim"), 243: ("AmbientFish", "anim"), 247: ("SpikedRoller", "anim"),
    248: ("BelchaFloorPlank", "anim"), 253: ("KaosBlade", "anim"), 254: ("KaosGlove", "anim"),
    255: ("KaosLaserImpact", "anim"), 256: ("KaosMissile", "anim"), 259: ("KRoolBarrelSwitch", "code"),
    260: ("KRoolPlatform", "code"), 261: ("KRoolCannon", "anim"), 262: ("KRoolFireball", "anim"),
    263: ("ElectricOrb", "anim"), 265: ("KRoolKeg", "anim"), 266: ("KRoolSpark", "anim"),
    268: ("BarbosEye", "anim"), 269: ("BarbosLurchin", "anim"), 270: ("MissileShell", "anim"),
    271: ("BarbosSpine", "anim"), 272: ("InvisibleSolid", "code"), 273: ("InvisibleSolid", "code"),
    274: ("InvisibleSolid", "code"), 280: ("BirdCaveShard", "anim"), 281: ("BirdCaveKong", "anim"),
    282: ("BananaBird", "anim"), 284: ("KaosCapsule", "emu"), 285: ("RescuedKong", "emu"),
    286: ("KaosEndCranky", "emu"), 287: ("KaosEndKongBack", "anim"), 288: ("KaosEndStandIn", "code"),
    289: ("KaosEndStandIn", "code"), 291: ("BananaQueenGlyph", "anim"), 292: ("BananaQueenBarrier", "code"),
    295: ("KroctopusTentacle", "anim"), 296: ("KroctopusBomb", "anim"), 297: ("EndSeqKRool", "emu"),
    298: ("EndSeqSkiBoat", "emu"), 299: ("EndSeqTheEndSign", "emu"), 300: ("EndSeqEgg", "emu"),
    301: ("EndSeqEggShard", "anim"), 302: ("EndSeqKong", "emu"), 303: ("KastleKaosArch", "anim"),
    304: ("KastleKaosBars", "anim"), 305: ("KastleKaosCurtain", "anim"), 306: ("MapKRoolHovercraft", "anim"),
    307: ("MapBananaQueen", "anim"), 308: ("MapBananaBird", "anim"), 309: ("KastleKaosSpark", "anim"),
    310: ("KastleKaosOrb", "anim"), 311: ("KastleKaosOrb", "anim"), 320: ("BleakKong", "code"),
    321: ("KongSnowball", "anim"), 322: ("BleakDkBarrel", "code"), 323: ("Squirt", "anim"),
    324: ("SquirtSpray", "code"), 325: ("SquirtSpray", "code"), 326: ("SquirtSpray", "code"),
    327: ("SwankyDashPillar", "anim"), 328: ("SwankyDixie", "anim"), 329: ("SwankyStar", "anim"),
    330: ("SwankySpikeBall", "anim"), 333: ("FrontendFish", "anim"), 334: ("IntroRareLogo", "anim"),
    335: ("IntroRareHalf", "anim"), 336: ("IntroNintendoLogo", "anim"), 337: ("IntroNintendoHalf", "anim"),
    338: ("IntroSeaweed", "anim"), 339: ("IntroKnautilusPass", "anim"), 340: ("IntroKnautilusCharge", "anim"),
    341: ("Knautilus", "anim"), 344: ("Platform344", "code"), 345: ("RocketBoostBarrel", "emu"),
    347: ("BananaBunch", "code"), 349: ("MapWaterfall", "anim"), 350: ("KrematoaBoulder", "anim"),
    351: ("BoomerFuse", "code"), 352: ("MapRock", "anim"), 353: ("MapCircleSecret", "code"),
    354: ("MapVolcano", "anim"), 355: ("MapEightSecret", "code"), 356: ("MapRockPile", "anim"),
    358: ("KaosKoreSecretLid", "code"), 359: ("MapCover", "code"), 360: ("MapCover", "code"),
    361: ("MapCover", "code"), 362: ("MapCover", "code"), 363: ("MapCover", "code"), 364: ("MapSmoke", "anim"),
    366: ("MapCover", "code"), 367: ("MapCover", "code"), 369: ("MapSwingHut", "anim"), 370: ("MapCover", "code"),
    371: ("MapCannon", "anim"), 372: ("MapFish", "anim"),
    # identified later (sources: emu = spawned on screen, anim = animation bank render, dist = rooms, code)
    59: ("MapBoat", "anim"), 60: ("MapTurboSki", "anim"), 61: ("MapHovercraft", "anim"),
    62: ("MapGyrocopter", "anim"), 232: ("FunkyGyrocopter", "code"),
    # identified later (sources: emu = spawned on screen, anim = animation bank render, dist = rooms, code)
    18: ("DkBarrel", "emu"), 19: ("DkBarrelFixed", "emu"), 29: ("BananaBunch", "code"),
    30: ("BananaBunchCollected", "code"), 31: ("Banana", "code"), 57: ("WorldMapKong", "code"),
    58: ("WorldMapPartner", "code"), 70: ("UnusedDkCoin", "anim"), 99: ("BazukaUp", "emu"),
    100: ("BazukaBarrel", "code"), 101: ("BazukaTnt", "code"), 102: ("BazukaKeg", "code"), 106: ("Bazza", "anim"),
    120: ("UnusedToboggan", "emu"), 143: ("BountyBass", "code"), 167: ("Kuchuka", "anim"),
    201: ("WaterSurface", "dist"), 203: ("ArichShot", "code"), 208: ("NpcBenny", "code"),
    229: ("FunkyBoat", "code"), 230: ("FunkyHovercraft", "code"), 231: ("FunkyTurboSki", "code"),
    245: ("BelchaBarrel", "anim"), 246: ("BelchaKnik", "anim"), 250: ("KaosJetFlame", "anim"),
    251: ("KaosHead", "anim"), 252: ("KaosGroundFlame", "anim"), 257: ("KaosChain", "anim"),
    275: ("BirdCavePrison", "anim"), 276: ("BirdCaveCrystal", "anim"), 277: ("BirdCaveCrystal", "anim"),
    278: ("BirdCaveCrystal", "anim"), 279: ("BirdCaveCrystal", "anim"), 316: ("StormySeasTrigger", "code"),
    317: ("Bleak", "anim"), 318: ("BleakSnowball", "anim"), 319: ("BleakSnowball", "anim"),
    331: ("DojoKong", "code"), 332: ("DojoCritter", "anim"), 346: ("Banana", "emu"), 348: ("Banana", "emu"),
    # final round: the last ten classes
    35: ('RotatableBarrel', 'code'),
    240: ('WaterSurfaceStub', 'dist'),
    264: ('KRoolKegDropper', 'emu'),
    312: ('KastleKaosSwirl', 'anim'),
    313: ('KnautilusArenaBar', 'emu'),
    314: ('KnautilusArenaDeco', 'emu'),
    315: ('KnautilusArenaDeco', 'emu'),
    357: ('FactoryRoller', 'anim'),
    365: ('MapCloud', 'anim'),
    368: ('MapGlow', 'anim'),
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
