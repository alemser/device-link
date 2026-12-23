# MR 780 (devices/mr780)

The **Magnat MR 780** hybrid receiver with a Raspberry Pi Pico 2 W inside. The Pico sits on a small board (the
**interposer**) in the display's flat cable: it reads what the amp shows, writes on the display when it has something of
its own, publishes the state on the network and controls the amp over Wi-Fi.

## Status (2026-12-23)

**In the amp and working**, firmware `92e577a7`. The display is a dot-matrix VFD, 2 lines × 16 characters.

| Feature | Status | Where |
|---|---|---|
| State on the network: on or standby, warm-up, input, volume, mute, DIRECT, the display's lines, temperature | Works. A value is `null` until the display has shown it | `docs/protocol.md` |
| Control: power, volume, mute, inputs, ◄◄ ►►, tuning, by the remote's codes down a wire | Works | `firmware/ir_codes.py` |
| DIRECT and the brightness, which the remote doesn't have | Work | `docs/interposer.md` |
| The owner's names for the inputs, on the display | Works | `firmware/glass.py` |
| The stylus's wear on line 2 | Works | `docs/stylus.md` |
| Meters on the display while music plays | Work; **switched off** by the owner's setting. Known defects open | `docs/vu.md`, `docs/plan.md` |
| A linked device that starts playing turns the amp on and selects its input | Works | `firmware/wake.py` |
| Bass, treble, balance over Wi-Fi | No: analogue knobs | `docs/plan.md` |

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
| `GET`, `PATCH /settings` | `settings.py` | Input names (in `/device`'s select and on line 1), the device linked to each input, the welcome, the temperature limits, what a linked device's play does (`on_play`), the meters (`vu`), the inputs with a turntable (`turntables`) |
| `GET /journal`, `POST /journal?reset=valves` | `journal.py` | Hours on, the valves' hours and cold starts, listening time by input |
| (none: `on_play` in `/settings`, `wake` in `/state`) | `wake.py` | A linked device starts playing with the amp in standby: the amp turns on, the device is held through the warm-up (`docs/contract-v2.md`, Announcements and Hold), the amp goes to its input, the device is let go. An amp already on is left alone. Off until the owner turns it on |
| `GET /sleep`, `POST /sleep?min=N&fade=1` | `night.py` | Standby after N minutes, the volume fading over the last minute |
| `GET /temperature`, `GET /board` | `board.py` | The board's sensor, the last day: `{"every_s": 300, "c": [...]}`, oldest first, kept in memory (a restart starts the day again). The reading itself is `temperature_c` in `/state`, in half degrees. `GET /board` shows the sensor, the standby 5 V (now, lowest, highest since the start: the app's Valves page draws it) and the VOLUME knob's two lines as read |

For diagnosis, outside the app: `GET /writer` (what the Pico has on the display, the meters, the stylus), `/display`
(the frames read), `/power`, `/heard` (the remote's codes), `/diag` (the recorder), `/tasks`, `/capture`. Each
is described at the top of its file.

## Documents

| Document | Contents |
|---|---|
| [`docs/plan.md`](docs/plan.md) | Safety, the decisions that stand, what is open |
| [`docs/circuit.md`](docs/circuit.md) | **Start here before touching the amp**: the circuit as far as it is known, the flat's 21 lines, traps |
| [`docs/measurements.md`](docs/measurements.md) | **Every reading on the amp**, by place, with its date and whether it still holds |
| [`docs/interposer.md`](docs/interposer.md) | The board in the amp: as reworked, its readings, rules, firmware requirements, design |
| [`docs/protocol.md`](docs/protocol.md) | What the main board sends to the display, and the display's custom characters |
| [`docs/vu.md`](docs/vu.md), [`docs/stylus.md`](docs/stylus.md) | What comes from the Oceano board: the meters, the stylus's wear |
| [`docs/research.md`](docs/research.md) | The amp from the photos, the manual and the web |
| [`docs/repair-2026-12.md`](docs/repair-2026-12.md) | The repair of December 2026: causes, fix, what is left |
| [`docs/interposer-rev3.md`](docs/interposer-rev3.md) | A corrected board, designed and **never built**, for anyone who wants one |
| [`docs/history/`](docs/history/README.md) | Superseded pages and the bench logs. They do not describe the present |

The official manual stays in the local copy only, in `docs/manual/` (copyrighted, not on GitHub).

## Folders

- `firmware/`: the Pico's program; `ponte.py` starts it. Which files are copies of the shared base, how to test,
  install and update: [`firmware-base/README.md`](../../firmware-base/README.md).
- `relay/`: `mr780-vu-relay` (Go), which runs on the Oceano board and sends the Pico the levels and the stylus's wear.
- `tools/simulator.py`: an MR 780 on the computer, for the app (`--today`: a bridge without the interposer).
- `tools/`: the tests, and what helps at the bench (`ir_try.py`, `bus_capture.py`, `diag_pull.py`, `fake_relay.py`,
  `vu_check.py`, `meter_look.py`).
- `hardware/`: the KiCad files of the two boards, and a printed mount that was never made.
- `captures/`: logic-analyzer captures. `docs/img/`: photos of the boards.
