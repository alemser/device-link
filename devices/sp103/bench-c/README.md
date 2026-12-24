# The SP103's bridge in C: a comparison, not a product

The same bridge as [`firmware/`](../firmware/), written in C with the Pico SDK to compare the two languages
(2026-12-24). **It has never run on a Pico**, and nothing here is sent to the amplifier: the bridge is the MicroPython one.

| File | What it is |
|---|---|
| `core.c`, `core.h` | every decision: display decoding, state, names, VU, log, settings, descriptions. No hardware |
| `pico.c`, `pins.pio` | pins, PIO, DMA, Wi-Fi, web server, control, waking, settings on the flash |
| `page.h` | `firmware/config_page.py`'s page, written by `page.py` (`page.py --check` compares) |
| `shim.c` | doors into `core.c` for the test and the benchmark |

**Not in it:** the Wi-Fi setup network, updates over Wi-Fi with trial, rollback and rescue, the radio's trial settings, and
what the display says when the program fails. The Wi-Fi's name and key are compiled in, from the environment.

## Checks

```sh
python3 devices/sp103/bench-c/test_parity.py                    # core.c against the Python modules, answer by answer
python3 devices/sp103/bench-c/host/host.py                      # all of pico.c on this computer, against a made-up amp
python3 devices/sp103/bench-c/bench/run.py <emulator>           # instructions for the same work in both
python3 devices/sp103/bench-c/bench/run.py <emulator> --start   # the Python program's start and collections
```

The emulator is `firmware-base/emulator/`'s, built with `USER_C_MODULES=devices/sp103/bench-c/bench`. It counts
instructions, not cycles: its figures compare the languages and are not a Pico's times.

To build for the Pico: `PICO_SDK_PATH`, `WIFI_SSID` and `WIFI_KEY` in the environment, then
`cmake -S devices/sp103/bench-c -B <dir> -DCMAKE_BUILD_TYPE=Release` and `make`. The figures below are from SDK, lwIP and
cyw43-driver as MicroPython v1.29.0 carries them (`PICO_LWIP_PATH`, `PICO_CYW43_DRIVER_PATH`, `PICO_TINYUSB_PATH`).

## Results (2026-12-24, measured on the build and the emulator)

| | Python | C |
|---|---|---|
| RAM in use, system included | 288 KB, and 12 KB of the collector's tables | 202 KB, all reserved when it is built |
| RAM free | 208 KB, the largest piece 149 KB | 310 KB in one piece |
| Program on the flash | 887 KB of MicroPython and 246 KB of `.py` | 395 KB, 225 KB of them the Wi-Fi chip's own |
| One word of the amp's bus | 4,478 instructions | 35 |
| One VU frame, by layout | 181,670 to 270,530 | 540 to 1,260 |
| `/state` as JSON | 123,500 | 8,503 |
| One collection of memory | 2.2 million | none |
