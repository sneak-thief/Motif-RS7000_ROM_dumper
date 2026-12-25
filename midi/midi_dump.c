/* RS7000 OS V1.22: dump the ROMs to MIDI OUT A, started by a SysEx on MIDI IN (or typed at the serial console).
 *
 *   mp  program flash IC37 + IC79   4 MB   (CPU 0xA0000000)
 *   ms  style ROM IC93 / IC43       2 MB   (CPU 0xA0400000)
 *   mw  wave ROM IC65 + IC68       16 MB   (through the SWP30B, as `wd` does)
 *   ma  all three
 *
 * The code runs from the flash at 0x801D0000, in space the update file leaves erased.  Three pointers change:
 * the console dispatcher compares the typed line with each name through a pointer to strcmp() (two of them), and
 * the end of a received SysEx asks "is the sequencer recording?" through a third.  No variables.
 *
 * SysEx commands (to MIDI IN):
 *   F0 7D 52 37 40 region f2 f1 f0 l2 l1 l0 F7   dump blocks f..l of a region (region 0 = everything, f, l ignored)
 *   F0 7D 52 37 41 F7                            stop
 * The MIDI task does not dump anything itself.  It puts a short line into the serial console's receive buffer
 * ("!" region first last, or "q"), exactly where the serial interrupt would have put typed characters, and the
 * console task does the rest.  Nothing needs to be connected to the serial port.
 *
 * MIDI packet (160 bytes for 128 data bytes):
 *   F0 7D 52 37 type region n2 n1 n0 [data] c2 c1 c0 F7
 *   type 1 data, 2 start (n = first block, data = last block), 3 end (n = blocks sent), 4 aborted
 *   region 1 program, 2 style, 3 wave;  n = 3 x 7 bits, MSB first
 *   data: 7 bytes -> 8 (first byte = their top bits, bit i for byte i)
 *   c: CRC-16/CCITT (init FFFF) of region, n (3 bytes, big-endian) and the unpacked data
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

/* ---- OS V1.22 entry points and variables ---- */
#define os_printf      ((int (*)(const char *, ...))0x8c016024)     /* cns_printf */
#define os_readline    ((char *(*)(char *))0x8c016124)
#define os_getchar     ((int (*)(u8 *))0x8c016292)                  /* serial; blocks when empty */
#define os_strcmp      ((int (*)(const char *, const char *))0x8c0eb3b8)
#define os_help        ((void (*)(void))0x8c0168e8)
#define os_lower_pri   ((int (*)(void))0x8c018932)                  /* what `wd` does first ...  */
#define os_restore_pri ((void (*)(int))0x8c0189f0)                  /* ... and last */
#define os_midi_out_a  ((void (*)(const u8 *, int))0x8c03eae4)      /* queue bytes for MIDI OUT A */
#define os_wave_read   ((void (*)(u32, u32, u16 *))0x8c1381d8)      /* SWP address, 16-bit words, buffer */
#define RX_WRITE       (*(volatile u32 *)0x8c1b20e0)
#define RX_READ        (*(volatile u32 *)0x8c1b20e4)
#define RX_BUFFER      ((volatile u8 *)0x8c500254)                  /* 16 bytes; 15 can be waiting */
#define RX_WAITING     (*(volatile u32 *)0x8c1b20ec)                /* the reading task is asleep ... */
#define RX_TASK        (*(volatile u16 *)0x8c1b20f0)                /* ... and this is its ID */
#define SYSEX_MSG      ((const volatile u8 *)0x8c506a18)            /* the SysEx just received, with its F7 */
#define SYSEX_COUNT    (*(volatile u16 *)0x8c506a16)                /* index of the F7 */
#define os_recording   ((int (*)(void))0x8c0dff14)                  /* what the third pointer used to call */
#define TX_HEAD        (*(volatile u8 *)0x8c506b1a)
#define TX_TAIL        (*(volatile u8 *)0x8c506b1b)
#define STR_HELP       ((const char *)0x8032f6c8)                   /* "?"  */
#define STR_RESET      ((const char *)0x8032f718)                   /* "rs": the dispatcher's last name */

enum { BLOCK = 128, PACKET = 160 };
enum { T_DATA = 1, T_START = 2, T_END = 3, T_ABORT = 4 };
enum { R_PROGRAM = 1, R_STYLE = 2, R_WAVE = 3 };

static void sleep_ms(int ms) {                                      /* kernel dly_tsk */
    register int r0 __asm__("r0") = -85;
    register int r4 __asm__("r4") = ms;
    __asm__ volatile("trapa #31" : "+r"(r0), "+r"(r4) : : "r1", "r2", "r3", "r5", "r6", "r7", "memory", "t");
}

static void wake_task(int id) {                                    /* kernel wup_tsk */
    register int r0 __asm__("r0") = -39;
    register int r4 __asm__("r4") = id;
    __asm__ volatile("trapa #31" : "+r"(r0), "+r"(r4) : : "r1", "r2", "r3", "r5", "r6", "r7", "memory", "t");
}

/* put characters where the serial receive interrupt puts them, and wake the console as it would */
static void type_keys(const u8 *s, int n) {
    u32 sr, w, wake = 0;
    __asm__ volatile("stc sr,%0" : "=r"(sr));
    __asm__ volatile("ldc %0,sr" : : "r"(sr | 0xf0) : "memory");    /* no interrupts */
    w = RX_WRITE;
    if ((int)((w - RX_READ) & 15) + n <= 15) {
        while (n--) {
            RX_BUFFER[w] = *s++;
            w = (w + 1) & 15;
        }
        RX_WRITE = w;
        wake = RX_WAITING;
        RX_WAITING = 0;
    }
    __asm__ volatile("ldc %0,sr" : : "r"(sr) : "memory");
    if (wake)
        wake_task(RX_TASK);
}

static u32 crc16(u32 c, u8 b) {
    int i;
    c ^= (u32)b << 8;
    for (i = 0; i < 8; i++)
        c = (c & 0x8000 ? (c << 1) ^ 0x1021 : c << 1) & 0xffff;
    return c;
}

static u8 *put21(u8 *p, u32 v) {
    *p++ = (v >> 14) & 0x7f;
    *p++ = (v >> 7) & 0x7f;
    *p++ = v & 0x7f;
    return p;
}

static void send(int type, int region, u32 n, const u8 *data, int len) {
    u8 msg[PACKET], *p = msg;
    u32 c = 0xffff;
    int i, k;
    *p++ = 0xf0; *p++ = 0x7d; *p++ = 0x52; *p++ = 0x37;
    *p++ = type; *p++ = region;
    p = put21(p, n);
    c = crc16(c, region);
    c = crc16(c, n >> 16);
    c = crc16(c, n >> 8);
    c = crc16(c, n);
    for (i = 0; i < len; i += 7) {
        u8 *top = p++;
        u8 msb = 0, bit = 1;
        for (k = i; k < i + 7 && k < len; k++, bit <<= 1) {
            u8 b = data[k];
            if (b & 0x80)
                msb |= bit;
            *p++ = b & 0x7f;
            c = crc16(c, b);
        }
        *top = msb;
    }
    p = put21(p, c);
    *p++ = 0xf7;
    /* Wait for room for the whole message, so that the OS's sender never has to spin on a full buffer.  The
     * buffer holds 255 bytes and empties at 3 per millisecond: it does not run dry while we sleep. */
    while (255 - (u8)(TX_HEAD - TX_TAIL) < (int)(p - msg) + 4)
        sleep_ms(2);
    os_midi_out_a(msg, p - msg);
}

/* drop anything already typed (the LF of a CR LF, for example) */
static void flush_input(void) {
    u8 ch;
    sleep_ms(20);
    while (RX_READ != RX_WRITE)
        os_getchar(&ch);
}

static int stop_key(void) {                                         /* q, Esc or Ctrl-C */
    u8 ch;
    while (RX_READ != RX_WRITE)
        if (os_getchar(&ch) == 0 && (ch == 'q' || ch == 0x1b || ch == 0x03))
            return 1;
    return 0;
}

static void read_block(int region, u32 n, u8 *out) {
    int i;
    if (region == R_WAVE) {
        u16 w[BLOCK / 2];
        os_wave_read(n * (BLOCK / 4), BLOCK / 2, w);
        for (i = 0; i < BLOCK / 2; i += 2) {                        /* w[0] = low half, w[1] = high half */
            *out++ = w[i + 1] >> 8; *out++ = w[i + 1];
            *out++ = w[i] >> 8;     *out++ = w[i];
        }
    } else {
        const volatile u8 *src = (const volatile u8 *)(region == R_STYLE ? 0xa0400000u : 0xa0000000u) + n * BLOCK;
        for (i = 0; i < BLOCK; i++)
            out[i] = src[i];
    }
}

static u32 blocks_of(int region) {
    return region == R_PROGRAM ? 0x8000 : region == R_STYLE ? 0x4000 : 0x20000;
}

static const char *name_of(int region) {
    return region == R_PROGRAM ? "program" : region == R_STYLE ? "style" : "wave";
}

/* returns 0 if stopped from the keyboard */
static int dump(int region, u32 first, u32 last) {
    u8 data[BLOCK], info[3];
    u32 n;
    os_printf("MIDI dump: %s, blocks %X-%X.  q = stop\n", name_of(region), first, last);
    put21(info, last);
    send(T_START, region, first, info, 3);
    for (n = first; n <= last; n++) {
        read_block(region, n, data);
        send(T_DATA, region, n, data, BLOCK);
        if ((n & 0x3ff) == 0x3ff)
            os_printf("  %X / %X\n", n + 1, last + 1);
        if (stop_key()) {
            send(T_ABORT, region, n, data, 0);
            os_printf("stopped after block %X\n", n);
            return 0;
        }
    }
    send(T_END, region, last - first + 1, data, 0);
    os_printf("%s done\n", name_of(region));
    return 1;
}

/* hex number typed at a prompt; `def` for an empty line, -1 if it is not a number up to `max` */
static int ask(const char *prompt, u32 def, u32 max) {
    char line[64];
    const char *s;
    u32 v = 0;
    int digits = 0;
    os_printf(prompt);
    line[0] = 0;
    os_readline(line);
    os_printf("\n");
    for (s = line; *s; s++) {
        int d = *s;
        if (d == ' ')
            continue;
        if (d >= '0' && d <= '9')
            d -= '0';
        else if ((d | 0x20) >= 'a' && (d | 0x20) <= 'f')
            d = (d | 0x20) - 'a' + 10;
        else
            return -1;
        v = v * 16 + d;
        if (++digits > 6)
            return -1;
    }
    if (!digits)
        return def;
    return v <= max ? (int)v : -1;
}

static void run(int region, u32 first, u32 last) {                  /* region 0 = all three */
    int pri, r;
    pri = os_lower_pri();
    if (region)
        dump(region, first, last);
    else
        for (r = R_PROGRAM; r <= R_WAVE; r++)
            if (!dump(r, 0, blocks_of(r) - 1))
                break;
    if (pri >= 0)
        os_restore_pri(pri);
}

static void command(int region) {                                   /* typed: mp ms mw ma */
    int first = 0, last = 0;
    flush_input();
    if (region) {
        u32 end = blocks_of(region) - 1;
        first = ask("First block (hex, Enter=0) : ", 0, end);
        if (first >= 0)
            last = ask("Last block (hex, Enter=end) : ", end, end);
        if (first < 0 || last < first) {
            os_printf("bad block number\n");
            return;
        }
    }
    run(region, first, last);
}

/* the line made by rk_sysex_hook(): '!', region, first and last as 3 x 6 bits.  All but '!' have bit 7 set, so
 * that none of them ends the line or reads as `q`. */
static void remote(const u8 *s) {
    int region, i;
    u32 first = 0, last = 0;
    for (i = 1; i < 8; i++)
        if (s[i] < 0x80)
            return;
    if (s[8])
        return;
    region = s[1] & 0x7f;
    for (i = 2; i < 5; i++) {
        first = first << 6 | (s[i] & 0x3f);
        last = last << 6 | (s[i + 3] & 0x3f);
    }
    if (region > R_WAVE || (region && (first > last || last >= blocks_of(region))))
        return;
    run(region, first, last);
}

__attribute__((section(".text.entry"), used))
int rk_strcmp_hook(const char *line, const char *name) {
    int r = os_strcmp(line, name);
    if (r == 0) {
        if (name != STR_HELP)
            return 0;
        os_help();
        os_printf("| << MIDI dump (to MIDI OUT A) >>          |\n");
        os_printf("|  mp :  program flash IC37+IC79    4 MB  |\n");
        os_printf("|  ms :  style ROM                  2 MB  |\n");
        os_printf("|  mw :  wave ROM                  16 MB  |\n");
        os_printf("|  ma :  all three                        |\n");
        os_printf("===========================================\n");
        return 1;                                                   /* help is done */
    }
    if (name == STR_RESET && line[0] == '!') {
        remote((const u8 *)line);
        return 1;
    }
    if (name == STR_RESET && line[0] == 'm' && line[1] && !line[2]) {
        switch (line[1]) {
        case 'p': command(R_PROGRAM); return 1;
        case 's': command(R_STYLE);   return 1;
        case 'w': command(R_WAVE);    return 1;
        case 'a': command(0);         return 1;
        }
    }
    return r;
}

/* called at the end of every received SysEx, in the MIDI task */
__attribute__((used))
int rk_sysex_hook(void) {
    const volatile u8 *m = SYSEX_MSG;
    if (m[0] == 0xf0 && m[1] == 0x7d && m[2] == 0x52 && m[3] == 0x37) {
        u32 count = SYSEX_COUNT;
        u8 key[10];
        if (m[4] == 0x41 && count == 5) {
            key[0] = 'q';
            key[1] = '\r';
            type_keys(key, 2);
        } else if (m[4] == 0x40 && count == 12 && m[5] <= R_WAVE) {
            u32 first = (u32)m[6] << 14 | (u32)m[7] << 7 | m[8];
            u32 last = (u32)m[9] << 14 | (u32)m[10] << 7 | m[11];
            int i;
            key[0] = '\r';                                          /* ends anything half typed */
            key[1] = '!';
            key[2] = 0x80 | m[5];
            for (i = 0; i < 3; i++) {
                key[3 + i] = 0x80 | ((first >> (12 - 6 * i)) & 0x3f);
                key[6 + i] = 0x80 | ((last >> (12 - 6 * i)) & 0x3f);
            }
            key[9] = '\r';
            type_keys(key, 10);
        }
    }
    return os_recording();
}
