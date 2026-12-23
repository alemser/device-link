# SP103 (devices/sp103)

Custom text on the front display of the **Acoustic Solutions SP103** amplifier, with a **Raspberry Pi Pico 2 W**
sitting between the original controller (T9311) and the display (16x2 LCD, HD44780).

- The controller and the amp's functions stay original. The Pico changes what the display shows: "TUNER" becomes
  "Rega Planar 2", and so on.
- The Pico publishes the amp's state (volume, input, menus) on the network (`docs/api-state.md`), in the DeviceLink
  contract: the device, its state and its remote, the same lean interface as the other devices.
- The display texts and the VU meter are the SP103's own extras: they are changed in the amp's own
  app (`android/sp103`, its Display page) or on the Pico's own web page, `http://<the Pico's IP>/` in a browser. Both
  use the same routes (`/settings`, `/settings/fields`).
- Optional: the two lines become a VU meter (L and R channels, with peak hold) while music plays, using data from the
  groove-detector (`docs/vu.md`).
- The Pico controls the amp over Wi-Fi: it sends the remote control codes straight onto the IR line, inside the amp, and presses
  the Function button. With the amp in standby, turning the volume knob turns the amp on (`docs/installation.md`).
- An input can be linked to the DeviceLink device that plays into it (the CD player, the cassette deck), in the
  app's Source page. A linked device that starts playing with the amp in standby turns the amp on and, if the owner
  wants, puts it on that input (`firmware/wake.py`, since 2026-12-16; both switches are off until turned on there).
- The remote control keeps working, and groove-rig still controls the amp through the Broadlink.

## How it works

```
T9311 controller ──(GP2–GP12, 8 bits)──► Pico 2 W ──(GP16–21, 4 bits)──► amp display
                  ◄── "not busy" on D7 ──┘
IR receiver ◄──────(GP15, pulls to 0 only)── Pico 2 W
volume knob ───────(GP14, read only)──────► Pico 2 W
Function button ◄──(GP0 reads, GP1 pulls to 0 only)── Pico 2 W
```

1. The display was desoldered at pins 4–14 (2026-10-29). Now the controller talks only to the Pico.
2. The Pico reads every byte the controller sends (`firmware/sniffer.py`, PIO + DMA) and answers "not busy" to the
   "busy?" queries (`firmware/busy.py`). To do that it only pulls D7 to 0, never drives 1.
3. The Pico rebuilds the screen (`firmware/hd44780.py`), swaps the names (`firmware/names.py`) and draws on the display
   (`firmware/lcd1602.py`). The main program is `firmware/proxy.py`.
4. To control the amp, the Pico pulls the IR line to 0 with the same timing as the remote control (`firmware/ir.py`) and
   imitates the Function button (`firmware/panel.py`). `firmware/control.py` combines the two for direct settings.
5. The Pico is powered by the amp itself (5 V from display pin 2, also in standby) and updated over Wi-Fi.

## Its own app

`android/sp103` ("SP103" on the phone) is drawn like the amp's front as its owner painted it, satin black: the green
display dot by dot, the aluminium Control knob, the six input buttons, Function and Power. Its Sound page holds what the
amp keeps behind Function (bass, treble, balance, loudness, speakers); its Display page the input names, the boot and
about screens and the VU meter, drawn from the bridge's own list (`GET /settings/fields`); its Source page the links.

## Usage

| What for | How |
|---|---|
| See the amp's state | the SP103 app (`android/sp103`, since 2026-12-16), or `curl http://<the Pico's IP>/state` (contract `api` 2, since 2026-11-17) |
| Change the input names, the start screens and the VU | the app's Display page, or the Pico's own page: open `http://<the Pico's IP>/` (or `/config`) in a browser (up to 16 characters, no accents; saved a second after you stop typing), or `PATCH /settings` (`docs/api-state.md`) |
| Control the amp | the app (power, volume, input, tone, loudness, speakers), or `curl -X POST "http://sp103.local/control?target=bass&dir=up"` (`docs/api-state.md`) |
| See the bus | `curl http://sp103.local/status` (the counters) and `curl http://sp103.local/bus` |
| Download the log | `curl http://sp103.local/bus.csv` |
| Set up or change the Wi-Fi network | no cable: join the Pico's `DeviceLink-SP103-XXXX` network (password `amplink-setup`) and open `http://192.168.4.1/` (`firmware-base/wifi.md`) |
| Update the Pico's program | `python3 tools/send.py`, or from the app once a release is published (`python3 tools/send.py --publish`) |
| Test on the computer | `python3 tools/test_proxy.py` (and the other `tools/test_*.py`); the bridge: `cd relay && make test` |

## Documents

| Document | Contents |
|---|---|
| [`docs/installation.md`](docs/installation.md) | **The current installation**: wiring, power, safety rules, troubleshooting |
| [`docs/api-state.md`](docs/api-state.md) | The contract for `/state`, `/events` and the `/control` and `/ir` routes (amp state and commands) |
| [`docs/vu.md`](docs/vu.md) | The VU meter: the bridge, the protocol, what the display shows, the settings |
| [`docs/relay-setup.md`](docs/relay-setup.md) | **Installing the bridge** on a board: do it when moving the capture to another board or flashing a new image |
| [`docs/measurements.md`](docs/measurements.md) | Readings on this unit: the noise on PHONO |
| [`docs/protocol.md`](docs/protocol.md) | How the controller talks to the display: commands, screens and the electrical side |
| [`docs/bench-wiring.md`](docs/bench-wiring.md) | Spare display on the bench (same 4-bit wiring as the amp's display) |
| [`docs/analyzer-wiring.md`](docs/analyzer-wiring.md) | Pin map of the LCD and the T9311, logic analyser wiring |
| [`docs/front-board/pin-map.md`](docs/front-board/pin-map.md) | Pin map of the T9311DP controller, measured with the multimeter, and photos of the board |
| [`docs/history/`](docs/history/) | Project record: initial goal, options considered, and measurement and capture plans. They do not describe the current state |

## Folders

- `firmware/`: the Pico's program (MicroPython). Which files are copies of the shared base, how to test, install and
  update: [`firmware-base/README.md`](../../firmware-base/README.md).
  - `device.py` (`/device`, contract `api` 2) describes the amp to the app: the device, its state and its remote.
    `config_page.py` (the page at `/`) and `settings.py` (`/settings`) are the SP103's own display configuration,
    outside the contract. `GET /status` gives the counters.
- `relay/`: the VU bridge (`sp103-vu-relay`, Go), which runs on the board with the groove-detector.
- `tools/`: Wi-Fi upload, tests on the computer, log reader and capture decoder.
- `captures/`: logic analyser `.lac` captures, used by the tests.
- `docs/`: documentation and photos of the board.
