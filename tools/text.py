#!/usr/bin/env python3
"""Dump the game text (archive type 8 text banks).

Bank layout (GetText @ US 0x08002E60, TextCache_LoadGroup @ 0x08002C94):
  u32 group_count
  group_count x {u16 first_id, u16 last_id, u32 offset}   offsets are relative to the index table below
  u16 index[]  per string id: offset/4 of the string record inside its unpacked group
  groups: each a normal archive blob (compression header + data, see decompress.py)
String record (in the unpacked group, at index*4): u32 flags, then the text: NUL-terminated bytes, or 16-bit JP codes
(flag 0x2000, see jp_decode).
Bank 0..n-2 = main text per language (EU: 5 languages), the last bank = secondary text, ids >= 10000.

Usage: text.py <ver> [bank]
"""
import sys
import unicodedata

from common import load, u16, u32
from decompress import Archive, decompress

# JP 16-bit text (record flag 0x2000). Codes < 0x80 are ASCII. Codes 0x80-0xF6 are glyphs of the JP fonts
# (chars resource type 4: entry 5 = 8x8 font, glyph = code; entry 6 = 8x16 font, glyph = code - 0x80).
# The high byte adds a mark: 0x0E = dakuten (glyph 0xF5), 0x0F = handakuten (0xF6). 0xFFFF = new line.
# Read off the font graphics. The fonts have no katakana he/ri: the hiragana forms are used for both.
JP_GLYPHS = (
    "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん"
    "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフホマミムメモヤユヨラルレロワンヲ"
    "ぁぃぅぇぉゃゅょっァィゥェォャュョッ・…～？！。、「」゛゜")
JP_MARK = {0x0E: "\u3099", 0x0F: "\u309A"}
JP_CONTROL = {0xFE10: "XX", 0xFE11: "XXXXX", 0xFE12: "YY"}   # number, player-name and second-number fields (as in the English text)


def jp_latin(g):
    """Codes < 0x80 index the 8x8 font's Latin glyphs: ASCII 0x20.. packed 13 per 16-glyph row."""
    row, col = g >> 4, g & 15
    return chr(0x20 + 13 * row + col) if col < 13 else "{%02X}" % g


def is_kana(ch):
    return "\u3041" <= ch <= "\u30FF"


KATA_FIX = {"り": "リ", "へ": "ヘ", "べ": "ベ", "ぺ": "ペ"}


def is_kata(ch):
    return "\u30A1" <= ch <= "\u30FA" or ch == "ー"


def fix_katakana(s):
    """The font has no katakana ri/he (and so no be/pe): the game draws the hiragana shapes, which look almost the
    same. Restore the katakana inside katakana words: before katakana (but after hiragana only when that is a
    particle, as in "no rifuto", since hiragana ri often ends a word: kowagari, anmari); after katakana (not he, which is also the
    particle); ri also between katakana or a wave dash and a following wave dash."""
    t = list(s)
    changed = True
    while changed:
        changed = False
        for i in range(len(t) - 1, -1, -1):
            c = t[i]
            if c not in KATA_FIX:
                continue
            prev = t[i - 1] if i else ""
            nxt = t[i + 1] if i + 1 < len(t) else ""
            hira_prev = "\u3041" <= prev <= "\u3096"
            ri_word_end = (c == "り" and hira_prev and nxt not in "ァィゥェォャュョッ"
                           and (prev not in "のがとをにはもでへや" or nxt in "アイウエオ"))
            if ((is_kata(nxt) and not ri_word_end)
                    or (c != "へ" and is_kata(prev))
                    or (c == "り" and nxt == "～" and (is_kata(prev) or prev == "～"))
                    or (c == "へ" and nxt == "～" and prev in ("", "\n", "、", "！"))):
                t[i] = KATA_FIX[c]
                changed = True
    return "".join(t)


def jp_decode(data, p):
    out = []
    while p + 1 < len(data):
        c = u16(data, p)
        p += 2
        if c == 0xFFFD:   # end of string (0 is the space glyph)
            break
        if c == 0xFFFE:   # new dialogue page, like 0x0C in the Latin banks
            out.append("\x0c")
            continue
        if c == 0xFFFF:
            out.append("\n")
            continue
        if c in JP_CONTROL:
            out.append(JP_CONTROL[c])
            continue
        lo, hi = c & 0xFF, c >> 8
        if lo < 0x80:
            ch = jp_latin(lo)
            if ch == "-" and out and is_kana(out[-1][-1]):
                ch = "ー"   # the font has no long-vowel mark; the dash is used
        elif lo - 0x80 < len(JP_GLYPHS):
            ch = JP_GLYPHS[lo - 0x80]
        else:
            ch = "{%04X}" % c
        out.append(unicodedata.normalize("NFC", ch + JP_MARK.get(hi, "")))
        if hi and hi not in JP_MARK:
            out.append("{%02X}" % hi)
    return fix_katakana("".join(out))


def bank_strings(d, off):
    n = u32(d, off)
    groups = [(u16(d, off + 4 + 8 * g), u16(d, off + 6 + 8 * g), u32(d, off + 8 + 8 * g)) for g in range(n)]
    base = off + 4 + 8 * n
    out = {}
    for first, last, goff in groups:
        try:
            data = decompress(d, base + goff)
        except Exception as e:
            for i in range(first, last + 1):
                out[i] = (None, "<group unpack failed: %s>" % e)
            continue
        for i in range(first, last + 1):
            rec = u16(d, base + 2 * (i - 10000 if i >= 10000 else i)) * 4   # index is per bank (GetText subtracts 10000)
            if rec + 4 > len(data):
                out[i] = (None, "<bad offset>")
                continue
            head = u32(data, rec)
            if head & 0x2000:
                out[i] = (head, jp_decode(data, rec + 4))
                continue
            end = data.find(b"\0", rec + 4)
            out[i] = (head, data[rec + 4:end if end >= 0 else len(data)].decode("latin1"))
    return out


def main():
    ver = sys.argv[1]
    d = load(ver)
    ar = Archive(d)
    banks = range(len(ar.types[8])) if len(sys.argv) < 3 else [int(sys.argv[2])]
    for b in banks:
        strings = bank_strings(d, ar.types[8][b])
        print("# %s text bank %d: %d strings" % (ver, b, len(strings)))
        for i, (h, s) in sorted(strings.items()):
            print("%5d  %s  %r" % (i, ("%08X" % h) if h is not None else "--------", s))


if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)   # allow `text.py us | head`
    main()
