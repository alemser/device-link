# KX-393 (devices/kx393)

The fourth modified device, after the SP103 (`devices/sp103`), the MR 780 (`devices/mr780`) and the CD-S300 (`devices/cds300`):
the **Yamaha KX-393** cassette deck. A Raspberry Pi Pico 2 W inside it will publish the deck's state on the network
and control it over Wi-Fi by sending the remote's codes down a wire.

It joins the **DeviceLink contract** (`api` 2, `device-link/docs/contract-v2.md`) as a `tape_deck`: found on the
network, it describes itself, and its own app (`android/kx393`) is drawn from what it says it has.

## Status (2026-11-17)

**Started away from the deck**: both manuals read, no photos or measurements yet.

| Requirement | Status |
|---|---|
| Know the state | Planned: from the microcontroller's 5 V mode pins and the port expander's bus; the display is driven directly, with no bus (`docs/plan.md`) |
| Remote control over Wi-Fi | In code, not tested: `POST /control?target=key&name=play`, the 11 keys of the service manual's table. The address (7F or 7A) is settled on the deck with `tools/ir_try.py` |
| Power over Wi-Fi | In code, not tested: `power_toggle` pulls the `KEY1` line low, which is what STANDBY/ON does |
| Easy to undo | Planned: wires on existing joints, nothing removed |
| DeviceLink | `/device`, discovery, Wi-Fi setup and updates from the shared base |
| Works with the amplifier | Works (rig, 2026-12-14: play with the amp in standby, the deck stopped within 2 s, the amp came on, warmed up, went to TAPE and the tape played on, 46 s after the key): the bridge announces `playing` and can be held (`docs/contract-v2.md`, Announcements and Hold). The deck has no pause, so held it is stopped and let go it plays on from there. The MR 780's bridge does the rest (`devices/mr780/firmware/wake.py`) |

Next: the photos (`docs/plan.md`, step 1), then the multimeter guide.

## Its own app

`android/kx393` is the KX-393's own app, drawn like its front panel: STANDBY/ON beside the cassette door, the amber
display (the four-digit counter in seven-segment figures, the level meter, the REC, Dolby and tape legends) and the
keys as the deck pairs them: □ ▷, intro scan, ◁◁ ▷▷, the music search, REC/PAUSE and REC MUTE, the counter's reset.

- **State (since 2026-12-09):** the bridge reads four of the microcontroller's mode lines (`firmware/lines.py`,
  `firmware/deck.py`) and `/state` carries `power`, `transport` and `counter`, which the app's display shows. On or
  standby is worked out (no line differs): unknown until something moves, then followed through the bridge's own
  STANDBY/ON and, since 2026-12-13, the panel's: `KEY1` going low that the bridge didn't pull, judged by what
  follows (nothing moving: STANDBY/ON). Not yet tried on the deck. A wind started on the panel has no direction, and the counter holds from a reset sent by the bridge.
  `tape`, `dolby` and the meter are not read: the display's lines sit at −21 V.
- **The amp and the deck, one touch apart** (`android/core` `Siblings.kt`), as with the CD-S300: the MR 780's tape
  input, linked to this deck, opens this app; "‹ MR 780" goes back.
- **Updates:** of itself (releases `app-kx393-<n>`, `python3 tools/publish_app.py --app kx393`) and of the bridge
  (releases `kx393-<version>`).

## Documents

| Document | Contents |
|---|---|
| [`docs/plan.md`](docs/plan.md) | The plan, the safety rules, the open decisions and the ideas |
| [`docs/research.md`](docs/research.md) | What the owner's manual and the service manual say: the microcontroller's pins, the display map, the flat, the power supply, the remote codes |
| [`docs/measurements.md`](docs/measurements.md) | The bench measurements and the log of what was done |

The manuals stay in the local copy only, in `docs/manual/` (copyrighted, not on GitHub). The service manual is
`Yamaha-KX493-tape-sm.pdf` from audiocircuit.dk (covers both models).

## Folders

- `firmware/`: the Pico's program (MicroPython).
  - This project's: `ponte.py` (the program), `device.py` (`/device`), `ir_codes.py` (the remote codes), `ir.py`
    (the IR line), `panel.py` (STANDBY/ON on the `KEY1` line) and `control.py` (the `/control` and `/ir` routes).
  - **Copies of the shared base** (`firmware-base/` at the repository's root): `wifi.py`, `web.py`, `ota.py`,
    `udp.py`, `listeners.py`, `backlog.py` and `main.py`. Change them there and copy with
    `python3 firmware-base/copy_base.py --all` from the repository's root, never here.
  - `main.py` (the update gatekeeper) only goes to the Pico by USB; everything else goes over Wi-Fi.
- `tools/`: the tests on the computer, `send.py` (update over Wi-Fi; `--publish` makes the GitHub release the app
  updates from) and `ir_try.py` (settles the remote's address on the deck). `send.py`, `test_wifi.py` and
  `test_listeners.py` come from the base.
- `captures/`: logic-analyzer captures, when there are any.

## Test on the computer

```sh
for t in wifi listeners backlog device ir control hold; do python3 tools/test_$t.py; done
python3 ../../firmware-base/copy_base.py --check    # are the base copies up to date?
```

`test_ir.py` compares the codes with the `groove-rig` model (`~/Projects/groove-rig`).

## Install on the Pico (by USB, once)

```sh
mpremote fs cp firmware/*.py : + reset
```

With no saved network, the Pico opens the `DeviceLink-KX393-XXXX` network (key `amplink-setup`): join it and open
`http://192.168.4.1/`, the Pico's own setup page (each device's app finds the bridge on the Wi-Fi from then on). From then on, updates go over Wi-Fi: `python3 tools/send.py`, or from the app once a
release is published (`python3 tools/send.py --publish`).
