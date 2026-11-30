# dkc3gba-disasm

Disassembly and research notes for the Game Boy Advance version of
**Donkey Kong Country 3** (Rare / Nintendo, 2005), covering all three retail releases.

| id | Title | Game code | SHA-1 |
|----|-------|-----------|-------|
| `us` | Donkey Kong Country 3 (USA) | `BDQE` | `c50982b4c26e25ba3538be97b585d95737d7ade7` |
| `eu` | Donkey Kong Country 3 (Europe, En/Fr/De/Es/It) | `BDQP` | `aa4eaf41d1339451ae42ef99d0c931fe624bd6fa` |
| `jp` | Super Donkey Kong 3 (Japan) | `BDQJ` | `4657c3070bd7ad8ce89f0491fc0f19a4f14ada88` |

## Setup

ROMs are **not** included and must never be committed (`*.gba` is git-ignored).
Put your own dumps in the repo root as:

```
baserom_us.gba
baserom_eu.gba
baserom_jp.gba
```

Tools need Python 3; `tools/disasm.py` also needs `capstone`.

```bash
python3 tools/rominfo.py
```

## Tools

| Script | Purpose |
|--------|---------|
| `tools/rominfo.py` | Identify dumps by hash; print the header, save type, crt0 info and padding layout |
| `tools/levels.py <ver>` | Dump the level/screen descriptor table with internal developer names |
| `tools/funcmatch.py <a> <b> [--csv f]` | Find Thumb functions and match them between two versions |
| `tools/songs.py <ver>` | List the 31 music song headers |
| `tools/disasm.py <ver> <addr> [len] [--arm]` | Quick Thumb/ARM disassembly with literal-pool annotation (`pip install capstone`) |

## Docs

* [`docs/notes.md`](docs/notes.md): findings so far
* `docs/levels_{us,eu,jp}.txt`: level table dumps (with decoded fields)
* `docs/songs_{us,eu,jp}.txt`: music song header lists
* `docs/funcmap_us_{eu,jp}.csv`: matched function addresses between versions
