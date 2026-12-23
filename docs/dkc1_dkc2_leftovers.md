# Leftovers from the DKC1 and DKC2 GBA games

DKC3 GBA was built on the engine and data of Rare's two earlier GBA ports, and it still carries pieces of both. This page
records what is shared, what is left over unused, and how the archives of the older games differ from DKC3's.

Compared ROMs (not in this repo, and nothing extracted from them is either):

| Game | Header | SHA-1 |
|---|---|---|
| Donkey Kong Country (USA) | `RAREDKC1`, `A5NE` | `fcc62356a3b7157ca7dda1398c9bf1af1dd31265` |
| Donkey Kong Country (Europe) | `RAREDKC1`, `A5NP` | `8995f0be99a9cff66474a8975b8499bd69fb4c45` |
| Super Donkey Kong (Japan) | `RAREDKC1`, `A5NJ` | `fca4288a99046dfd7dd193ee9f4f8114e3758fcd` |
| Donkey Kong Country 2 (USA) | `RAREDKC2`, `B2DE` | `b0a4d59447c8d7c321bea4dc7253b0f581129ede` |
| Donkey Kong Country 2 (Europe) | `RAREDKC2`, `B2DP` | `2243e9b8c299744e351bdd9e28bc2212f0840782` |
| Super Donkey Kong 2 (Japan) | `RAREDKC2`, `B2DJ` | `cd2a45c2af945d5861684060f087db44024dfe59` |

Bank and entry numbers of the older games are the US ones unless a region is named. Marks: [ROM] = read from the ROM data, [inference] = a
conclusion from it, [tentative] = not certain.

Method: every sprite frame was decoded in all games and compared pixel by pixel, ignoring palette and mirroring. A match
therefore means the same drawing, not merely a similar one. Backgrounds, object lists, samples and strings were compared
as whole entries.

## The prototype's game code

The DKC3 prototype has game code `A5NE`, which is DKC1 USA's code. Retail DKC3 has its own, `BDQE` [ROM]. The prototype's
header was presumably carried over from DKC1 [inference].

## Unused code that was live in the older games

DKC3 still has code for several objects that it never creates. Every unused DKC3 (US) function was compared with the named
functions of our `dkcgba-disasm` and `dkc2gba-disasm` projects, by instruction structure with registers and addresses
masked. 1.00 = same structure.

| DKC3 | What it is | Where it was used |
|---|---|---|
| `UnusedGlimmer_*` (`0x08018E0C`-`0x080191DC`) | **Glimmer**, the angler fish that lights the way | DKC2: Glimmer's Galleon and its bonus room 2 |
| `RotatableBarrel_*` (class 35) | the Rotatable Barrel | DKC2: 46 placed in five levels, 24 of them in Klobber Karnage |
| `UnusedToboggan_*` (class 120) | the **skull cart**, reworked for the sled | DKC2: Target Terror, Rickety Race, Haunted Hall and their bonus rooms |
| `UnusedCritter_*`, `UnusedPatroller_*`, `UnusedPathCritter_*` | small background animals | DKC1 and DKC2, see below |
| `UnusedOptionMenu_*`, `UnusedSaveMessage_*` | an options menu and save messages | DKC2's `OptionMenu_*` and `SaveMessage_*` |

* **Glimmer** [ROM]: follows 45 px behind and 6 px above the lead Kong, allows one of himself, and works out the two edges of
  a light beam from a point 16 px ahead. The 48 bytes of beam tables (DKC3 `0x086EC21C`, DKC2 `0x087F9ED0`) are identical.
  Follow state 0.72, beam 0.84, steering 0.88. It was named `UnusedFollower` here before.
* DKC2's Glimmer was itself built on **DKC1's Squawks**, who carries the lantern in Torchlight Trouble. The steering routine is
  1.00 between DKC1 and DKC3, but DKC1's beam tables and follow state differ, so DKC3's copy is Glimmer [ROM].
* **Rotatable Barrel** [ROM]: placement reader 0.95, path steps 1.00, idle state 0.87. The class works in DKC3, no level uses it.
* **Skull cart** [inference]: jump check 1.00, landing 0.86, snapping to the track 0.86, falling 0.73. The riding states
  differ much more (0.38 to 0.56), because they were rewritten for slopes and sled zones.
* **No counterpart** in either game: `RoomFxUnused` (the wave that chases a toboggan), `UnusedTour_*` and
  `KastleKaosSwirl`. Those are DKC3's own [tentative].

How much code is shared: of 3,478 DKC3 functions with 20 or more instructions, 253 have the same structure as one in the older
games (247 in DKC2, 87 in DKC1, 81 in both), and 460 are at least 0.85 alike. Different compiler settings or small edits lower the
score, so the real share is higher.

## The unused critters are DKC1's

The eight animals that only the DKC3 prototype has (e3 banks 106-113) are in both older games, pixel for pixel [ROM]:

| DKC3 prototype | Animal | Frames | DKC1 US bank, rooms that place it | DKC2 US bank, rooms that place it |
|---|---|---|---|---|
| 106 | bat | 12 | 131: Reptile Rumble, Bouncy Bonanza, Stop & Go Station, Torchlight Trouble, Elevator Antics, Blackout Basement, Manic Mincers, Misty Mine, Loopy Lights | 145: Castle Crush, Chain Link Chamber, Toxic Tower |
| 107 | butterfly | 6 | 132: Jungle Hijinxs, Ropey Rampage, Barrel Cannon Canyon, Orang-Utan Gang, DK's Treehouse | 146: Web Woods |
| 108 | rat | 23 | 133: Stop & Go Station, Slipslide Ride, Oil Drum Alley, Elevator Antics | 147: Pirate Panic |
| 109 | parrot | 12 | 134: Jungle Hijinxs, Ropey Rampage, Barrel Cannon Canyon, Vulture Culture, Tree Top Town, Orang-Utan Gang, Rope Bridge Rumble | 148: Ghostly Grove, Web Woods, Klobber Karnage |
| 110 | frog | 16 | 137 (14 of 16): Ropey Rampage, Forest Frenzy | 149: Barrel Bayou, Krockhead Klamber, Kudgel's Kontest, Mudhole Marsh, Cranky's room, Barrel Bayou bonus 1 |
| 111 | lizard | 13 | 138: Jungle Hijinxs, Orang-Utan Gang | 150: **none** |
| 112 | snake or low lizard | 13 | 139: Vulture Culture | 151: **none** |
| 113 | spider | 16 | 140: Bouncy Bonanza, Tree Top Town, Orang-Utan Gang | 152: Web Woods |

* So they are the background animals of DKC1, most common in its jungle and cave levels. The lizard and the snake-like one were already unused in
  DKC2, which kept their art and code [tentative: not placed, no spawn found].
* The two extra frog frames first appear in DKC2, so DKC3 took the set from DKC2, which had it from DKC1 [inference].
* DKC3's code for them (`UnusedCritter_*`, `UnusedPatroller_*`, `UnusedPathCritter_*`) is in every version. The prototype
  has class entries (237-244) but places none; retail dropped the entries and the art.
* The three ambient fish next to them (US banks 104-106) are also from DKC1 (128-130) and DKC2 (142-144). DKC3 does use those.

## Other unused DKC3 sprites that come from the older games

US bank numbers. No code, class or placement in DKC3 was found that uses them [tentative].

| DKC3 | What | From |
|---|---|---|
| 111 | white plus sign | DKC1 16; DKC2 **Japan** 280 |
| 112 | white and red corner cursors | DKC1 17; DKC2 **Japan** 281 |
| 113 | large white X | DKC2 **Japan** 282 |
| 186 | sparkle | DKC2 377 |
| 301 | talking Dixie head, 4 frames | DKC2 175 |
| 408 | burst, 14 frames | DKC1 111 |

Unused banks with **no** match in either game, so probably made for DKC3: 192, 197 (flames), 241, 307 and 308 (tumbling
Dixie and Kiddy), 309 (cannon), 327 (waterfall), 369 (plank; EU uses it), 423. The same goes for the prototype-only banks
224, 287, 304, 365-369 (the five fish) and 411-420.

111-113 sit side by side in DKC3 just as 280-282 do in DKC2 Japan, and the X is in no other version of either game. DKC3's data
was therefore probably continued from a state close to DKC2 Japan [inference]. The fonts point the same way (below), and so does
the text code, which is that of DKC2 Europe and Japan. The US version of DKC2 came out last (November 2004) but is the older
build inside.

DKC3 Japan's second PAUSED sign, which it never shows, reads PAUSE. The same drawing is in DKC1 (bank 77, all regions) and in
DKC2 Europe (bank 26, French and German) [ROM].

## Sound effects

* DKC3's effects 0x00-0xA9 (170) come from DKC2, broadly in its table order with some dropped: 169 have their sample there, and
  0xA4 is too short to compare. 87 are in DKC1 too. The result is the same for all three regions. DKC3's own effects start at 0xAA [ROM].
* Five of the inherited ones have no player in retail DKC3: 0x06, 0x07, 0x4F, 0x84 and 0x98. See
  [`notes.md`](notes.md), "Unused sound effects".
* Sfx pointer tables: DKC1 US `0x0853EA30`, DKC2 US `0x0854F280`. Their exact ends were not verified.

## Backgrounds and strings

* Identical entries (DKC3 US numbers) [ROM]:
  * type 2 (metatiles): 36, 67, 72, 73 in DKC2;
  * type 3: 295, 308, 313, 329, 335, 368, 371, 374-376 in DKC2;
  * type 4: 4 and 78 in both games, 52 in DKC1, 72 and 76 in DKC2.
* Fonts (type 4) [ROM]: DKC3's entries 0 and 3 (all versions) and 2 (US and prototype) equal DKC2 **Europe's and Japan's**,
  not DKC2 US's. DKC3 Japan's Japanese font, entries 5 and 6, equals DKC2 Japan's 4 and 5.
* No object list or actor list is shared, in any region. The older Cotton-Top Cove draft (object list 155) is therefore DKC3's own.
* Test rooms: DKC1 has `SPRITE GRID` (room 140) and `Trevors Test Map` (141, a small jungle level that still runs when
  forced), the forerunner by name of DKC3's `Trev's Test Level`. It also has a `James Test Map` (139).
* `SPRITE GRID` and `Press START to continue.` are already in DKC1, `SPRITE GRID` and `Game Over Page` in DKC2. `NOT USED` is
  in DKC2 and the DKC3 prototype.

## Archive format of the older games

Useful for the DKC1/DKC2 disassemblies. The archive layout was checked in all six ROMs, the details in the US ones.

| ROM | Directory table | Base of all offsets | Entries per type 0-8 |
|---|---|---|---|
| DKC1 US | `0x9BAC8` | `0x9BAEC` | 361, 297, 108, 276, 111, 155, 150, 23, 2 |
| DKC1 EU | `0x9C7F0` | `0x9C814` | 361, 323, 108, 276, 109, 155, 150, 23, 10 |
| DKC1 JP | `0x9C540` | `0x9C564` | 361, 298, 108, 276, 111, 155, 150, 23, 2 |
| DKC2 US | `0xE7838` | `0xE785C` | 473, 391, 101, 325, 105, 198, 179, 42, 2 |
| DKC2 EU | `0xE867C` | `0xE86A0` | 473, 391, 101, 325, 105, 198, 179, 42, 6 |
| DKC2 JP | `0xE7F48` | `0xE7F6C` | 476, 394, 102, 327, 108, 200, 181, 42, 2 |

* The addresses are ROM offsets. The nine types have the same meaning as in DKC3: 0 palettes, 1 sprite banks, 2 metatiles,
  3 maps, 4 tiles and fonts, 5 object lists, 6 actor lists, 7 map data.
* DKC2's palette directory uses DKC3's packed form too (`0x80000000 | entry << 8 | n`, see `notes.md`, "Backgrounds").
* Each type's table is a u32 count followed by u32 offsets, all from the one base.
* Compression methods are the same as DKC3's (`tools/decompress.py`), except that DKC1 also uses method `0x28`, the GBA
  BIOS 8-bit Huffman format. Not decoded: DKC1 type 8 entries with method byte `0xF0` (US and JP 1, EU 5-9).

DKC2's level table: 100-byte records at ROM offset `0x546328` (US, 231), `0x542128` (EU, 232) and `0x52AAE8` (JP, 232). u32 room
id, u32 name pointer, `+0x08` palette, `+0x0A` object list, `+0x0C` actor list, then four 20-byte layers from `+0x14`, each
starting `{s16 metatiles, s16 tiles, s16 map}`. All names are the same in the three versions; EU and JP have one more
`FF Options Menu`.

Sprite banks:

* Header: 8 bytes in DKC2 (as in DKC3); 4 bytes in DKC1 (u16 palette, u8 animation count, u8). Then u32 animation offsets.
* Animation: u8 frame count, u8, u16 total tiles, then one `{u32 graphics offset, u32 piece offset}` per frame. DKC3 packs
  these into u16s with counts.
* Piece: `{s8 dx, s8 dy, u8 tiles, u8 attr}`, where attr = shape << 6 | size << 2. DKC3 uses shape << 2 | size.

## Unused levels in DKC2 Japan

DKC2 Japan holds two level maps that no level record uses and that are not in the US or European ROM [ROM]:

| | Deck level | Rigging level |
|---|---|---|
| Map (type 3) | 268, 224 x 16 blocks | 269, 24 x 84 blocks |
| Drawn with | metatiles 9, tiles 18 (Pirate Panic's) | its own metatiles 26 and tiles 22 |
| Like | Pirate Panic (map 115): 92% of the blocks look the same | Mainbrace Mayhem (map 142): 93% |
| Object list (type 5) | 164, partly the same as Pirate Panic's | 165, partly the same as Mainbrace Mayhem's |
| Actor list (type 6) | 166 (18 entries) | 167 (5 entries) |

* Which actor list goes with which map is assumed from the order; the contents fit [tentative]. The deck level has a Kong cannon with
  its ball and nine barrels lined up under the ship, out of reach. The rigging level has two hooks and a DK Barrel.
* Both have odd loose pieces, such as a block of planks hanging in the air, so they look like test or unfinished versions
  [inference]. Pirate Panic and Mainbrace Mayhem themselves are identical in all three regions.
* The three icons at sprite banks 280-282 are also only in DKC2 Japan. Whether they belong to these levels is unknown.

## Regional differences inside DKC1 and DKC2

Found while comparing; US numbers unless a region is named [ROM].

* **DKC1**: Europe adds translated words (sprite banks 217-220, 225-228 and 305-322). Japan adds a scroll (178) and has
  "Super Donkey Kong" title art instead of 234. Object list 115 differs in both, 101 and 110 only in Europe. Actor lists are the
  same everywhere.
* **DKC2**: the 14 preview pictures (sprite banks 193-206) are animated in the US version only; Europe and Japan have one still
  picture each. Europe has translated PAUSED and PRESS START signs, Japan its own title logo.
* **DKC2** object lists 1, 10, 16, 18, 36, 39, 51, 62, 70, 80, 103, 144, 156 and 174 and 45 actor lists were changed after the US
  version. Europe and Japan have the same changes in every list compared.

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
| 106 | AmbientFish | 8 | 130 | 144 |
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
