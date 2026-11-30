#!/usr/bin/env python3
"""Drive the harness and make a contact sheet.

  play.py <name> "run 600; shot; run 5 START; run 120; shot; ..."

Env: ROM (default baserom_e3.gba), SAV (optional save file), OUT (output dir, default cwd),
FULL=1 prints the whole harness log. Writes <OUT>/<name>.png with every "shot" frame."""
import subprocess, sys, os
from PIL import Image
S = os.environ.get("OUT", os.getcwd())
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness")
ROM = os.environ.get("ROM", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../baserom_e3.gba"))
SAV = os.environ.get("SAV", "")
name, steps = sys.argv[1], sys.argv[2]
lines, shots = [], []
for st in steps.split(";"):
    st = st.strip()
    if not st:
        continue
    if st == "shot":
        p = "%s/_%s_%02d.ppm" % (S, name, len(shots))
        shots.append(p)
        lines.append("shot " + p)
    else:
        lines.append(st)
out = subprocess.run([H, ROM] + ([SAV] if SAV else []), input="\n".join(lines) + "\n", capture_output=True, text=True).stdout
print(out if os.environ.get("FULL") else out[-3000:])
ims = [Image.open(p) for p in shots if os.path.exists(p)]
if ims:
    cols = min(4, len(ims))
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 242, rows * 162), (255, 0, 255))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * 242, (i // cols) * 162))
    sheet.save("%s/%s.png" % (S, name))
    for p in shots:
        os.remove(p)
