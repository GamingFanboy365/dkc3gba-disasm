#!/usr/bin/env python3
"""Export every archive type-0 palette as a PNG swatch, a JASC .pal and JSON (BGR555 + RGB).

Type-0 directory values (docs/notes.md "Backgrounds", render_bg.PaletteBank):
  plain offset -> 16 colours (32 bytes, OBJ palettes: ObjPalette_LoadSlot) or, once, 512 bytes;
                  or a packed palette set (compression header, size a multiple of 512 = N x 256 colours);
  0x80000000 | set << 8 | n -> 256-colour sub-palette n of packed set `set` (BG palettes, level record +0x08).
Output (outdir = <root>/<ver>/palettes/): pal_<index>[_<user name>].{png,pal,json} and index.json.
Users noted per palette: level records (+0x08 BG palette), animation banks (+0 default palette, with the actor
classes whose default bank it is) and code calls with a constant palette id (asm/<ver>, heuristic).

Usage: extract_palettes.py <ver> [-o outdir]
"""
import json
import os
import re
import sys


def _find_tools():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.environ.get("DKC3_TOOLS", ""), os.path.join(os.path.dirname(here), "tools")):
        if p and os.path.exists(os.path.join(p, "common.py")) and os.path.exists(os.path.join(p, "render_bg.py")):
            if p not in sys.path:
                sys.path.insert(0, p)
            return p
    raise SystemExit("cannot find the repo tools/ directory (set DKC3_TOOLS)")


_find_tools()
from PIL import Image  # noqa: E402

from common import REPO_ROOT, ROM_BASE, cstr, load, u16, u32  # noqa: E402
from decompress import Archive, decompress  # noqa: E402
from levels import REC_SIZE, find_table  # noqa: E402
from render_bg import PaletteBank  # noqa: E402

KIND = "palettes"

# functions taking a palette id (type-0 index): {name: argument register(s)}
PAL_FUNCS = {"ObjPalette_Acquire": 0, "ObjPalette_LoadSlot": 1, "ObjPalette_FindSlot": 0, "Sprite_SetPalette": 1,
             "Sprite_Create": 1, "Palette_SetFadeExempt": 0, "Palette_IsFadeExempt": 0, "BgPalette_Load": 0,
             "BgPalette_StartCrossFade": 0, "Palette_LoadExpanded": 0}

# ---- constant-argument call scanner over asm/<ver>/*.s (shared by several extract_* modules) ----
_RE_REG = re.compile(r"^(r\d+|sb|sl|fp|ip|lr|sp|pc)$")
_REG_ALIAS = {"sb": "r9", "sl": "r10", "fp": "r11", "ip": "r12"}


def _reg(s):
    s = s.strip().rstrip(",")
    s = _REG_ALIAS.get(s, s)
    return s if _RE_REG.match(s) else None


def scan_const_calls(ver, targets):
    """Find calls `bl <name>` to the functions in `targets` ({name: argument register index or tuple}) whose argument
    is a constant built in straight-line code just before the call (movs / ldr =imm / lsls / adds / subs / mov).
    Returns [(caller function, callee, register index, value)]. Heuristic: constants are forgotten at every label
    and call. Needs the generated disassembly asm/<ver>/*.s; returns [] when it is missing."""
    asm_dir = os.path.join(REPO_ROOT, "asm", ver)
    out = []
    if not os.path.isdir(asm_dir):
        return out
    for fn in sorted(os.listdir(asm_dir)):
        if not fn.endswith(".s"):
            continue
        func = None
        regs = {}
        with open(os.path.join(asm_dir, fn), encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith("\tthumb_func_start") or line.startswith("\tarm_func_start"):
                    func = line.split()[-1]
                    regs = {}
                    continue
                if not line.startswith("\t"):
                    if line.rstrip().endswith(":"):
                        regs = {}
                    continue
                parts = line.strip().split(None, 1)
                if not parts:
                    continue
                op = parts[0]
                args = parts[1] if len(parts) > 1 else ""
                if op.startswith("."):
                    continue
                if op == "bl":
                    name = args.strip()
                    if name in targets:
                        want = targets[name]
                        for ri in ((want,) if isinstance(want, int) else want):
                            if "r%d" % ri in regs:
                                out.append((func, name, ri, regs["r%d" % ri]))
                    regs = {}
                    continue
                ops = [a.strip() for a in args.split("@")[0].split(",")]
                dst = _reg(ops[0]) if ops else None
                if op in ("str", "strh", "strb", "cmp", "cmn", "tst", "push", "b", "bx", "stm", "stmia") or \
                        op.startswith("b") and op not in ("bics",):
                    continue
                if op == "pop" or op in ("ldm", "ldmia"):
                    regs = {}
                    continue
                if dst is None:
                    continue

                def val(x):
                    x = x.strip()
                    if x.startswith("#"):
                        try:
                            return int(x[1:], 0)
                        except ValueError:
                            return None
                    r = _reg(x)
                    return regs.get(r) if r else None
                v = None
                try:
                    if op in ("movs", "mov") and len(ops) == 2:
                        v = val(ops[1])
                    elif op == "ldr" and "@ =" in args:
                        lit = args.split("@ =")[1].strip()
                        v = int(lit, 16) if lit.startswith("0x") else None
                    elif op in ("lsls", "lsrs", "asrs") and len(ops) == 3:
                        a, k = val(ops[1]), val(ops[2])
                        if a is not None and k is not None:
                            v = (a << k) & 0xFFFFFFFF if op == "lsls" else (a & 0xFFFFFFFF) >> k
                    elif op in ("adds", "subs", "add", "sub"):
                        if len(ops) == 2:
                            a, b = regs.get(dst), val(ops[1])
                        else:
                            a, b = val(ops[1]), val(ops[2])
                        if a is not None and b is not None:
                            v = (a + b if op.startswith("add") else a - b) & 0xFFFFFFFF
                    elif op == "rsbs" and len(ops) >= 2:
                        a = val(ops[1])
                        v = (-a) & 0xFFFFFFFF if a is not None else None
                    elif op == "mvns" and len(ops) == 2:
                        a = val(ops[1])
                        v = (~a) & 0xFFFFFFFF if a is not None else None
                except Exception:
                    v = None
                if v is None:
                    regs.pop(dst, None)
                else:
                    regs[dst] = v
    return out
# ---- end of scanner ----


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def _safe(s):
    return re.sub(r"_+", "_", "".join(c if c.isalnum() else "_" for c in s)).strip("_")[:40]


def bgr555_to_rgb(c):
    r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
    return (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2)


def write_swatch(path, colours, cell=None):
    """16 colours per row; one row per 16-colour bank."""
    n = len(colours)
    rows = (n + 15) // 16
    cell = cell or (16 if rows <= 16 else 8)
    img = Image.new("RGB", (16 * cell, rows * cell))
    px = img.load()
    for k, c in enumerate(colours):
        rgb = bgr555_to_rgb(c)
        x0, y0 = (k % 16) * cell, (k // 16) * cell
        for y in range(cell):
            for x in range(cell):
                px[x0 + x, y0 + y] = rgb
    img.save(path)


def write_jasc(path, colours):
    with open(path, "w", newline="") as f:
        f.write("JASC-PAL\r\n0100\r\n%d\r\n" % len(colours))
        for c in colours:
            f.write("%d %d %d\r\n" % bgr555_to_rgb(c))


def _load_class_names():
    try:
        from actor_names import CLASSES
        return CLASSES
    except Exception:
        return {}


def palette_users(ver, d, ar, nvals):
    """index -> list of users."""
    users = {}

    def add(i, what):
        if 0 <= i < nvals:
            users.setdefault(i, [])
            if what not in users[i]:
                users[i].append(what)
    names = {}
    try:
        s, e = find_table(d)
        for i in range((e - s) // REC_SIZE):
            r = s + i * REC_SIZE
            p = u16(d, r + 8)
            nm = cstr(d, u32(d, r + 4) - ROM_BASE)
            if p != 0xFFFF:
                add(p, {"kind": "room_bg", "room": i, "name": nm})
    except Exception:
        pass
    # actor classes by default animation bank (class record +0x04), for naming
    bank_classes = {}
    try:
        from actors import CLASS_REC, class_table
        ct, ncls = class_table(d)
        cls_names = _load_class_names()
        for c in range(ncls):
            b = u32(d, ct + c * CLASS_REC + 4)
            if b < 0x10000:
                bank_classes.setdefault(b, []).append("%d %s" % (c, cls_names.get(c, ("?",))[0]) if ver != "e3"
                                                      else "%d" % c)
    except Exception:
        pass
    for b, off in enumerate(ar.types[1]):
        try:
            h = u32(d, off)
            raw = d[off + 4:off + 8] if h & 0xF0 in (0x00, 0x40) else decompress(d, off)[:4]
            p = u16(raw, 0)
            u = {"kind": "anim_bank_default", "bank": b}
            if b in bank_classes:
                u["classes"] = bank_classes[b]
            add(p, u)
        except Exception:
            pass
    for func, callee, reg, v in scan_const_calls(ver, PAL_FUNCS):
        if v < 0x8000:
            add(v, {"kind": "code", "function": func, "call": callee})
    return users


def _user_name(us):
    for u in us or []:
        if u["kind"] == "room_bg":
            return u["name"]
    for u in us or []:
        if u["kind"] == "anim_bank_default" and u.get("classes"):
            nm = u["classes"][0].split(" ", 1)
            if len(nm) > 1 and nm[1] != "?":
                return nm[1]
    for u in us or []:
        if u["kind"] == "anim_bank_default":
            return "bank%d" % u["bank"]
    for u in us or []:
        if u["kind"] == "code":
            return u["function"]
    return ""


def extract(ver, outdir, log=print):
    os.makedirs(outdir, exist_ok=True)
    d = load(ver)
    ar = Archive(d)
    pb = PaletteBank(d, ar)
    vals = pb.vals
    users = palette_users(ver, d, ar, len(vals))
    # references into each set, so set entries can list them
    refs_of = {}
    for i, v in enumerate(vals):
        if v & 0x80000000:
            refs_of.setdefault((v >> 8) & 0x7FFFFF, []).append((i, v & 0xFF))
    direct = sorted(set(v for v in vals if not v & 0x80000000))
    first_with = {}
    index = {"version": ver, "archive_type": 0, "count": len(vals),
             "format": "colours are BGR555 (bit 0-4 red, 5-9 green, 10-14 blue); RGB = c << 3 | c >> 2. "
                       "Swatches: 16 colours per row (one row = one 16-colour bank); colour 0 of each bank is the "
                       "transparent colour on the GBA but is drawn opaque here.",
             "palettes": []}
    files = errors = 0
    for i, v in enumerate(vals):
        rec = {"index": i, "value": "0x%08X" % v}
        try:
            if v & 0x80000000:
                setno, sub = (v >> 8) & 0x7FFFFF, v & 0xFF
                data = pb.raw(setno)[sub * 512:sub * 512 + 512]
                rec.update(kind="reference", set_entry=setno, sub_palette=sub)
                if len(data) < 512:
                    rec["warning"] = "set %d has no sub-palette %d (%d bytes)" % (setno, sub, len(data))
            else:
                off = ar.base + v
                rec["rom_address"] = "0x%08X" % (ROM_BASE + off)
                if v in first_with:
                    rec["alias_of"] = first_with[v]
                else:
                    first_with[v] = i
                h = u32(d, off)
                if h & 0x0F == 0 and h & 0xF0 in (0x10, 0x30, 0x50, 0x60) and (h >> 8) % 512 == 0 and h >> 8:
                    data = pb.raw(i)
                    rec.update(kind="packed_set", sub_palettes=len(data) // 512,
                               referenced_by=[{"index": r, "sub_palette": s} for r, s in refs_of.get(i, [])])
                else:
                    k = direct.index(v)
                    nxt = ar.next_offset(off)
                    size = (nxt - off) if nxt is not None and nxt - off <= 512 else 32
                    data = bytes(d[off:off + size])
                    rec.update(kind="plain", size=size)
                    if size == 512:
                        rec["note"] = "512-byte slot: 32 bytes used as an OBJ palette, or a full 256-colour palette"
            colours = [u16(data, 2 * k) for k in range(len(data) // 2)]
            us = users.get(i, [])
            # a set entry is also used through its references
            if rec["kind"] == "packed_set":
                for r, s in refs_of.get(i, []):
                    for u in users.get(r, []):
                        us = us + [dict(u, via_reference=r, sub_palette=s)]
            nm = _user_name(us)
            base = "pal_%03d" % i + ("_" + _safe(nm) if nm else "")
            write_swatch(os.path.join(outdir, base + ".png"), colours)
            write_jasc(os.path.join(outdir, base + ".pal"), colours)
            rec.update(colours=len(colours), files=[base + ".png", base + ".pal", base + ".json"], users=us)
            _write_json(os.path.join(outdir, base + ".json"),
                        dict(rec, version=ver,
                             bgr555=["0x%04X" % c for c in colours],
                             rgb=["#%02X%02X%02X" % bgr555_to_rgb(c) for c in colours]))
            files += 3
        except Exception as e:
            rec["error"] = str(e)
            errors += 1
            log("  palette %d: %s" % (i, e))
        index["palettes"].append(rec)
    kinds = {}
    for r in index["palettes"]:
        kinds[r.get("kind", "error")] = kinds.get(r.get("kind", "error"), 0) + 1
    index["kinds"] = kinds
    index["unused"] = [r["index"] for r in index["palettes"] if not r.get("users")]
    _write_json(os.path.join(outdir, "index.json"), index)
    log("%s palettes: %d entries %s, %d files, %d errors, %d without a known user"
        % (ver, len(vals), kinds, files, errors, len(index["unused"])))
    return {"palettes": len(vals), "files": files + 1, "errors": errors, "kinds": kinds,
            "without_known_user": len(index["unused"])}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ver")
    ap.add_argument("-o", "--outdir")
    a = ap.parse_args()
    out = a.outdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extracted", a.ver, KIND)
    print(extract(a.ver, out))
