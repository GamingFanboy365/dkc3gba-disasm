# dkc3gba-disasm

Disassembly and research notes for the Game Boy Advance version of
**Donkey Kong Country 3** (Rare / Nintendo, 2005), covering all three retail releases and a prototype.

| id | Title | Game code | SHA-1 |
|----|-------|-----------|-------|
| `us` | Donkey Kong Country 3 (USA) | `BDQE` | `c50982b4c26e25ba3538be97b585d95737d7ade7` |
| `eu` | Donkey Kong Country 3 (Europe, En/Fr/De/Es/It) | `BDQP` | `aa4eaf41d1339451ae42ef99d0c931fe624bd6fa` |
| `jp` | Super Donkey Kong 3 (Japan) | `BDQJ` | `4657c3070bd7ad8ce89f0491fc0f19a4f14ada88` |
| `e3` | Prototype, cartridge dated 2005-05-06 (possibly E3 2005) | `A5NE` | `6e4855197b7deffd089dfde46875bebdc4739fa2` |

## Setup

ROMs are **not** included and must never be committed (`*.gba` is git-ignored).
Put your own dumps in the repo root as:

```
baserom_us.gba
baserom_eu.gba
baserom_jp.gba
baserom_e3.gba
```

Tools need Python 3; `tools/disasm.py` also needs `capstone`, `tools/render_bg.py` needs `Pillow`.

```bash
python3 tools/rominfo.py
```

## Progress

Progress = functions identified and named in `symbols/<ver>.sym`, out of all known functions
(BL call targets plus named addresses). Regenerate with `python3 tools/symbols.py progress`.
This counts code only; data formats are tracked in [`docs/notes.md`](docs/notes.md).

<!-- progress:start -->
| Version | Named functions | Known functions | Progress |
|---------|-----------------|-----------------|----------|
| USA (BDQE) | 58 | 2682 | 2.16% |
| Europe (BDQP) | 58 | 2693 | 2.15% |
| Japan (BDQJ) | 58 | 2695 | 2.15% |
| Prototype 2005-05-06 (A5NE) | 59 | 2701 | 2.18% |
<!-- progress:end -->

## Tools

| Script | Purpose |
|--------|---------|
| `tools/rominfo.py` | Identify dumps by hash; print the header, save type, crt0 info and padding layout |
| `tools/levels.py <ver>` | Dump the level/screen descriptor table with internal developer names |
| `tools/funcmatch.py <a> <b> [--csv f]` | Find Thumb functions and match them between two versions |
| `tools/songs.py <ver>` | List the music song headers |
| `tools/decompress.py <ver> --test` / `<ver> <type> <index> -o f` | Resource archive reader; every compression method (LZ77, RLE, static + adaptive Huffman) |
| `tools/render_bg.py <ver> <record\|name\|--all> [-o dir]` | Render level/screen backgrounds (each layer + composite) to PNG (needs Pillow) |
| `tools/symbols.py port us <ver>` / `progress` | Port symbols between versions; print the progress table |
| `tools/mgba_harness/` | Headless mGBA harness (breakpoints, stepping, save states, screenshots) for dynamic analysis |
| `tools/make_patches.py` | Build the IPS patches in `patches/` |

## Patches

* `patches/proto_poisonous_pipeline_fix.ips`: fixes the prototype's Poisonous Pipeline crash, a stack buffer
  overflow, by applying retail's buffer size. Apply to `A5NE` only.
| `tools/disasm.py <ver> <addr> [len] [--arm]` | Quick Thumb/ARM disassembly with literal-pool annotation (`pip install capstone`) |

## Docs

* [`docs/notes.md`](docs/notes.md): findings so far
* `docs/levels_{us,eu,jp,e3}.txt`: level table dumps (with decoded fields)
* `docs/songs_{us,eu,jp,e3}.txt`: music song header lists
* `docs/resources_{us,eu,jp,e3}.txt`: resource archive summary and decompression test results
* `symbols/{us,eu,jp,e3}.sym`: named functions
* `docs/funcmap_us_{eu,jp,e3}.csv`: matched function addresses between versions

Once the disassembly is done: MediaWiki articles about the game's subjects and technical details, and
scripts that extract every asset (including metasprites assembled from their tiles).
