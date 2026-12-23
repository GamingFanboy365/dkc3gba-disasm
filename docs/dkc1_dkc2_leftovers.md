# Leftovers from the DKC1 and DKC2 GBA games

DKC3 GBA was built on the engine and data of Rare's two earlier GBA ports, and it still carries pieces of both. This page
records what is shared, what is left over unused, and how the archives of the older games differ from DKC3's.

Compared ROMs (US versions; not in this repo, and nothing extracted from them is either):

| Game | Header | SHA-1 |
|---|---|---|
| Donkey Kong Country (USA) | `RAREDKC1`, `A5NE` | `fcc62356a3b7157ca7dda1398c9bf1af1dd31265` |
| Donkey Kong Country 2 (USA) | `RAREDKC2`, `B2DE` | `b0a4d59447c8d7c321bea4dc7253b0f581129ede` |

The European and Japanese DKC1/DKC2 ROMs were not analysed. Marks: [ROM] = read from the ROM data, [inference] = a
conclusion from it, [tentative] = not certain.

Method: every sprite frame was decoded in all games and compared pixel by pixel, ignoring palette and mirroring. A match
therefore means the same drawing, not merely a similar one. Backgrounds, object lists, samples and strings were compared
as whole entries.

## The prototype's game code

The DKC3 prototype has game code `A5NE`, which is DKC1 USA's code. Retail DKC3 has its own, `BDQE` [ROM]. The prototype's
header was presumably carried over from DKC1 [inference].

## The unused critters are DKC1's

The eight animals that only the DKC3 prototype has (e3 banks 106-113) are in both older games, pixel for pixel [ROM]:

| DKC3 prototype | Frames | DKC1 US bank | DKC2 US bank |
|---|---|---|---|
| 106 | 12 | 131 | 145 |
| 107 | 6 | 132 | 146 |
| 108 | 23 | 133 | 147 |
| 109 | 12 | 134 | 148 |
| 110 (frog) | 16 | 137 (14 of 16) | 149 |
| 111 | 13 | 138 | 150 |
| 112 | 13 | 139 | 151 |
| 113 | 16 | 140 | 152 |

* The two extra frog frames first appear in DKC2, so DKC3 took the set from DKC2, which had it from DKC1 [inference].
* DKC3's code for them (`UnusedCritter_*`, `UnusedPatroller_*`, `UnusedPathCritter_*`) is in every version. The prototype
  has class entries (237-244) but places none; retail dropped the entries and the art.
* The two ambient fish next to them (US banks 104/105) are also from DKC1 (128/129) and DKC2 (142/143). DKC3 does use those.
* Not checked: which of the critters DKC1 and DKC2 themselves show, and where.

## Other unused DKC3 sprites that come from the older games

US bank numbers. No code, class or placement in DKC3 was found that uses them [tentative].

| DKC3 | What | From |
|---|---|---|
| 111 | white plus sign | DKC1 16 |
| 112 | white and red corner cursors | DKC1 17 |
| 186 | sparkle | DKC2 377 |
| 301 | talking Dixie head, 4 frames | DKC2 175 |
| 408 | burst, 14 frames | DKC1 111 |

Unused banks with **no** match in either game, so probably made for DKC3: 113, 192, 197 (flames), 241, 307 and 308 (tumbling
Dixie and Kiddy), 309 (cannon), 327 (waterfall), 369 (plank; EU uses it), 423. The same goes for the prototype-only banks
224, 287, 304, 365-369 (the five fish) and 411-420.

## Sound effects

* DKC3's effects 0x00-0xA9 (170) all have their samples in DKC2, broadly in DKC2's table order with some dropped; about 89
  are in DKC1 too. DKC3's own effects start at 0xAA [ROM].
* Five of the inherited ones have no player in retail DKC3: 0x06, 0x07, 0x4F, 0x84 and 0x98. See
  [`notes.md`](notes.md), "Unused sound effects".
* Sfx pointer tables: DKC1 US `0x0853EA30`, DKC2 US `0x0854F280`. Their exact ends were not verified.

## Backgrounds and strings

* Identical entries (DKC3 US numbers) [ROM]:
  * type 2 (metatiles): 36, 67, 72, 73 in DKC2;
  * type 3: 295, 308, 313, 329, 335, 368, 371, 374-376 in DKC2;
  * type 4: 4 and 78 in both games, 52 in DKC1, 72 and 76 in DKC2.
* No object list or actor list is shared. The older Cotton-Top Cove draft (object list 155) is therefore DKC3's own.
* `SPRITE GRID` and `Press START to continue.` are already in DKC1, `SPRITE GRID` and `Game Over Page` in DKC2. `NOT USED` is
  in DKC2 and the DKC3 prototype.

## Archive format of the older games

Useful for the DKC1/DKC2 disassemblies. All read from the US ROMs.

| | DKC1 | DKC2 | DKC3 |
|---|---|---|---|
| Directory table (ROM offset) | `0x9BAC8` | `0xE783C` | see `notes.md` |
| Base of all offsets | `0x9BAEC` | `0xE785C` | |
| Types | 9 | 8 | |
| Entries per type | 361, 297, 108, 276, 111, 155, 150, 23, 2 | 391, 101, 325, 105, 198, 179, 42, 2 | |
| Palettes | type 0 | not in this table | type 0 |
| Sprite banks | type 1 | type 0 | type 1 |

* DKC1's type numbers equal DKC3's. DKC2's are one lower (DKC2 type 1/2/3 = DKC3 type 2/3/4).
* Each type's table is a u32 count followed by u32 offsets, all from the one base.
* Compression methods are the same as DKC3's (`tools/decompress.py`), except that DKC1 also uses method `0x28`, the GBA
  BIOS 8-bit Huffman format. DKC1 type 8 entry 1 (method byte `0xF0`) was not decoded.

Sprite banks:

* Header: 8 bytes in DKC2 (as in DKC3); 4 bytes in DKC1 (u16 palette, u8 animation count, u8). Then u32 animation offsets.
* Animation: u8 frame count, u8, u16 total tiles, then one `{u32 graphics offset, u32 piece offset}` per frame. DKC3 packs
  these into u16s with counts.
* Piece: `{s8 dx, s8 dy, u8 tiles, u8 attr}`, where attr = shape << 6 | size << 2. DKC3 uses shape << 2 | size.

## All sprite banks with shared frames

DKC3 US bank numbers. A count in brackets means that only that many frames match. Dixie's match is DKC2's Dixie; Kiddy and
Ellie have none.

| DKC3 | Used by | Frames | DKC1 bank | DKC2 bank |
|---|---|---|---|---|
| 0 | Dixie | 432 |  | 1 (341 frames) |
| 15 | Enguarde | 38 | 6 | 9 |
| 16 | Squawks | 22 |  | 10 |
| 17 | SquawksEgg | 8 |  | 11 |
| 18 | Squitter | 30 |  | 12 |
| 19 | SquitterWeb / SquitterWebPlatform | 26 |  | 13 |
| 21 | (no user found) | 2 |  | 17 |
| 24 | KongLetterK / KongLetterO | 32 | 60 | 20 |
| 25 | HudKongLetters | 20 | 61 | 21 |
| 26 | Banana / GreenBanana | 8 | 11 | 22 |
| 27 | BananaBunch / BananaBunchCollected | 6 |  | 23 |
| 28 | HudLives | 12 | 13 (11 frames) | 24 (11 frames) |
| 29 | BonusRoom | 10 | 15 | 25 |
| 30 | SwankyDash | 1 | 77 | 26 |
| 31 | BarrelSpawner / BreakableWall | 16 | 143 | 28 |
| 37 | Barrel | 23 | 34 | 29 |
| 38 | StarBarrel | 8 | 29 | 30 |
| 40 | DkBarrel / DkBarrelFixed | 21 | 28 (8 frames) | 31 |
| 43 | DkBarrel | 8 | 35 | 32 |
| 44 | ReturnBarrel | 10 | 36 | 35 |
| 46 | TntBarrel / BazukaTnt | 13 |  | 37 (5 frames) |
| 47 | Explosion | 16 | 57 | 38 |
| 48 | StarBarrel | 12 | 141 | 39 |
| 49 | KRoolKeg | 12 | 10 | 40 |
| 50 | AutoFireBarrel | 16 |  | 43 |
| 51 | BonusBarrel / ReturnBarrel | 16 | 31 | 44 |
| 52 | ArrowBarrel | 3 |  | 259 |
| 53 | InvincibilityBarrel | 1 |  | 269 |
| 55 | RotatableBarrel | 1 |  | 275 |
| 56 | EllieCrate | 2 |  | 260 |
| 57 | (no user found) | 1 |  | 261 |
| 58 | (no user found) | 1 |  | 262 |
| 59 | (no user found) | 1 |  | 265 |
| 62 | NoAnimalSign / NoNibblaSign | 1 |  | 266 |
| 63 | NoAnimalSign | 6 |  | 267 (3 frames) |
| 67 | RotatableBarrel | 5 |  | 268 |
| 69 | EnguardeBarrel | 1 |  | 270 |
| 70 | (no user found) | 1 |  | 273 |
| 71 | (no user found) | 1 |  | 274 |
| 72 | Kroctopus | 3 |  | 220 |
| 75 | (no user found) | 1 |  | 49 |
| 104 | AmbientFish | 8 | 128 | 142 |
| 105 | AmbientFish | 8 | 129 | 143 |
| 107 | UnusedDkCoin | 16 |  | 294 (8 frames) |
| 110 | SwankyDash | 8 |  | 296 |
| 111 | (no user found) | 1 | 16 |  |
| 112 | (no user found) | 2 | 17 |  |
| 114 | BreakableWall | 8 | 146 | 41 |
| 115 | BreakableWall | 8 | 147 | 42 |
| 116 | TextIcons | 9 |  | 386 |
| 117 | SaveSlotSelect | 1 | 288 | 212 |
| 149 | KrematoaBoulder | 15 |  | 351 |
| 155 | RoomFxSnow | 37 | 93 |  |
| 183 | (no user found) | 10 |  | 376 (9 frames) |
| 184 | SaveSlotSelect | 3 |  | 213 |
| 185 | SaveSlotSelect | 3 |  | 214 |
| 186 | (no user found) | 7 |  | 377 |
| 189 | (no user found) | 1 | 287 | 380 |
| 190 | HudEnemyCount | 4 | 187 | 181 |
| 191 | MusicPlayer | 6 | 255 | 84 |
| 215 | NpcCranky | 47 |  | 226 |
| 216 | KaosCapsule | 14 | 1 (8 frames) | 0 (8 frames) |
| 219 | NpcSwanky | 26 |  | 234 |
| 301 | (no user found) | 4 |  | 175 |
| 306 | WorldMap | 2 | 186 | 183 |
| 316 | WorldMap | 12 | 279 (1 frames) | 78 |
| 371 | OptionsMenu | 11 |  | 229 |
| 372 | OptionsMenu | 2 |  | 383 |
| 373 | Keyboard | 8 | 241 | 165 |
| 376 | IntroNintendoLogo | 1 | 239 |  |
| 408 | (no user found) | 14 | 111 |  |
| 443 | HutFunky | 1 |  | 168 |
