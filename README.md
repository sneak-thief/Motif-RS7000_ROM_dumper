# ROM dumper for the Yamaha RS7000, Motif, Motif ES (no rack!)
Save your own unit's ROMs for personal archiving. One script, `rs7kdump.py`, does everything.

| RS7000 | [Over MIDI](#rs7000-over-midi) | [Over the serial port](#rs7000-over-the-serial-port) |
|---|---|---|
| Soldering | none | 3 wires |
| Changes the unit | flashes a patched OS (you can flash Yamaha's back) | nothing: it only reads |
| Time | about 2 hours | about 6 to 7 hours |

Motif ES and Motif (6/7/8): serial port only, see [Motif ES and Motif](#motif-es-and-motif-before-you-start).

## Before you start

1. **Download** this repository (green **Code** button > **Download ZIP**, then unpack) and open a terminal in its folder.
2. **Install Python 3 and its libraries:**

   | System | Command |
   |---|---|
   | Ubuntu, Debian, Mint | `sudo apt install python3-mido python3-rtmidi python3-serial` |
   | Windows | install [Python 3.12](https://www.python.org/downloads/), then `py -3.12 -m pip install mido python-rtmidi pyserial` |
   | macOS | install [Python 3.12](https://www.python.org/downloads/), then `python3.12 -m pip install mido python-rtmidi pyserial` |

   In the commands below, Windows users type `py -3.12` and macOS users `python3.12` instead of `python3`.
3. **Get Yamaha's RS7000 V1.22 OS update** and put the file `0532OS_.PGM` in the same folder.

## RS7000 over MIDI

You need a SmartMedia card and a MIDI interface.

> **This writes your unit's flash.** It installs a modified V1.22 OS. The boot loader and updater are not touched, so
> Yamaha's original file can be flashed again at any time. Do not switch off while it is writing. If your unit has
> another OS version, it will be V1.22 afterwards.

**1. Make the patched OS**

```
python3 rs7kdump.py patch 0532OS_.PGM
```

**2. Flash it**

- Copy `patched/0532OS_.PGM` to a SmartMedia card. It must be the only `.PGM` file on the card.
- Hold **[REC]** + **[STOP]** and switch the RS7000 on.
- Press **[ENTER]** and wait for "Completed. Reboot RS7000."
- Switch off and on again.

**3. Connect MIDI, both ways**

| From | To |
|---|---|
| interface **MIDI OUT** | RS7000 **MIDI IN** |
| RS7000 **MIDI OUT A** | interface **MIDI IN** |

**4. Dump** (stop the sequencer first, then leave the RS7000 alone)

```
python3 rs7kdump.py midi
```

The script finds the RS7000 by itself, reads the three ROMs, verifies them and builds the program ROM.
Interrupted? Run the same command again: it continues where it stopped.

**5. IMPORTANT: Go back to the stock OS:** repeat step 2 with Yamaha's original `0532OS_.PGM`.

## RS7000 over the serial port

You need a USB-to-serial adapter with **3.3 V** logic (FT232R, CP2102, or a CH340 set to 3.3 V).

> **Never use an RS-232 port or a 5 V adapter:** it destroys the CPU's pins. Solder with the unit switched off.

**1. Wire it to header CN23** on the main board (not fitted at the factory)

| CN23 pin | Signal | Adapter |
|---|---|---|
| 1 | +5 V | **leave unconnected** |
| 2 | TXD0 (unit sends) | RX |
| 3 | RXD0 (unit receives) | TX |
| 4 | GND | GND |

Resistors **R148** and **R149** (underside of the board) are not fitted. Bridge or fit them, or solder your wires to
their pads on the side furthest from CN23.

**2. Switch the RS7000 on, let it boot, and dump**

```
python3 rs7kdump.py serial
```

The script finds the adapter and the speed by itself, reads the three ROMs, verifies them and builds the program ROM.
Interrupted? Run the same command again: it continues where it stopped. If you have several USB serial devices, name
the port: `--port /dev/ttyUSB0` (Windows: `--port COM3`).

It only sends the console's read commands. Don't type into a terminal program on this port while the unit is wired up.

**On Ubuntu**, allow your user to open the port once, then log out and in: `sudo usermod -aG dialout $USER`

## What you get

Both methods write the same files to `roms/`:

| File | Contents | Size |
|---|---|---|
| `rs7000_program_merged.bin` | **program ROM** (IC37 + IC79), built from the next file and `0532OS_.PGM` | 4 MB |
| `rs7000_rtos.bin` | boot loader, RTOS and updater: the part that is not in Yamaha's update file | 128 KB |
| `ic93_style.bin` | **style ROM** (IC93 or IC43) | 2 MB |
| `wave_words_lo_hi.bin` | **wave ROM** (IC65 + IC68) | 16 MB |

The program, style and wave ROM files are the ones the [RS7007 emulator](https://github.com/sneak-thief/RS7007) asks for.

One part at a time: add `rtos`, `style` or `wave` to the command, for example `python3 rs7kdump.py midi style`.

**Verification:** each dumped ROM is compared with the SHA-256 of a known good dump (the style ROM is also checked the
way the OS checks it). `python3 rs7kdump.py check` repeats this at any time.

## If something goes wrong

| Problem | What to do |
|---|---|
| `the RS7000 did not answer on MIDI` | Check both cables. `python3 rs7kdump.py ports` lists the ports; name them with `--midi-in "name" --midi-out "name"`. |
| `does not start the dump` | The patched OS is not installed: repeat steps 1 and 2. |
| `no answer on` a serial port | Swap TX and RX, check GND, check R148 and R149, close other programs using the port. |
| Ubuntu: `Permission denied` on `/dev/ttyUSB0` | See **On Ubuntu** above. |
| Ubuntu: the CH340 adapter's port disappears | `sudo apt remove brltty`, then plug the adapter in again. |
| `hash: DOES NOT MATCH` | Read it again: `midi style --verify` or `serial style --verify` (use the part's name). If that says identical, your unit's ROM differs from the reference: please post the SHA-256 in an issue. If not, delete the file and dump it again. |

## Motif ES and Motif: before you start

Both are dumped **over the serial port only** (the MIDI dump is RS7000 only). Neither has been run on a real unit yet:
the support has only been checked against a simulated console. The rack versions are not supported.

- Install Python and `pyserial` as in [Before you start](#before-you-start).
- Use the same **3.3 V** USB-to-serial adapter as for the RS7000: never RS-232 or 5 V. Only TX, RX and GND are wired,
  and the unit and the adapter share a **common ground**.
- Get Yamaha's updater file for your unit's OS version (`.PGM`), to prove the program dump is correct.
- Replace `COM3` in the commands with your port (Linux: `/dev/ttyUSB0`; macOS: `ls /dev/cu.usbserial*`).
- The tools only read. Don't type into a terminal program on this port while the unit is wired up.
- Every dump continues where it stopped after an interrupt: run the same command again.
- The options of these commands are listed in [README_advanced.md](README_advanced.md#how-the-serial-dump-works).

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

### If something goes wrong (Motif ES and Motif)

- **`probe` shows no menu:** check that TX and RX aren't swapped (adapter TX goes to the unit's RxD0), the ground,
  the 3.3 V levels, and that the unit has finished booting. Try `--scan`.
- **Garbage or many retries:** wrong baud rate (`--scan`), or the unit drops characters (`--char-delay 0.01`).
- **`check-update` shows differing 4 KB blocks:** either the unit runs another OS version (see the version string
  at 0x20000) or the capture went wrong (look at the pattern of the blocks). Dump again.
- **Undetected errors:** memory pages carry an ASCII column that is cross-checked with the hex bytes, but a flipped
  digit in a non-printable byte isn't caught: use `check-update` and `verify`. Wave pages have no redundancy at all:
  always run `verify wave ... --samples 0`, or dump twice and compare.

## Status

- **RS7000 over MIDI:** flashing the patch and dumping the RTOS and style ROMs work on a real unit.
- **RS7000 over serial:** the console reads are proven on a real unit. The one-command `serial` wrapper around them has
  only been run against a simulated console.
- **Finding the MIDI ports by itself** has only been run in the emulator. If it fails, name the ports.
- **Motif ES and Motif:** not yet run on a unit.

## Legal

The dumps contain Yamaha's firmware and samples: keep them for your own use.

**Don't bother asking me for rom dumps - they're only for my personal use. Please make your own instead.**

The code is under the [MIT license](LICENSE). It covers only these tools, not what you dump with them.

## More

- [README_advanced.md](README_advanced.md): the individual commands and technical notes.
- [README_console.md](README_console.md): the built-in debug console.
- [CHANGELOG.md](CHANGELOG.md)
