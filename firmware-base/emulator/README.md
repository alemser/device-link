# The programs on an emulated Pico

Says, before anything is sent, whether a bridge's program starts in the Pico's memory and how much it leaves. The
computer's tests can't: Python there has no such limit.

QEMU runs MicroPython 1.29.0 for a 32-bit Arm, with the Pico's options, compiler, garbage collector, littlefs and
exactly its heap (457088 bytes, read in the official `RPI_PICO2_W` build). `boot.py`, `main.py` and the program are the
real files, compiled from the flash as on the Pico. The pins, the PIO, the DMA, the Wi-Fi and the sockets are fakes
(`emu.py`), and the clients are 24 requests, one after another.

| File | What it does |
|---|---|
| `build.sh`, `patch_port.py` | Build it from MicroPython's own source |
| `emu.py` | The fakes, frozen into it |
| `flash_image.py` | Writes the flash: the program, the previous one in `old/`, a made-up network |
| `start.py` | Starts every program at the Pico's memory and at less, and prints what is left |

## Use

Needs `qemu-system-arm`, the Arm GNU toolchain and a clean MicroPython checkout at `v1.29.0` with its submodules, a copy
for this alone (as in [`../micropython/README.md`](../micropython/README.md)). Build once (about 10 s):

    firmware-base/emulator/build.sh <micropython checkout> <toolchain bin dir> <output dir>

Then, for every change of a program (about 10 s for the five):

    python3 firmware-base/emulator/start.py <output dir>

It fails if a program doesn't start with a quarter of the memory taken away, or leaves less than `room.py`'s
`MIN_PIECE` in one piece.

## What it shows, and what it doesn't

- It gave the SP103's failure of 2026-12-23 as the display told it: `memory allocation failed`, at the start, in
  `buslog.py`, for 16 KB, with over 200 KB free.
- It is not the Pico to the byte: that program had started twice on the real one, and here it never does.
- The bus, the remote and a real network are absent, and so is what they allocate. No time measured here means anything.

## Against a real Pico (measured 2026-12-24)

A spare Pico 2 W on USB, nothing wired to it, a made-up network it never joined, so no request was answered. The
SP103's program without `room.py` stopped with `MemoryError` (32,768 bytes). With it, all five start:

| Program | Free, KB | Largest piece, KB | One collection, ms |
|---|---|---|---|
| SP103 | 233 | 160 | 18.0 |
| MR 780 | 256 | 208 | 16.1 |
| CD-S300 | 352 | 264 | 9.6 |
| KX-393 | 361 | 293 | 9.0 |
| SL-3 | 380 | 309 | 7.7 |
