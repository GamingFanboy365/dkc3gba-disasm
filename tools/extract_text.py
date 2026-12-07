#!/usr/bin/env python3
"""Export all game text (archive type 8 text banks) for every language, plus the secondary (credits) bank.

Output (outdir = <root>/<ver>/text/):
  index.json                         banks, languages, files, control-code legend
  bank_<b>_<language>.txt            one block per string: "[id] flags" header, then the text (control codes as {..})
  bank_<b>_<language>.json           per string: id, group, flags, rendered text, raw bytes / 16-bit codes,
                                     control codes found, and the code/data that uses the id where known

Bank format and decoding come from tools/text.py (GetText, TextCache_LoadGroup); JP 16-bit text uses text.jp_decode.
Usage: extract_text.py <ver> [-o outdir]
"""
import json
import os
import re
import sys


def _find_tools():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (here, os.environ.get("DKC3_TOOLS", ""), os.path.join(os.path.dirname(here), "tools")):
        if p and os.path.exists(os.path.join(p, "common.py")) and os.path.exists(os.path.join(p, "text.py")):
            if p not in sys.path:
                sys.path.insert(0, p)
            return p
    raise SystemExit("cannot find the repo tools/ directory (set DKC3_TOOLS)")


_find_tools()
from common import REPO_ROOT, ROM_BASE, cstr, load, u16, u32  # noqa: E402
from decompress import Archive, decompress  # noqa: E402
from levels import REC_SIZE, find_table  # noqa: E402
import text as textmod  # noqa: E402

KIND = "text"

FLAG_BITS = {0x100: "centred / dialogue and message text (Text_GetAlignOffset: 0x100 centre)",
             0x200: "right-aligned (Text_GetAlignOffset)",
             0x2000: "16-bit Japanese text (JP GetFont switches to the JP fonts)"}
CONTROL_LEGEND = {
    "\\n / 0x0A (JP 0xFFFF)": "new line",
    "{PAGE} / 0x0C (JP 0xFFFE)": "new dialogue page (TextBox_RenderPage stops here); JP 0xFFFD ends the string",
    "{ICON:xx NAME}": "control byte < 0x20 (not 0x0A/0x0C): inline icon (TextBox_RenderPage / TextSprite_Create -> "
                      "TextIcon_Place) looked up by code in gTextIconTable; NAME = the button picture it shows "
                      "(sprite bank TextIcons), NONE = a table entry with no sprite and width 0 (codes 0x0F-0x12), "
                      "UNDEFINED = no table entry (nothing drawn, width 0)",
    "XXXXX": "name token: replaced by the player name, or in hut dialogue by Dixie/Kiddy/Kongs (Text_GetWithKongName)",
    "XX / YY": "number fields filled in by the code (JP codes 0xFE10 / 0xFE12)",
    "{xx} / {xxxx} (JP)": "16-bit code with no known glyph",
}

# functions that take a text id: {name: argument register(s)}. Names missing from a version simply never match.
TEXT_FUNCS = {"GetText": 0, "Text_CopyToBuffer": 1, "Text_CopyLine": 1, "Text_GetReplaced": (0, 1, 2),
              "Text_GetWithKongName": 0, "Hut_SayText": 0, "Hut_SayById": 0, "TextSprite_CreateFromId": 0,
              "DialogRect_CreateFromId": 0, "Text_GetLengthById": 0, "Text_GetLineLengthById": 0,
              "UnusedOptionMenu_AddTextId": 1, "UnusedOptionMenu_SetTitleId": 0}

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


def load_syms(ver):
    out = {}
    path = os.path.join(REPO_ROOT, "symbols", "%s.sym" % ver)
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        p = line.split()
        if len(p) >= 2 and not line.startswith("#"):
            try:
                out[p[1]] = int(p[0], 16)
            except ValueError:
                pass
    return out


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


# Inline text icons. gTextIconTable (US 0x086EBF8C; 13 x 0x10 bytes, prototype 10):
#   {s16 anim bank (-1 = no sprite), s16 animation, s16 control code, s16 width in px, u32 animate mode
#    (0 none, 1 once, 2 loop, 3 ping-pong; TextIcons_Update), s16 speed, s16 pad}.
# The animations of the TextIcons sprite bank (116; prototype 126) show these button pictures:
TEXT_ICON_ANIM_NAMES = ("A", "B", "DPAD", "DOWN", "UP", "LEFT", "RIGHT", "L", "R")
TEXT_ICONS = {}   # control code -> name, filled by load_text_icons(ver, d)


def load_text_icons(ver, d):
    """Read gTextIconTable (or the table TextIcon_GetWidth reads) and return {code: name}."""
    syms = load_syms(ver)
    f = syms.get("TextIcon_GetWidth")
    if f is None:
        return {}
    o = f - ROM_BASE
    tab, count = syms.get("gTextIconTable"), None
    for k in range(o, o + 0x30, 2):
        h = u16(d, k)
        if tab is None and h >> 11 == 0x09:                      # ldr rX, [pc, #imm]
            tab = u32(d, ((k + 4) & ~3) + (h & 0xFF) * 4)
        if h >> 8 == 0x2A and count is None:                     # cmp r2, #n: n + 1 entries
            count = (h & 0xFF) + 1
    if tab is None or count is None:
        return {}
    out = {}
    for i in range(count):
        e = tab - ROM_BASE + 0x10 * i
        bank, anim, code = (u16(d, e + 2 * j) for j in range(3))
        if bank == 0xFFFF:
            out[code] = "NONE"
        else:
            out[code] = TEXT_ICON_ANIM_NAMES[anim] if anim < len(TEXT_ICON_ANIM_NAMES) else "ANIM%d" % anim
    return out


def _render8(raw):
    out, codes = [], []
    for k, b in enumerate(raw):
        if b == 0x0A:
            out.append("\n")
            codes.append({"pos": k, "code": "0x0A", "meaning": "new line"})
        elif b == 0x0C:
            out.append("{PAGE}\n")
            codes.append({"pos": k, "code": "0x0C", "meaning": "new page"})
        elif b < 0x20:
            name = TEXT_ICONS.get(b, "UNDEFINED")
            out.append("{ICON:%02X %s}" % (b, name))
            codes.append({"pos": k, "code": "0x%02X" % b, "meaning": "inline icon", "icon": name})
        else:
            out.append(bytes([b]).decode("latin1"))
    return "".join(out), codes


def _tokens(s):
    toks = []
    for m in re.finditer(r"X{5}|X{2,4}|YY", s):
        t = m.group(0)
        toks.append({"token": t, "pos": m.start(),
                     "meaning": "name" if t == "XXXXX" else "number field"})
    return toks


def bank_records(d, off):
    """[(id, group, flags, raw, rendered, codes)] for one bank (layout as tools/text.py bank_strings)."""
    n = u32(d, off)
    groups = [(u16(d, off + 4 + 8 * g), u16(d, off + 6 + 8 * g), u32(d, off + 8 + 8 * g)) for g in range(n)]
    base = off + 4 + 8 * n
    recs = []
    for g, (first, last, goff) in enumerate(groups):
        try:
            data = decompress(d, base + goff)
        except Exception as e:
            for i in range(first, last + 1):
                recs.append({"id": i, "group": g, "error": "group unpack failed: %s" % e})
            continue
        for i in range(first, last + 1):
            rec = u16(d, base + 2 * (i - 10000 if i >= 10000 else i)) * 4
            r = {"id": i, "group": g, "record_offset": rec}
            if rec + 4 > len(data):
                r["error"] = "bad offset"
                recs.append(r)
                continue
            head = u32(data, rec)
            r["flags"] = "0x%08X" % head
            r["flag_meanings"] = [m for b, m in FLAG_BITS.items() if head & b]
            if head & 0x2000:
                # 0xFFFE = page break, 0xFFFD = end of string: decode page by page with jp_decode and join
                # with {PAGE}, the marker the Latin banks use for 0x0C.
                codes16, p = [], rec + 4
                while p + 1 < len(data):
                    c = u16(data, p)
                    p += 2
                    codes16.append(c)
                    if c == 0xFFFD:
                        break
                r["raw_codes16"] = " ".join("%04X" % c for c in codes16)
                pages, cur = [], []
                for c in codes16:
                    if c in (0xFFFD, 0xFFFE):
                        seg = b"".join(x.to_bytes(2, "little") for x in cur) + b"\xfd\xff"
                        pages.append(textmod.jp_decode(seg, 0))
                        cur = []
                    else:
                        cur.append(c)
                if cur:
                    pages.append(textmod.jp_decode(b"".join(x.to_bytes(2, "little") for x in cur) + b"\xfd\xff", 0))
                r["text"] = "{PAGE}\n".join(pages)
                r["control_codes"] = [{"pos": k, "code": "0x%04X" % c,
                                       "meaning": {0xFFFF: "new line", 0xFFFD: "end of string", 0xFFFE: "new page",
                                                   0xFE10: "number field (XX)", 0xFE11: "name (XXXXX)",
                                                   0xFE12: "second number field (YY)"}[c]}
                                      for k, c in enumerate(codes16)
                                      if c in (0xFFFF, 0xFFFD, 0xFFFE, 0xFE10, 0xFE11, 0xFE12)]
            else:
                end = data.find(b"\0", rec + 4)
                raw = data[rec + 4:end if end >= 0 else len(data)]
                r["raw"] = raw.hex()
                r["text"], r["control_codes"] = _render8(raw)
            r["tokens"] = _tokens(r["text"])
            recs.append(r)
    return recs


def language_names(d, ar):
    """Names of the language banks, read from the ROM: JP if the records are 16-bit, else the Options language list
    (a string whose lines start with "English" and number the language banks), else English."""
    nlang = len(ar.types[8]) - 1
    first = bank_records(d, ar.types[8][0])
    if any(r.get("flags") and int(r["flags"], 16) & 0x2000 for r in first):
        return ["japanese"] if nlang == 1 else ["japanese_%d" % i for i in range(nlang)]
    if nlang > 1:
        for r in bank_records(d, ar.types[8][1]):
            lines = r.get("text", "").split("\n")
            if len(lines) == nlang and lines[0] == "English":
                names = []
                for x in lines:
                    x = x.lower().replace("ç", "c").replace("ñ", "n")
                    names.append({"deutsch": "german", "deutsche": "german", "francais": "french",
                                  "espanol": "spanish", "italiano": "italian"}.get(x, x))
                return names
        return ["language_%d" % i for i in range(nlang)]
    return ["english"]


def text_users(ver, d):
    """(id -> list of code/data users, id -> level records naming a room with a line of that text)."""
    users, rooms = {}, {}

    def add(i, what):
        users.setdefault(i, [])
        if what not in users[i]:
            users[i].append(what)
    for func, callee, reg, v in scan_const_calls(ver, TEXT_FUNCS):
        if v >= 0x80000000:
            continue
        if callee == "Text_GetReplaced" and reg != 0:
            add(v, "%s: %s(%s id)" % (func, callee, "token" if reg == 1 else "replacement"))
        else:
            add(v, "%s: %s" % (func, callee))
    try:
        s, e = find_table(d)
        for i in range((e - s) // REC_SIZE):
            r = s + i * REC_SIZE
            tid, line = u32(d, r + 0x30), u32(d, r + 0x34)
            if tid < 0x10000:
                rooms.setdefault(tid, []).append({"room": i, "room_name": cstr(d, u32(d, r + 4) - ROM_BASE),
                                                  "line": line})
    except Exception:
        pass
    syms = load_syms(ver)
    if "gKeyboardKeys" in syms:
        a = syms["gKeyboardKeys"] - ROM_BASE
        for k in range(30):
            tid = u16(d, a + 0x18 * k + 2)
            if tid != 0xFFFF:
                add(tid, "gKeyboardKeys[%d] (+2 key label)" % k)
    return users, rooms


def write_txt(path, title, recs):
    with open(path, "w", encoding="utf-8") as f:
        f.write("# %s\n# [id] flags; text follows, control codes as {..}; strings end with a blank line\n\n" % title)
        for r in recs:
            extra = ""
            if r.get("used_by"):
                extra += "  ; used by " + ", ".join(r["used_by"])
            if r.get("room_name_lines"):
                extra += "  ; room names (level record +0x30/+0x34) of %d rooms" % len(r["room_name_lines"])
            f.write("[%d] %s%s\n" % (r["id"], r.get("flags", "--------"), extra))
            f.write((r.get("text") if "text" in r else "<%s>" % r.get("error")) + "\n\n")


def extract(ver, outdir, log=print):
    os.makedirs(outdir, exist_ok=True)
    d = load(ver)
    ar = Archive(d)
    banks = ar.types[8]
    langs = language_names(d, ar)
    users, rooms = text_users(ver, d)
    TEXT_ICONS.clear()
    TEXT_ICONS.update(load_text_icons(ver, d))
    index = {"version": ver, "archive_type": 8, "banks": [], "control_codes": CONTROL_LEGEND,
             "flag_bits": {"0x%X" % k: v for k, v in FLAG_BITS.items()},
             "users_note": "used_by = calls with a constant text id found in asm/%s (heuristic, straight-line code only) "
                           "and gKeyboardKeys labels; room_name_lines = level records whose name is line +0x34 of "
                           "text +0x30. Ids >= 10000 "
                           "are in the secondary bank." % ver}
    nstr = 0
    for b, off in enumerate(banks):
        secondary = b == len(banks) - 1
        lang = "secondary" if secondary else langs[b] if b < len(langs) else "language_%d" % b
        name = "bank_%d_%s" % (b, lang)
        try:
            recs = bank_records(d, off)
        except Exception as e:
            log("  bank %d: %s" % (b, e))
            index["banks"].append({"bank": b, "language": lang, "error": str(e)})
            continue
        # cross-check against tools/text.py
        ref = textmod.bank_strings(d, off)
        mism = []
        for r in recs:
            if "text" not in r:
                continue
            # JP: tools/text.py stops at the first page break, so compare the first page only
            mine = bytes.fromhex(r["raw"]).decode("latin1") if "raw" in r else r["text"].split("{PAGE}\n")[0]
            if ref.get(r["id"], (None, None))[1] != mine:
                mism.append(r["id"])
        for r in recs:
            u = users.get(r["id"])
            if u:
                r["used_by"] = u
            if r["id"] in rooms:
                r["room_name_lines"] = rooms[r["id"]]
        write_txt(os.path.join(outdir, name + ".txt"), "%s text bank %d (%s): %d strings" % (ver, b, lang, len(recs)), recs)
        _write_json(os.path.join(outdir, name + ".json"),
                    {"version": ver, "bank": b, "language": lang, "secondary": secondary,
                     "rom_address": "0x%08X" % (ROM_BASE + off), "groups": u32(d, off), "strings": recs})
        index["banks"].append({"bank": b, "language": lang, "secondary": secondary, "strings": len(recs),
                               "id_range": [recs[0]["id"], recs[-1]["id"]] if recs else None,
                               "rom_address": "0x%08X" % (ROM_BASE + off), "groups": u32(d, off),
                               "files": [name + ".txt", name + ".json"],
                               "mismatch_vs_tools_text": mism})
        nstr += len(recs)
        log("%s text bank %d (%s): %d strings" % (ver, b, lang, len(recs)))
    index["text_icons"] = {"0x%02X" % k: v for k, v in sorted(TEXT_ICONS.items())}
    index["ids_with_known_users"] = len(set(users) | set(rooms))
    _write_json(os.path.join(outdir, "index.json"), index)
    return {"banks": len(banks), "strings": nstr, "files": 2 * len(banks) + 1, "ids_with_users": len(set(users) | set(rooms)),
            "languages": langs}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ver")
    ap.add_argument("-o", "--outdir")
    a = ap.parse_args()
    out = a.outdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extracted", a.ver, KIND)
    print(extract(a.ver, out))
