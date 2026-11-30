# Research notes

All addresses are GBA bus addresses (ROM = `0x08000000` + file offset) unless stated.

## ROM header

* All three: internal title `RAREDKC3`, maker `01` (Nintendo), version 0, 16 MiB (128 Mbit).
* Header checksums: US `0xA5`, EU `0x9A`, JP `0xA0` (all valid).
* Save type: Nintendo save library `EEPROM_V124` string in every version.
  The 4 bytes after it are `00 00 02 00`.

## ROM usage / padding (64 KiB granularity)

| ver | data | FF padding | data |
|-----|------|------------|------|
| us | `0x000000-0xFC0000` | `0xFC0000-0xFD0000` | `0xFD0000-0x1000000` |
| eu | `0x000000-0x1000000` (no free 64 KiB block) | n/a | n/a |
| jp | `0x000000-0xF40000` | `0xF40000-0xFE0000` | `0xFE0000-0x1000000` |

The EU 5-language ROM is completely full. The data at the very end of every ROM is debugger leftovers;
see "Debugger leftovers" below.

## crt0 / startup (identical in all versions)

* `0x08000000`: `b 0x080000C0`
* `0x080000C0`: ARM crt0. Sets IRQ mode SP = `0x03007F00` and System mode SP = `0x03007FA0`,
  stores the IRQ handler into `0x03007FFC`, then `bx` to **main at `0x08000260` (Thumb)**.
  If main returns, the code loops back to reset.
* `0x080000FC` / `0x08000114`: tiny ARM helpers that clear / set the CPSR I bit (enable / disable IRQs).
* `0x0800012C`: ARM IRQ dispatcher. Reads IE&IF and dispatches by priority through a
  handler table in IWRAM at `0x03000350`, checking bits in this order:
  VCount(2), VBlank(1), HBlank(4), Serial/Timer3 mask `0xC0`, Timer0(8), Timer1(0x10),
  Timer2(0x20), Timer3(0x40), DMA0(0x100), ...

## Code region

* Game code is Thumb and lives in roughly the first `0xE0000` bytes of every ROM.
  (code ends about `0x080AF000` in US; `0x080D0000`-`0x080E0000` is data). Found by BL scan: about 2650 called functions (US 2651, EU 2662, JP 2664). Leaf
  functions and functions only called through a pointer are not counted.
* The code is **not** at the same addresses across versions. EU and JP already differ from US
  at `0x08000E68` (shift `+0x14C`), and the shift grows to `+0xDD4` by `0x08090000`.
  `tools/funcmatch.py` matches about 80% of functions uniquely (US↔EU 2138, US↔JP 2144).
  Unmatched functions are either really changed or have duplicate fingerprints.
* Right after the code is a pool of developer-facing ASCII strings (US `0x080E20AC`..`0x080E38A3`)
  followed by the `EEPROM_V124` library.

## Level / screen descriptor table

Fixed-size **0x9C-byte** records, indexed by record number (`base + n * 0x9C`).
Code example: `0x08002EF4` (US) loads the base, multiplies the index by `0x9C`, and checks `+0x0A` against `0xFFFF`.
Code also uses the end-of-table address (US `0x087000E4`).

| ver | table base | entries |
|-----|------------|---------|
| us | `0x086F6EA4` | 240 |
| eu | `0x08714AE4` | 244 |
| jp | `0x086FD258` | 240 |

### Record layout (US offsets, same in all versions)

| off | type | meaning | confidence |
|-----|------|---------|------------|
| `+0x00` | u32 | record index (0..N-1) | certain |
| `+0x04` | ptr | internal developer name (ASCII) | certain |
| `+0x08` | u16 | id shared by a level and its bonus rooms (`0x16F`-`0x1DA`). Trev's Test Level uses `0x172`, the same as Tidal Trouble | unknown purpose |
| `+0x0A` | u16 | `0xFFFF` on non-gameplay screens; code skips work when it is `0xFFFF` | partial |
| `+0x0C` | u16 | usually `+0x0A` + 1 | unknown |
| `+0x0E` | u16 | world-map number `0x11`-`0x1A` on the 10 map screens, else `0xFFFF` | likely |
| `+0x10` | u32 | 0 / 1 / 2 | unknown |
| `+0x14` | u32 | flags (`0x100`, `0x4`, `0x8`, `0x40` bits seen) | unknown |
| `+0x1C` | s32 | level number **including** bosses (Lakeside Limbo 0, Doorstop Dash 1, ... Belcha's Barn 5, Barrel Shield Bust-Up 6); `-1` = none | high |
| `+0x20` | u32 | `0x99`, `0x9A`, `0x9B`... per world group | unknown |
| `+0x28` | s32 | level number **excluding** bosses | high |
| `+0x2C` | s32 | boss-related id (Belcha's Barn = `0xA`); 4 on world maps | unknown |
| `+0x34` | u32 | another per-level sequence number | unknown |
| `+0x38` | u32 | **music track**: index into the 31-song table (see Sound) | confirmed |
| `+0x3C` | u32 | 0-3 | unknown |
| `+0x40` | u32 | **bonus-room type** (BR rooms only) | confirmed |
| `+0x44` | u32 | **bonus-room time limit** in seconds (10-60) | high |
| `+0x48` | u32 | **bonus-room target count** (0 for "find the coin") | high |
| `+0x4C`, `+0x60`, `+0x74`, `+0x88` | 4 x 0x14 | one block per background layer; first two u16s are indices (0-126) into a graphics table, `0xFFFF` = layer unused | likely |

Evidence for `+0x38` = music: all bosses share 8; all Brothers Bear huts plus Funky, Swanky and Wrinkly share 9;
all world maps share 2; Cranky's Dojo 1-9 share `0x1B`; the credits and HEROPAGE screens share `0x1E`; mill levels
(Doorstop Dash, Murky Mill, Squeals on Wheels) share 1; treetop levels share `0xB`. Values range 0-30, which
matches the 31 song headers exactly.

Bonus types: the prompt text at US `0x08692980` is one newline-separated list:
`BASH THE BADDIES! / FIND THE COIN! / COLLECT XX STARS! / LEVEL WARP! / COLLECT XX BANANAS!`.
Type **3** always has count 0, so it is **Find the Coin**. Types 1, 2 and 4 are tentative, based on count ranges:
type 1 (counts 20-90) = probably bananas, type 2 (counts 3-12) = probably bash the baddies,
type 4 (counts 10-30) = probably stars. This still needs confirming in code.

### Names

* **`SPRITE GRID`** (entry 0) and **`Trev's Test Level`** (entry 1) are leftover debug/test rooms in all three
  versions. Trev's Test Level reuses Tidal Trouble's `+0x08` id and has no level number.
* World maps (entries 153-162): `Main World Map`, `Lake Orangatanga`, `Kremwood Forest`, `Cotton-Top Cove`,
  `Mekanos`, **`K3`** (the snow world), `Pacifica`, `Razor Ridge`, `Kaos Kore`, `Krematoa`.
* `BR1 ...` / `BR2 ...` = Bonus Room 1/2 of each level; `Exit ...` = exit sublevels;
  `Cave ...` = Brothers Bear caves/secret areas; `Cranky's Dojo 1-9`, `Swankys World 1-8`,
  `Cobra Track 0-4` (Funky's rentals racing), `HEROPAGE 1-3`, `Diddymask Frontend`,
  `Warning Page`, `SAVE PAGE`, `Game Over Page`, `WORLDMAP PAUSE`, `DK Hut for intro`.
* Developer typos are kept: `BR 3 Tyrant Twin Tussle ` (trailing space), `BR1  Krevice Kreepers`,
  `Arichs's Ambush - Boss`, `Belchas' Barn - Boss`, `funky  backdrop`.
* `BR3 Stampede Sprint` / `BR 3 Tyrant Twin Tussle` are the only third bonus rooms.

### Version differences

* US and JP have **the same 240 entries in the same order**. EU adds **4 extra `Warning Page` entries**
  (240-243), giving 5 in total, one per language. The EU debug log (below) shows record **241** being loaded.
* **EU**: 41 records differ from US, all inside the background-layer blocks. The affected records are the world
  maps, Cobra Track 0 and Blunder Bear, which are screens with on-screen text, so the graphics are probably localised.
* **JP**: nearly every record differs, but only at layer-block `+0x02`, and always by **+2** for values >= 5.
  JP has two extra entries inserted into the background graphics table.

## Sound / music

* No BIOS sound or decompression calls (see below). The game has its own sequencer.
* **31 song headers** (US `0x08701B3C`, EU `0x0871F9EC`, JP `0x08707EF0`), each 0x14 bytes:
  `{u32 track_count, u32 480, ptr track_list, ptr channel_map, ptr instrument_table}`.
  480 is the classic MIDI PPQN (ticks per quarter note), so this is a MIDI-derived format.
  An array of 31 pointers to the headers sits right before them.
* Track counts: 9 9 9 8 8 9 9 6 7 5 5 8 10 9 8 7 10 7 7 7 9 8 9 8 4 7 9 8 7 3 9, which is **238 tracks** in total.
  The 238 track pointers are one contiguous list (US `0x0871E354`) pointing to **byte-aligned** streams
  (US `0x08E970ED`-`0x08F2C6CF`).
* All songs share one table of **1658 x 0x44-byte records** (US `0x08700154`), probably instruments/samples.
* The music sequence data is **byte-identical in all three versions**. Only its address changes.
* An ARM block at US `0x080ADB00` is copied to IWRAM `0x03002A20` by code whose literals also
  hit `SOUNDCNT_H` (`0x04000082`) and `SOUNDBIAS` (`0x04000088`). This is most likely the software mixer.
* `tools/songs.py` lists the headers.

## BIOS usage / compression

* The game makes **no BIOS SWI calls at all**: no `LZ77UnComp`, `RLUnComp`, `HuffUnComp`, `CpuSet`,
  `Div` or `VBlankIntrWait` in either Thumb (`DFxx`) or ARM (`EFxx0000`) form.
  Any decompression is custom code. Not yet identified.
* The developer log mentions `fours` (probably 4x4 metatiles), `chars` (4bpp tiles: 368 chars = `0x2E00` bytes)
  and background modes `DM_1024` and `DM_DLOAD_2_LAYERS`. These are good names for the BG loader once it is found.

## Debugger leftovers at the end of the ROM

The cartridge bus mirrors a 16 MiB ROM, so `0x09FDxxxx`/`0x09FExxxx` read file offsets `0xFDxxxx`/`0xFExxxx`.

* **`0x09FD0000`: AGBPrint log buffer with a real developer debug log.** This is Nintendo's AGBPrint
  buffer address (struct at `0x09FE20F8`, protect at `0x09FE2FFE`), and the debug module below references
  exactly those addresses. US (954 bytes) and EU (2214 bytes) still contain the text printed during a
  test session; JP's buffer is blank (`FF`). Excerpt (US):

  ```
  ===========================================
  DK3 START
  ===========================================

  EEPROM SIZE: 512
  EEPROM SAVE SIZE: 120 *3
  EEPROM GLOBAL SIZE: 136
  EEPROM TOTAL USE: 496

  NEW BACKGROUND :206 Warning Page
  fours layer 0:1172
  chars, size:368, 0x2e00
  ...
  Background type: DM_1024
  ...
  NEW BACKGROUND :28 Barrel Drop Bounce
  fours main layer :8240
  char data : 59040
  ...
  Background type: DM_DLOAD_2_LAYERS
  ```

  * Save layout: **4 Kbit (512-byte) EEPROM; 3 save slots x 120 bytes plus 136 bytes of global data = 496 bytes used.**
  * The numbers after `NEW BACKGROUND` are level-table record indices (206 = Warning Page and 28 = Barrel Drop Bounce
    in US; the EU log loads 241 Warning Page, 200 Diddymask Frontend, 167 Title Screen, 189 FRONTEND, 11 Springin' Spiders).
* **`0x09FE0000`-`0x09FE4000`: a debugger monitor module.** ARM/Thumb code linked to run at `0x09FE0000`.
  It starts with an ARM branch vector table (4 x `b 0x09FE0040`), uses `0x09FE2xxx` as work RAM and handshakes
  through `0x09FE20F8`/`0x09FE2FFE`. The game code never calls it with `BL`. It differs byte-for-byte between
  the three versions, because its work area holds runtime state. This looks like the development hardware's monitor
  stub, left in the dumped image. The exact tool (for example IS-AGB) is not confirmed.
* `0x0FFF000`-`0x0FFFEFF` (file offset): about 3.8 KB of mostly-zero data that differs per version. Probably also
  debugger work RAM. Not identified.

## Misc

* The JP ROM contains a partly LZ-compressed `©1996-2005 Nintendo / Game By Rare` string
  near `0x0869DC50`. The `2005` copyright date matches the GBA release.

## TODO / open questions

* Find the custom decompressor(s) (BG loader: search for code using the layer-block ids).
* Find the graphics table that the layer-block ids index (JP has 2 extra entries).
* Confirm bonus types 1/2/4 in code.
* Decode the remaining record fields (`+0x08`-`+0x14`, `+0x20`, `+0x2C`-`+0x34`, `+0x3C`).
* Work out whether `SPRITE GRID` / `Trev's Test Level` can be reached (debug menu? cheat?).
* Decode the music track stream format and the 0x44-byte instrument records.
