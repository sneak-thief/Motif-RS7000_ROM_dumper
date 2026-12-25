OUTPUT_FORMAT("elf32-sh-linux")
ENTRY(rk_strcmp_hook)
SECTIONS {
  . = 0x801D0000;
  .text : { *(.text.entry) *(.text*) *(.rodata*) . = ALIGN(4); }
  .data : { *(.data*) *(.bss*) *(COMMON) }
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame) }
  ASSERT(SIZEOF(.data) == 0, "no variables allowed")
  ASSERT(SIZEOF(.text) < 0x10000, "too big")
}
