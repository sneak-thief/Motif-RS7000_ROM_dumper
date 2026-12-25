#!/usr/bin/env python3
# SPDX-License-Identifier: MIT  (see LICENSE)
"""Offline test of the MIDI side of rs7kdump.py against a simulated unit (no hardware, no MIDI or serial libraries)."""
import importlib.util, os, random, sys, tempfile, time

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name, fname):
    spec = importlib.util.spec_from_file_location(name, os.path.join(here, fname))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


D = load("rs7kdump", "rs7kdump.py")
D.find_pgm = lambda a: None                                     # the program ROM is built at the end
rnd = random.Random(1)
D.REGIONS = {1: ("rtos", "rs7000_rtos.bin", 300, "mp"),        # small regions: a fast test
             2: ("style", "ic93_style.bin", 200, "ms"),
             3: ("wave", "wave_words_lo_hi.bin", 500, "mw")}
ROM = {r: rnd.randbytes(v[2] * D.BLOCK) for r, v in D.REGIONS.items()}
real_hashes = D.KNOWN_SHA256
D.KNOWN_SHA256 = {1: (D.hashlib.sha256(ROM[1]).hexdigest(),), 2: (), 3: ()}


def check(ok, what):
    print("%-60s %s" % (what, "ok" if ok else "FAILED"))
    if not ok:
        sys.exit(1)


class Unit:
    """MIDI IN and MIDI OUT A of a patched RS7000.  `lose` / `damage`: blocks spoilt once."""
    def __init__(self, lose=(), damage=()):
        self.midi = []
        self.lose, self.damage = set(lose), set(damage)
        self.requests = []

    def send(self, msg):
        if msg == D.IDENTITY_REQUEST:
            self.midi.append(D.IDENTITY_RS7000 + bytes([0, 0, 0, 1, 0xF7]))
            return
        self.midi.append(msg)                                   # MIDI thru-style echo: must be ignored
        if msg[4] == D.CMD_DUMP:
            r, first, last = msg[5], D.get21(msg[6:9]), D.get21(msg[9:12])
            self.run(r, first, last)

    def run(self, r, first, last):
        self.requests.append((r, first, last))
        self.midi.append(D.encode(D.T_START, r, first, D.put21(last)))
        for n in range(first, last + 1):
            p = D.encode(D.T_DATA, r, n, ROM[r][n * D.BLOCK:(n + 1) * D.BLOCK])
            if (r, n) in self.lose:
                self.lose.discard((r, n))
                continue
            if (r, n) in self.damage:
                self.damage.discard((r, n))
                p = p[:20] + bytes([p[20] ^ 1]) + p[21:]
            self.midi.append(p)
        self.midi.append(D.encode(D.T_END, r, last - first + 1))

    def messages(self):
        while self.midi:
            yield self.midi.pop(0)


def files_match(out):
    return all(open(os.path.join(out, v[1]), "rb").read() == ROM[r] for r, v in D.REGIONS.items())


t = tempfile.mkdtemp()
data = bytes(range(256))[:D.BLOCK]
p = D.encode(D.T_DATA, 3, 299, data)
check(len(p) == D.PACKET_BYTES and D.decode_packet(p) == (D.T_DATA, 3, 299, data), "packet: 160 bytes, round trip")
check(all(b < 0x80 for b in p[1:-1]), "packet: 7-bit")

# the unit does everything; some blocks get lost or damaged and are asked for again
out = os.path.join(t, "auto")
unit = Unit(lose=[(1, 0), (1, 299), (3, 250)], damage=[(2, 7)])
clock = [0.0]
D.time.time = lambda: clock[0]                                  # simulated time: nothing really waits
D.time.sleep = lambda s: clock.__setitem__(0, clock[0] + max(s, 0.001))
AUTO = []
rc = D.main(["midi", "all", "--out", out] + AUTO, midi=unit)
check(rc == 0 and files_match(out), "automated dump with lost and damaged blocks")
check((1, 0, 0) in unit.requests and (1, 299, 299) in unit.requests and (2, 7, 7) in unit.requests,
      "only the missing blocks were asked for again")

# verify: identical, then with one wrong byte
u = Unit()
check(D.main(["midi", "wave", "--out", out, "--verify"] + AUTO, midi=u) == 0, "--verify: identical")
with open(os.path.join(out, "wave_words_lo_hi.bin"), "r+b") as f:
    f.seek(1234); f.write(bytes([ROM[3][1234] ^ 0xFF]))
u = Unit()
check(D.main(["midi", "wave", "--out", out, "--verify"] + AUTO, midi=u) == 5, "--verify: a difference is reported")

# a unit without the patch answers the identity request only; no unit answers nothing
class Stock(Unit):
    def send(self, msg):
        if msg == D.IDENTITY_REQUEST:
            Unit.send(self, msg)


class Silent(Unit):
    def send(self, msg):
        pass


for unit, words, what in ((Stock(), "patched OS", "unpatched unit: says so"),
                          (Silent(), "no answer", "nothing connected: says so")):
    try:
        D.main(["midi", "style", "--out", os.path.join(t, what[:3])] + AUTO, midi=unit)
        said = ""
    except SystemExit as e:
        said = str(e)
    check(words in said, what)
check(D.start_command(3, 0x1F000, 0x1FFFF) == bytes.fromhex("F07D52374003076000077F7FF7"), "start command bytes")

# a .syx capture with clock bytes inside the packets, then the rest from a second capture
u = Unit(lose=[(2, 100), (2, 101)])
u.run(2, 0, 199)
raw = bytearray()
for m in u.messages():
    for i, b in enumerate(m):
        raw.append(b)
        if i % 37 == 5:
            raw.append(0xF8)
    raw.append(0xFE)
first = os.path.join(t, "a.syx")
open(first, "wb").write(raw)
out = os.path.join(t, "decode")
check(D.main(["decode", first, "--out", out]) == 4, "decode: missing blocks give exit code 4")
u.run(2, 100, 101)
second = os.path.join(t, "b.syx")
open(second, "wb").write(b"".join(u.messages()))
check(D.main(["decode", second, "--out", out]) == 0, "decode: a second capture fills the gap")
check(open(os.path.join(out, "ic93_style.bin"), "rb").read() == ROM[2], "decode: the file is right")

# never overwrite a file this script did not make (the serial dumper's 6 MB dump, for example)
other = os.path.join(t, "other")
os.makedirs(other)
open(os.path.join(other, "ic93_style.bin"), "wb").write(b"x" * 100)
try:
    u = Unit(); u.run(2, 0, 3)
    third = os.path.join(t, "p.syx")
    open(third, "wb").write(b"".join(u.messages()))
    D.main(["decode", third, "--out", other])
    refused = False
except SystemExit:
    refused = True
check(refused and open(os.path.join(other, "ic93_style.bin"), "rb").read() == b"x" * 100,
      "another dump with the same name is left alone")
# a whole-flash capture: the OS blocks after the RTOS are left out, and are not "damaged"
rx = D.Receiver(os.path.join(t, "whole"), [1], quiet=True)
for n in range(300):
    rx.message(D.encode(D.T_DATA, 1, n, ROM[1][n * D.BLOCK:(n + 1) * D.BLOCK]))
rx.message(D.encode(D.T_DATA, 1, 300, bytes(D.BLOCK)))
rx.close()
check(rx.damaged == 0 and rx.complete() and
      open(os.path.join(t, "whole", "rs7000_rtos.bin"), "rb").read() == ROM[1], "OS blocks are not kept")

# verification of the finished files
import contextlib, io


def run(*argv, **kw):
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        rc = D.main(list(argv), **kw)
    return rc, text.getvalue()


out = os.path.join(t, "hashes")
rc, said = run("midi", "all", "--out", out, *AUTO, midi=Unit())
check(rc == 0 and "matches the known good file" in said and said.count("NOT VERIFIED") == 2,
      "after a dump: known hash matches, unknown ones say so")
D.KNOWN_SHA256 = {1: ("0" * 64,), 2: (), 3: (D.hashlib.sha256(ROM[3]).hexdigest(),)}
rc, said = run("check", "--out", out)
check(rc == 6 and "DOES NOT MATCH" in said and "matches the known good file" in said, "check: a wrong hash, exit code 6")
with open(os.path.join(out, "rs7000_rtos.bin.midimap"), "r+b") as f:
    f.write(b"\0")
rc, said = run("check", "--out", out)
check(rc == 4 and "incomplete" in said, "check: an unfinished file is not hashed")
style = bytearray(D.STYLE_ROM_BYTES)
style[0x1FFFFE:] = b"\xaa\x55"
path = os.path.join(t, "style.bin")
for sig_ok in (True, False):
    style[2] = 0 if sig_ok else 1
    open(path, "wb").write(style)
    with contextlib.redirect_stdout(io.StringIO()):
        got = D.check_file(2, path)
    check(got == sig_ok, "style ROM test of the OS: %s" % ("passes" if sig_ok else "fails"))
# a second run leaves a verified file alone; an unverified one is reported again
D.KNOWN_SHA256 = {1: (D.hashlib.sha256(ROM[1]).hexdigest(),), 2: (), 3: ()}
u = Unit()
rc, said = run("midi", "rtos", "--out", os.path.join(t, "auto"), midi=u)
check(rc == 0 and "already dumped and verified" in said and u.requests == [], "a verified file is not read again")


# the ports are found by themselves: three outputs, two inputs, only one pair is the RS7000
class Msg:
    type = "sysex"

    def __init__(self, kind="sysex", data=()):
        self.data = tuple(data)


class Port:
    def __init__(self, name, hears=None):
        self.name, self.queue, self.hears, self.closed = name, [], hears, False

    def iter_pending(self):
        while self.queue:
            yield self.queue.pop(0)

    def send(self, m):
        if self.hears is not None and bytes([0xF0, *m.data, 0xF7]) == D.IDENTITY_REQUEST:
            self.hears.queue.append(Msg(data=(D.IDENTITY_RS7000 + bytes(4))[1:]))

    def close(self):
        self.closed = True


class Mido:
    Message = Msg

    def __init__(self, wired=True):
        self.ins = {n: Port(n) for n in ("Keyboard", "Interface in")}
        self.outs = {n: Port(n) for n in ("Synth", "Interface out", "Drum box")}
        if wired:
            self.outs["Interface out"].hears = self.ins["Interface in"]

    def get_input_names(self):
        return list(self.ins)

    def get_output_names(self):
        return list(self.outs)

    def open_input(self, n):
        return self.ins[n]

    def open_output(self, n):
        return self.outs[n]


with contextlib.redirect_stdout(io.StringIO()):
    m = Mido()
    i, o = D.find_unit(m)
check(i.name == "Interface in" and o.name == "Interface out" and m.ins["Keyboard"].closed, "ports found by themselves")
try:
    D.find_unit(Mido(wired=False))
    said = ""
except SystemExit as e:
    said = str(e)
check("did not answer" in said, "no RS7000 on any port: says so")

# the program ROM: RTOS dump + the updater file
pgm = os.path.join(t, "0532OS_.PGM")
fake = bytes(0x680) + rnd.randbytes(0x3746C6)
open(pgm, "wb").write(fake)
D.ORIGINAL_SHA256 = D.hashlib.sha256(fake).hexdigest()
D.REGIONS[1] = ("rtos", "rs7000_rtos.bin", 0x400, "mp")
out = os.path.join(t, "build")
os.makedirs(out)
rtos = rnd.randbytes(0x20000)
open(os.path.join(out, "rs7000_rtos.bin"), "wb").write(rtos)
D.find_pgm = lambda a: a.pgm
rc, said = run("build", "--out", out, "--pgm", pgm)
img = open(os.path.join(out, "rs7000_program_merged.bin"), "rb").read()
check(rc == 0 and img == rtos + fake[0x680:] + b"\xff" * (0x400000 - 0x3946C6), "build: program ROM")
open(pgm, "wb").write(fake[:-1] + b"\0")
rc, said = run("build", "--out", out, "--pgm", pgm)
check(rc == 2 and "not Yamaha's original" in said, "build: refuses another updater file")
check(all(len(h) == 64 and set(h) <= set("0123456789abcdef") for v in real_hashes.values() for h in v),
      "the built-in hashes are well formed")
print("ALL MIDI DUMP TESTS PASSED")
