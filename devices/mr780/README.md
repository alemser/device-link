# MR 780 (devices/mr780)

The **Magnat MR 780** hybrid receiver with a Raspberry Pi Pico 2 W inside: it reads what the amp shows on its
display, publishes the state on the network and controls the amp over Wi-Fi.

## Status (2026-12-21)

**The amp works; no bridge is connected to it.** The interposer's install on 2026-12-14 was followed by two burnt parts
and a dark display. Both faults were found and the display and sound are back since 2026-12-21
([`docs/repair-2026-12.md`](docs/repair-2026-12.md)). The interposer rev 2.2 has design errors; the owner's reworked board stays out until it
passes its tests ([`docs/interposer.md`](docs/interposer.md)). Next: six wires for state and control. The original flat is in place. The sections below describe the bridge as it
worked until then.

## The bridge until 2026-12-14

**The read-only phase** (owner, 2026-11-18): the bridge gives the device, its state
and its remote (IR by wire), on the DeviceLink contract and nothing beyond it. Nothing is written to the display, and
nothing on the amp is cut or desoldered: the Pico's wires go on existing joints (`docs/plan.md`, "The read-only
phase"). The remote has ten learned keys: power, volume, mute, inputs, ◄◄ ►► and tuning.
The description offers volume as the contract's volume step, its value the volume the display shows; the inputs as a
select.

Before that, **phase 1: read the state only** (what goes to the display, on or standby), without cutting anything. The
display is a **dot-matrix VFD, 2 lines × 16 characters**, with its controller inside the glass, connected to the main
board by a 21-way flat cable with 1.0 mm pitch (`docs/research.md`). On 2026-11-07, with the multimeter and the amp
unplugged, the GND lines, all the buttons, VOLUME, SOURCE and the remote's signal were mapped on the flat
(`docs/measurements.md`). Next step: the voltages with the amp powered, then the logic analyzer (`docs/plan.md`).

The firmware started on 2026-11-09, without the amp: the **bridge base** (`firmware/ponte.py`), which sets up Wi-Fi
without a cable through the `DeviceLink-MR780-XXXX` network, is found by its app with no IP typed in, and
updates itself over Wi-Fi. It already runs on the shared base (`firmware-base/`) (see "Folders"); updates
over Wi-Fi take no password (a contract v2 decision; `firmware/secrets.example.py` explains). The bridge is on the
DeviceLink contract `api` 2 since 2026-11-17 (`firmware/device.py`), with no state, controls or settings yet, and
`/state` does not read the display yet: its protocol is decoded
(`docs/protocol.md`, 2026-11-23), and the reader in the firmware is the plan's step 4. Even so, the Pico can already go inside the
amp and get the rest over Wi-Fi.

## What the bridge does

| Feature | Status | Notes |
|---|---|---|
| Custom names for the inputs | Yes | The MR 780 has 15 sources: PHONO, CD, DVD, AUX 1/2, TAPE, LINE IN, FM, DAB, OPT 1/2, COAX 1/2, USB, BT |
| Amp state on the network (`/state`, `/device`) | Yes | DeviceLink contract (`docs/contract-v2.md`) |
| Control over Wi-Fi: remote codes straight into the IR line | Yes | By wire, no Broadlink. Plus the panel buttons (DIRECT, DIM), which the remote does not have |
| Power the amp on from standby | Yes | On the MR 780 the amp warms up the valves for ~30 s at power-on |
| VU meter on the display while playing | Not with the interposer as built | Depends on the VFD controller accepting custom characters, and the board has no audio input (`docs/interposer.md`, "Ideas the board allows") |
| Information screens (needle, Bluetooth quality) | Yes | On the 2×16 VFD |
| Bass and treble over Wi-Fi | Hard | Knobs, probably analogue. DIRECT (tone on and off) is feasible |
| Powered by the amp itself, also in standby | To be measured | The Pico from `D5V` |
| Raspberry Pi Zero 2 W inside the amp | No | Dropped on 2026-11-08: no new power supply inside the amp and no risk of interference with the electronics |

All of this is detailed in `docs/plan.md`.

## Its own app

`android/mr780` is the MR 780's own app, drawn like its front panel: the VFD dot by dot, the valves glowing with the
warm-up, the volume knob and the panel's buttons (Panel); the inputs under the owner's names, each linked to the
DeviceLink device that plays into it, found on the network and offered the input it most likely belongs to (Source);
the valves' hours and cold starts, the heat inside the amp over the last day with its limits and a notification when
it crosses them, and the standby supply as the board measures it (Valves); and the display: its brightness, the welcome during the warm-up, every input's line 1
(Display). The sleep timer sits on the panel. At the foot of Source, what a linked device's play does: turn the amp
on, and switch to its input.

What only this amp has lives on the bridge, on routes of its own (`docs/contract-v2.md`, "A device's own page"), so
every phone sees the same and the amp keeps to it with no phone around:

| Route | Firmware | What |
|---|---|---|
| `GET`, `PATCH /settings` | `settings.py` | Input names (in `/device`'s select; on line 1 once the board's writer is in), the device linked to each input, the welcome, the temperature limits, what a linked device's play does (`on_play`) |
| `GET /journal`, `POST /journal?reset=valves` | `journal.py` | Hours on, the valves' hours and cold starts, listening time by input |
| (none: `on_play` in `/settings`, `wake` in `/state`) | `wake.py` | A linked device starts playing with the amp in standby: the amp turns on, the device is held through the warm-up (`docs/contract-v2.md`, Announcements and Hold), the amp goes to its input, the device is let go. An amp already on is left alone. Off until the owner turns it on |
| `GET /sleep`, `POST /sleep?min=N&fade=1` | `night.py` | Standby after N minutes, the volume fading over the last minute |
| `GET /temperature` | `board.py` | The board's sensor, the last day: `{"every_s": 300, "c": [...]}`, oldest first, kept in memory (a restart starts the day again). The reading itself is `temperature_c` in `/state`, in half degrees. `GET /board` shows the sensor, the standby 5 V (now, lowest, highest since the start: the app's Valves page draws it) and the VOLUME knob's two lines as read |

## Documents

| Document | Contents |
|---|---|
| [`docs/plan.md`](docs/plan.md) | The plan, step by step, and the questions the first measurements need to answer |
| [`docs/research.md`](docs/research.md) | What is known about the MR 780 from the web, the manual and the photos: display, boards, buttons, remote |
| [`docs/circuit.md`](docs/circuit.md) | **Start here before touching the amp**: what is known of the circuit, the flat's 21 lines, reference readings, traps |
| [`docs/repair-2026-12.md`](docs/repair-2026-12.md) | The repair of December 2026: causes, fix, what is left to do |
| [`docs/measurements.md`](docs/measurements.md) | **Every reading on the amp**, by place, with its date, conditions and whether it still holds |
| [`docs/interposer.md`](docs/interposer.md) | **Everything about the interposer board**: its purposes, the board as reworked, its readings, what is left, the design as made and its history |
| [`docs/interposer-rev3.md`](docs/interposer-rev3.md) | The rev 3 design (not ordered): what changed from rev 2.2 and why, the safety rule it is built on, pin map, firmware changes, checks |
| [`docs/stylus.md`](docs/stylus.md) | The stylus's wear on line 2 of the display, on PHONO and the inputs with a turntable, from the Oceano board |
| [`docs/history/`](docs/history/README.md) | Superseded pages and the two bench logs in the order they were taken |
| [`docs/protocol.md`](docs/protocol.md) | What the main board sends to the display, decoded from the captures, and the screens seen |
| [`docs/history/brief-2026-10.md`](docs/history/brief-2026-10.md) | The brief of 2026-10-28 to 30: first photos, flat cable measurements and the phase decisions. It does not describe the current state |

The official manual stays in the local copy only, in `docs/manual/` (copyrighted, not on GitHub).

## Folders

- `firmware/`: the Pico's program (MicroPython).
  - This project's: `ponte.py` (the program), `device.py` (`/device`), `control.py` (`/control`, `/ir`), `ir.py`
    (the IR sender, by wire) and `ir_codes.py` (the known codes).
  - **Copies of the shared base** (`firmware-base/` at the repository's root): `wifi.py`, `web.py`, `ota.py`,
    `udp.py`, `listeners.py`, `backlog.py` and `main.py`. Change them there and copy with
    `python3 firmware-base/copy_base.py --all` from the repository's root, never here.
  - `main.py` (the update gatekeeper) only goes to the Pico by USB; everything else goes over Wi-Fi.
- `tools/simulator.py`: an MR 780 on the computer, for the apps: discovery, `/device`, `/state`, `/events`,
  `/control` and the bridge's own routes above, as today's bridge (`--today`) or as the bridge on the interposer
  board (the default).
- `tools/`: the tests on the computer and `send.py` (update over Wi-Fi). `send.py`, `test_wifi.py` and
  `test_listeners.py` come from the base; `test_device.py`, `test_control.py`, `test_ir.py` and `ir_try.py` (trying
  remote keys not learned yet) are this project's.
- `captures/`: logic-analyzer captures.
- `docs/img/`: photos of the boards.

## Test on the computer

```sh
for t in wifi listeners backlog device control ir settings wake client; do python3 tools/test_$t.py; done
python3 ../../firmware-base/copy_base.py --check    # are the base copies up to date?
```

## Install on the Pico (by USB, once)

```sh
mpremote fs cp firmware/*.py : + reset
```

With no saved network, the Pico opens the `DeviceLink-MR780-XXXX` network (key `amplink-setup`): join it and open
`http://192.168.4.1/`, the Pico's own setup page (each device's app finds the bridge on the Wi-Fi from then on). From then on, updates go over Wi-Fi: `python3 tools/send.py`.
