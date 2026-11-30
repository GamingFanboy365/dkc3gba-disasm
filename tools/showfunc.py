#!/usr/bin/env python3
"""Print a function from the generated asm: showfunc.py <ver> <name|address> [max_lines]"""
import glob, re, sys
from common import REPO_ROOT
ver, key = sys.argv[1], sys.argv[2]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 60
if re.match(r"(0x)?[0-9A-Fa-f]{7,8}$", key):
    key = "%08X" % int(key, 16)
for f in sorted(glob.glob("%s/asm/%s/code_*.s" % (REPO_ROOT, ver))):
    lines = open(f).read().split("\n")
    for i, l in enumerate(lines):
        if l.startswith(("\tthumb_func_start", "\tarm_func_start")) and (l.split()[1] == key or l.split()[1].endswith(key)):
            out = [lines[i]]
            for l2 in lines[i + 1:]:
                if l2.startswith(("\tthumb_func_start", "\tarm_func_start")) or len(out) >= n:
                    break
                out.append(l2)
            print("\n".join(out))
            sys.exit(0)
print("not found")
