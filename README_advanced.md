# Advanced use: the individual commands

The dumping instructions for the RS7000, Motif ES and Motif are in the [main README](README.md).

- [How the serial dump works](#how-the-serial-dump-works)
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
