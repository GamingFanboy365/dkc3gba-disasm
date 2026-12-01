#!/usr/bin/env python3
"""spawn_actor.py <class> [room_name] [dx] [dy]

Identify an actor class visually (US). Enters the room (or the first room whose placement list uses the class),
copies one of that class's real placement entries next to the player, spawns it with
Actor_SpawnFromPlacement through the harness `call` command, and compares the frame 45 frames later with a
control run without the spawn. The emulator is deterministic, so the difference is the new actor.

Needs `us_map.state` (a save state on the world map) in the working directory (or SPAWN_DIR).
Writes spawn_<class>.png (control | spawned) and spawncrop_<class>.png (zoomed difference).
"""
import os, sys, re, struct, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from actors import actor_lists
from common import ROM_BASE
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'harness')
ROM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'baserom_us.gba')
EMU = os.environ.get('SPAWN_DIR', os.getcwd())
cls = int(sys.argv[1]); want = sys.argv[2] if len(sys.argv) > 2 else None
dx = int(sys.argv[3]) if len(sys.argv) > 3 else 60; dy = int(sys.argv[4]) if len(sys.argv) > 4 else -10
d, ct, n, lists = actor_lists('us')
room = entry = None
for i, name, ents in lists:
    if not ents or (want and name != want):
        continue
    for c, fl, raw in ents:
        if c == cls:
            room, entry = (i, name), bytearray(raw); break
    if entry: break
if not entry:
    sys.exit('class not found')
def run(cmds):
    return subprocess.run([H, ROM], input="\n".join(cmds) + "\n", capture_output=True, text=True).stdout
pre = ["load %s/us_map.state" % EMU, "poke8 0x0300025C %d" % (room[0] & 0xff), "poke8 0x0300025D %d" % (room[0] >> 8),
       "poke8 0x030002EC 1", "poke8 0x030002ED 0", "poke8 0x030002EE 0", "poke8 0x030002EF 0", "run 420",
       "bp 0x080020F4 3000000", "list 0x03000344 0x60 28"]
out = run(pre)
px = py = None
for l in out.splitlines():
    if l.startswith('node'):
        bs = bytes(int(x, 16) for x in l.split(':')[1].split())
        if struct.unpack_from('<h', bs, 0x18)[0] == 1:
            px, py = struct.unpack_from('<i', bs, 0)[0] >> 8, struct.unpack_from('<i', bs, 4)[0] >> 8
if px is None:
    sys.exit('player not found:\n' + out[-800:])
struct.pack_into('<hh', entry, 4, px + dx, py + dy)
entry[0] &= ~0x18          # clear "done" flags
scr = "%s/_sp_%d" % (EMU, cls)
ctrl = pre + ["run 45", "shot %s_a.ppm" % scr]           # control: same frames, no spawn
run(ctrl)
cmds = pre + ["pokebytes 0x0203FE00 " + entry.hex(), "call 0x08006738 0x0203FE00",
              "run 45", "shot %s_b.ppm" % scr, "list 0x03000344 0x60 28"]
out = run(cmds)
m = re.search(r"call 08006738 -> r0=(\w+).*", out)
print("class %d from %s: player (%d,%d), spawned at (%d,%d): %s" % (cls, room[1], px, py, px + dx, py + dy, m.group(0) if m else out[-300:]))
from PIL import Image, ImageChops
a, b = Image.open(scr + "_a.ppm"), Image.open(scr + "_b.ppm")
diff = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 24 else 0)
box = diff.getbbox()
print("   changed region vs control:", box)
if box:
    x0, y0, x1, y1 = box
    pad = 6
    crop = b.crop((max(0, x0 - pad), max(0, y0 - pad), min(240, x1 + pad), min(160, y1 + pad)))
    crop = crop.resize((crop.width * 3, crop.height * 3), Image.NEAREST)
    crop.save("%s/spawncrop_%d.png" % (EMU, cls))
s = Image.new("RGB", (484, 160)); s.paste(a, (0, 0)); s.paste(b, (244, 0)); s.save("%s/spawn_%d.png" % (EMU, cls))
os.remove(scr + "_a.ppm"); os.remove(scr + "_b.ppm")
