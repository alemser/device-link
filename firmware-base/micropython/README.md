# DeviceLink's MicroPython build (Pico 2 W)

The official MicroPython v1.29.0 with its network memory resized, so that a client that stops acknowledging
(a phone that slept) can no longer stall a bridge.

| | Official | This build |
|---|---|---|
| lwIP memory (`MEM_SIZE`) | 8000 B | 48000 B |
| One connection may queue (`TCP_SND_BUF`) | 6400 B | 2400 B |
| TCP connections | 5 | 12 |
| A write with no memory left, non-blocking socket | waits up to 10 s, nothing else runs | `EAGAIN` at once |
| `import lwipstat` | no | heap and TCP pools: in use, high-water mark, failures |

- `lwip_sizes.h`: the sizes, appended to the board's `mpconfigboard.h`.
- `patch_lwip.py`: the two source changes (the write in `extmod/modlwip.c`, the counters' switch).
- `modules/lwipstat/`: the counters, as a module.

## Build

Needs `cmake`, the Arm GNU toolchain (`arm-none-eabi-gcc` with newlib) and a checkout of MicroPython at `v1.29.0`
with the rp2 submodules (`make -C ports/rp2 BOARD=RPI_PICO2_W submodules`).

    ./build.sh <micropython checkout> <toolchain bin dir> <output dir>

It writes `devicelink-pico2w-1.29.0-net1.uf2` and prints its SHA-256.

## Flash

By USB only. The `.uf2` holds the firmware and leaves the Pico's files (the bridge's program, Wi-Fi, settings) alone.

1. Put the Pico in BOOTSEL: hold the button while plugging USB, or `mpremote bootloader` with it already plugged.
2. Copy the `.uf2` to the `RP2350` drive. The Pico restarts into the bridge.
3. Check: `GET /wifi` answers, and `mpremote exec "import lwipstat; print(lwipstat.read())"` prints three rows.

Going back: flash the official `RPI_PICO2_W` v1.29.0 `.uf2` the same way.
