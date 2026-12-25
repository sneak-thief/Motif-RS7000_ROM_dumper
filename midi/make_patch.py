#!/usr/bin/env python3
"""Regenerates the CODE block in rs7kdump.py from midi_dump.c (run after build.sh)."""
import base64, os, re, subprocess, textwrap
here = os.path.dirname(os.path.abspath(__file__))
blob = open(os.path.join(here, "midi_dump.bin"), "rb").read()
p = os.path.join(here, "..", "rs7kdump.py")
src = open(p).read()
new = 'CODE = base64.b64decode("""\n%s\n""")' % "\n".join(textwrap.wrap(base64.b64encode(blob).decode(), 100))
src, n = re.subn(r'CODE = base64\.b64decode\("""\n.*?\n"""\)', lambda m: new, src, flags=re.S)
assert n == 1
syms = subprocess.check_output(["sh4-linux-gnu-nm", os.path.join(here, "midi_dump.elf")], text=True)
entry = {name: int(addr, 16) for addr, _, name in (l.split() for l in syms.splitlines())}
assert entry["rk_strcmp_hook"] == 0x801D0000
src, n = re.subn(r'SYSEX_HOOK = 0x[0-9A-F]+', "SYSEX_HOOK = 0x%08X" % entry["rk_sysex_hook"], src)
assert n == 1
open(p, "w").write(src)
print("rs7kdump.py: %d bytes of code" % len(blob))
