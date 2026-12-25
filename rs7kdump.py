#!/usr/bin/env python3
# SPDX-License-Identifier: MIT  (see LICENSE)
"""ROM dumper for the Yamaha RS7000 (and Motif ES / Motif).

RS7000 over MIDI (fastest, no soldering):
  python3 rs7kdump.py patch 0532OS_.PGM     make the patched OS, then flash it from a SmartMedia card
  python3 rs7kdump.py midi                  dump the ROMs

RS7000 over the serial port (3 soldered wires, no flashing):
  python3 rs7kdump.py serial                dump the ROMs

The files land in roms/ and are verified.  Full instructions: README.md.  Motif ES, Motif and the advanced commands:
README_advanced.md.
"""
import argparse, base64, binascii, hashlib, json, os, random, re, struct, sys, time


# ==================================================================== RS7000: the patch for the MIDI dump (source: midi/midi_dump.c)
ORIGINAL_SHA256 = "ce98359f9f69aca6f2b5203588528cf39e6d2105e2ad76aa050f10c7594ae007"
SEG1_FILE, SEG1_FLASH, SEG1_LEN = 0x680, 0x20000, 0x1E0000      # the OS segment of the update file
CHECKSUM_AT = 0x86                                              # its 16-bit byte sum, in the header
CODE_FLASH = 0x1D0000                                           # erased space after the OS
HOOK = 0x801D0000
STRCMP = 0x8C0EB3B8
POINTERS = (0x26830, 0x26AAC)                                   # the console dispatcher's two strcmp() pointers
SYSEX_HOOK = 0x801D0700
SYSEX_POINTER = 0x4FA94                                         # called at the end of a received SysEx ...
SYSEX_WAS = 0x8C0DFF14                                          # ... and what it called

CODE = base64.b64decode("""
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
PT09PT09PT09PT09PT09PT09PT09CgAAAAA=
""")


def at(flash):
    return SEG1_FILE + (flash - SEG1_FLASH)


def patch(data):
    if hashlib.sha256(data).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("this is not the original RS7000 V1.22 updater file (0532OS_.PGM); nothing written")
    d = bytearray(data)
    seg = d[SEG1_FILE:SEG1_FILE + SEG1_LEN]
    assert sum(seg) & 0xFFFF == struct.unpack_from(">H", d, CHECKSUM_AT)[0]
    c = at(CODE_FLASH)
    assert d[c:c + len(CODE)] == b"\xff" * len(CODE)
    d[c:c + len(CODE)] = CODE
    for p in POINTERS:
        assert struct.unpack_from(">I", d, at(p))[0] == STRCMP
        struct.pack_into(">I", d, at(p), HOOK)
    assert struct.unpack_from(">I", d, at(SYSEX_POINTER))[0] == SYSEX_WAS
    struct.pack_into(">I", d, at(SYSEX_POINTER), SYSEX_HOOK)
    struct.pack_into(">H", d, CHECKSUM_AT, sum(d[SEG1_FILE:SEG1_FILE + SEG1_LEN]) & 0xFFFF)
    return bytes(d)


# ==================================================================== MIDI dump: packets, verification, files, ports
BLOCK = 128
HEADER = bytes([0xF0, 0x7D, 0x52, 0x37])
T_DATA, T_START, T_END, T_ABORT = 1, 2, 3, 4
CMD_DUMP, CMD_STOP = 0x40, 0x41                     # computer -> RS7000
IDENTITY_REQUEST = bytes([0xF0, 0x7E, 0x7F, 0x06, 0x01, 0xF7])
IDENTITY_RS7000 = bytes([0xF0, 0x7E, 0x7F, 0x06, 0x02, 0x43, 0x00, 0x41, 0x14, 0x04])
# region number -> (name, file name, blocks, console command)
# Region 1 is the whole program flash to the unit.  Only its first 128 KB are kept: the rest is the OS.
PROGRAM_BLOCKS = 0x8000
REGIONS = {1: ("rtos", "rs7000_rtos.bin", 0x400, "mp"),
           2: ("style", "ic93_style.bin", 0x4000, "ms"),
           3: ("wave", "wave_words_lo_hi.bin", 0x20000, "mw")}
BY_NAME = {v[0]: k for k, v in REGIONS.items()}
# region number -> SHA-256 values of known good files.  More than one if ROM revisions differ; add new ones here.
KNOWN_SHA256 = {
    1: ("19c1d438cf6a0e0d5e0513df4fcb9a88aa036adb4f67756434ed7c2bd907522d",),     # boot loader + RTOS, from hardware
    2: ("ffda6c82d22f19bb36385f27422aad63db0040492a0bf3c42f611581c7cb1a20",),     # IC93, data 1.20
    3: ("219cb5343975a5efc05a68d86cc622e3ef46611fe301d62b15e0a999e05bb02d",),     # IC65 + IC68, from hardware
}
STYLE_ROM_BYTES = 0x200000
MIDI_BYTES_PER_S = 3125.0
PACKET_BYTES = 160


# ------------------------------------------------------------------ packets
def crc16(data, c=0xFFFF):
    return binascii.crc_hqx(bytes(data), c)


def put21(v):
    return bytes([(v >> 14) & 0x7F, (v >> 7) & 0x7F, v & 0x7F])


def get21(b):
    return b[0] << 14 | b[1] << 7 | b[2]


def pack7(data):
    out = bytearray()
    for i in range(0, len(data), 7):
        g = data[i:i + 7]
        out.append(sum(1 << k for k, b in enumerate(g) if b & 0x80))
        out += bytes(b & 0x7F for b in g)
    return bytes(out)


def unpack7(data):
    out = bytearray()
    for i in range(0, len(data), 8):
        top, g = data[i], data[i + 1:i + 8]
        out += bytes(b | (0x80 if top >> k & 1 else 0) for k, b in enumerate(g))
    return bytes(out)


def encode(kind, region, n, data=b""):
    """A packet as the unit builds it (used by the tests)."""
    c = crc16(bytes([region]) + n.to_bytes(3, "big") + bytes(data))
    return HEADER + bytes([kind, region]) + put21(n) + pack7(data) + put21(c) + b"\xf7"


def start_command(region, first, last):
    """Ask the unit for blocks first..last of a region (region 0: everything)."""
    return HEADER + bytes([CMD_DUMP, region]) + put21(first) + put21(last) + b"\xf7"


STOP_COMMAND = HEADER + bytes([CMD_STOP, 0xF7])


def decode_packet(msg):
    """(type, region, n, data) or None if this is not one of ours or it is damaged."""
    if len(msg) < 13 or msg[:4] != HEADER or msg[-1] != 0xF7 or any(b & 0x80 for b in msg[1:-1]):
        return None
    kind, region = msg[4], msg[5]
    if region not in REGIONS:
        return None
    n = get21(msg[6:9])
    data = unpack7(msg[9:-4])
    if crc16(bytes([region]) + n.to_bytes(3, "big") + data) != get21(msg[-4:-1]):
        return None
    if kind == T_DATA and (len(data) != BLOCK or n >= (PROGRAM_BLOCKS if region == 1 else REGIONS[region][2])):
        return None
    return kind, region, n, data


class SysexSplitter:
    """Raw MIDI bytes -> SysEx messages.  Clock and active sensing may arrive in the middle of one."""
    def __init__(self):
        self.buf = None

    def feed(self, data):
        for b in data:
            if b >= 0xF8:
                continue
            if b == 0xF0:
                self.buf = bytearray([b])
            elif self.buf is not None:
                self.buf.append(b)
                if b == 0xF7:
                    yield bytes(self.buf)
                    self.buf = None
                elif b >= 0x80 or len(self.buf) > PACKET_BYTES * 2:
                    self.buf = None


# ------------------------------------------------------------------ verification
def style_signature(data):
    """The OS's own style ROM test (flash 0xCE8FA): the 16-bit sum of the big-endian words at offsets 2^k
    (k = 1..20) and 0x1FFFFE is 0xAA55.  It reads 21 words, so it catches a wrong chip or bad addressing, not every
    bad byte."""
    offsets = [1 << k for k in range(1, 21)] + [0x1FFFFE]
    return sum(int.from_bytes(data[o:o + 2], "big") for o in offsets) & 0xFFFF


def check_file(number, path):
    """Print the verdict on a complete file.  False if it is known to be wrong."""
    with open(path, "rb") as f:
        data = f.read()
    digest = hashlib.sha256(data).hexdigest()
    known = KNOWN_SHA256.get(number, ())
    good = True
    print("    SHA-256 %s" % digest)
    if number == 2 and len(data) == STYLE_ROM_BYTES:
        total = style_signature(data)
        good = total == 0xAA55
        print("    style ROM test of the OS: %s (sum 0x%04X, want 0xAA55)" % ("passed" if good else "FAILED", total))
    if digest in known:
        print("    hash: matches the known good file")
    elif known:
        good = False
        print("    hash: DOES NOT MATCH the known good file.  Read it again with --verify (`midi %s --verify`"
              " or `serial %s --verify`): if that says identical,\n    this unit's ROM differs from the reference one; if not, delete the file and dump it again." % (REGIONS[number][0], REGIONS[number][0]))
    else:
        print("    hash: NOT VERIFIED, no known good hash for this ROM yet (see KNOWN_SHA256 in rs7kdump.py)")
    return good


# ------------------------------------------------------------------ files
class Region:
    """One output file plus <file>.midimap, a byte per block that says which blocks are in."""
    def __init__(self, out, number, verify=False):
        self.number = number
        self.name, fname, self.blocks, self.command = REGIONS[number]
        self.path = os.path.join(out, fname)
        self.map_path = self.path + ".midimap"
        self.verify = verify
        size = self.blocks * BLOCK
        if verify:
            if not os.path.exists(self.path) or os.path.getsize(self.path) != size:
                raise SystemExit("--verify: %s is not there or not %d bytes" % (self.path, size))
            self.have = bytearray(self.blocks)
        else:
            os.makedirs(out, exist_ok=True)
            if not os.path.exists(self.path):
                with open(self.path, "wb") as f:
                    f.truncate(size)
                if os.path.exists(self.map_path):
                    os.remove(self.map_path)
            elif os.path.getsize(self.path) != size or not os.path.exists(self.map_path):
                raise SystemExit("%s exists and is not from a MIDI dump (a serial dump not finished?): delete it, or"
                                 " use --out" % self.path)
            self.have = bytearray(self.blocks)
            if os.path.exists(self.map_path):
                with open(self.map_path, "rb") as f:
                    self.have = bytearray(f.read().ljust(self.blocks, b"\0")[:self.blocks])
        self.f = open(self.path, "rb" if verify else "r+b")
        self.count = self.have.count(1)
        self.differ = set()
        self.unsaved = 0
        if not verify:
            self.save()

    def put(self, n, data):
        self.f.seek(n * BLOCK)
        if self.verify:
            if self.f.read(BLOCK) != data:
                self.differ.add(n)
        else:
            self.f.write(data)
        if not self.have[n]:
            self.have[n] = 1
            self.count += 1
        self.unsaved += 1
        if self.unsaved >= 512:
            self.save()

    def save(self):
        self.unsaved = 0
        if self.verify:
            return
        self.f.flush()
        tmp = self.map_path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(self.have)
        os.replace(tmp, self.map_path)

    def missing(self, join=64):
        """[(first, last)] of the blocks still to come; gaps closer than `join` blocks are asked for together."""
        out = []
        i = self.have.find(0)
        while i >= 0:
            j = self.have.find(1, i)
            j = self.blocks if j < 0 else j
            if out and i - out[-1][1] <= join:
                out[-1] = (out[-1][0], j - 1)
            else:
                out.append((i, j - 1))
            i = self.have.find(0, j)
        return out


class Receiver:
    def __init__(self, out, regions, verify=False, quiet=False):
        self.regions = {r: Region(out, r, verify) for r in regions}
        self.quiet = quiet
        self.ended = None           # (region, "end" | "abort") of the last command that finished
        self.damaged = 0
        self.current = None
        self.last_packet = None
        self.identified = False     # an RS7000 answered the identity request
        self._shown = 0.0

    def message(self, msg):
        if msg[:len(IDENTITY_RS7000)] == IDENTITY_RS7000:
            self.identified = True
        if msg[:4] != HEADER or len(msg) < 6 or msg[4] not in (T_DATA, T_START, T_END, T_ABORT):
            return                  # not the unit's (it may echo our commands back)
        p = decode_packet(msg)
        if p is None:
            self.damaged += 1
            return
        kind, number, n, data = p
        r = self.regions.get(number)
        if r is None:
            return
        self.last_packet = time.time()
        if kind == T_DATA:
            self.current = r
            if n >= r.blocks:
                return              # OS blocks, from `ma` or a whole-flash request: not kept
            r.put(n, data)
            if not self.quiet and time.time() - self._shown >= 1.0:
                self._shown = time.time()
                left = (r.blocks - r.count) * PACKET_BYTES / MIDI_BYTES_PER_S
                print("\r%-7s %5.1f%%  %d/%d blocks, about %d:%02d left   " %
                      (r.name, 100.0 * r.count / r.blocks, r.count, r.blocks, left // 3600, left % 3600 // 60),
                      end="", flush=True)
        elif kind == T_START:
            self.current, self.ended = r, None
        else:
            r.save()
            self.ended = (number, "end" if kind == T_END else "abort")

    def complete(self):
        return all(r.count == r.blocks for r in self.regions.values())

    def close(self):
        for r in self.regions.values():
            r.save()
            r.f.close()

    def report(self):
        """Print what arrived and verify the complete files; returns the exit code."""
        code = 0
        for r in self.regions.values():
            gaps = r.missing(join=0)
            if gaps:
                print("\n%s: %d of %d blocks missing -> %s" % (r.name, r.blocks - r.count, r.blocks, r.path))
                for a, b in gaps[:8]:
                    print("    blocks %X to %X" % (a, b))
                if len(gaps) > 8:
                    print("    ... and %d more gaps" % (len(gaps) - 8))
                print("    run the same command again to get them")
                code = 4
            elif r.differ:
                print("\n%s: DIFFERS from %s in %d blocks, first at offset 0x%X" %
                      (r.name, r.path, len(r.differ), min(r.differ) * BLOCK))
                code = 5
            else:
                print("\n%s: %s -> %s" % (r.name, "identical" if r.verify else "complete", r.path))
                if not r.f.closed:
                    r.f.flush()
                if not check_file(r.number, r.path):
                    code = code or 6
        if self.damaged:
            print("(%d damaged packets were dropped)" % self.damaged)
        return code


# ------------------------------------------------------------------ MIDI
def find_port(names, want, kind):
    match = [n for n in names if n == want] or [n for n in names if want.lower() in n.lower()]
    if len(match) != 1:
        raise SystemExit("MIDI %s %r matches %d ports: %s" % (kind, want, len(match), names))
    return match[0]


NEED_MIDO = "MIDI needs two Python libraries:  pip install mido python-rtmidi   (see README.md)"


def midi_names(mido):
    """(inputs, outputs), or a plain message if the computer's MIDI system cannot be opened at all."""
    try:
        return mido.get_input_names(), mido.get_output_names()
    except Exception as e:                  # e.g. Linux without the ALSA sequencer: rtmidi's own SystemError
        raise SystemExit("MIDI is not available on this computer: %s" % e)


def find_unit(mido, in_name=None, out_name=None):
    """(input, output) of the RS7000: ask every output who is there and see which input hears the answer."""
    def match(names, want):
        return [n for n in names if not want or want.lower() in n.lower()]

    inputs = []
    for name in match(mido.get_input_names(), in_name):
        try:
            inputs.append(mido.open_input(name))
        except (OSError, RuntimeError):
            pass                        # in use by another program
    for name in match(mido.get_output_names(), out_name):
        try:
            output = mido.open_output(name)
            for p in inputs:
                list(p.iter_pending())
            output.send(mido.Message("sysex", data=IDENTITY_REQUEST[1:-1]))
        except (OSError, RuntimeError):
            continue
        end = time.time() + 0.7
        while time.time() < end:
            for p in inputs:
                for m in p.iter_pending():
                    if m.type == "sysex" and bytes([0xF0, *m.data, 0xF7]).startswith(IDENTITY_RS7000):
                        for other in inputs:
                            if other is not p:
                                other.close()
                        print("RS7000 found: MIDI out %r, MIDI in %r" % (name, p.name))
                        return p, output
            time.sleep(0.005)
        output.close()
    raise SystemExit("the RS7000 did not answer on MIDI.  Check both cables (computer OUT -> RS7000 MIDI IN, RS7000 MIDI\n"
                     "OUT A -> computer IN) and that the unit has booted.  `python3 rs7kdump.py ports` lists the ports;\n"
                     "they can be named with --midi-in and --midi-out.")


class MidiPorts:
    def __init__(self, in_name=None, out_name=None, listen=False):
        try:
            import mido
        except ImportError:
            raise SystemExit(NEED_MIDO)
        self.mido = mido
        self.output = None
        midi_names(mido)                    # fails here, with a message, if there is no MIDI at all
        if listen:
            names = mido.get_input_names()
            if not in_name and len(names) != 1:
                raise SystemExit("--listen: name the input with --midi-in; there are: %s" % names)
            self.input = mido.open_input(find_port(names, in_name or names[0], "input"))
        elif in_name and out_name:
            self.input = mido.open_input(find_port(mido.get_input_names(), in_name, "input"))
            self.output = mido.open_output(find_port(mido.get_output_names(), out_name, "output"))
        else:
            self.input, self.output = find_unit(mido, in_name, out_name)

    def messages(self):
        for m in self.input.iter_pending():
            if m.type == "sysex":
                yield bytes([0xF0, *m.data, 0xF7])

    def send(self, msg):
        self.output.send(self.mido.Message("sysex", data=msg[1:-1]))


def receive(rx, midi, seconds):
    """Take whatever arrives for this long."""
    end = time.time() + seconds
    while True:
        for m in midi.messages():
            rx.message(m)
        if time.time() >= end:
            return
        time.sleep(0.005)


def pump(rx, midi, region, start_timeout=5.0, silence=5.0):
    """Take packets of the dump just asked for until the unit says it is done, or nothing more comes.
    Returns "end", "abort", "silence" or "no start"."""
    t0 = time.time()
    rx.ended = rx.current = rx.last_packet = None
    while True:
        for m in midi.messages():
            rx.message(m)
        # a start or data packet of this region: the dump is running (the start packet itself can get lost)
        if rx.current is not None and rx.current.number == region:
            if rx.ended is not None and rx.ended[0] == region:
                return rx.ended[1]
            if time.time() - rx.last_packet > silence:
                return "silence"
        elif time.time() - t0 > start_timeout:
            return "no start"
        time.sleep(0.005)


def no_answer(rx, midi):
    rx.identified = False
    midi.send(IDENTITY_REQUEST)
    receive(rx, midi, 1.0)
    if rx.identified:
        return ("\nthe RS7000 answers on MIDI but does not start the dump: is the patched OS installed?"
                " (If it is, turn the unit off and on and try again.)")
    return ("\nno answer from the RS7000: check that the interface's output goes to its MIDI IN and its input comes"
            " from MIDI OUT A")


def dump_auto(rx, midi, passes=5):
    """Ask for every region, then again for what did not arrive."""
    heard = False
    for r in rx.regions.values():
        for attempt in range(passes):
            todo = r.missing()                  # with --verify nothing is in yet: the whole region
            if not todo:
                break
            for first, last in todo:
                midi.send(STOP_COMMAND)         # a dump may still be running; harmless if not
                receive(rx, midi, 0.3)
                midi.send(start_command(r.number, first, last))
                result = pump(rx, midi, r.number)
                if result == "no start" and not heard:
                    raise SystemExit(no_answer(rx, midi))
                heard = heard or result != "no start"
                if result in ("silence", "no start"):
                    print("\n%s: the data stopped; checking what is missing" % r.name)
                elif result == "abort":
                    print("\nthe dump was stopped")
                    return


def listen(rx, midi, regions, verify):
    """Receive a dump that is started at the console (mp / ms / mw)."""
    how = {1: "`mp` (first block 0, last block %X)" % (REGIONS[1][2] - 1),
           2: "`ms` (press Enter twice)", 3: "`mw` (press Enter twice)"}
    print("Listening.  On the unit's console type %s.  Ctrl-C ends." % ", then ".join(how[r] for r in regions))
    if any(r.count for r in rx.regions.values()) and not rx.complete():
        rx.report()
    while not (rx.complete() and (not verify or rx.ended)):
        for m in midi.messages():
            rx.message(m)
        if rx.ended and not rx.complete():
            rx.ended = None
            if len(regions) == 1:
                rx.report()
        time.sleep(0.005)


def cmd_decode(a):
    split = SysexSplitter()
    packets = []
    for path in a.files:
        with open(path, "rb") as f:
            packets += [p for p in split.feed(f.read()) if p[:4] == HEADER]
    regions = sorted({p[5] for p in packets if p[5] in REGIONS})
    if not regions:
        print("no RS7000 dump packets in the file(s)")
        return 4
    rx = Receiver(a.out, regions, a.verify, quiet=True)
    for p in packets:
        rx.message(p)
    rx.close()
    return rx.report()


# ==================================================================== serial console: protocol (RS7000, Motif ES, Motif)
ADDR_PROMPT = "Address ? : 0x"
WAVE_PROMPT = "Wave Address (SWP 32bit Address) ? : 0x"
MORE_PROMPT = "More? (Y/N) : "
# The idle prompt looks like  CNS> / CNS*>  (strings "CNS" "*" " " ">" in the OS);
# `probe` shows the real one.
DEFAULT_PROMPT_RE = r"CNS\S{0,2}\s*>\s*$"

MEM_LINE = re.compile(r"^([0-9A-F]{8}) ((?:[0-9A-F]{2} ){16})(.*)$")
WAVE_LINE = re.compile(r"^([0-9A-F]{8}) ((?:[0-9A-F]{4} ){8})")

# Per-unit defaults.  `--target` on the tools picks one.
#   rs7000: program flash 6 MB (CS0, incl. style ROM IC93), wave ROM 16 MB (0x400000 dwords).
#   es    : Motif ES.  The console, `db` and `wd` text formats are the same as the RS7000's
#           (checked in the 1.08 OS image), but `wd` reads a different chip: its read routine (ROM 0x28EDD4)
#           writes the 32-bit dword address to registers 0xB80848FC (high 16) / 0xB80848FE (low 16) and
#           stores every dword as [reg 0xB8085CFC, reg 0xB8085CFE].  By the same high-at-lower-offset
#           convention the first printed half-word is therefore the HIGH half -> default "hi_lo"
#           (inferred, not measured).  96 MB wave ROM = 0x1800000 dwords (size as given by the
#           user; not derivable from the OS image).  Program flash: the 1.08 OS ends at 0x3F5C01, so
#           0x400000 (4 MB) is the assumed size -- override with --length.
#   motif : original Motif 6/7/8 (V1.90 OS image `0638OS_.PGM`, "WSSx" firmware).  Same console (SCI0, SCBRR = 15,
#           so baud = Pphi/512 like the RS7000) and same `db` / `wd` text formats.  `wd` reads the wave ROM
#           with the RS7000's register protocol (address high/low -> +0x11C/+0x11E, length -> +0x19C/+0x19E,
#           command -> +0x21C, data from +0x29C/+0x29E, each dword stored [reg 0x29E, reg 0x29C]) but at base
#           0xB4000000 instead of 0xB80848xx -> low half first, `lo_hi`, like the RS7000.  The OS's own flash
#           address check accepts 0x000000-0x3FFFFF and 0xA0000000-0xA03FFFFF: 4 MB.  The wave ROM size is NOT
#           in the OS (the test screen names six wave ROMs IC-1..IC-6, the size of each is not shown), so there
#           is no default: `wave` needs --words, `wave-probe` helps to find it.
#   The Motif's two program flash chips (IC31, IC25) are interleaved on a 32-bit bus (the OS's flash table is
#   {0xA0000000, 0xA0000002}; the RS7000's is {0xA0000000, 0xA0200000}, i.e. consecutive), and its program mask
#   ROM IC101 is a 2 MB chip at 0x10000000 (CS4; dump it with `mem --area mask`, CPU address 0xB0000000).
TARGETS = {
    "rs7000": dict(half_order="lo_hi", wave_words=0x400000, mem_length=0x600000, out="dump",
                   mask_base=None, mask_length=None),
    "es":     dict(half_order="hi_lo", wave_words=0x1800000, mem_length=0x400000, out="dump_es",
                   mask_base=None, mask_length=None),
    "motif":  dict(half_order="lo_hi", wave_words=None,      mem_length=0x400000, out="dump_motif",
                   mask_base=0xB0000000, mask_length=0x200000),
}


def apply_target(a):
    """Fill in option values the user left unset from the chosen target."""
    t = TARGETS[getattr(a, "target", "rs7000")]
    mem_len = "mask_length" if getattr(a, "area", "flash") == "mask" else "mem_length"
    for name, key in (("half_order", "half_order"), ("words", "wave_words"),
                      ("length", mem_len), ("size", "mem_length"), ("out", "out")):
        if hasattr(a, name) and getattr(a, name) is None:
            setattr(a, name, t[key])
    return a


PAGE_BYTES = 256            # one db page
C_PAGE = PAGE_BYTES
WAVE_PAGE_WORDS = 128       # one wd page (256 half-words)


class PageError(Exception):
    pass


MORE_AT_LINE_START = re.compile(r"^More\? \(Y/N\) : ", re.M)


# ----------------------------------------------------------------- parsing
def ascii_ok(data: bytes, col: str) -> bool:
    """The ASCII column repeats the 16 bytes; use it as a per-line checksum."""
    col = col.rstrip("\r\n").ljust(16)[:16]
    for b, c in zip(data, col):
        want = chr(b) if 0x20 <= b <= 0x7E else " "
        if c != want:
            return False
    return True


def parse_mem_lines(text: str):
    """Yield (address, 16 bytes) for every internally consistent db line."""
    for raw in text.replace("\r", "\n").split("\n"):
        # a line may be preceded by echo / prompt residue: look for the address
        m = MEM_LINE.search(raw) if len(raw) >= 8 + 1 + 48 else None
        if not m:
            continue
        # anchor at the start of the 8-digit address (search() may start late)
        start = m.start()
        if start and re.match(r"[0-9A-F]", raw[start - 1]):
            continue
        try:
            data = bytes(int(x, 16) for x in m.group(2).split())
        except ValueError:
            continue
        if len(data) != 16 or not ascii_ok(data, m.group(3)):
            continue
        yield int(m.group(1), 16), data


def parse_wave_lines(text: str, half_order="lo_hi"):
    """Yield (word_address, [4 x u32]) for every well-formed wd line."""
    for raw in text.replace("\r", "\n").split("\n"):
        m = WAVE_LINE.search(raw)
        if not m:
            continue
        start = m.start()
        if start and re.match(r"[0-9A-F]", raw[start - 1]):
            continue
        h = [int(x, 16) for x in m.group(2).split()]
        if len(h) != 8:
            continue
        if half_order == "hi_lo":
            words = [(h[i] << 16) | h[i + 1] for i in range(0, 8, 2)]
        else:
            words = [(h[i + 1] << 16) | h[i] for i in range(0, 8, 2)]
        yield int(m.group(1), 16), words


def assemble_mem_page(text: str, start: int):
    """Return 256 bytes if the 16 expected lines are all present, else None."""
    got = {}
    for a, d in parse_mem_lines(text):
        got[a] = d
    out = bytearray()
    for i in range(16):
        a = (start + 16 * i) & 0xFFFFFFFF
        if a not in got:
            return None
        out += got[a]
    return bytes(out)


def assemble_wave_page(text: str, start_word: int, half_order="lo_hi"):
    """Return 128 words (list of u32) if all 32 expected lines are present."""
    got = {}
    for a, w in parse_wave_lines(text, half_order):
        got[a] = w
    out = []
    for i in range(32):
        a = start_word + 4 * i
        if a not in got:
            return None
        out += got[a]
    return out


# --------------------------------------------------------------- transport
NEED_PYSERIAL = "the serial port needs a Python library:  pip install pyserial"


def find_serial_port():
    try:
        from serial.tools import list_ports
    except ImportError:
        raise SystemExit(NEED_PYSERIAL)
    usb = [p.device for p in list_ports.comports() if p.vid is not None]
    if len(usb) != 1:
        raise SystemExit("say which serial port with --port; found %s" % (", ".join(usb) or "no USB serial port"))
    return usb[0]


class SerialLink:
    def __init__(self, port, baud):
        try:
            import serial
        except ImportError:
            raise SystemExit(NEED_PYSERIAL)
        self.s = serial.Serial(port, baudrate=baud, bytesize=8, parity="N",
                               stopbits=1, timeout=0.05, xonxoff=False,
                               rtscts=False, dsrdtr=False)

    def write(self, b: bytes):
        self.s.write(b)
        self.s.flush()

    def read(self) -> bytes:
        n = self.s.in_waiting
        return self.s.read(n if n else 1)

    def reset_input(self):
        self.s.reset_input_buffer()

    def close(self):
        self.s.close()


class Console:
    def __init__(self, link, char_delay=0.003, prompt_re=DEFAULT_PROMPT_RE,
                 raw_log=None, verbose=False, quiet=0.3):
        self.link = link
        self.char_delay = char_delay
        self.prompt_re = re.compile(prompt_re)
        self.buf = ""
        self.raw_log = raw_log          # open text file or None
        self.verbose = verbose
        self.prompt_misses = 0
        self.use_prompt = True
        self.quiet = quiet

    # -- output side
    def send(self, s: str):
        for ch in s:
            self.link.write(ch.encode("ascii"))
            if self.char_delay:
                time.sleep(self.char_delay)

    def _pull(self):
        b = self.link.read()
        if not b:
            return False
        t = b.decode("latin-1")
        self.buf += t.replace("\r", "")
        if self.raw_log:
            self.raw_log.write(t)
        if self.verbose:
            sys.stdout.write(t)
            sys.stdout.flush()
        return True

    def expect(self, needle, timeout=5.0):
        """Wait for a literal string (or compiled regex).  Returns the text
        up to and including the match; raises TimeoutError otherwise."""
        end = time.time() + timeout
        while True:
            if isinstance(needle, str):
                i = self.buf.find(needle)
                if i >= 0:
                    j = i + len(needle)
                    out, self.buf = self.buf[:j], self.buf[j:]
                    return out
            else:
                m = needle.search(self.buf)
                if m:
                    out, self.buf = self.buf[:m.end()], self.buf[m.end():]
                    return out
            if not self._pull() and time.time() > end:
                raise TimeoutError("waiting for %r; got tail %r" %
                                   (needle if isinstance(needle, str)
                                    else needle.pattern, self.buf[-120:]))

    def soft_prompt(self, timeout=0.5):
        """Wait briefly for the idle prompt; stop waiting if it never shows."""
        if not self.use_prompt:
            return
        try:
            self.expect(self.prompt_re, timeout)
            self.prompt_misses = 0
        except TimeoutError:
            self.prompt_misses += 1
            if self.prompt_misses >= 3:
                self.use_prompt = False

    def drain(self, quiet=0.2, limit=3.0):
        end_q = time.time() + quiet
        end = time.time() + limit
        while time.time() < end_q and time.time() < end:
            if self._pull():
                end_q = time.time() + quiet
        self.buf = ""

    def resync(self):
        """Get back to an idle prompt (abandon any half-finished command)."""
        self.send("n\r")        # answers a pending More? prompt, harmless otherwise
        self.drain(self.quiet)
        self.send("\r")
        self.drain(self.quiet)

    # -- commands
    def mem_session(self, addr, cmd="db"):
        self.buf = ""
        self.send(cmd + "\r")
        self.expect(ADDR_PROMPT, 5)
        self.send("%08X\r" % addr)

    def _scan_mem_page(self, addr):
        """Look for one complete, valid db page at the start of the buffer.
        Returns bytes, or None if more input is needed.  Raises PageError when the
        real More? prompt (which sits at the start of a line -- the same text inside
        a data line's ASCII column does not count) shows up before 16 valid lines."""
        buf = self.buf
        pos = 0
        data = bytearray()
        while len(data) < C_PAGE:
            nl = buf.find("\n", pos)
            if nl < 0:
                m = MORE_AT_LINE_START.match(buf[pos:])
                if m:                     # prompt has no newline after it
                    self.buf = buf[pos + m.end():]
                    raise PageError("More? prompt after only %d valid bytes" % len(data))
                return None
            line = buf[pos:nl]
            m = MORE_AT_LINE_START.match(line)
            if m:
                self.buf = buf[pos + m.end():]
                raise PageError("More? prompt after only %d valid bytes" % len(data))
            mm = MEM_LINE.match(line)
            if mm and int(mm.group(1), 16) == (addr + len(data)) & 0xFFFFFFFF:
                try:
                    d = bytes(int(x, 16) for x in mm.group(2).split())
                except ValueError:
                    d = b""
                if len(d) == 16 and ascii_ok(d, mm.group(3)):
                    data += d
            pos = nl + 1
        # all 256 bytes are in; now consume up to the real prompt
        m = MORE_AT_LINE_START.search(buf, pos)
        if not m:
            return None
        self.buf = buf[m.end():]
        return bytes(data)

    def mem_page(self, addr, timeout=10.0):
        end = time.time() + timeout
        while True:
            r = self._scan_mem_page(addr)
            if r is not None:
                return r
            if not self._pull() and time.time() > end:
                raise TimeoutError("page 0x%08X incomplete; tail %r" % (addr, self.buf[-120:]))

    def wave_page_text(self, word_addr, cmd="wd", prompt=WAVE_PROMPT,
                       timeout=10.0, half_order="lo_hi"):
        self.send(cmd + "\r")
        self.expect(prompt, 5)
        self.send("%08X\r" % word_addr)
        # collect until all 32 lines are present
        end = time.time() + timeout
        while True:
            page = assemble_wave_page(self.buf, word_addr, half_order)
            if page is not None:
                text, self.buf = self.buf, ""
                return text
            if not self._pull():
                if self.prompt_re.search(self.buf):
                    raise PageError("wave page %08X: idle prompt before 32 valid lines" % word_addr)
                if time.time() > end:
                    raise TimeoutError("wave page %08X incomplete; tail %r" %
                                       (word_addr, self.buf[-120:]))


# ==================================================================== serial console: dump commands
SCAN_BAUDS = [38400, 39062, 31250, 57600, 19200, 9600, 115200]


def open_console(a, link=None):
    link = link or SerialLink(a.port or find_serial_port(), a.baud)
    if a.raw_log:
        os.makedirs(os.path.dirname(os.path.abspath(a.raw_log)), exist_ok=True)     # e.g. --raw-log wave/wave.log
    log = open(a.raw_log, "a", encoding="latin-1") if a.raw_log else None
    return Console(link, char_delay=a.char_delay, prompt_re=a.prompt_re,
                     raw_log=log, verbose=a.verbose, quiet=a.quiet)


# ------------------------------------------------------------------ probe
def cmd_probe(a):
    bauds = SCAN_BAUDS if a.scan else [a.baud]
    for baud in bauds:
        a.baud = baud
        print("== %d baud" % baud)
        try:
            con = open_console(a)
        except Exception as e:
            print("cannot open port:", e)
            return 1
        con.link.reset_input() if hasattr(con.link, "reset_input") else None
        con.send("\r")
        time.sleep(0.5)
        con.send("?\r")
        t_end = time.time() + 3.0
        while time.time() < t_end:
            con._pull()
        txt = con.buf
        printable = sum(1 for ch in txt if 32 <= ord(ch) < 127 or ch in "\r\n")
        ok = "CONSOLE FUNCTIONS" in txt or "Waveform List" in txt
        print("received %d chars, %d%% printable%s" %
              (len(txt), 100 * printable // max(1, len(txt)),
               "  <-- CONSOLE MENU SEEN" if ok else ""))
        print(txt[-600:] if txt else "(nothing)")
        con.link.close()
        if ok:
            print("\nUse:  --baud %d" % baud)
            return 0
    if a.target == "motif":
        print("No menu seen.  Check: 3.3 V adapter TX -> the CPU's RxD0 pin, RX <- TxD0, common GND, power on, "
              "and that the unit has finished booting (see README, \"Original Motif\").")
    else:
        print("No menu seen.  Check: 3.3 V adapter TX->CN23 pin3, RX<-pin2, GND, "
              "R148/R149 fitted or bridged, power on.")
    return 2


# -------------------------------------------------------------------- mem
def load_progress(path, key, restart):
    if restart or not os.path.exists(path):
        return {key: 0}
    with open(path) as f:
        d = json.load(f)
    d.setdefault(key, 0)
    return d


def save_progress(path, d):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
    os.replace(tmp, path)


def cmd_mem(a, link=None):
    os.makedirs(a.out, exist_ok=True)
    if a.area == "mask":
        mb = TARGETS[a.target]["mask_base"]
        if mb is None:
            print("--area mask exists only for --target motif (IC101).  RS7000: the style ROM IC93 is part of the 6 MB flash dump.")
            return 1
        a.base = mb
        out_path = os.path.join(a.out, "mask_rom_%08X.bin" % a.start)
    else:
        out_path = os.path.join(a.out, getattr(a, "name", None) or "cs0_flash_%08X.bin" % a.start)
    if a.start % PAGE_BYTES or a.length % PAGE_BYTES:
        print("start and length must be multiples of 0x100"); return 1
    prog_path = out_path + ".progress.json"
    npages = a.length // PAGE_BYTES
    prog = load_progress(prog_path, "next_page", a.restart or not os.path.exists(out_path))
    page = prog["next_page"]
    if not os.path.exists(out_path):
        with open(out_path, "wb") as f:
            f.truncate(a.length)
    con = open_console(a, link)
    # leave any half-finished command (e.g. a "More?" prompt from an interrupted run)
    con.resync()
    print("dumping %d pages (0x%X bytes) from CPU address 0x%08X -> %s, resuming at page %d"
          % (npages, a.length, a.base + a.start, out_path, page))
    t0 = time.time(); done0 = page; retries = 0; sess_fails = 0
    f = open(out_path, "r+b")
    try:
        while page < npages:
            addr = a.base + a.start + page * PAGE_BYTES
            try:
                con.mem_session(addr)
            except TimeoutError as e:
                sess_fails += 1; retries += 1
                print("\n! cannot start db session: %s" % e)
                if sess_fails > a.max_retries:
                    print("giving up; progress saved, rerun to resume"); return 3
                con.resync()
                continue
            sess_fails = 0
            fails = 0
            while page < npages:
                addr = a.base + a.start + page * PAGE_BYTES
                try:
                    data = con.mem_page(addr, a.timeout)
                except (TimeoutError, PageError) as e:
                    data = None; print("\n! %s" % e)
                if data is None:
                    fails += 1; retries += 1
                    print("\n! page %d (0x%08X) failed validation (%d)" % (page, addr, fails))
                    if fails > a.max_retries:
                        print("giving up; progress saved, rerun to resume"); return 3
                    con.resync()
                    break                       # restart a db session at the same page
                fails = 0
                f.seek(page * PAGE_BYTES); f.write(data)
                page += 1
                if page % 64 == 0:
                    f.flush(); prog["next_page"] = page; save_progress(prog_path, prog)
                    el = time.time() - t0; rate = (page - done0) / max(el, 1)
                    eta = (npages - page) / max(rate, 1e-9)
                    print("\r%5.1f%%  page %d/%d  %.1f pages/s  ETA %d:%02d  retries %d   "
                          % (100.0 * page / npages, page, npages, rate,
                             eta // 3600, eta % 3600 // 60, retries), end="", flush=True)
                if page < npages:
                    con.send("y\r")
                else:
                    con.send("n\r")
    except KeyboardInterrupt:
        print("\ninterrupted; progress saved")
    finally:
        f.flush(); f.close()
        prog["next_page"] = page; save_progress(prog_path, prog)
    print("\nmem dump %s (%d/%d pages)" % ("complete" if page >= npages else "incomplete", page, npages))
    return 0 if page >= npages else 4


# ------------------------------------------------------------------- wave
def need_words(a):
    """The wave ROM size is not known for every target (--target motif); refuse to guess."""
    if a.words is None:
        print("The wave ROM size of --target %s is not known: pass --words N (32-bit words = chip bytes in total / 4;\n"
              "e.g. 0x1800000 for 96 MB).  `wave-probe` shows where the ROM seems to end." % a.target)
        return False
    return True


def cmd_wave(a, link=None):
    if not need_words(a):
        return 2
    os.makedirs(a.out, exist_ok=True)
    npages = (a.words + WAVE_PAGE_WORDS - 1) // WAVE_PAGE_WORDS
    out_path = os.path.join(a.out, "wave_words_%s.bin" % a.half_order)
    prog_path = out_path + ".progress.json"
    prog = load_progress(prog_path, "next_page", a.restart or not os.path.exists(out_path))
    page = prog["next_page"]
    if not os.path.exists(out_path):
        with open(out_path, "wb") as f:
            f.truncate(a.words * 4)
    con = open_console(a, link)
    print("dumping %d words (%d pages) with `%s` -> %s, resuming at page %d"
          % (a.words, npages, a.cmd, out_path, page))
    t0 = time.time(); done0 = page; retries = 0
    f = open(out_path, "r+b")
    try:
        while page < npages:
            w0 = a.first_word + page * WAVE_PAGE_WORDS
            ok = False
            for attempt in range(a.max_retries + 1):
                try:
                    txt = con.wave_page_text(w0, a.cmd, a.wave_prompt, a.timeout, a.half_order)
                    words = assemble_wave_page(txt, w0, a.half_order)
                except (TimeoutError, PageError) as e:
                    words = None; print("\n! %s" % e)
                if words is not None:
                    ok = True; break
                retries += 1; con.resync()
            if not ok:
                print("\npage %d (word 0x%06X) failed %d times; progress saved" %
                      (page, w0, a.max_retries + 1)); return 3
            f.seek(page * WAVE_PAGE_WORDS * 4)
            f.write(b"".join(w.to_bytes(4, "big") for w in words))
            page += 1
            if page % 32 == 0:
                f.flush(); prog["next_page"] = page; save_progress(prog_path, prog)
                el = time.time() - t0; rate = (page - done0) / max(el, 1)
                eta = (npages - page) / max(rate, 1e-9)
                print("\r%5.1f%%  page %d/%d  %.2f pages/s  ETA %d:%02d  retries %d   "
                      % (100.0 * page / npages, page, npages, rate,
                         eta // 3600, eta % 3600 // 60, retries), end="", flush=True)
    except KeyboardInterrupt:
        print("\ninterrupted; progress saved")
    finally:
        f.flush(); f.close()
        prog["next_page"] = page; save_progress(prog_path, prog)
    print("\nwave dump %s (%d/%d pages)" % ("complete" if page >= npages else "incomplete", page, npages))
    return 0 if page >= npages else 4


def cmd_wave_probe(a, link=None):
    """Read one wd page at word address 0 and at 2^k (k = --min-bits .. --max-bits) and say what each looks like.

    Wave ROM that is not fitted / past the end typically reads blank (all 0000 or FFFF) or wraps around and
    repeats an earlier page.  The hardware decides; this only reports, so look at the table yourself:
    the size is the first power of two where the pages stop being real data (or start repeating page 0)."""
    con = open_console(a, link)
    con.resync()

    def page(w0):
        for attempt in range(a.max_retries + 1):
            try:
                txt = con.wave_page_text(w0, a.cmd, a.wave_prompt, a.timeout, a.half_order)
                words = assemble_wave_page(txt, w0, a.half_order)
                if words is not None:
                    return words
            except (TimeoutError, PageError) as e:
                print("! %s" % e)
            con.resync()
        return None

    base = page(a.first_word)
    if base is None:
        print("cannot read page 0"); return 3
    print("page at word 0x%08X: %s ..." % (a.first_word, " ".join("%08X" % w for w in base[:4])))
    print("%-12s %-12s  %s" % ("word addr", "byte addr", "first dwords / verdict"))
    for k in range(a.min_bits, a.max_bits + 1):
        w0 = 1 << k
        words = page(w0)
        if words is None:
            print("0x%08X   0x%08X   UNREADABLE" % (w0, w0 * 4)); continue
        if words == base:
            verdict = "SAME AS PAGE 0 (wrap-around?)"
        elif all(w == 0 for w in words):
            verdict = "all 0"
        elif all(w == 0xFFFFFFFF for w in words):
            verdict = "all FFFFFFFF (blank / not fitted?)"
        elif len(set(words)) == 1:
            verdict = "constant %08X" % words[0]
        else:
            verdict = "data"
        print("0x%08X   0x%08X   %s  %s" % (w0, w0 * 4, " ".join("%08X" % w for w in words[:4]), verdict))
    return 0


def cmd_verify(a, link=None):
    """Re-read N random pages (or all, --samples 0) and compare with an existing dump.

    Like `mem` and `wave`, every page is retried (with a resync) when the console glitches, and a page that
    differs from the file is re-read before it is counted as a mismatch, so one noisy line does not abort
    a multi-hour run or create a false mismatch.  Use --start-page N to continue an interrupted run."""
    con = open_console(a, link)
    with open(a.file, "rb") as f:
        img = f.read()
    con.resync()                                    # leave any half-finished command
    if a.kind == "mem":
        unit = PAGE_BYTES
    else:
        unit = WAVE_PAGE_WORDS * 4
    total = len(img) // unit
    if total == 0:
        print("%s is smaller than one page (%d bytes)" % (a.file, unit)); return 1
    if len(img) % unit:
        print("note: %d trailing bytes in %s are not a whole page and are not checked" % (len(img) % unit, a.file))
    pages = list(range(total)) if a.samples == 0 else sorted(random.sample(range(total), min(a.samples, total)))
    pages = [p for p in pages if p >= a.start_page]

    def read_page(p):
        """one page as bytes, or None after max_retries failed attempts"""
        for attempt in range(a.max_retries + 1):
            try:
                if a.kind == "mem":
                    addr = a.base + a.start + p * PAGE_BYTES
                    con.mem_session(addr)
                    data = con.mem_page(addr, a.timeout)
                    con.send("n\r"); con.drain(0.2)
                    return data
                w0 = a.first_word + p * WAVE_PAGE_WORDS
                txt = con.wave_page_text(w0, a.cmd, a.wave_prompt, a.timeout, a.half_order)
                words = assemble_wave_page(txt, w0, a.half_order)
                if words is not None:
                    return b"".join(w.to_bytes(4, "big") for w in words)
            except (TimeoutError, PageError) as e:
                print("\n! page %d: %s" % (p, e))
            con.resync()
        return None

    bad = unreadable = rereads = 0
    t0 = time.time()
    try:
        for n, p in enumerate(pages):
            ref = img[p * unit:(p + 1) * unit]
            data = read_page(p)
            if data is not None and data != ref:
                for _ in range(2):                  # a real difference repeats; line noise does not
                    again = read_page(p)
                    if again == ref:
                        data = again; rereads += 1; break
                    if again is not None:
                        data = again
            where = ("addr 0x%08X" % (a.base + a.start + p * unit)) if a.kind == "mem" else ("word 0x%06X" % (a.first_word + p * WAVE_PAGE_WORDS))
            if data is None:
                unreadable += 1; print("\nUNREADABLE page %d (%s)" % (p, where))
            elif data != ref:
                bad += 1; print("\nMISMATCH page %d (%s)" % (p, where))
            if (n + 1) % 32 == 0 or n + 1 == len(pages):
                el = time.time() - t0; rate = (n + 1) / max(el, 1e-9)
                eta = (len(pages) - n - 1) / max(rate, 1e-9)
                print("\r%5.1f%%  page %d  %.2f pages/s  ETA %d:%02d  mismatches %d  unreadable %d   "
                      % (100.0 * (n + 1) / len(pages), p, rate, eta // 3600, eta % 3600 // 60, bad, unreadable),
                      end="", flush=True)
    except KeyboardInterrupt:
        print("\ninterrupted at page %d; continue with --start-page %d" % (p, p))
        return 4
    print("\nverified %d pages, %d mismatches, %d unreadable (%d noisy reads fixed by re-reading)"
          % (len(pages), bad, unreadable, rereads))
    return 0 if bad == 0 and unreadable == 0 else 5


# ==================================================================== offline tools for serial dumps
def sha(b):
    return hashlib.sha256(b).hexdigest()


def cmd_mem_log(a):
    size = a.size
    img = bytearray(b"\xff" * size)
    have = bytearray(size // 16)
    conflicts = 0
    for path in a.logs:
        with open(path, "r", encoding="latin-1") as f:
            text = f.read()
        for addr, data in parse_mem_lines(text):
            off = (addr & 0x1FFFFFFF) - a.start
            if not 0 <= off < size:
                continue
            if have[off // 16] and img[off:off + 16] != data:
                conflicts += 1
            img[off:off + 16] = data
            have[off // 16] = 1
    missing = [i for i, h in enumerate(have) if not h]
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(img)
    print("lines placed: %d / %d   conflicts between duplicate lines: %d"
          % (len(have) - len(missing), len(have), conflicts))
    if missing:
        runs = []
        s = p = missing[0]
        for i in missing[1:]:
            if i != p + 1:
                runs.append((s, p)); s = i
            p = i
        runs.append((s, p))
        print("MISSING %d lines in %d range(s); first ones:" % (len(missing), len(runs)))
        for s, p in runs[:10]:
            print("  0x%08X - 0x%08X" % (a.start + s * 16, a.start + p * 16 + 15))
    print("wrote", a.out, "sha256", sha(bytes(img)))
    return 0 if not missing and not conflicts else 1


def cmd_wave_log(a):
    nwords = a.words
    img = bytearray(nwords * 4)
    have = bytearray(nwords // 4)
    conflicts = 0
    for path in a.logs:
        with open(path, "r", encoding="latin-1") as f:
            text = f.read()
        for waddr, words in parse_wave_lines(text, a.half_order):
            w = waddr - a.first_word
            if not 0 <= w < nwords:
                continue
            b = b"".join(x.to_bytes(4, "big") for x in words)
            if have[w // 4] and img[w * 4:w * 4 + 16] != b:
                conflicts += 1
            img[w * 4:w * 4 + 16] = b
            have[w // 4] = 1
    missing = [i for i, h in enumerate(have) if not h]
    with open(a.out, "wb") as f:
        f.write(img)
    print("lines placed: %d / %d  conflicts: %d" % (len(have) - len(missing), len(have), conflicts))
    if missing:
        print("MISSING %d lines; first word addresses:" % len(missing),
              [hex(a.first_word + i * 4) for i in missing[:10]])
    print("wrote", a.out, "sha256", sha(bytes(img)))
    return 0 if not missing and not conflicts else 1


def image_start(a):
    """CPU-physical address of byte 0 of the file: --start, else taken from a
    cs0_flash_XXXXXXXX.bin file name, else 0."""
    if a.start is not None:
        return a.start
    m = re.search(r"cs0_flash_([0-9A-Fa-f]{8})\.bin", os.path.basename(a.flash))
    return int(m.group(1), 16) if m else 0


def cmd_carve(a):
    d = open(a.flash, "rb").read()
    base = image_start(a)
    print("image starts at CPU address 0x%06X, %d bytes" % (base, len(d)))
    os.makedirs(a.out, exist_ok=True)
    if a.target == "motif":
        return carve_motif(a, d, base)
    if a.target == "es":
        # ES program flash: chip split unknown, keep it whole.  Sanity: version string at 0x20000.
        ver = d[0x20000 - base:0x20008 - base] if base <= 0x20000 else b""
        with open(os.path.join(a.out, "es_program.bin"), "wb") as f:
            f.write(d)
        print("es_program.bin      sha256 %s  version string at 0x20000: %r" % (sha(d), ver))
        return 0
    # Schematic: ROM1/IC37 = 0x000000, ROM2/IC79 = 0x200000, ROM3 = 0x400000.
    # ROM3 = style mask ROM IC93 (fitted on the user's unit; the schematic's
    # "not mounted" note on IC93 / IC43-flash alternative does not apply to it).
    parts = [("ic37_program1.bin", 0x000000), ("ic79_program2.bin", 0x200000),
             ("ic93_style.bin", 0x400000)]
    rc = 0
    prog = []
    for name, off in parts:
        lo = off - base
        chunk = d[lo:lo + 0x200000] if lo >= 0 else b""
        if len(chunk) < 0x200000:
            print("%s: not fully in this dump (%d of 2097152 bytes), skipped" % (name, len(chunk))); continue
        flag = " (ALL 0xFF - erased/unmapped?)" if chunk.count(0xFF) == len(chunk) else ""
        if name == "ic93_style.bin":
            sig = style_signature(chunk)
            flag += "  OS signature %s (sum 0x%04X, want 0xAA55)" % ("OK" if sig == 0xAA55 else "FAILED", sig)
            if sig != 0xAA55:
                rc = 1
        with open(os.path.join(a.out, name), "wb") as f:
            f.write(chunk)
        print("%-20s sha256 %s%s" % (name, sha(chunk), flag))
        if name != "ic93_style.bin":
            prog.append(chunk)
    if len(prog) == 2:                       # IC37 + IC79 = the 4 MB program flash, in CPU address order
        merged = prog[0] + prog[1]
        with open(os.path.join(a.out, "rs7000_program_merged.bin"), "wb") as f:
            f.write(merged)
        print("%-20s sha256 %s  (IC37 + IC79)" % ("rs7000_program_merged.bin", sha(merged)))
    if rc:
        print("\nStyle ROM signature failed: re-read IC93 (compare two dumps) before trusting it.")
    return rc


def lanes(d, endian):
    """Split a 32-bit-bus image into its two 16-bit chip lanes: (bytes 0-1 of every dword, bytes 2-3).
    endian 'big' keeps the byte order of the dump inside each half-word, 'little' swaps it."""
    n = len(d) // 4
    first, second = bytearray(n * 2), bytearray(n * 2)
    a, b = (0, 1) if endian == "big" else (1, 0)
    first[0::2], first[1::2] = d[a::4][:n], d[b::4][:n]
    second[0::2], second[1::2] = d[2 + a::4][:n], d[2 + b::4][:n]
    return bytes(first), bytes(second)


def carve_motif(a, d, base):
    """Original Motif.  Program flash = IC31 + IC25, 2 MB each, interleaved by 16-bit halves on the 32-bit bus
    (the OS's flash table is {0xA0000000, 0xA0000002}); IC31 = bytes 0-1 of every dword, IC25 = bytes 2-3
    (assumed from the table order = the test screen's label order; --swap-chips if a chip read says otherwise).
    Program mask ROM IC101 = 2 MB, a separate dump (mask_rom_*.bin) with the OS's own 0xAA55 signature."""
    rc = 0
    if a.mask or os.path.basename(a.flash).startswith("mask_rom_"):
        if len(d) < 0x200000:
            print("IC101 needs 2 MB (0x200000 bytes); this file has %d" % len(d)); return 2
        chunk = d[:0x200000]
        sig = style_signature(chunk)
        print("ic101_mask.bin       sha256 %s  OS signature %s (sum 0x%04X, want 0xAA55)"
              % (sha(chunk), "OK" if sig == 0xAA55 else "FAILED", sig))
        with open(os.path.join(a.out, "ic101_mask.bin"), "wb") as f:
            f.write(chunk)
        if sig != 0xAA55:
            print("\nIC101 signature failed: re-read it (compare two dumps) before trusting it."); rc = 1
        return rc
    if base != 0 or len(d) < 0x400000:
        print("the program flash needs the full 4 MB from CPU address 0 (cs0_flash_00000000.bin); got %d bytes at 0x%X"
              % (len(d), base)); return 2
    d = d[:0x400000]
    c31, c25 = lanes(d, a.chip_endian)
    if a.swap_chips:
        c31, c25 = c25, c31
    for name, data in (("ic31_program.bin", c31), ("ic25_program.bin", c25), ("motif_program_merged.bin", d)):
        with open(os.path.join(a.out, name), "wb") as f:
            f.write(data)
        print("%-24s %7d bytes  sha256 %s" % (name, len(data), sha(data)))
    print("version string at 0x20000: %r" % d[0x20000:0x20008])
    print("merged = the CPU's view of the 4 MB window; ic31 / ic25 = its two interleaved 16-bit chips (assignment assumed).")
    return rc


def cmd_split_wave(a):
    d = open(a.wave, "rb").read()          # u32 big-endian words as dumped
    n = len(d) // 4
    lo = bytearray(n * 2); hi = bytearray(n * 2)
    for i in range(n):
        w = int.from_bytes(d[i * 4:i * 4 + 4], "big")
        l, h = w & 0xFFFF, w >> 16
        lo[2 * i:2 * i + 2] = l.to_bytes(2, a.chip_endian)
        hi[2 * i:2 * i + 2] = h.to_bytes(2, a.chip_endian)
    first, second = (hi, lo) if a.swap else (lo, hi)
    os.makedirs(a.out, exist_ok=True)
    names = ((a.target + "_wave_lo16.bin", a.target + "_wave_hi16.bin") if a.target in ("es", "motif")
             else ("ic65_wave_l.bin", "ic68_wave_h.bin"))      # ES / Motif chip layout unknown: just the two halves
    for name, data in zip(names, (first, second)):
        with open(os.path.join(a.out, name), "wb") as f:
            f.write(data)
        print("%-16s %d bytes sha256 %s" % (name, len(data), sha(bytes(data))))
    print("NOTE: L=low half / H=high half and the chip byte order are assumptions; "
          "compare against a T76 read of IC65/IC68 and use --swap / --chip-endian / "
          "--half-order to match.")
    return 0


def pgm_segments_es(d):
    """Motif ES `MOTIF2 OS File` and original Motif `WSSx OS File`: entries of [8 bytes][u32 dest][u32 size] from 0x80 until
    dest == 0xFFFFFFFF; the data of all entries is the end of the file, back to back."""
    segs, o = [], 0x80
    while o + 16 <= len(d):
        dst, ln = int.from_bytes(d[o + 8:o + 12], "big"), int.from_bytes(d[o + 12:o + 16], "big")
        if dst == 0xFFFFFFFF or ln == 0:
            break
        segs.append((dst, ln)); o += 16
    return segs


def pgm_flash_es(path):
    d = open(path, "rb").read()
    segs = pgm_segments_es(d)
    off = len(d) - sum(ln for _, ln in segs)
    img = bytearray(b"\xff" * 0x400000)
    for dst, ln in segs:
        img[dst:dst + ln] = d[off:off + ln]; off += ln
    return bytes(img), segs


def pgm_flash(path):
    d = open(path, "rb").read()
    img = bytearray(b"\xff" * 0x400000)
    segs = [(0x00020000, 0x1E0000), (0x00200000, 0x1946C6)]
    off = 0x680
    for dst, ln in segs:
        img[dst:dst + ln] = d[off:off + ln]; off += ln
    return bytes(img), segs


def cmd_check_update(a):
    dump = open(a.flash, "rb").read()
    ref, segs = (pgm_flash_es if a.target in ("es", "motif") else pgm_flash)(a.pgm)
    ok = True
    for dst, ln in segs:
        d = dump[dst:dst + ln]; r = ref[dst:dst + ln]
        diff = [i for i in range(0, min(len(d), len(r)), 4096)
                if d[i:i + 4096] != r[i:i + 4096]]
        print("segment 0x%06X-0x%06X: %s" % (dst, dst + ln - 1,
              "IDENTICAL" if d == r else "%d of %d 4 KB blocks differ" %
              (len(diff), (ln + 4095) // 4096)))
        if d != r:
            ok = False
            n = next(i for i in range(min(len(d), len(r))) if d[i] != r[i])
            print("   first difference at 0x%06X: dump %02X, updater %02X" % (dst + n, d[n], r[n]))
    print("\nIf these are identical the capture path (addresses, byte order, validation) is "
          "proven for the program ROMs." if ok else
          "\nDifferences can mean a different OS version in your unit (check the version "
          "string at 0x20000) or a capture problem (look for the pattern of the differing blocks).")
    return 0 if ok else 1


def cmd_analyze_wave(a):
    d = open(a.wave, "rb").read()
    n = min(len(d) // 4, a.words)
    def roughness(samples):
        s = 0
        for x, y in zip(samples, samples[1:]):
            s += abs(x - y)
        return s / max(1, len(samples) - 1)
    best = []
    start = a.skip_words
    words = [int.from_bytes(d[(start + i) * 4:(start + i) * 4 + 4], "big") for i in range(n)]
    for half in ("L,H", "H,L"):
        for order in ("be", "le"):
            seq = []
            for w in words:
                l, h = w & 0xFFFF, w >> 16
                pair = (l, h) if half == "L,H" else (h, l)
                for v in pair:
                    if order == "le":
                        v = ((v & 0xFF) << 8) | (v >> 8)
                    seq.append(v - 0x10000 if v & 0x8000 else v)
            best.append((roughness(seq), half, order))
    best.sort()
    print("mean |sample[i+1]-sample[i]| (smaller = smoother audio):")
    for r, half, order in best:
        print("  stream %s, 16-bit %s: %.1f" % (half, order, r))
    print("Only meaningful on a region that holds 16-bit PCM; try --skip-words at a few offsets.")
    return 0


# ==================================================================== the everyday commands
OUT = "roms"
PGM_NAME = "0532OS_.PGM"                    # Yamaha's V1.22 updater file
MERGED = "rs7000_program_merged.bin"
# what `serial` reads with `db`: region number -> (start, length).  Region 3, the wave ROM, is read with `wd`.
SERIAL_MEM = {1: (0x000000, 0x20000), 2: (0x400000, 0x200000)}
SERIAL_TIME = {1: "about 3 minutes", 2: "about 50 minutes", 3: "5 to 6 hours"}


def state(out, number):
    """"missing", "wrong size", "incomplete" or "complete": one of the three ROM files."""
    fname, blocks = REGIONS[number][1], REGIONS[number][2]
    path = os.path.join(out, fname)
    if not os.path.exists(path):
        return "missing"
    size = blocks * BLOCK
    if os.path.getsize(path) != size:
        return "wrong size"
    if os.path.exists(path + ".midimap"):                  # a MIDI dump: one byte per block
        with open(path + ".midimap", "rb") as f:
            if 0 in f.read():
                return "incomplete"
    if os.path.exists(path + ".progress.json"):            # a serial dump: the next page to read
        page = WAVE_PAGE_WORDS * 4 if number == 3 else PAGE_BYTES
        if load_progress(path + ".progress.json", "next_page", False)["next_page"] * page < size:
            return "incomplete"
    return "complete"


def already_good(out, number):
    if state(out, number) != "complete":
        return False
    with open(os.path.join(out, REGIONS[number][1]), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest() in KNOWN_SHA256.get(number, ())


def wanted(a):
    return [1, 2, 3] if a.what == "all" else [BY_NAME[a.what]]


def to_do(a):
    """The regions still to be read; says which are there already."""
    todo = []
    for r in wanted(a):
        if not a.verify and already_good(a.out, r):
            print("%s: already dumped and verified (%s)" % (REGIONS[r][0], os.path.join(a.out, REGIONS[r][1])))
        else:
            todo.append(r)
    return todo


def find_pgm(a):
    for path in ([a.pgm] if a.pgm else [PGM_NAME, os.path.join(os.path.dirname(os.path.abspath(__file__)), PGM_NAME)]):
        if os.path.isfile(path):
            return path
    return None


def cmd_build(a):
    """RTOS dump + Yamaha's updater file = the 4 MB program flash."""
    if state(a.out, 1) != "complete":
        print("build needs a complete %s: dump it first" % os.path.join(a.out, REGIONS[1][1]))
        return 4
    pgm = find_pgm(a)
    if not pgm:
        print("build needs Yamaha's original %s: put it in this folder, or give --pgm FILE" % PGM_NAME)
        return 2
    with open(pgm, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != ORIGINAL_SHA256:
            print("%s is not Yamaha's original V1.22 updater file (do not use the patched one)" % pgm)
            return 2
    img = bytearray(pgm_flash(pgm)[0])
    with open(os.path.join(a.out, REGIONS[1][1]), "rb") as f:
        rtos = f.read()
    img[:len(rtos)] = rtos
    path = os.path.join(a.out, MERGED)
    with open(path, "wb") as f:
        f.write(img)
    print("program ROM -> %s (RTOS dump + %s)" % (path, os.path.basename(pgm)))
    return 0


def finish(a, code):
    """After `midi` / `serial`: make the program ROM, or say how."""
    if code:
        return code
    if 1 in wanted(a):
        if find_pgm(a):
            return cmd_build(a)
        print("\nLast step, for the program ROM: put Yamaha's original %s in this folder and run\n"
              "    python3 rs7kdump.py build%s" % (PGM_NAME, "" if a.out == OUT else " --out " + a.out))
    return 0


def cmd_patch(a):
    if os.path.exists(a.output) and os.path.samefile(a.output, a.original):
        print("the output must not be the original file"); return 1
    try:
        with open(a.original, "rb") as f:
            out = patch(f.read())
    except (OSError, ValueError) as e:
        print(e); return 1
    os.makedirs(os.path.dirname(os.path.abspath(a.output)), exist_ok=True)
    with open(a.output, "wb") as f:
        f.write(out)
    print("wrote %s (%d bytes, sha256 %s)\n" % (a.output, len(out), hashlib.sha256(out).hexdigest()))
    print("Next: copy it to a SmartMedia card, turn the RS7000 on holding [REC] + [STOP], press [ENTER], wait for\n"
          "\"Completed. Reboot RS7000.\", restart it, connect MIDI both ways and run:  python3 rs7kdump.py midi")
    return 0


def cmd_midi(a, midi=None):
    todo = to_do(a)
    code = 0
    if todo:
        midi = midi or MidiPorts(a.midi_in, a.midi_out, a.listen)
        rx = Receiver(a.out, todo, a.verify)
        try:
            if a.listen:
                listen(rx, midi, todo, a.verify)
            else:
                dump_auto(rx, midi)
        except KeyboardInterrupt:
            print("\ninterrupted; what arrived is saved, run the same command to continue")
            if not a.listen:
                midi.send(STOP_COMMAND)
        finally:
            rx.close()
        code = rx.report()
    return finish(a, code)


def open_unit(a, port):
    """The serial link to the console, at --baud or at the first speed where the menu answers."""
    for baud in ([a.baud] if a.baud else SCAN_BAUDS):
        link = SerialLink(port, baud)
        con = Console(link, char_delay=a.char_delay, quiet=a.quiet)
        link.reset_input()
        con.resync()
        con.send("?\r")
        end = time.time() + 3.0
        while time.time() < end and "CONSOLE FUNCTIONS" not in con.buf:
            con._pull()
        if "CONSOLE FUNCTIONS" in con.buf:
            con.drain()
            print("RS7000 found on %s at %d baud" % (port, baud))
            return link
        link.close()
    raise SystemExit("no answer on %s.  Check: unit on and booted; adapter TX -> CN23 pin 3, RX -> pin 2, GND -> pin 4;\n"
                     "3.3 V adapter; R148 / R149 fitted or bridged; no other program using the port." % port)


def cmd_serial(a, link=None):
    todo = to_do(a)
    if todo and link is None:
        link = open_unit(a, a.port or find_serial_port())
    code = 0
    for number in todo:
        name, fname = REGIONS[number][0], REGIONS[number][1]
        path = os.path.join(a.out, fname)
        o = argparse.Namespace(**vars(a))
        o.base, o.start, o.first_word, o.cmd, o.wave_prompt = 0xA0000000, 0, 0, "wd", WAVE_PROMPT
        o.half_order, o.name = "lo_hi", fname
        o.area, o.target = "flash", "rs7000"
        if number in SERIAL_MEM:
            o.start, o.length = SERIAL_MEM[number]
        else:
            o.words = REGIONS[3][2] * BLOCK // 4
        if a.verify:
            if state(a.out, number) != "complete":
                print("%s: nothing complete to verify, dump it first (without --verify)" % name); code = code or 4
                continue
            o.kind, o.file = ("mem" if number in SERIAL_MEM else "wave"), path
            o.samples, o.start_page = 0, 0
            print("\n%s: reading it a second time (%s)" % (name, SERIAL_TIME[number]))
            rc = cmd_verify(o, link)
        else:
            print("\n%s: %s" % (name, SERIAL_TIME[number]))
            o.restart = a.restart
            if os.path.exists(path + ".midimap"):          # left by a MIDI dump: read it all again
                os.remove(path + ".midimap")
                o.restart = True
            rc = cmd_mem(o, link) if number in SERIAL_MEM else cmd_wave(o, link)
        if rc:
            return rc                                      # it has said why, and that progress is saved
        if not check_file(number, path):
            code = code or 6
    return finish(a, code)


def cmd_check(a):
    code, found = 0, False
    for number, (name, fname, _, _) in REGIONS.items():
        s = state(a.out, number)
        if s == "missing":
            continue
        found = True
        path = os.path.join(a.out, fname)
        print("\n%s: %s" % (name, path))
        if s == "wrong size":
            print("    wrong size: %d bytes, not %d" % (os.path.getsize(path), REGIONS[number][2] * BLOCK))
            code = code or 6
        elif s == "incomplete":
            print("    incomplete: run the same dump command again")
            code = code or 4
        elif not check_file(number, path):
            code = code or 6
    if not found:
        print("no dump files in %s" % a.out)
        return 4
    return code


def cmd_ports(a):
    try:
        import mido
        inputs, outputs = midi_names(mido)
        print("MIDI inputs:\n  " + ("\n  ".join(inputs) or "(none)"))
        print("MIDI outputs:\n  " + ("\n  ".join(outputs) or "(none)"))
    except ImportError:
        print(NEED_MIDO)
    except SystemExit as e:                 # still list the serial ports
        print(e)
    try:
        from serial.tools import list_ports
        print("serial ports:\n  " + ("\n  ".join("%s  %s" % (p.device, p.description) for p in list_ports.comports())
                                     or "(none)"))
    except ImportError:
        print(NEED_PYSERIAL)
    return 0


# ==================================================================== command line
def parser():
    ap = argparse.ArgumentParser(prog="rs7kdump.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="Advanced and Motif commands (see README_advanced.md): decode, probe, mem, wave,\n"
                                        "wave-probe, verify, carve, split-wave, check-update, analyze-wave, mem-log, wave-log")
    sub = ap.add_subparsers(dest="command", required=True, metavar="command")
    num = lambda x: int(x, 0)
    what = dict(nargs="?", choices=["all", "rtos", "style", "wave"], default="all", help="default: all")

    def outputs(p):
        p.add_argument("--out", default=OUT, help="folder for the ROM files (default: %(default)s)")
        p.add_argument("--pgm", help="Yamaha's original %s, for the program ROM (default: in this folder)" % PGM_NAME)

    def serial_options(p, target=True):
        if target:
            p.add_argument("--target", choices=sorted(TARGETS), default="rs7000",
                           help="rs7000 (default), es (Motif ES) or motif (original Motif 6/7/8)")
        p.add_argument("--port", help="serial port (default: the only USB serial port)")
        p.add_argument("--char-delay", type=float, default=0.003, help="seconds between typed characters")
        p.add_argument("--prompt-re", default=DEFAULT_PROMPT_RE)
        p.add_argument("--raw-log", help="append everything received to this text file")
        p.add_argument("--timeout", type=float, default=10.0)
        p.add_argument("--max-retries", type=int, default=5)
        p.add_argument("--verbose", action="store_true")
        p.add_argument("--quiet", type=float, default=0.3, help="idle time that counts as end of output when resyncing")

    p = sub.add_parser("patch", help="RS7000: make the patched OS for the MIDI dump")
    p.add_argument("original", help="Yamaha's original %s" % PGM_NAME)
    p.add_argument("-o", "--output", default=os.path.join("patched", PGM_NAME))

    p = sub.add_parser("midi", help="RS7000: dump the ROMs over MIDI (patched OS)")
    p.add_argument("what", **what)
    p.add_argument("--midi-in", help="input connected to the RS7000's MIDI OUT A (default: found by itself)")
    p.add_argument("--midi-out", help="output connected to the RS7000's MIDI IN (default: found by itself)")
    p.add_argument("--listen", action="store_true", help="only receive: the dump is started with mp/ms/mw at the console")
    p.add_argument("--verify", action="store_true", help="read again and compare with the files")
    outputs(p)

    p = sub.add_parser("serial", help="RS7000: dump the ROMs over the serial port (stock OS)")
    p.add_argument("what", **what)
    serial_options(p, target=False)
    p.add_argument("--baud", type=int, help="default: found by itself")
    p.add_argument("--restart", action="store_true", help="start again instead of continuing")
    p.add_argument("--verify", action="store_true", help="read again and compare with the files")
    outputs(p)

    p = sub.add_parser("check", help="verify the dumped files again")
    p.add_argument("--out", default=OUT)
    p = sub.add_parser("build", help="make the program ROM from the RTOS dump and %s" % PGM_NAME)
    outputs(p)
    sub.add_parser("ports", help="list the MIDI and serial ports")

    # ---- advanced: no help= , so they stay out of the list above
    p = sub.add_parser("decode")
    p.add_argument("files", nargs="+"); p.add_argument("--out", default=OUT); p.add_argument("--verify", action="store_true")

    def console(name):
        q = sub.add_parser(name)
        serial_options(q)
        q.add_argument("--baud", type=int, default=38400)
        return q

    p = console("probe"); p.add_argument("--scan", action="store_true")
    p = console("mem")
    p.add_argument("--out", default=None)
    p.add_argument("--base", type=num, default=0xA0000000,
                   help="CPU address of physical 0 (0xA0000000 = uncached P2, 0x80000000 = cached P1)")
    p.add_argument("--start", type=num, default=0)
    p.add_argument("--length", type=num, default=None, help="bytes (default: 6 MB rs7000, 4 MB es and motif)")
    p.add_argument("--area", choices=["flash", "mask"], default="flash",
                   help="flash (default): program flash.  mask: program mask ROM IC101 of --target motif")
    p.add_argument("--restart", action="store_true")
    p = console("wave")
    p.add_argument("--out", default=None)
    p.add_argument("--cmd", default="wd"); p.add_argument("--wave-prompt", default=WAVE_PROMPT)
    p.add_argument("--first-word", type=num, default=0)
    p.add_argument("--words", type=num, default=None, help="32-bit words (default 0x400000 rs7000, 0x1800000 es; motif: required)")
    p.add_argument("--half-order", choices=["hi_lo", "lo_hi"], default=None)
    p.add_argument("--restart", action="store_true")
    p = console("wave-probe")
    p.add_argument("--cmd", default="wd"); p.add_argument("--wave-prompt", default=WAVE_PROMPT)
    p.add_argument("--first-word", type=num, default=0)
    p.add_argument("--min-bits", type=int, default=16, help="first probe address is 2^MIN_BITS words (default 16)")
    p.add_argument("--max-bits", type=int, default=25, help="last probe address is 2^MAX_BITS words (default 25 = 128 MB)")
    p.add_argument("--half-order", choices=["hi_lo", "lo_hi"], default=None)
    p = console("verify")
    p.add_argument("kind", choices=["mem", "wave"]); p.add_argument("file")
    p.add_argument("--samples", type=int, default=200, help="0 = every page")
    p.add_argument("--start-page", type=int, default=0, help="skip pages below this number (continue an interrupted run)")
    p.add_argument("--base", type=num, default=0xA0000000)
    p.add_argument("--start", type=num, default=0)
    p.add_argument("--cmd", default="wd"); p.add_argument("--wave-prompt", default=WAVE_PROMPT)
    p.add_argument("--first-word", type=num, default=0)
    p.add_argument("--half-order", choices=["hi_lo", "lo_hi"], default=None)

    TGT = dict(choices=sorted(TARGETS), default="rs7000")
    p = sub.add_parser("mem-log"); p.add_argument("logs", nargs="+"); p.add_argument("--target", **TGT)
    p.add_argument("--out", default="dump/cs0_flash_rebuilt.bin")
    p.add_argument("--start", type=num, default=0); p.add_argument("--size", type=num, default=None)
    p = sub.add_parser("wave-log"); p.add_argument("logs", nargs="+"); p.add_argument("--target", **TGT)
    p.add_argument("--out", default="dump/wave_words_rebuilt.bin")
    p.add_argument("--first-word", type=num, default=0); p.add_argument("--words", type=num, default=None)
    p.add_argument("--half-order", choices=["hi_lo", "lo_hi"], default=None)
    p = sub.add_parser("carve"); p.add_argument("--target", **TGT); p.add_argument("flash")
    p.add_argument("--out", default="dump/chips")
    p.add_argument("--mask", action="store_true", help="motif: the file is the IC101 mask ROM dump")
    p.add_argument("--swap-chips", action="store_true", help="motif: swap the IC31 / IC25 assignment")
    p.add_argument("--chip-endian", choices=["big", "little"], default="big", help="motif: byte order inside each chip word")
    p.add_argument("--start", type=num, default=None, help="CPU address of the first byte of FLASH")
    p = sub.add_parser("split-wave"); p.add_argument("--target", **TGT); p.add_argument("wave")
    p.add_argument("--out", default="dump/chips")
    p.add_argument("--swap", action="store_true"); p.add_argument("--chip-endian", choices=["little", "big"], default="little")
    p = sub.add_parser("check-update"); p.add_argument("--target", **TGT); p.add_argument("flash"); p.add_argument("pgm")
    p = sub.add_parser("analyze-wave"); p.add_argument("wave"); p.add_argument("--words", type=num, default=20000)
    p.add_argument("--skip-words", type=num, default=0x1000)
    return ap


OFFLINE = {"mem-log": cmd_mem_log, "wave-log": cmd_wave_log, "carve": cmd_carve, "split-wave": cmd_split_wave,
           "check-update": cmd_check_update, "analyze-wave": cmd_analyze_wave}
CONSOLE = {"mem": cmd_mem, "wave": cmd_wave, "wave-probe": cmd_wave_probe, "verify": cmd_verify}


def main(argv=None, midi=None, link=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = parser()
    if not argv:
        ap.print_help()
        return 0
    a = ap.parse_args(argv)
    if a.command == "midi":
        return cmd_midi(a, midi)
    if a.command == "serial":
        return cmd_serial(a, link)
    if a.command in CONSOLE:
        return CONSOLE[a.command](apply_target(a), link)
    if a.command == "probe":
        return cmd_probe(apply_target(a))
    if a.command in OFFLINE:
        return OFFLINE[a.command](apply_target(a))
    return {"patch": cmd_patch, "check": cmd_check, "build": cmd_build, "ports": cmd_ports,
            "decode": cmd_decode}[a.command](a)


if __name__ == "__main__":
    sys.exit(main())
