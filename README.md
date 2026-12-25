# ROM dumper for the Yamaha RS7000, Motif, Motif ES (no rack!)
Save your own unit's ROMs for personal archiving. One script, `rs7kdump.py`, does everything.

| RS7000 | [Over MIDI](#rs7000-over-midi) | [Over the serial port](#rs7000-over-the-serial-port) |
|---|---|---|
| Soldering | none | 3 wires |
| Changes the unit | flashes a patched OS (you can flash Yamaha's back) | nothing: it only reads |
| Time | about 2 hours | about 6 to 7 hours |

Motif ES and Motif: serial port only, see [README_advanced.md](README_advanced.md). 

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

- [README_advanced.md](README_advanced.md): Motif ES and Motif, the individual commands, technical notes.
- [README_console.md](README_console.md): the built-in debug console.
- [CHANGELOG.md](CHANGELOG.md)
