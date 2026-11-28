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

The EU 5-language ROM is completely full. Every version also has data at the very end of the ROM
(after the padding), so something is placed at a fixed location near `0x09FFxxxx`. Not identified yet.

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
  Found by BL scan: about 2650 called functions (US 2651, EU 2662, JP 2664). Leaf
  functions and functions only called through a pointer are not counted.
* The code is **not** at the same addresses across versions. EU and JP already differ from US
  at `0x08000E68` (shift `+0x14C`), and the shift grows to `+0xDD4` by `0x08090000`.
  `tools/funcmatch.py` matches about 80% of functions uniquely (US↔EU 2138, US↔JP 2144).
  Unmatched functions are either really changed or have duplicate fingerprints.
* Right after the code is a pool of developer-facing ASCII strings (US `0x080E20AC`..`0x080E38A3`)
  followed by the `EEPROM_V124` library.

## Level / screen descriptor table

Fixed-size **0x9C-byte** records. Field `+0x00` points to an internal name string.

| ver | table start | entries |
|-----|-------------|---------|
| us | `0x086F6EA8` | 240 |
| eu | `0x08714AE8` | 244 |
| jp | `0x086FD25C` | 240 |

* `+0x04` (u16): looks like a resource / graphics-set id (`0x016F`-`0x01DA` seen).
* `+0x06` (u16): `0xFFFF` for non-gameplay screens; otherwise a small index (map / level number?). Unconfirmed.

The internal names show developer naming:

* **`SPRITE GRID`** (entry 0) and **`Trev's Test Level`** (entry 1) are leftover debug/test rooms
  in all three versions.
* `BR1 ...` / `BR2 ...` = Bonus Room 1/2 of each level; `Exit ...` = exit sublevels;
  `Cave ...` = Brothers Bear caves/secret areas; `Cranky's Dojo 1-9`, `Swankys World 1-8`,
  `Cobra Track 0-4` (Funky's rentals racing), `HEROPAGE 1-3`, `Diddymask Frontend`,
  `Warning Page`, `SAVE PAGE`, `Game Over Page`, `WORLDMAP PAUSE`, `DK Hut for intro`.
* A short entry named `K3` (index 159), meaning unknown.
* Developer typos are kept: `BR 3 Tyrant Twin Tussle ` (trailing space), `BR1  Krevice Kreepers`,
  `Arichs's Ambush - Boss`, `Belchas' Barn - Boss`, `funky  backdrop`.
* `BR3 Stampede Sprint` is the only "BR3": Stampede Sprint has a third bonus room.

### Version differences

* US and JP have **the same 240 entries in the same order**.
* EU adds **4 extra `Warning Page` entries** at the end (indices 240-243), giving 5 in total.
  This probably means one warning/health screen per language.

## Misc

* The JP ROM contains a partly LZ-compressed `©1996-2005 Nintendo / Game By Rare` string
  near `0x0869DC50`. The `2005` copyright date matches the GBA release.

## TODO / open questions

* Identify the compression format(s) used for graphics/text (likely GBA BIOS LZ77 in places).
* Find the code that indexes the level table and work out the remaining 0x98 bytes of each record.
* Work out whether `SPRITE GRID` / `Trev's Test Level` can be reached (debug menu? cheat?).
* Identify the data block at the end of each ROM.
