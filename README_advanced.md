# Advanced use: Motif ES, Motif and the individual commands

For an RS7000 you only need the [main README](README.md).

- [How the serial dump works](#how-the-serial-dump-works)
- [Motif ES](#motif-es---target-es-not-yet-run-on-a-unit)
- [Motif 6/7/8](#motif-678-original---target-motif-not-yet-run-on-a-unit)
- [RS7000: individual commands](#rs7000-individual-commands)
- [RS7000: MIDI details](#rs7000-midi-details)
- [Self-tests and source](#self-tests-and-source)

## How the serial dump works

The OS has a debug console on the CPU's SCI0 port ([README_console.md](README_console.md)). `rs7kdump.py` types its
read commands (`db`, `wd`, `?`, `y`, `n`, Enter) and never its write commands (`cb`, `cw`, `cl`) or reset (`rs`).
The speed is 38,400 baud (the firmware divides the peripheral clock by 512), 8N1, no flow control. Only TX, RX and GND
are wired; the unit runs on its own power supply.

Options for the console commands (`probe`, `mem`, `wave`, `wave-probe`, `verify`):

| Option | Default | Meaning |
|---|---|---|
| `--target rs7000\|es\|motif` | `rs7000` | Sets the sizes, the wave half order and the output folder (`dump`, `dump_es`, `dump_motif`). |
| `--port`, `--baud` | the only USB serial port, 38400 | Use the same values for `verify` as for the dump. |
| `--raw-log FILE` | none | Keeps the whole console transcript. `mem-log` / `wave-log` can rebuild a dump from it. |
| `--timeout` | 10 s | How long to wait for a page. |
| `--char-delay` | 0.003 s | Pause between typed characters; raise it if the unit drops characters. |
| `--max-retries` | 5 | Retries per page. |

`mem` and `wave` also take `--out DIR` and `--restart`. `carve` and `split-wave` write to `dump/chips/` unless you give
`--out`. Every dump continues where it stopped after an interrupt.

---

## Motif ES (`--target es`): not yet run on a unit

### Hardware

There is no console header, but the ES schematic shows two unpopulated parts on the CPU's SCI0 pins, which give you
pads to solder to:

| CPU pin | Signal | Solder point | Connect to |
|---|---|---|---|
| 198 | RxD0/SCPT[0] (unit receives) | **IC42 pin 5** (IC42 not fitted) | adapter TX |
| 191 | TxD0/SCPT[0] (unit sends) | **R243**, the pad on the CPU pin 191 side (R243 not fitted) | adapter RX |
| | GND | any ground | adapter GND |

Solder three wires with the unit switched off. Check with the meter that each pad has continuity to its CPU pin
before soldering. Then run `probe --target es --scan`.

The ES console uses divisor 26 (baud = peripheral clock / 864), so it only runs at 38,400 if that clock is about
33.18 MHz. The CPU clock isn't known yet, which is why `--scan` matters here.

### Commands

```
python3 rs7kdump.py probe --target es --port COM3 --scan
python3 rs7kdump.py mem --target es --port COM3 --start 0x20000 --length 0x100      # must show 1.08
python3 rs7kdump.py mem --target es --port COM3                                      # 4 MB, about 1.4 h
python3 rs7kdump.py check-update --target es dump_es/cs0_flash_00000000.bin 0745OS_.PGM
python3 rs7kdump.py carve --target es dump_es/cs0_flash_00000000.bin           # -> dump/chips/
python3 rs7kdump.py wave --target es --port COM3 --words 0x800                       # look at it first
python3 rs7kdump.py wave --target es --port COM3                                     # 96 MB, 22-25 h
python3 rs7kdump.py verify wave dump_es/wave_words_hi_lo.bin --target es --samples 0 --port COM3
python3 rs7kdump.py split-wave --target es dump_es/wave_words_hi_lo.bin         # -> dump/chips/
```

### Files

| File | Contents | Size | Made by |
|---|---|---|---|
| `cs0_flash_00000000.bin` | program flash as the CPU sees it | 4 MB (assumed) | `mem` |
| `es_program.bin` | the same, carved; the chip layout is unknown, so there are no per-chip files | 4 MB | `carve` |
| `wave_words_hi_lo.bin` | all wave ROMs as 32-bit words | 96 MB (assumed) | `wave` |
| `es_wave_lo16.bin`, `es_wave_hi16.bin` | the low and high 16-bit halves (not individual chips) | 48 MB each | `split-wave` |

### Notes (from the OS 1.08 image, `0745OS_.PGM`)

- The `db` and `wd` text formats are the RS7000's.
- **`check-update --target es`** must match the updater's program image (0x20000-0x3F5C01) exactly.
- **Half order:** `wd` prints the high half of each 32-bit word first, so the default is `hi_lo`. This is inferred
  from the code; if it's wrong, `split-wave --swap` fixes it.
- If `wd` prints stale or all-zero pages, look first at the RAM flag at 0x8C2FF890: the ES skips the read when it is set.
- **Assumed, not in the firmware:** the 96 MB wave ROM size (`--words` overrides it) and the 4 MB program flash at
  0xA0000000 (`--length` overrides it).

---

## Motif 6/7/8, original (`--target motif`): not yet run on a unit

### Hardware

There is no console header. The console is the CPU's SCI0: **TxD0 is CPU pin 164, RxD0 is CPU pin 171** (SH-3,
208-pin QFP; pins 157-208 are side 4, so these are the 15th and 8th pins from the 156/157 corner). Neither pin goes
to a connector or test point; each only has a 10 k resistor to a supply rail, which you can solder to:

| Adapter | Unit |
|---|---|
| TX | RxD0: the CPU-side pad of **R46** (or CPU pin 171) |
| RX | TxD0: the CPU-side pad of **R390** (or CPU pin 164) |
| GND | any ground |

Work with the unit switched off. Find the CPU-side pad of each resistor with the meter (continuity to the CPU pin)
before soldering, and leave the resistors in place. The fallback is fine enamelled wire on the CPU pins. The rear
TO HOST and MIDI connectors are not this port.

### Commands

```
python3 rs7kdump.py probe --target motif --port COM3 --scan                          # look for the CONSOLE FUNCTIONS menu
python3 rs7kdump.py mem --target motif --port COM3 --start 0x20000 --length 0x100    # first line: A0020000 31 2E 39 30 ... 1.90
python3 rs7kdump.py mem --target motif --port COM3 --raw-log dump_motif/mem.log      # program flash, 4 MB, about 1.5 h
python3 rs7kdump.py check-update --target motif dump_motif/cs0_flash_00000000.bin 0638OS_.PGM
python3 rs7kdump.py carve --target motif dump_motif/cs0_flash_00000000.bin      # -> dump/chips/
python3 rs7kdump.py mem --target motif --area mask --port COM3                        # IC101, 2 MB, about 45 min
python3 rs7kdump.py carve --target motif dump_motif/mask_rom_00000000.bin        # -> ic101_mask.bin, signature checked
python3 rs7kdump.py wave-probe --target motif --port COM3                             # where does the wave ROM end?
python3 rs7kdump.py wave --target motif --port COM3 --words 0x800                     # look at it first
python3 rs7kdump.py wave --target motif --port COM3 --words N                         # full run, about 14 min per MB
python3 rs7kdump.py verify wave dump_motif/wave_words_lo_hi.bin --target motif --samples 0 --port COM3
python3 rs7kdump.py analyze-wave dump_motif/wave_words_lo_hi.bin                 # check the half order
```

### Files

| File | Contents | Size | Made by |
|---|---|---|---|
| `cs0_flash_00000000.bin` | IC31 + IC25 as the CPU sees them (CPU address 0) | 4 MB | `mem` |
| `ic31_program.bin` | program flash IC31: the even 16-bit halves | 2 MB | `carve` |
| `ic25_program.bin` | program flash IC25: the odd 16-bit halves | 2 MB | `carve` |
| **`motif_program_merged.bin`** | **IC31 + IC25 merged**: the CPU's 4 MB view, including the 128 KB boot kernel | 4 MB | `carve` |
| `mask_rom_00000000.bin` | program mask ROM IC101 (CPU 0x10000000) | 2 MB | `mem --area mask` |
| `ic101_mask.bin` | IC101, signature checked | 2 MB | `carve` |
| `wave_words_lo_hi.bin` | wave ROMs IC70, 71, 73, 74, 78, 79 as 32-bit words | unknown | `wave --words N` |
| `motif_wave_lo16.bin`, `motif_wave_hi16.bin` | the low and high 16-bit halves (not individual chips) | half each | `split-wave` |

### Notes

- **Interleaved program flash:** IC31 and IC25 share a 32-bit bus (the OS's flash table is {0xA0000000, 0xA0000002}),
  so the 4 MB image is not "IC31, then IC25". `ic31_program.bin` is bytes 0-1 of every 4 bytes and `ic25_program.bin`
  is bytes 2-3. Which chip is which is assumed from the table order; `carve --swap-chips` swaps them.
- **`check-update`** with `0638OS_.PGM`: bytes 0x20000-0x3FEABB must read IDENTICAL on a unit running OS V1.90. The
  updater doesn't contain the first 128 KB (the boot kernel), so that part is only checked by dumping it twice or
  running `verify mem`.
- **IC101:** 2 MB at CPU address 0x10000000 (chip select 4), read at 0xB0000000. `carve` checks it the way the OS does
  (16-bit word sum 0xAA55, the same test as the RS7000's IC93) and exits with code 1 if it fails: read it again. To
  check it on the unit: `verify mem dump_motif/mask_rom_00000000.bin --base 0xB0000000 --samples 40`.
- **The wave ROM size isn't in the firmware**, so `wave` refuses to run without `--words N` (N = total bytes of the six
  chips / 4; six 128 Mbit chips = 96 MB = `0x1800000`). Read the chip part numbers, or run `wave-probe`: it reads one
  page at word 0 and at 2^16 ... 2^25 and reports each as `data`, `SAME AS PAGE 0` (the address wrapped),
  `all FFFFFFFF` or `all 0`. The ROM ends where the real data ends.
- **Wave chips:** how IC70 ... IC79 map onto the wave addresses is unknown, so there are no per-chip wave files. The
  half order `lo_hi` is inferred from the code (check it with `analyze-wave`; `split-wave --swap` fixes it).
- **Don't send `e`** on the Motif's console: it changes how `wd` reads (RAM flag 0x8C384998).

**Assumed, not verified:** that the CPU pins are set up as the serial port (the OS never sets them; the boot kernel
might), the real baud rate (the CPU clock is unknown), IC31 = even halves / IC25 = odd halves, the wave ROM size,
chip mapping and half order, and the console formats (read from the code, not seen on a unit). If `probe` or the
first `mem` shows something different, keep the `--raw-log` and look at it.

What the V1.90 firmware says (flash addresses; the OS runs from RAM = flash + 0x8BFF0000):

| Item | Value | Where |
|---|---|---|
| Console port | SCI0 (0xFFFFFE80), 8N1, SCBRR 15 (baud = Pphi/512); starts at boot with the prompt `CNS >` | TX 0x24488, init 0x243CA-0x243E8 |
| Commands | `?`, `db`/`dw`/`dl`, `wd`/`wn`/`wds`/`wns`, `wl`, `cb`/`cw`/`cl`, `cs`, `rs`, ... as on the RS7000 | menu 0x1B6BB0 |
| `wd` read | the RS7000's protocol at base 0xB4000000 (RS7000: 0xB80848xx); each dword stored [reg 0x29E, reg 0x29C], so `lo_hi` | 0x321B24 |
| Program flash | 4 MB window at 0xA0000000; two interleaved chips at 0xA0000000 and 0xA0000002 | address check 0x98A30, table 0x1BB948 |
| IC101 | 2 MB at 0x10000000, sum check 0xAA55 | 0x419FE |
| Test screen | lists "Flash ROM IC-31, IC-25, IC-36" and "Wave ROM IC.-1 ... IC.-6"; the third flash entry is probably the mask ROM test, labelled IC-36 instead of IC101 | 0x1B901C |

---

## RS7000: individual commands

`serial` reads only what Yamaha's update file lacks. These read more, or check more:

```
python3 rs7kdump.py probe --scan                                  # find the speed, show the console menu
python3 rs7kdump.py mem --raw-log dump/mem.log                    # all 6 MB: program flash + style ROM, 2-3 h
python3 rs7kdump.py check-update dump/cs0_flash_00000000.bin 0532OS_.PGM
python3 rs7kdump.py carve dump/cs0_flash_00000000.bin             # -> dump/chips/: IC37, IC79, IC93, merged
python3 rs7kdump.py wave                                          # 16 MB, 5-6 h
python3 rs7kdump.py verify wave dump/wave_words_lo_hi.bin --samples 0
python3 rs7kdump.py split-wave dump/wave_words_lo_hi.bin          # -> dump/chips/: IC65, IC68
python3 rs7kdump.py split-wave roms/wave_words_lo_hi.bin          # the same for a `serial` or `midi` dump
```

- **`check-update`:** bytes 0x20000-0x3946C5 must read IDENTICAL on a unit running OS V1.22. The dump has the version
  string at 0x20000.
- **Style ROM: IC93 or IC43.** The service manual's schematic shows either and says IC93 is not installed. The verified
  unit has IC93 fitted and IC43 empty; a unit with IC43 is **not tested**. The tool reads CPU address 0x400000, so if
  IC43 shares IC93's chip select and address lines nothing changes. If the style test fails on an IC43 unit, please
  report it in an issue with the schematic's chip-select net for IC43.
- **Wave:** 16 MB = `--words 0x400000` in 32-bit words. The half order `lo_hi` was confirmed on a real unit.
- **Errors the serial line can hide:** memory pages carry an ASCII column that is cross-checked with the hex bytes, but
  a flipped digit in a non-printable byte isn't caught, and wave pages have no redundancy. The hashes, `check-update`
  and `verify` catch these.

## RS7000: MIDI details

`patch` adds code to the V1.22 OS that sends the ROMs to **MIDI OUT A**. `midi` asks for them by SysEx, checks each
packet's CRC, asks again for lost ones and notes what has arrived in `<file>.midimap`.

- `rtos` (128 KB) takes under a minute, `style` about 14 minutes, `wave` about 1 h 50 min.
- **Without the script:** send one of these with a SysEx librarian, record the answer, and run
  `python3 rs7kdump.py decode capture.syx`. Wait for one dump to finish before sending the next.
  - RTOS: `F0 7D 52 37 40 01 00 00 00 00 07 7F F7`
  - Style: `F0 7D 52 37 40 02 00 00 00 00 7F 7F F7`
  - Wave: `F0 7D 52 37 40 03 00 00 00 07 7F 7F F7`
  - Stop: `F0 7D 52 37 41 F7`
- **From the serial console:** the patched OS also has the commands `mp`, `ms`, `mw`, `ma`; receive them with
  `python3 rs7kdump.py midi --listen --midi-in "name"`.
- Known hashes are in `KNOWN_SHA256` in `rs7kdump.py`.

---

## Serial troubleshooting (all units)

- **`probe` shows no menu:** check that TX and RX aren't swapped (adapter TX goes to the unit's RxD0), the ground,
  the 3.3 V levels, and that the unit has finished booting. Try `--scan`.
- **Garbage or many retries:** wrong baud rate (`--scan`), or the unit drops characters (`--char-delay 0.01`).
- **`check-update` shows differing 4 KB blocks:** either the unit runs another OS version or the capture went wrong
  (look at the pattern of the blocks). Dump again.

**Exit codes:** 0 = OK; 1 = signature failed or bad argument; 2 = missing or wrong input file; 3 = gave up after retries
(progress saved, run again to resume); 4 = dump incomplete; 5 = `verify` found differences or unreadable pages;
6 = hash or style test failed.

## Self-tests and source

```
python3 tests/test_midi.py
FLASH_BIN=roms/rs7000_program_merged.bin python3 tests/test_serial.py
```

Neither needs hardware or extra libraries. `test_serial.py` needs a 4 MB RS7000 program ROM. Optional updater
comparisons: `PGM=0532OS_.PGM` (RS7000), `ES_FLASH_BIN=... ES_PGM=0745OS_.PGM` (Motif ES), `MOTIF_PGM=0638OS_.PGM`
(Motif).

The MIDI patch's source is `midi/midi_dump.c`; the packet format is described at the top of it.
`sh midi/build.sh && python3 midi/make_patch.py` rebuilds it and puts it into `rs7kdump.py` (needs `sh4-linux-gnu-gcc`).
