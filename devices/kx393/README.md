# KX-393 (devices/kx393)

The **Yamaha KX-393** cassette deck with a Raspberry Pi Pico 2 W inside: it publishes the deck's state on the network
and controls it over Wi-Fi by sending the remote's codes down a wire. On the DeviceLink contract
([`docs/contract-v2.md`](../../docs/contract-v2.md)) as a `tape_deck`.

## Status (2026-12-23)

**In the deck and working** since 2026-11-18, firmware `02a0235d`. Nothing on the deck was cut or removed.

| Feature | Status |
|---|---|
| Remote control over Wi-Fi | Works: `POST /control?target=key&name=play`. Record and rec mute not tried: they need a recordable tape |
| Power over Wi-Fi | Works: `power_toggle` pulls the `KEY1` line low, as STANDBY/ON does. The Pico stays on in standby |
| State: power, transport, counter | Works, from four of the microcontroller's lines ("State", below). Rec pause and recording follow the schematic, not tried |
| Tape type, Dolby, level meter | Not read: the display's lines sit at −21 V |
| Held for an amplifier's warm-up | Works (2026-12-14): with the amp in standby, play stopped within 2 s, the amp came on and went to TAPE, and the tape played on 46 s after the key. The deck has no pause, so held it is stopped |
| Quiet radio | The bridge transmits at 4 dBm: at full power its Wi-Fi is heard as a click once a second in play (`docs/measurements.md`, 2026-12-21) |

What is left is in [`docs/plan.md`](docs/plan.md), "Open".

## Its own app

`android/kx393` is the KX-393's own app, drawn like its front panel: STANDBY/ON beside the cassette door, the amber
display (the four-digit counter in seven-segment figures, the level meter, the REC, Dolby and tape legends) and the
keys as the deck pairs them: □ ▷, intro scan, ◁◁ ▷▷, the music search, REC/PAUSE and REC MUTE, the counter's reset.

- **State:** the bridge reads four of the microcontroller's mode lines (`firmware/lines.py`,
  `firmware/deck.py`) and `/state` carries `power`, `transport` and `counter`, which the app's display shows. On or
  standby is worked out (no line differs): unknown until something moves, then followed through the bridge's own
  STANDBY/ON and the panel's: `KEY1` going low that the bridge didn't pull, judged by what
  follows (nothing moving: STANDBY/ON; the panel's half not yet tried on the deck). A wind started on the panel has no direction, and the counter holds from a reset sent by the bridge.
  `tape`, `dolby` and the meter are not read: the display's lines sit at −21 V.
- **No skip is announced** (`docs/contract-v2.md`, Announcements): a wind, or the music search, is not told to whoever
  follows the music.
- **The amp and the deck, one touch apart** (`android/core` `Siblings.kt`), as with the CD-S300: the MR 780's tape
  input, linked to this deck, opens this app; "‹ MR 780" goes back.
- **Updates:** of itself (releases `app-kx393-<n>`, `python3 tools/publish_app.py --app kx393`) and of the bridge
  (releases `kx393-<version>`).

## Documents

| Document | Contents |
|---|---|
| [`docs/plan.md`](docs/plan.md) | Safety, the wiring as soldered, what is open, the ideas |
| [`docs/research.md`](docs/research.md) | What the owner's manual and the service manual say: the microcontroller's pins, the display map, the flat, the power supply, the remote codes |
| [`docs/measurements.md`](docs/measurements.md) | The bench measurements and the log of what was done |

The manuals stay in the local copy only, in `docs/manual/` (copyrighted, not on GitHub). The service manual is
`Yamaha-KX493-tape-sm.pdf` from audiocircuit.dk (covers both models).

## Folders

- `firmware/`: the Pico's program; `ponte.py` starts it. The deck's own files: `device.py` (`/device`), `ir.py` and
  `ir_codes.py` (the remote), `panel.py` (STANDBY/ON), `control.py` (`/control`, `/ir`), `lines.py` and `deck.py` (the state).
- `tools/`: the tests, `send.py`, and `ir_try.py` (tries a remote code on the deck). `test_ir.py` compares the codes
  with `~/Projects/groove-rig`.

Which files are copies of the shared base, how to test, install over USB and update over Wi-Fi:
[`firmware-base/README.md`](../../firmware-base/README.md).
