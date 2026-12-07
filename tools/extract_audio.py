#!/usr/bin/env python3
"""Extract the music, instruments, samples and sound effects (Rare's custom ARM sound driver).

Output (outdir = <root>/<ver>/audio/):
  samples/     sample_NNNN_<addr>.wav   every distinct sample (8-bit PCM, 'smpl' chunk: unity note + loop)
  instruments/ index.json               every record of the instrument pool (programs, key maps, sfx)
  sfx/         sfx_NNN_<addr>.wav       every sound effect id (they are plain samples, not sequences)
  songs/       song_NN_<name>.mid       every song as a Standard MIDI File (format 1, 480 PPQN)
  soundfont/   dkc3_<ver>.sf2           the song instruments as a SoundFont 2 (bank 0, preset = MIDI program)
  render/      song_NN_<name>.wav       optional offline mixdown (render=True / --render)
Each folder has an index.json. See extract_audio.md for the formats and the evidence.

Usage: extract_audio.py <ver> [-o outdir] [--render] [--songs 0,5,12] [--rate 22050]
"""
import json
import math
import os
import re
import struct
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from common import ROM_BASE, VERSIONS, load, u32  # noqa: E402

KIND = "audio"

PPQN_EXPECTED = 480
MIX_RATE = 13379          # Snd_Init -> Snd_SetMixRate(0x3443)
FRAME_HZ = 60.0           # the driver steps 16666.67 us per frame (SndArm_SetTempo constant 60000000/3600)

# Song event low nibble -> (name, total length in bytes), from gSndSongEventTable (US 0x080AE3E4).
# 4 is a stub in the prototype (it calls Snd_Error) and never occurs; retail maps it to the NoteOn handler.
EVENTS = {0: ("tempo", 4), 1: ("wait8", 2), 2: ("wait16", 3), 3: ("wait24", 4), 4: ("noteon_alias", 3),
          5: ("noteon", 3), 6: ("noteoff", 3), 7: ("control", 3), 8: ("program", 2), 9: ("skip1", 2),
          10: ("pitchbend", 3), 11: ("end", 1), 12: ("nop", 1)}

REC_SIZE = 0x44
T_SAMPLE, T_SAMPLE2, T_DRUMKIT, T_KEYSPLIT = 0x20, 0x21, 0x22, 0x23
LOOPING = (2, 4)          # SndArm_HandleSampleEnd: 2/4 rewind by the loop length, 1/3 (and anything else) stop


# ----------------------------------------------------------------------------------------------------------------
# small helpers

def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


def is_ptr(v, d):
    return ROM_BASE <= v < ROM_BASE + len(d)


def safe_name(s):
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")
    return s or "unnamed"


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def read_sym(ver, name):
    try:
        from symbols import read_syms
        for addr, n, _c in read_syms(ver):
            if n == name:
                return addr
    except Exception:
        pass
    return None


# ----------------------------------------------------------------------------------------------------------------
# driver tables

def read_record(d, ptr):
    o = ptr - ROM_BASE
    w = struct.unpack_from("<17I", d, o)
    return {
        "addr": ptr, "type": w[0], "loop_type": s32(w[1]), "rate": w[2], "base_note": s32(w[3]),
        "start": w[4], "loop_len": w[5], "end": w[6], "keymap": w[7], "sublist": w[8],
        "attack": s32(w[9]), "decay": s32(w[10]), "sustain": s32(w[11]), "release": s32(w[12]),
        "fine_tune": s32(w[13]), "bend_range": s32(w[14]), "vib_rate": w[15], "vib_depth": s32(w[16]),
    }


def valid_record_ptr(d, p):
    if not is_ptr(p, d) or (p - ROM_BASE) + REC_SIZE > len(d):
        return False
    t = u32(d, p - ROM_BASE)
    if t in (T_SAMPLE, T_SAMPLE2):
        s, e = u32(d, p - ROM_BASE + 0x10), u32(d, p - ROM_BASE + 0x18)
        return is_ptr(s, d) and is_ptr(e, d) and e > s
    if t in (T_DRUMKIT, T_KEYSPLIT):
        return is_ptr(u32(d, p - ROM_BASE + 0x1C), d) and is_ptr(u32(d, p - ROM_BASE + 0x20), d)
    return False


def valid_song_header(d, p):
    if not is_ptr(p, d):
        return False
    o = p - ROM_BASE
    if o + 0x14 > len(d):
        return False
    n, ppqn, tl, pm, it = struct.unpack_from("<5I", d, o)
    return ppqn == PPQN_EXPECTED and 1 <= n <= 16 and is_ptr(tl, d) and is_ptr(pm, d) and is_ptr(it, d)


def find_driver_tables(d, ver, log):
    """Song header pointer list and sfx table: the two ROM pointers Snd_Init stores (US: 0x03003D34 and
    0x03001370). Found by scanning Snd_Init's literal pool and checking what the pointers point at."""
    init = read_sym(ver, "Snd_Init")
    spans = []
    if init:
        spans.append(((init & ~3) - ROM_BASE, (init & ~3) - ROM_BASE + 0x400))
    spans.append((0x0A0000, 0x0C0000))   # fallback: the sound driver area of every version
    songs = sfx = None
    for a, b in spans:
        for o in range(a, min(b, len(d) - 4), 4):
            w = u32(d, o)
            if not is_ptr(w, d) or (w - ROM_BASE) + 8 > len(d):
                continue
            first = u32(d, w - ROM_BASE)
            if songs is None and valid_song_header(d, first):
                songs = w
            elif sfx is None and u32(d, w - ROM_BASE + 4) and valid_record_ptr(d, first) and \
                    u32(d, first - ROM_BASE) in (T_SAMPLE, T_SAMPLE2) and valid_record_ptr(d, u32(d, w - ROM_BASE + 4)):
                sfx = w
        if songs and sfx:
            break
    if not songs:
        raise RuntimeError("song header pointer list not found")
    n_songs = 0
    while valid_song_header(d, u32(d, songs - ROM_BASE + 4 * n_songs)):
        n_songs += 1
    n_sfx = 0
    if sfx:
        while True:
            a = sfx + 4 * n_sfx
            if a >= songs and sfx < songs:       # the sfx table ends where the song list starts
                break
            p = u32(d, a - ROM_BASE)
            if not valid_record_ptr(d, p) or u32(d, p - ROM_BASE) not in (T_SAMPLE, T_SAMPLE2):
                break
            n_sfx += 1
    log("  driver tables: %d songs @ 0x%08X, %d sfx @ 0x%08X%s" % (
        n_songs, songs, n_sfx, sfx or 0, " (Snd_Init 0x%08X)" % init if init else ""))
    return songs, n_songs, sfx, n_sfx


def walk_pool(d, base):
    """The shared instrument pool: a pointer array starting at the song header's +0x10 pointer. Programs,
    key-map sub-lists and the sfx table are all slices of it."""
    out = []
    while valid_record_ptr(d, u32(d, base - ROM_BASE + 4 * len(out))):
        out.append(u32(d, base - ROM_BASE + 4 * len(out)))
    return out


# ----------------------------------------------------------------------------------------------------------------
# song stream decoding

def decode_track(d, ptr, limit=None, max_events=400000):
    """Run one track stream like SndArm_UpdateSong. limit=None: stop at the first loop jump (controller 0x67)
    or end of track. limit=T: follow loop jumps and stop before the first event at tick >= T.
    Returns (events, info): events are (tick, kind, chan, a, b); info has loop_start/loop_end/end ticks."""
    p = ptr - ROM_BASE
    tick = 0
    ev = []
    loop_ptr = None
    info = {"loop_start": None, "loop_end": None, "end": None, "ended": False}
    last_jump_tick = None
    n = 0
    while n < max_events:
        n += 1
        if p >= len(d):
            info["error"] = "ran off the ROM"
            break
        e = d[p]
        lo, ch = e & 15, e >> 4
        if lo not in EVENTS:
            info["error"] = "bad event 0x%02X at 0x%08X" % (e, p + ROM_BASE)
            break
        name, ln = EVENTS[lo]
        if name == "end":
            info["ended"] = True
            info["end"] = tick
            break
        if lo in (1, 2, 3):
            delta = d[p + 1] | (d[p + 2] << 8 if lo >= 2 else 0) | (d[p + 3] << 16 if lo == 3 else 0)
            tick += delta
            p += ln
            continue
        if limit is not None and tick >= limit:
            info["end"] = tick
            break
        a = d[p + 1] if ln > 1 else 0
        b = d[p + 2] if ln > 2 else 0
        p += ln
        if name == "tempo":
            ev.append((tick, "tempo", ch, a | b << 8 | d[p - 1] << 16, 0))
        elif name in ("noteon", "noteon_alias"):
            ev.append((tick, "on", ch, a, b))
        elif name == "noteoff":
            ev.append((tick, "off", ch, a, b))
        elif name == "program":
            ev.append((tick, "program", ch, a, 0))
        elif name == "pitchbend":
            ev.append((tick, "bend", ch, a | b << 8, 0))
        elif name == "control":
            if a == 0x66:                          # loop start: save the stream pointer
                loop_ptr = p
                if info["loop_start"] is None:
                    info["loop_start"] = tick
                    ev.append((tick, "loopstart", ch, 0, 0))
            elif a == 0x67:                        # loop jump: restore it
                if loop_ptr is None:
                    info["error"] = "loop jump without loop start"
                    info["end"] = tick
                    break
                if info["loop_end"] is None:
                    info["loop_end"] = tick
                    ev.append((tick, "loopend", ch, 0, 0))
                if limit is None:
                    info["end"] = tick
                    break
                if last_jump_tick == tick:         # empty loop: would spin forever
                    info["end"] = tick
                    break
                last_jump_tick = tick
                p = loop_ptr
            elif a == 0x68:
                ev.append((tick, "section", ch, b, 0))
            else:
                ev.append((tick, "cc", ch, a, b))
        # skip1 / nop: nothing
    if info["end"] is None:
        info["end"] = tick
    return ev, info


def decode_song(d, hdr_ptr):
    o = hdr_ptr - ROM_BASE
    ntr, ppqn, tl, pm, it = struct.unpack_from("<5I", d, o)
    track_ptrs = [u32(d, tl - ROM_BASE + 4 * t) for t in range(ntr)]
    first = [decode_track(d, tp) for tp in track_ptrs]
    loops = [(i["loop_start"], i["loop_end"]) for _e, i in first if i["loop_end"] is not None]
    song = {"header": hdr_ptr, "tracks": ntr, "ppqn": ppqn, "track_ptrs": track_ptrs,
            "program_map": pm, "pool": it, "loop": None, "loop_kind": "none"}
    if not loops:
        song["events"] = [e for e, _i in first]
        song["infos"] = [i for _e, i in first]
        song["length"] = max(i["end"] for _e, i in first)
        return song
    lengths = sorted(set(b - a for a, b in loops))
    L = 1
    for x in lengths:
        L = L * x // math.gcd(L, x) if x > 0 else L
    # all tracks repeat with the least common multiple of their loop lengths once every track is inside its
    # loop; use it when it stays reasonable (Bonus Time: 3840/7680/46080 -> 46080)
    if lengths and lengths[0] > 0 and L <= 8 * lengths[-1]:
        gstart = max(a for a, _b in loops)
        gend = gstart + L
        full = [decode_track(d, tp, limit=gend) for tp in track_ptrs]
        song["events"] = [[x for x in e if x[1] not in ("loopstart", "loopend")] for e, _i in full]
        song["infos"] = [i for _e, i in first]
        song["loop"] = (gstart, gend)
        song["loop_kind"] = "common" if len(lengths) == 1 else "common (lcm of %s)" % "/".join(map(str, lengths))
        song["length"] = gend
    else:
        # tracks loop with different lengths (only Enchanted River): keep each track to its own first loop,
        # and mark the loop points in the track itself
        song["events"] = [e for e, _i in first]
        song["infos"] = [i for _e, i in first]
        song["loop_kind"] = "per-track"
        song["length"] = max(i["end"] for _e, i in first)
    return song


# ----------------------------------------------------------------------------------------------------------------
# MIDI

def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def meta(t, data):
    return b"\xFF" + bytes([t]) + vlq(len(data)) + data


def mtrk(events):
    """events: list of (tick, order, bytes)."""
    events = sorted(events, key=lambda x: (x[0], x[1]))
    out = bytearray()
    last = 0
    for tick, _o, data in events:
        out += vlq(tick - last) + data
        last = tick
    out += vlq(0) + b"\xFF\x2F\x00"
    return b"MTrk" + struct.pack(">I", len(out)) + bytes(out)


def song_to_midi(song, name, prog_bend_range):
    tracks = []
    for ti, evs in enumerate(song["events"]):
        out = []
        order = 0
        tname = "Conductor" if ti == 0 else "Track %d" % ti
        if ti == 0:
            tname = name
        chans = sorted(set(e[2] for e in evs if e[1] in ("on", "off", "program", "bend", "cc")))
        if ti != 0 and chans:
            tname += " (ch %s)" % ",".join(str(c + 1) for c in chans)
        out.append((0, -1, meta(0x03, tname.encode("latin1", "replace"))))
        if ti == 0:
            out.append((0, -1, meta(0x58, bytes([4, 2, 24, 8]))))
            if song["loop"]:
                out.append((song["loop"][0], -1, meta(0x06, b"loopStart")))
                out.append((song["loop"][1], -1, meta(0x06, b"loopEnd")))
        held = {}
        cur_range = {}
        for (tick, kind, ch, a, b) in evs:
            order += 1
            if kind == "tempo":
                out.append((tick, order, meta(0x51, struct.pack(">I", a & 0xFFFFFF)[1:])))
            elif kind == "on":
                out.append((tick, order, bytes([0x90 | ch, a & 0x7F, max(1, b & 0x7F)])))
                held[(ch, a)] = held.get((ch, a), 0) + 1
            elif kind == "off":
                out.append((tick, order, bytes([0x80 | ch, a & 0x7F, b & 0x7F])))
                held.pop((ch, a), None)
            elif kind == "program":
                rng = prog_bend_range.get(a)
                if rng is not None and cur_range.get(ch) != rng:
                    cur_range[ch] = rng
                    for cc, v in ((101, 0), (100, 0), (6, max(0, min(127, rng))), (38, 0), (101, 127), (100, 127)):
                        out.append((tick, order, bytes([0xB0 | ch, cc, v])))
                        order += 1
                out.append((tick, order, bytes([0xC0 | ch, a & 0x7F])))
            elif kind == "bend":
                v = a & 0x3FFF
                out.append((tick, order, bytes([0xE0 | ch, v & 0x7F, v >> 7])))
            elif kind == "cc":
                if a in (0x7E, 0x7F):            # driver mono on / off = MIDI mono / poly mode messages
                    out.append((tick, order, bytes([0xB0 | ch, a, 0])))
                elif a in (100, 101, 6, 38):     # would be read as RPN by a MIDI player: keep as text
                    out.append((tick, order, meta(0x01, ("ctrl %d=%d" % (a, b)).encode())))
                else:
                    out.append((tick, order, bytes([0xB0 | ch, a & 0x7F, min(127, b)])))
            elif kind == "section":
                out.append((tick, order, meta(0x07, ("section %d" % a).encode())))
            elif kind == "loopstart":
                out.append((tick, order, meta(0x06, b"loopStart")))
            elif kind == "loopend":
                out.append((tick, order, meta(0x06, b"loopEnd")))
        if held:
            last = song["loop"][1] if song["loop"] else max([e[0] for e in evs] + [song["infos"][ti]["end"] or 0])
            for (ch, k) in sorted(held):
                out.append((last, 1 << 30, bytes([0x80 | ch, k & 0x7F, 0])))
        tracks.append(mtrk(out))
    hdr = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), song["ppqn"])
    return hdr + b"".join(tracks)


# ----------------------------------------------------------------------------------------------------------------
# WAV

def wav_bytes(pcm, rate, bits=8, smpl=None):
    """pcm: bytes (8-bit unsigned or 16-bit little-endian signed). smpl: dict(unity, fraction, loop=(s, e))."""
    ch = 1
    fmt = struct.pack("<HHIIHH", 1, ch, rate, rate * ch * bits // 8, ch * bits // 8, bits)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt
    data = bytes(pcm)
    body += b"data" + struct.pack("<I", len(data)) + data + (b"\0" if len(data) & 1 else b"")
    if smpl is not None:
        loops = [smpl["loop"]] if smpl.get("loop") else []
        ch_ = struct.pack("<9I", 0, 0, int(round(1e9 / rate)), smpl["unity"], smpl["fraction"], 0, 0,
                          len(loops), 0)
        for i, (s, e) in enumerate(loops):
            ch_ += struct.pack("<6I", i, 0, s, e, 0, 0)
        body += b"smpl" + struct.pack("<I", len(ch_)) + ch_
    return b"RIFF" + struct.pack("<I", len(body)) + body


def unity_of(base, fine):
    """Driver: pitch index = note - base + fine/100, so the sample's own pitch is base - fine/100."""
    u = base - fine / 100.0
    n = math.floor(u)
    frac = u - n
    return max(0, min(127, n)), int(round(frac * 4294967295.0)) & 0xFFFFFFFF


# ----------------------------------------------------------------------------------------------------------------
# SoundFont 2

def tc(seconds):
    if seconds <= 0.001:
        return -12000
    return max(-12000, min(8000, int(round(1200 * math.log2(seconds)))))


def env_frames(rec, rate_table):
    """Frames of each envelope phase as the driver computes them (SndArm_EnvAttack/Decay/Release)."""
    a = max(0, min(99, rec["attack"]))
    att = (99 - a) * 32 // 99
    dec = rate_table[max(0, min(99, rec["decay"]))]
    rel = rate_table[max(0, min(99, rec["release"]))]
    sus = max(0, min(99, rec["sustain"])) / 99.0
    return att, dec, sus, rel


def build_sf2(name, samples, programs, pool_recs, sample_index, rate_table):
    """samples: list of dicts with pcm (signed 8-bit bytes), rate, unity, fine, loop (start,end) or None.
    programs: {program: pool record}. pool_recs: {ptr: record}."""
    # --- sample data
    smpl = bytearray()
    shdr = []
    for i, s in enumerate(samples):
        start = len(smpl) // 2
        pcm = s["pcm"]
        buf = bytearray(2 * len(pcm))
        buf[1::2] = pcm                                    # 16-bit LE: low byte 0, high byte = the s8 sample
        smpl += buf
        smpl += b"\0" * 92                                 # 46 zero points after each sample
        end = start + len(pcm)
        if s["loop"]:
            ls, le = start + s["loop"][0], start + s["loop"][1]
        else:
            ls, le = start, max(start, end - 1)
        root, frac = s["unity"], s["unity_cents"]
        shdr.append(struct.pack("<20sIIIIIBbHH", ("S%04d" % i).encode(), start, end, ls, le, s["rate"],
                                root, frac, 0, 1))
    shdr.append(struct.pack("<20sIIIIIBbHH", b"EOS", 0, 0, 0, 0, 0, 0, 0, 0, 0))

    # --- instruments: one per program record
    inst, ibag, igen = [], [], []
    imod = [b"\0" * 10]

    def gen(oper, amount, signed=True):
        return struct.pack("<Hh" if signed else "<HH", oper, amount)

    def keyrange(lo, hi):
        return struct.pack("<HBB", 43, lo, hi)

    def zone_gens(rec, sidx, lo, hi, root_override=None):
        s = samples[sidx]
        g = [keyrange(lo, hi)]
        att, dec, sus, rel = env_frames(rec, rate_table)
        g.append(gen(34, tc((att + 1) / FRAME_HZ) if att else -12000))
        g.append(gen(36, tc((dec + 1) / FRAME_HZ * 3) if dec else -12000))
        g.append(gen(37, 1440 if sus <= 0 else max(0, min(1440, int(round(-200 * math.log10(sus)))))))
        g.append(gen(38, tc((rel + 1) / FRAME_HZ * 3) if rel else tc(0.006)))
        # pitch: the driver plays key k at 2^((k - base + fine/100)/12) * rate
        cents = rec["fine_tune"]
        if rec["rate"] != s["rate"] and rec["rate"] > 0:
            cents += int(round(1200 * math.log2(rec["rate"] / s["rate"])))
        root = rec["base_note"] if root_override is None else root_override
        coarse = int(cents / 100)
        fine = cents - coarse * 100
        if coarse:
            g.append(gen(51, coarse))
        if fine:
            g.append(gen(52, fine))
        loop = rec["loop_type"] in LOOPING and s["loop"] is not None
        g.append(gen(54, 1 if loop else 0))
        g.append(gen(58, max(0, min(127, root))))
        g.append(gen(53, sidx, False))
        return g

    for prog in sorted(programs):
        rec = programs[prog]
        inst.append(struct.pack("<20sH", ("P%03d_%08X" % (prog, rec["addr"])).encode(), len(ibag)))
        zones = []
        if rec["type"] in (T_SAMPLE, T_SAMPLE2):
            si = sample_index.get((rec["start"], rec["end"]))
            if si is not None:
                zones.append(zone_gens(rec, si, 0, 127))
        else:
            km = rec["_keymap"]
            subs = rec["_subs"]
            k = 0
            while k < 128:
                idx = km[k]
                if idx == 0xFF or idx >= len(subs) or subs[idx] is None:
                    k += 1
                    continue
                if rec["type"] == T_DRUMKIT:
                    sub = pool_recs.get(subs[idx])
                    si = sample_index.get((sub["start"], sub["end"])) if sub else None
                    if si is not None:
                        zones.append(zone_gens(sub, si, k, k, root_override=k))
                    k += 1
                    continue
                hi = k
                while hi + 1 < 128 and km[hi + 1] == idx:
                    hi += 1
                sub = pool_recs.get(subs[idx])
                si = sample_index.get((sub["start"], sub["end"])) if sub else None
                if si is not None and sub["type"] in (T_SAMPLE, T_SAMPLE2):
                    zones.append(zone_gens(sub, si, k, hi))
                k = hi + 1
        for z in zones:
            ibag.append(struct.pack("<HH", len(igen), 0))
            igen.extend(z)
    inst.append(struct.pack("<20sH", b"EOI", len(ibag)))
    ibag.append(struct.pack("<HH", len(igen), 0))
    igen.append(b"\0\0\0\0")

    # --- presets: bank 0, preset = program number
    phdr, pbag, pgen = [], [], []
    pmod = [b"\0" * 10]
    for ii, prog in enumerate(sorted(programs)):
        phdr.append(struct.pack("<20sHHHIII", ("Program %03d" % prog).encode(), prog, 0, len(pbag), 0, 0, 0))
        pbag.append(struct.pack("<HH", len(pgen), 0))
        pgen.append(gen(41, ii, False))
    phdr.append(struct.pack("<20sHHHIII", b"EOP", 0, 0, len(pbag), 0, 0, 0))
    pbag.append(struct.pack("<HH", len(pgen), 0))
    pgen.append(b"\0\0\0\0")

    def chunk(cid, data):
        data = bytes(data)
        return cid + struct.pack("<I", len(data)) + data + (b"\0" if len(data) & 1 else b"")

    def lst(lid, body):
        return b"LIST" + struct.pack("<I", len(body) + 4) + lid + body

    def zstr(s):
        b = s.encode("latin1", "replace") + b"\0"
        return b + (b"\0" if len(b) & 1 else b"")

    info = lst(b"INFO", chunk(b"ifil", struct.pack("<HH", 2, 1)) + chunk(b"isng", zstr("EMU8000")) +
               chunk(b"INAM", zstr(name)) + chunk(b"ISFT", zstr("extract_audio.py")))
    sdta = lst(b"sdta", chunk(b"smpl", smpl))
    pdta = lst(b"pdta", chunk(b"phdr", b"".join(phdr)) + chunk(b"pbag", b"".join(pbag)) +
               chunk(b"pmod", b"".join(pmod)) + chunk(b"pgen", b"".join(pgen)) +
               chunk(b"inst", b"".join(inst)) + chunk(b"ibag", b"".join(ibag)) +
               chunk(b"imod", b"".join(imod)) + chunk(b"igen", b"".join(igen)) +
               chunk(b"shdr", b"".join(shdr)))
    body = b"sfbk" + info + sdta + pdta
    return b"RIFF" + struct.pack("<I", len(body)) + body


# ----------------------------------------------------------------------------------------------------------------
# offline renderer (numpy)

def render_song(song, ctx, out_rate=22050, tail=2.0, master=0.55, mute=()):
    import numpy as np
    d = ctx["d"]
    rate_table = ctx["rate_table"]
    # tempo map from all tempo events (driver: global tempo, waits converted at the current tempo)
    tempos = sorted((e[0], e[3]) for evs in song["events"] for e in evs if e[1] == "tempo")
    if not tempos or tempos[0][0] != 0:
        tempos.insert(0, (0, 500000))
    seg = []
    t_us = 0.0
    for i, (tk, us) in enumerate(tempos):
        if seg:
            ptk, pus, pt = seg[-1]
            t_us = pt + (tk - ptk) * pus / song["ppqn"]
        seg.append((tk, us, t_us))

    def tick2sec(tk):
        lo = 0
        for i in range(len(seg)):
            if seg[i][0] <= tk:
                lo = i
        ptk, pus, pt = seg[lo]
        return (pt + (tk - ptk) * pus / song["ppqn"]) / 1e6

    # merge channel events of all tracks (state is per MIDI channel in the driver)
    merged = []
    for ti, evs in enumerate(song["events"]):
        for k, e in enumerate(evs):
            merged.append((e[0], ti, k, e))
    merged.sort(key=lambda x: (x[0], x[1], x[2]))
    end_sec = tick2sec(song["length"]) + tail
    nframes = int(end_sec * FRAME_HZ) + 2
    # per-channel per-frame controller curves
    vol = np.full((16, nframes), 127.0)
    bend = np.full((16, nframes), float(0x2000))
    vdep = np.zeros((16, nframes))
    prog_at = {}
    cur_prog = [None] * 16
    env_ovr = [[None] * 4 for _ in range(16)]
    notes = []                   # (frame_on, ch, key, vel, prog, ovr)
    offs = {}
    for tk, _ti, _k, (tick, kind, ch, a, b) in merged:
        f = int(tick2sec(tick) * FRAME_HZ)
        if f >= nframes:
            continue
        if kind == "cc":
            if a == 7:
                vol[ch, f:] = b
            elif a == 1:
                vdep[ch, f:] = b
            elif 0x14 <= a <= 0x17:
                env_ovr[ch][a - 0x14] = b if b < 0x80 else None
        elif kind == "bend":
            bend[ch, f:] = a & 0xFFFF
        elif kind == "program":
            cur_prog[ch] = a
            env_ovr[ch] = [None] * 4
        elif kind == "on":
            notes.append([f, ch, a, b, cur_prog[ch], list(env_ovr[ch]), None])
            offs.setdefault((ch, a), []).append(len(notes) - 1)
        elif kind == "off":
            for ni in offs.pop((ch, a), []):
                if notes[ni][6] is None:
                    notes[ni][6] = f
    # vibrato phase per channel (Snd_UpdateVibratoPhases: phase += program +0x3C per frame, 24 bits)
    sine = ctx["vib_table"]
    out = np.zeros(int(end_sec * out_rate) + out_rate, dtype=np.float64)
    spf = out_rate / FRAME_HZ
    stats = {"notes": 0, "skipped": 0}
    for f0, ch, key, vel, prog, ovr, foff in notes:
        if ch in mute:
            continue
        prec = ctx["programs"].get(prog) if prog is not None else None
        if prec is None:
            stats["skipped"] += 1
            continue
        # resolve the sample record like SndArm_SongEvNoteOn
        note = key
        rec = prec
        if prec["type"] in (T_DRUMKIT, T_KEYSPLIT):
            idx = prec["_keymap"][key & 0x7F]
            if idx == 0xFF or idx >= len(prec["_subs"]):
                stats["skipped"] += 1
                continue
            rec = ctx["pool_recs"].get(prec["_subs"][idx])
            if rec is None or rec["type"] not in (T_SAMPLE, T_SAMPLE2):
                stats["skipped"] += 1
                continue
            if prec["type"] == T_DRUMKIT:
                note = rec["base_note"]
        smp = ctx["sample_pcm"].get((rec["start"], rec["end"]))
        if smp is None or len(smp) < 2:
            stats["skipped"] += 1
            continue
        looping = rec["loop_type"] in LOOPING and 0 < rec["loop_len"] <= len(smp)
        # envelope per frame
        a_ = env_frames(rec, rate_table)
        att = a_[0] if ovr[0] is None else ovr[0]
        dec = a_[1] if ovr[1] is None else ovr[1]
        sus = a_[2] if ovr[2] is None else ovr[2] / 128.0
        rel = a_[3] if ovr[3] is None else ovr[3]
        if foff is None:
            foff = nframes - 1
        max_len = nframes - f0
        if not looping:
            # longest possible duration at the highest pitch we may reach is unknown; bound by sample length
            pass
        lv = []
        level = 0.0 if att else 1.0
        phase = "a" if att else "d"
        fr = 0
        while fr < max_len:
            released = f0 + fr >= foff
            if released and phase != "r":
                phase = "r"
                rstep = level / (rel + 1) if rel else level
            if phase == "a":
                level += 1.0 / (att + 1)
                if level >= 1.0:
                    level, phase = 1.0, "d"
            elif phase == "d":
                if dec:
                    level -= (1.0 - sus) / (dec + 1)
                if level <= sus or not dec:
                    level, phase = sus, "s"
            elif phase == "r":
                level -= rstep
                if level < 1.0 / 128:
                    break
            lv.append(level)
            fr += 1
        if not lv:
            continue
        nf = len(lv)
        frames = np.arange(f0, f0 + nf)
        envl = np.array(lv)
        gain = master * (vol[ch, frames] + 1) / 128.0 * (vel + 1) / 128.0 * envl / 128.0
        semis = (note - rec["base_note"]) + rec["fine_tune"] / 100.0
        semis = semis + (bend[ch, frames] - 0x2000) / 0x2000 * prec["bend_range"]
        dep = vdep[ch, frames]
        if dep.any() and prec["vib_rate"]:
            ph = (np.arange(f0, f0 + nf) * prec["vib_rate"]) & 0xFFFFFF
            vib = sine[(ph >> 16).astype(int)] * (dep + 1) * prec["vib_depth"] / 4294967296.0
            semis = semis + np.where(dep > 0, vib, 0.0)
        ratio = np.power(2.0, semis / 12.0) * rec["rate"] / out_rate
        # per output sample
        s0 = int(round(f0 * spf))
        ns = int(round((f0 + nf) * spf)) - s0
        if ns <= 0:
            continue
        fi = np.minimum((np.arange(ns) / spf).astype(int), nf - 1)
        pos = np.concatenate(([0.0], np.cumsum(ratio[fi])[:-1]))
        L = len(smp)
        if looping:
            ls = L - rec["loop_len"]
            over = pos >= L
            pos = np.where(over, ls + np.mod(pos - ls, rec["loop_len"]), pos)
            ext = np.append(smp, smp[ls])
        else:
            keep = pos < L - 1
            if not keep.all():
                ns = int(np.argmin(keep))
                pos = pos[:ns]
                fi = fi[:ns]
            ext = np.append(smp, 0.0)
        if len(pos) == 0:
            continue
        ip = pos.astype(int)
        fr_ = pos - ip
        v = ext[ip] + (ext[ip + 1] - ext[ip]) * fr_
        seg_ = v * gain[fi]
        e_ = min(len(out), s0 + len(seg_))
        out[s0:e_] += seg_[:e_ - s0]
        stats["notes"] += 1
    peak = float(np.max(np.abs(out))) if len(out) else 0.0
    if peak > 0.98:
        out *= 0.98 / peak
    pcm = (np.clip(out, -1, 1) * 32767).astype("<i2").tobytes()
    stats["peak_before_norm"] = round(peak, 3)
    stats["seconds"] = round(len(out) / out_rate, 2)
    return pcm, stats


def sfx_mentions(ver):
    """Hints only: functions whose symbol comment names an sfx id ('sfx 0x6E', 'SFX 0x46 / 0x47')."""
    out = {}
    try:
        from symbols import read_syms
        for _a, name, c in read_syms(ver):
            for m in re.finditer(r"(?i)\bsfx\s+((?:0x[0-9a-f]+)(?:\s*(?:/|,|and)\s*0x[0-9a-f]+)*)", c):
                for h in re.findall(r"0x[0-9a-fA-F]+", m.group(1)):
                    lst = out.setdefault(int(h, 16), [])
                    if name not in lst:
                        lst.append(name)
    except Exception:
        pass
    return out


def swim_mix_song(d, ver):
    """The song whose channel groups LevelMusic_UpdateSwimMix cross-fades (US: cmp r0, #0xC -> 12)."""
    a = read_sym(ver, "LevelMusic_UpdateSwimMix")
    if not a:
        return None
    o = (a & ~1) - ROM_BASE
    for k in range(o, o + 0x40, 2):
        h = d[k] | d[k + 1] << 8
        if h >> 8 == 0x28:                # thumb: cmp r0, #imm
            return h & 0xFF
    return None


# ----------------------------------------------------------------------------------------------------------------
# names

def music_player_names(d, n_songs):
    """Text string 19 of the main text bank (Music Player list); retail only."""
    try:
        from decompress import Archive
        from text import bank_strings
        ar = Archive(d)
        s = bank_strings(d, ar.types[8][0]).get(19)
        if s and s[1]:
            names = s[1].split("\n")
            if len(names) == n_songs and all(0 < len(x) < 40 for x in names):
                return names
    except Exception:
        pass
    return None


def song_signature(d, hdr_ptr):
    o = hdr_ptr - ROM_BASE
    ntr, _p, tl, _pm, _it = struct.unpack_from("<5I", d, o)
    sigs = []
    for t in range(ntr):
        p = u32(d, tl - ROM_BASE + 4 * t) - ROM_BASE
        q = p
        n = 0
        while q < len(d) and n < 500000:
            e = d[q]
            if e & 15 not in EVENTS:
                break
            q += EVENTS[e & 15][1]
            n += 1
            if e & 15 == 11:
                break
        sigs.append(bytes(d[p:q]))
    return sigs


def names_by_matching(d, songs_ptr, n_songs, log):
    """Prototype: no Music Player list. Match each song against a retail ROM (US) by identical track streams."""
    for ref in ("us", "eu", "jp"):
        try:
            r = load(ref)
        except Exception:
            continue
        try:
            rs, rn, _a, _b = find_driver_tables(r, ref, lambda *_: None)
        except Exception:
            continue
        rnames = music_player_names(r, rn)
        if not rnames:
            continue
        rsig = [song_signature(r, u32(r, rs - ROM_BASE + 4 * i)) for i in range(rn)]
        sigs = [song_signature(d, u32(d, songs_ptr - ROM_BASE + 4 * i)) for i in range(n_songs)]

        def noted(sig):   # tracks with notes only: conductor (tempo) tracks are identical in many songs
            return set(t for t in sig if any((t[k] & 15) == 5 for k in range(len(t))))

        def score(i, j):
            return len(noted(sigs[i]) & noted(rsig[j]))

        # 1. identical songs anchor the alignment; 2. between two anchors, unmatched songs are paired in
        # order (if one side has more songs, the best partial track matches win and the rest are 'cut')
        exact = {}
        used = set()
        for i in range(n_songs):
            for j in range(rn):
                if j not in used and sigs[i] == rsig[j]:
                    exact[i] = j
                    used.add(j)
                    break
        anchors = [(-1, -1)] + sorted(exact.items()) + [(n_songs, rn)]
        pair = dict(exact)
        for (i0, j0), (i1, j1) in zip(anchors, anchors[1:]):
            U = list(range(i0 + 1, i1))
            V = [j for j in range(j0 + 1, j1) if j not in used]
            if not U:
                continue
            if len(U) <= len(V):
                for i, j in zip(U, V):
                    pair[i] = j
            else:
                ranked = sorted(((score(i, j), -i, i, j) for i in U for j in V), reverse=True)
                taken_i, taken_j = set(), set()
                for _s, _n, i, j in ranked:
                    if i not in taken_i and j not in taken_j:
                        pair[i] = j
                        taken_i.add(i)
                        taken_j.add(j)
        names, notes = [], []
        for i in range(n_songs):
            j = pair.get(i)
            if j is None:
                names.append("Cut song %d" % i)
                notes.append("no counterpart in %s (cut)" % ref.upper())
            elif i in exact:
                names.append(rnames[j])
                notes.append("identical to %s song %d" % (ref.upper(), j))
            else:
                names.append(rnames[j] + " (proto)")
                notes.append("different data; aligned with %s song %d (%d of %d note tracks identical)"
                             % (ref.upper(), j, score(i, j), len(noted(sigs[i]))))
        log("  song names taken from %s by matching track data" % ref.upper())
        return names, notes
    return None, None


# ----------------------------------------------------------------------------------------------------------------
# main

def extract(ver, outdir, log=print, render=False, render_songs=None, render_rate=22050):
    d = load(ver)
    os.makedirs(outdir, exist_ok=True)
    summary = {"version": ver, "errors": []}

    songs_ptr, n_songs, sfx_ptr, n_sfx = find_driver_tables(d, ver, log)
    hdrs = [u32(d, songs_ptr - ROM_BASE + 4 * i) for i in range(n_songs)]
    pools = sorted(set(u32(d, h - ROM_BASE + 0x10) for h in hdrs))
    maps = sorted(set(u32(d, h - ROM_BASE + 0x0C) for h in hdrs))
    if len(pools) != 1 or len(maps) != 1:
        log("  note: songs use %d pools / %d program maps" % (len(pools), len(maps)))
    pool_base, map_ptr = pools[0], maps[0]
    pool = walk_pool(d, pool_base)
    pool_recs = {}
    for p in set(pool):
        try:
            pool_recs[p] = read_record(d, p)
        except Exception as e:
            summary["errors"].append("record 0x%08X: %s" % (p, e))
    sfx_list = [u32(d, sfx_ptr - ROM_BASE + 4 * i) for i in range(n_sfx)] if sfx_ptr else []
    for p in sfx_list:
        if p not in pool_recs:
            pool_recs[p] = read_record(d, p)

    # key-map details
    for p, r in pool_recs.items():
        if r["type"] in (T_DRUMKIT, T_KEYSPLIT):
            km = d[r["keymap"] - ROM_BASE:r["keymap"] - ROM_BASE + 128]
            r["_keymap"] = list(km)
            used = [x for x in km if x != 0xFF]
            nsub = (max(used) + 1) if used else 0
            subs = []
            for i in range(nsub):
                q = u32(d, r["sublist"] - ROM_BASE + 4 * i)
                if valid_record_ptr(d, q):
                    subs.append(q)
                    if q not in pool_recs:
                        pool_recs[q] = read_record(d, q)
                else:
                    subs.append(None)
            r["_subs"] = subs

    # programs: program map byte -> pool index
    pmap = list(d[map_ptr - ROM_BASE:map_ptr - ROM_BASE + 128])
    programs = {}
    prog_pool_idx = {}
    for prog, idx in enumerate(pmap):
        if idx != 0xFF and idx < len(pool):
            programs[prog] = pool_recs[pool[idx]]
            prog_pool_idx[prog] = idx

    rate_sym = read_sym(ver, "gSndEnvRateTable")
    rate_table = list(d[rate_sym - ROM_BASE:rate_sym - ROM_BASE + 100]) if rate_sym else None
    if not rate_table or rate_table[-1] != 0:
        # find by content: the table ends ... 3, 2, 1, 0
        i = d.find(bytes([7, 7, 6, 6, 5, 4, 3, 2, 1, 0]), 0x0A0000, 0x0C0000)
        rate_table = list(d[i + 10 - 100:i + 10]) if i > 0 else [0] * 100
    vib_sym = read_sym(ver, "gSndVibratoTable")
    if vib_sym:
        vib = [s32(u32(d, vib_sym - ROM_BASE + 4 * i)) for i in range(257)]
    else:
        vib = [int(round(335544 * math.sin(2 * math.pi * i / 256))) for i in range(257)]

    # ---------------- samples
    sdir = os.path.join(outdir, "samples")
    os.makedirs(sdir, exist_ok=True)
    users = {}
    for p, r in pool_recs.items():
        if r["type"] in (T_SAMPLE, T_SAMPLE2):
            users.setdefault((r["start"], r["end"]), []).append(p)
    keys = sorted(users)
    sample_index = {k: i for i, k in enumerate(keys)}
    sample_pcm = {}
    sf_samples = []
    sindex = []
    pool_pos = {}
    for i, p in enumerate(pool):
        pool_pos.setdefault(p, []).append(i)
    sfx_pos = {}
    for i, p in enumerate(sfx_list):
        sfx_pos.setdefault(p, []).append(i)
    n_wav = 0
    try:
        import numpy as np
    except Exception:
        np = None
    for si, (st, en) in enumerate(keys):
        try:
            raw = d[st - ROM_BASE:en - ROM_BASE]
            recs = [pool_recs[p] for p in sorted(users[(st, en)])]
            r0 = next((r for r in recs if r["loop_type"] in LOOPING), recs[0])
            loop = None
            if r0["loop_type"] in LOOPING and 0 < r0["loop_len"] <= len(raw):
                loop = (len(raw) - r0["loop_len"], len(raw) - 1)
            unity, frac = unity_of(r0["base_note"], r0["fine_tune"])
            fname = "sample_%04d_%08X.wav" % (si, st)
            pcm_u8 = bytes((b + 128) & 0xFF for b in raw)
            with open(os.path.join(sdir, fname), "wb") as f:
                f.write(wav_bytes(pcm_u8, r0["rate"] or MIX_RATE, 8,
                                  {"unity": unity, "fraction": frac, "loop": loop}))
            n_wav += 1
            if np is not None:
                sample_pcm[(st, en)] = np.frombuffer(raw, dtype=np.int8).astype(np.float64)
            # SoundFont sample: the header states root = base, correction = -fine (zones restate it)
            sf_samples.append({"pcm": raw, "rate": r0["rate"] or MIX_RATE, "loop": loop,
                               "unity": max(0, min(127, r0["base_note"])),
                               "unity_cents": 0})
            sindex.append({
                "id": si, "file": fname, "rom_start": "0x%08X" % st, "rom_end": "0x%08X" % en,
                "length": len(raw), "rate": r0["rate"], "base_note": r0["base_note"],
                "fine_tune_cents": r0["fine_tune"], "loop_type": r0["loop_type"],
                "loop_start": loop[0] if loop else None, "loop_end_inclusive": loop[1] if loop else None,
                "seconds": round(len(raw) / float(r0["rate"] or MIX_RATE), 3),
                "used_by_records": ["0x%08X" % r["addr"] for r in recs],
                "pool_indices": sorted(i for r in recs for i in pool_pos.get(r["addr"], [])),
                "sfx_ids": sorted(i for r in recs for i in sfx_pos.get(r["addr"], [])),
                "variants": sorted(set((r["rate"], r["base_note"], r["fine_tune"], r["loop_type"], r["loop_len"])
                                       for r in recs)) if len(recs) > 1 else None,
            })
        except Exception as e:
            summary["errors"].append("sample 0x%08X: %s" % (st, e))
            log("  ! sample 0x%08X: %s" % (st, e))
    write_json(os.path.join(sdir, "index.json"), {
        "description": "Every distinct sample of the instrument pool (signed 8-bit PCM in ROM, written as "
                       "unsigned 8-bit WAV). 'smpl' chunk: MIDI unity note (base_note - fine_tune/100) and the "
                       "loop (last loop_len bytes) for loop types 2/4.",
        "count": len(sindex), "samples": sindex})
    log("  samples: %d WAV" % n_wav)

    # ---------------- instruments
    idir = os.path.join(outdir, "instruments")
    os.makedirs(idir, exist_ok=True)

    def rec_json(r):
        j = {"addr": "0x%08X" % r["addr"],
             "type": {T_SAMPLE: "sample", T_SAMPLE2: "sample(0x21)", T_DRUMKIT: "drumkit",
                      T_KEYSPLIT: "keysplit"}.get(r["type"], hex(r["type"]))}
        if r["type"] in (T_SAMPLE, T_SAMPLE2):
            j.update({"sample": sample_index.get((r["start"], r["end"])), "rate": r["rate"],
                      "base_note": r["base_note"], "fine_tune_cents": r["fine_tune"], "loop_type": r["loop_type"],
                      "loop_len": r["loop_len"], "length": r["end"] - r["start"],
                      "adsr": [r["attack"], r["decay"], r["sustain"], r["release"]]})
            a, dcy, s, rl = env_frames(r, rate_table)
            j["adsr_frames"] = {"attack": a + 1 if a else 0, "decay": dcy + 1 if dcy else 0,
                                "sustain_level": round(s, 3), "release": rl + 1 if rl else 0}
        else:
            zones = []
            km = r["_keymap"]
            k = 0
            while k < 128:
                hi = k
                while hi + 1 < 128 and km[hi + 1] == km[k]:
                    hi += 1
                if km[k] != 0xFF:
                    sp = r["_subs"][km[k]] if km[k] < len(r["_subs"]) else None
                    sub = pool_recs.get(sp)
                    zones.append({"keys": [k, hi], "sub_index": km[k],
                                  "record": "0x%08X" % sp if sp else None,
                                  "sample": sample_index.get((sub["start"], sub["end"])) if sub else None})
                k = hi + 1
            j.update({"keymap": "0x%08X" % r["keymap"], "sublist": "0x%08X" % r["sublist"], "zones": zones,
                      "note": "drumkit: each key plays its sample at the sample's own base note"
                      if r["type"] == T_DRUMKIT else "keysplit: the played key is transposed against the "
                                                     "zone sample's base note"})
        j.update({"bend_range_semitones": r["bend_range"], "vibrato_rate": r["vib_rate"],
                  "vibrato_depth_scale": r["vib_depth"]})
        return j

    write_json(os.path.join(idir, "index.json"), {
        "description": "Instrument pool (pointer array at the song header +0x10). Programs: MIDI program p -> "
                       "pool[program_map[p]]. Sfx table: a slice of the same pool.",
        "pool": "0x%08X" % pool_base, "pool_count": len(pool), "program_map": "0x%08X" % map_ptr,
        "sfx_table": "0x%08X" % sfx_ptr if sfx_ptr else None,
        "programs": {str(p): {"pool_index": prog_pool_idx[p], **rec_json(programs[p])} for p in sorted(programs)},
        "records": [dict(pool_index=i, **rec_json(pool_recs[p])) for i, p in enumerate(pool)],
    })
    log("  instruments: %d pool records, %d programs" % (len(pool), len(programs)))

    # ---------------- sfx
    xdir = os.path.join(outdir, "sfx")
    os.makedirs(xdir, exist_ok=True)
    xindex = []
    hints = sfx_mentions(ver)
    for i, p in enumerate(sfx_list):
        try:
            r = pool_recs[p]
            raw = d[r["start"] - ROM_BASE:r["end"] - ROM_BASE]
            loop = None
            if r["loop_type"] in LOOPING and 0 < r["loop_len"] <= len(raw):
                loop = (len(raw) - r["loop_len"], len(raw) - 1)
            unity, frac = unity_of(r["base_note"], r["fine_tune"])
            fname = "sfx_%03d_%08X.wav" % (i, r["start"])
            with open(os.path.join(xdir, fname), "wb") as f:
                f.write(wav_bytes(bytes((b + 128) & 0xFF for b in raw), r["rate"] or MIX_RATE, 8,
                                  {"unity": unity, "fraction": frac, "loop": loop}))
            xindex.append({"id": i, "hex_id": "0x%02X" % i, "file": fname, "record": "0x%08X" % p,
                           "sample": sample_index.get((r["start"], r["end"])), "rate": r["rate"],
                           "base_note": r["base_note"], "loop_type": r["loop_type"],
                           "looping": loop is not None, "length": len(raw),
                           "seconds": round(len(raw) / float(r["rate"] or MIX_RATE), 3),
                           "adsr": [r["attack"], r["decay"], r["sustain"], r["release"]],
                           "mentioned_in_symbols": hints.get(i, [])})
        except Exception as e:
            summary["errors"].append("sfx %d: %s" % (i, e))
            log("  ! sfx %d: %s" % (i, e))
    write_json(os.path.join(xdir, "index.json"), {
        "description": "Sound effects: PlaySfx(id, volume, pitch) -> Snd_AllocSfxChannel plays sfx_table[id] "
                       "(an instrument record) at its base note, so every sfx is a plain sample. "
                       "Pitch arguments of 0x10000 = the WAV rate.",
        "sfx_table": "0x%08X" % sfx_ptr if sfx_ptr else None, "count": len(xindex), "sfx": xindex})
    log("  sfx: %d WAV" % len(xindex))

    # ---------------- songs
    names = music_player_names(d, n_songs)
    name_notes = None
    if names:
        log("  song names from the Music Player list (text 19)")
    else:
        names, name_notes = names_by_matching(d, songs_ptr, n_songs, log)
    if not names:
        names = ["Song %d" % i for i in range(n_songs)]
    mdir = os.path.join(outdir, "songs")
    os.makedirs(mdir, exist_ok=True)
    prog_bend = {p: r["bend_range"] for p, r in programs.items()}
    mindex = []
    decoded = {}
    for i, h in enumerate(hdrs):
        try:
            song = decode_song(d, h)
            decoded[i] = song
            fname = "song_%02d_%s.mid" % (i, safe_name(names[i]))
            with open(os.path.join(mdir, fname), "wb") as f:
                f.write(song_to_midi(song, names[i], prog_bend))
            tempos = sorted(set(e[3] for evs in song["events"] for e in evs if e[1] == "tempo"))
            tr = []
            for t, (evs, inf) in enumerate(zip(song["events"], song["infos"])):
                tr.append({"track": t, "stream": "0x%08X" % song["track_ptrs"][t],
                           "channels": sorted(set(e[2] for e in evs if e[1] in ("on", "program", "cc", "bend"))),
                           "programs": sorted(set(e[3] for e in evs if e[1] == "program")),
                           "notes": sum(1 for e in evs if e[1] == "on"),
                           "loop_start": inf["loop_start"], "loop_end": inf["loop_end"],
                           "end_tick": inf["end"], "error": inf.get("error")})
            sections = sorted(set((e[3], e[0]) for evs in song["events"] for e in evs if e[1] == "section"))
            bpm = [round(60e6 / t, 2) for t in tempos if t]
            entry = {"id": i, "name": names[i], "file": fname, "header": "0x%08X" % h, "tracks": song["tracks"],
                     "ppqn": song["ppqn"], "tempo_us_per_quarter": tempos, "bpm": bpm,
                     "loop_kind": song["loop_kind"],
                     "loop_ticks": list(song["loop"]) if song["loop"] else None,
                     "length_ticks": song["length"],
                     "sections": [{"value": v, "tick": t} for v, t in sections],
                     "track_info": tr}
            if name_notes:
                entry["name_source"] = name_notes[i]
            mindex.append(entry)
        except Exception as e:
            summary["errors"].append("song %d: %s" % (i, e))
            log("  ! song %d: %s" % (i, e))
    write_json(os.path.join(mdir, "index.json"), {
        "description": "Songs as Standard MIDI Files (format 1, 480 PPQN, MIDI track n = song track n; track 0 "
                       "is the conductor with the tempo). Looping songs: the intro plus one full loop, with "
                       "'loopStart'/'loopEnd' markers on track 0 (loop_kind 'common'); tracks whose loops differ "
                       "in length carry their own markers (loop_kind 'per-track'). Section markers (controller "
                       "0x68, start points used by gSongSection) are cue points 'section N'. Program change p "
                       "is preceded by RPN 0 = the program's pitch-bend range. Play with soundfont/*.sf2.",
        "count": len(mindex), "songs": mindex})
    log("  songs: %d MIDI" % len(mindex))

    # ---------------- soundfont
    fdir = os.path.join(outdir, "soundfont")
    os.makedirs(fdir, exist_ok=True)
    sf_name = "dkc3_%s.sf2" % ver
    try:
        sf = build_sf2("DKC3 GBA (%s) instruments" % ver.upper(), sf_samples, programs, pool_recs,
                       sample_index, rate_table)
        with open(os.path.join(fdir, sf_name), "wb") as f:
            f.write(sf)
        write_json(os.path.join(fdir, "index.json"), {
            "description": "SoundFont 2 with one preset per song program (bank 0, preset = MIDI program number), "
                           "built from the instrument pool: key splits and drum kits become key-ranged zones; "
                           "envelopes are converted from the driver's linear frame-based ADSR (approximate).",
            "file": sf_name, "bytes": len(sf), "presets": sorted(programs), "samples": len(sf_samples)})
        log("  soundfont: %s (%d KB)" % (sf_name, len(sf) // 1024))
    except Exception as e:
        summary["errors"].append("soundfont: %s" % e)
        log("  ! soundfont: %s" % e)

    # ---------------- render (optional)
    n_rendered = 0
    if render:
        rdir = os.path.join(outdir, "render")
        os.makedirs(rdir, exist_ok=True)
        ctx = {"d": d, "rate_table": rate_table, "programs": programs, "pool_recs": pool_recs,
               "sample_pcm": sample_pcm, "vib_table": __import__("numpy").array(vib, dtype=float)}
        rindex = []
        swim = swim_mix_song(d, ver)
        for i, song in sorted(decoded.items()):
            if render_songs is not None and i not in render_songs:
                continue
            variants = [("", ())]
            if i == swim:
                # LevelMusic_UpdateSwimMix / RampSwimMix: channels 0-3 = land mix, 4-8 = underwater mix
                variants += [("_land", tuple(range(4, 16))), ("_underwater", (0, 1, 2, 3))]
            for suffix, mute in variants:
                try:
                    pcm, st = render_song(song, ctx, render_rate, mute=mute)
                    fname = "song_%02d_%s%s.wav" % (i, safe_name(names[i]), suffix)
                    with open(os.path.join(rdir, fname), "wb") as f:
                        f.write(wav_bytes(pcm, render_rate, 16))
                    rindex.append(dict(id=i, name=names[i], file=fname, rate=render_rate,
                                       muted_channels=list(mute), **st))
                    n_rendered += 1
                    log("  rendered %s (%.1f s)" % (fname, st["seconds"]))
                except Exception as e:
                    summary["errors"].append("render %d%s: %s" % (i, suffix, e))
                    log("  ! render %d%s: %s" % (i, suffix, e))
        write_json(os.path.join(rdir, "index.json"), {
            "description": "Offline mixdown: intro + one loop (+2 s tail), mono 16-bit. Approximate: no 8-voice "
                           "mix budget, float mixing and normalisation instead of the driver's 8-bit clipping, "
                           "events on 60 Hz frames, linear interpolation, envelope simulated per frame.",
            "count": len(rindex), "renders": rindex})

    summary.update({"songs": len(mindex), "midi_files": len(mindex), "samples": n_wav, "sfx": len(xindex),
                    "pool_records": len(pool), "programs": len(programs), "rendered": n_rendered,
                    "tracks": sum(m["tracks"] for m in mindex)})
    write_json(os.path.join(outdir, "index.json"), {
        "kind": KIND, "version": ver,
        "folders": {"samples": "distinct instrument/sfx samples (WAV + smpl)",
                    "instruments": "instrument pool, programs, key maps (JSON)",
                    "sfx": "sound effects by id (WAV)", "songs": "songs (MIDI)",
                    "soundfont": "SF2 for the MIDI files", "render": "optional WAV mixdowns"},
        "summary": summary})
    log("  done: %s" % json.dumps({k: v for k, v in summary.items() if k != "errors"}))
    if summary["errors"]:
        log("  %d errors" % len(summary["errors"]))
    return summary


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("ver", choices=VERSIONS)
    ap.add_argument("-o", "--outdir")
    ap.add_argument("--render", action="store_true", help="also mix the songs to WAV (slow, large)")
    ap.add_argument("--songs", help="comma-separated song ids to render")
    ap.add_argument("--rate", type=int, default=22050, help="render sample rate")
    a = ap.parse_args()
    out = a.outdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "extracted", a.ver, KIND)
    sel = set(int(x) for x in a.songs.split(",")) if a.songs else None
    extract(a.ver, out, print, render=a.render, render_songs=sel, render_rate=a.rate)
