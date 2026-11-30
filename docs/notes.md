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
| `+0x4C`, `+0x60`, `+0x74`, `+0x88` | 4 x 0x14 | one block per BG layer: `u16 fours_id` (type 2; `0xFFFF` = layer unused), `u16 chars_id` (type 4), `u16 map_id` (type 3), `u16 ?`, then 12 more bytes | confirmed |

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
* **JP**: nearly every record differs, but only at layer-block `+0x02` (the chars id), and always by **+2** for
  values >= 5. JP's type-4 bank has 129 entries instead of 127: two JP-only tile sets inserted at index 5.

## Sound / music

* The game has its own sequencer.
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

## Resource archive and compression

**Correction:** an earlier version of these notes said the game makes no BIOS calls. That was wrong: the scan
only covered `0x08000000-0x080B0000`. The game's BIOS wrapper library is at **`0x080DD900`** (US):

| addr | SWI | wrapper |
|------|-----|---------|
| `0x080DD900` | `0x0A` | ArcTan2 |
| `0x080DD904` | `0x0C` | CpuFastSet |
| `0x080DD908` | `0x0B` | CpuSet |
| `0x080DD90C` / `0x080DD910` | `0x07` | DivArm (quotient / remainder) |
| `0x080DD918` | `0x13` | HuffUnComp |
| `0x080DD91C` / `0x080DD920` | `0x12` / `0x11` | LZ77UnComp Vram / Wram |
| `0x080DD924` / `0x080DD928` | `0x15` / `0x14` | RLUnComp Vram / Wram |
| `0x080DDCD0`... | n/a | `bx r1` .. `bx r4` call veneers |

### Archive

All graphics and level data go through one archive (US: directory `0x080E3A10`, base `0x080E3A38`;
EU `0x080E4BD8`, JP `0x080E5050`, prototype `0x080E1E38`):

```
GetResource(type, index)        @ 0x080028E8
    sub = base + dir[type]                  ; dir = 10 x u32 offsets
    return base + u32[sub + 4 + index*4]    ; u32[sub] = entry count
```

Every entry of types 1-9 starts with a BIOS-style header: `u32 = size << 8 | method << 4`.
`LoadResource(dest, type, index, *size)` @ `0x08002908` and `AllocLoadResource(type, index, heap, *size)`
@ `0x080029F8` switch on the method:

| method | meaning | implementation |
|--------|---------|----------------|
| `0x00` | stored | BIOS CpuSet |
| `0x10` | LZ77 (BIOS format) | SWI 0x11 / 0x12 |
| `0x20` | Huffman (BIOS format) | SWI 0x13, **never used by data** |
| `0x30` | RLE (BIOS format) | SWI 0x14 / 0x15 |
| `0x40` | stored. The 19 type-1 entries using it are animation banks that the sprite code (e.g. `0x08009A90`) detects and reads **in place** | same path as `0x00` |
| `0x50` | **static Huffman, Mark Nelson *HUFF.C* layout**: count runs `first,last,counts...` (0-terminated), EOS = `0x100`, tree built with strict `<` and sentinel node `0x201`, bits LSB-first from 32-bit words, then 4-byte aligned | Thumb setup `0x08015330`, ARM decoder `0x08015970` / `0x080159D0` |
| `0x60` | **adaptive Huffman (no LZ)**, see below | Thumb setup `0x08015000`, ARM decoder `0x080155E0` (bytes) / `0x08015660` (halfwords, VRAM) |

Jump table in `LoadResource` (`0x0800293C`): `[0]=stored [1]=LZ77 [2]=Huff [3]=RLE [4]=stored [5]=static Huffman [6]=adaptive Huffman`.
(Earlier versions of these notes had 0x40 and 0x50 swapped. The size-only test could not catch it, because a stored
entry always "matches" its header size. The test now also checks that stored entries exactly fill their slot.)

`IsVramAddress` (`0x080144E4`) picks the byte or halfword-writing decoder. The ARM decoders are copied
into RAM before running.

### Method 0x60: adaptive Huffman

* Workspace `0x1224` bytes: `+0` source pointer, `+4` next free node, `+8` symbol->node map (`0x102` x s16),
  `+0x20C` node array (`0x203` x 8 bytes: `u32 weight, s16 parent, u16 child`).
  `child` bit 15 set = leaf with symbol in the low bits; otherwise the node's children are `child` (bit 0) and `child+1` (bit 1).
* Initial tree: root(weight 2) -> leaf `0x100` (end of stream, weight 1), leaf `0x101` (escape, weight 1). Next free node = 3.
* Bits are read **LSB-first from little-endian 32-bit words**.
* Escape: the next 8 bits are a literal, most significant bit first. A new symbol is added by splitting the
  **last** node (index `free-1`) into a copy of itself plus the new leaf (weight 0).
* After each output symbol: if root weight >= `0x8000`, rescale (halve leaf weights rounding up, rebuild);
  then FGK-style update: increment, swap with the lowest-index node of the same old weight, move to parent.
* `tools/decompress.py` has a 1:1 Python port.

### Verification

`tools/decompress.py <ver> --test` decompresses every entry of types 1-9 and checks the output size against
the header; stored entries must also exactly fill the space up to the next entry or directory. **Every entry passes
in all four versions** (US 1542, EU 1559, JP 1546, prototype 1546 entries). See `docs/resources_*.txt`.

### Resource types (partly identified)

| type | count US/EU/JP/proto | contents |
|------|----------------------|----------|
| 0 | 482/482/482/468 | **palettes**, no common header (see Backgrounds) |
| 1 | 444/444/444/456 | sprite/animation banks (code checks the method nibble) |
| 2 | 122/126/122/120 | **"fours"**: BG metatile definitions (layer block `+0x00`) |
| 3 | 425/429/426/421 | **BG maps** (layer block `+0x04`) |
| 4 | 127/131/129/125 | **BG "chars"**: 4bpp tile graphics (layer block `+0x02`) |
| 5 | 189/189/189/190 | per-room object list (record `+0x0A`; parsed with a 16-byte-per-type size table) |
| 6 | 194/194/194/195 | per-room region list (record `+0x0C`; boxes -> grid cells) |
| 7 | 30/31/31/29 | world-map data (record `+0x0E`) |
| 8, 9 | | unknown |

## Backgrounds

`tools/render_bg.py <ver> <record|name|--all>` renders every layer of a level record, plus a composite, to PNG.

* **Palette**: level record `+0x08` is an index into type 0. Type-0 directory values:
  * plain offset: either 32 bytes of raw colours (one 16-colour bank), or a packed **palette set**:
    a normal compression header (LZ77 / static Huffman...) whose size is a multiple of 512, i.e. N x 256-colour palettes;
  * `0x80000000 | entry << 8 | n`: **sub-palette n** (512 bytes = 256 colours) of packed set `entry`.
  * Example: entry `0x16F` = LZ77 set of 16 palettes; records use `0x16F` (SPRITE GRID, sub 0), `0x170`
    (Lakeside Limbo -> `0x80016F01`, sub 1), `0x171` (Doorstop Dash, sub 2)...
* **Fours** (type 2): `u16 header = 0x8000 (wide) | 0x4000 (byte map) | count`; metatiles are **3x3 tiles (24x24 px)**.
  The two flag bits are independent.
  * not wide: `count x 9` GBA tile entries (u16: tile 0-9, hflip 10, vflip 11, palette 12-15).
  * wide (`0x8000`): `u16 tile[count*9]` followed by `u8 attr[count*9]` (attr = high byte of a GBA entry:
    hflip `0x04`, vflip `0x08`, palette `0xF0`). Used when a layer has more than 1024 tiles: the streamed main layers
    (e.g. Main World Map 6233 tiles) and full-screen artwork such as `HEROPAGE 1-3` (1793 tiles).
  * byte map (`0x4000`): the map uses 1-byte metatile indices.
* **Map** (type 3): `u16 width, u16 height` in metatiles, then `width*height` indices (u8 when the fours
  have flag 1, else u16), row-major. Sizes are rounded up to 4 bytes.
* **Chars** (type 4): plain 4bpp tiles, indices relative to the layer's own chars.
* Layer blocks 0/1 of levels usually share fours+chars with two different maps (the main play layer and
  a second layer); blocks 2/3 are parallax/backdrop layers. The renderer draws block 3 at the back.
* Known gaps: animated/cycled palette slots show as their placeholder colour (bright magenta on the world map),
  sprites (title logo etc.) are not part of BG data, and the layer `+0x06`.. fields (priority/scroll?) are unused.

Proof for types 2/3/4: the developer log's sizes match exactly. For example, Warning Page layer 0
(`fours layer 0:1172`, `chars, size:368, 0x2e00`, `map layer 0 size :76`) = type 2 #93 (1172 bytes),
type 4 #98 (`0x2E00`), type 3 #370 (76). All eight figures for Barrel Drop Bounce match too.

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

## Prototype (A5NE, cartridge dated 2005-05-06)

Possibly the E3 2005 demo (E3 2005 was 18-20 May). Not confirmed. sha1 `6e4855197b7deffd089dfde46875bebdc4739fa2`.

* Game code **`A5NE`** (retail US is `BDQE`). Same crt0; `main` is also at `0x08000260`, but the compiler
  allocated registers differently.
* Only about 46% of functions match retail by exact fingerprint (`tools/funcmatch.py us e3`), against about 80% between the retail versions.
* Has the same `0x09FE0000` debugger module, but **no debug log** in the AGBPrint buffer.
* **Level table: 239 entries.**
  * Record 206 is **`NOT USED`**; retail reuses it as `Warning Page`.
  * **`Cranky's Dojo 9` does not exist yet.**
  * `BR2 Barrel Shield Bust Up` asks for **15** items in the prototype and **10** in retail.
* **Music: 32 songs (retail 31), 250 tracks (retail 238).**
  * Prototype song **13 (12 tracks) was cut**, and no level uses it. Every song from 14 up moves down by one in retail.
  * Songs 6, 12, 21, 22, 27 and 31 have different sequence data from their retail counterparts
    (earlier arrangements, or different tunes).
  * Stampede Sprint uses prototype song 27; retail uses song 10.
  * Cobra Track 0-4 and End Sequence have **no music** (`-1`) in the prototype.
* Resource archive: same format, same compression methods. Every entry decompresses correctly.
* **Poisonous Pipeline crashes this build on load: SOLVED (stack buffer overflow).** See the section below.

## Prototype crash: Poisonous Pipeline (stack buffer overflow)

Reproduced in mGBA with `tools/mgba_harness`. The room load was redirected to record 49, see the harness README.

**Chain** (prototype addresses; retail US in brackets):

* `Room_LoadType6` `0x08006624` [`0x08006654`] loads the room's **type-6 region list** (record `+0x0C`; 121 entries
  for Poisonous Pipeline). It is called on every room entry (6 call sites).
* `Room_BuildCellLists` `0x08006398` [`0x080063C8`] then calls `CellList_Query0` `0x0800631C` [`0x0800634C`] for each entry.
  `CellList_Query1`/`Query2` (`0x08006330`, `0x08006364`) use the same pattern.
* `CellList_Query*` reserves a stack list: `sub sp,#0x104` = u32 count + **64** cell pointers.
* `CollectGridCellsInBox` `0x08006280` [`0x080062B0`] turns the entry's box (shape index = `hw[0] >> 11`, table
  `0x08730568`, converted to grid cells by `0x08017618`/`0x08017638`) into a list of cell pointers
  (`0x08017658`). **It never checks the list size.**

**Fault:** seven entries in Poisonous Pipeline's list each cover **72 cells**:
`0800 00E9 xxxx 00B9` with x = `0x06D 0x1ED 0x426 0x4EC 0x5A8 0x66D 0x72D` (shape 1, 233, y = 185).
The other 114 entries cover 1-4 cells. Entry 64 of the list lands on the saved LR (`0x03007EA4`). It holds an
EWRAM cell pointer (`0x0200D04C`), so `pop {r1}; bx r1` jumps into EWRAM in ARM mode and runs data as code.
mGBA stops at `0x0200D070` (invalid opcode); on hardware the game crashes.

**Retail fix:** Rare fixed it twice:

1. all three `CellList_Query*` buffers became `0x124` bytes = **exactly 72** entries;
2. the seven entries were changed to `1000 00C9 ...` (shape 2, 201).

The rest of the type-6 list was also adjusted (111 bytes differ).

**Patch:** `patches/proto_poisonous_pipeline_fix.ips` (built by `tools/make_patches.py`) applies the retail buffer
size to the prototype (6 halfwords). Verified in the harness: the same redirect no longer overflows or crashes.
A full playthrough of the level with the patch has not been tested.

Side findings from running the prototype:

* `0x08073860` writes through a null pointer every few frames on the world map (`Store32` to `0x28`). It is harmless
  on hardware.
* `EnterWorldMapRoom` `0x0808A118`:
  * stores the room in `0x0300031C` and calls `LoadBackground`;
  * then calls `0x08083154(room)`, which builds the room state at `*0x0300039C` (`+6` = room id);
  * then calls `Room_LoadType6(+0x0C)`, `Room_LoadObjectList`, and `Room_LoadType7(+0x0E)` (world-map data, type 7).

## Misc

* The JP ROM contains a partly LZ-compressed `©1996-2005 Nintendo / Game By Rare` string
  near `0x0869DC50`. The `2005` copyright date matches the GBA release.

## TODO / open questions

* Identify resource types 0 and 5-9.
* Confirm bonus types 1/2/4 in code.
* Decode the remaining record fields (`+0x08`-`+0x14`, `+0x20`, `+0x2C`-`+0x34`, `+0x3C`).
* Work out whether `SPRITE GRID` / `Trev's Test Level` can be reached (debug menu? cheat?).
* Decode the music track stream format and the 0x44-byte instrument records.
* Rip and compare the prototype's changed/cut songs.
* After the disassembly is done: MediaWiki articles on the game's subjects and technical topics.
* After the disassembly is done: scripts that extract every asset, including metasprites assembled from their tiles.
* Palette animation (magenta placeholder slots), BG layer `+0x06`.. fields, 8bpp layers (if any).
