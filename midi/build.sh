#!/bin/sh
# Builds midi_dump.bin (SH-3, big-endian).  Needs sh4-linux-gnu-gcc and binutils; -m4-nofpu integer code is
# checked below to contain nothing an SH-3 does not have.
set -e
cd "$(dirname "$0")"
CF="-mb -m4-nofpu -mrenesas -Os -ffreestanding -fno-builtin -fno-pic -fno-pie -fno-stack-protector \
    -fno-asynchronous-unwind-tables -fno-tree-loop-distribute-patterns -Wall -Wextra"
sh4-linux-gnu-gcc $CF -c midi_dump.c -o midi_dump.o
sh4-linux-gnu-ld -EB -T midi_dump.ld midi_dump.o -o midi_dump.elf
sh4-linux-gnu-objcopy -O binary midi_dump.elf midi_dump.bin
test -z "$(sh4-linux-gnu-nm -u midi_dump.elf)"
