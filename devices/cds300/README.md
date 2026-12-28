# CD-S300 (devices/cds300)

The **Yamaha CD-S300** CD player with a Raspberry Pi Pico 2 W inside: it reads what the display shows, publishes the
state on the network, and controls the player over Wi-Fi by sending the remote's codes down a wire. On the DeviceLink
contract ([`docs/contract-v2.md`](../../docs/contract-v2.md)) as a `cd_player`.

## Status

**In the player and working** since 2026-11-16:

| Requirement | Status |
|---|---|
| Know the exact state | The display reader (`firmware/display.py`, `vfd.py`) publishes `transport` (playing, paused, stopped, loading, open), the track and elapsed time, and the disc's track count and total time |
| Remote control over Wi-Fi | `POST /control?target=key&name=play` (30 keys), sent as NEC IR down a wire to the receiver's output |
| Easy to undo | Six wires soldered on top of existing joints; nothing removed |
| DeviceLink | Discovered by its app, described by `/device`, firmware updates from the GitHub release |

**The player can be held** (the base's `hold.py`; `docs/contract-v2.md`, Announcements and Hold): when it
starts playing, from its panel, its remote or the app, the bridge announces it on the Wi-Fi; an amplifier that has to
warm up first (the MR 780, `devices/mr780/firmware/wake.py`) asks it to wait, and lets it go when ready. Held, the
player is paused (the amp is off, nobody hears the second or two that played); let go, the track starts again from
0:00 with the remote's number keys (paused, they only cue the track) and a play. The bridge knows nothing of the amplifier: no settings,
no addresses, and a play is never refused. A hold ends by itself after 90 s, or when the person stops the player.

**A skip is announced** (`skip`, in the same section of the contract; `firmware/skip.py`), so whoever follows the music
knows that what comes next does not continue it. What the bridge can tell:

| The person | Announced |
|---|---|
| Presses next, previous or a number through the bridge (an app, `/control`) | Yes, as the key goes out |
| Uses the remote or the panel to reach an earlier track, one further than the next, or the start of the same one; or any other track while paused | Yes, from what the display shows |
| Presses next on the remote or the panel while it plays | **No**: the display shows the same as when the track ends |
| Nobody: the bridge starts the track again after a hold | No |

With an icon lit that isn't mapped, the display's jumps are not announced: in repeat, shuffle or a program the player
jumps by itself. Repeat and shuffle light one, and so does the time remaining (`docs/protocol.md`); a program was not
tried. A track of two digits from the remote shows two tracks, one after the other, and is announced twice. The rules were
run on what the player really showed (`captures/2026-12-28-skips.json`); the remote and the panel themselves were not tried.

What is still open is in `docs/plan.md` ("Open") and `docs/protocol.md` (icons still to map: A-B, program,
USB mode, Pure Direct, dimmer).

## How it works

- **The display:** a VFD with its controller inside the glass, driven by 4 lines (`FL_/CS`, `FL_CLK`, `FL_DATA`,
  `FL_/RST`) at 3.3 V on the 15-way flat cable between the main board (`CB304`) and the front board (`CB701`). The
  microcontroller sends the 12 characters as ASCII and draws the icons as two custom characters (`docs/protocol.md`).
  The Pico listens with the PIO, never driving the lines.
- **The remote:** NEC, address 79/86, every key in the service manual (`docs/research.md`). The Pico pulls the
  receiver's output (`U701`, leg C) low, as the SP103 does.
- **Power:** the Pico runs from `D+5` (pin 5 of `CB301`), so it is on whenever the CD player is. The player has no
  standby: its front button switches the 230 V (`docs/plan.md`, "Power on and off").

## Its own app

`android/cds300` is the CD-S300's own app, drawn like its front panel: the tray with its eject key, the 12-character
VFD dot by dot with the CD, ▶ and ❚❚ icons, the transport keys under their silk-screened symbols (hold ⏮ or ⏭ to
search), the disc's tracks to touch (the remote's number keys) and the remote's play modes. It uses only the routes
every bridge has (`/device`, `/state`, `/events`, `/control`, `/update`); the bridge needs nothing new.

- **The amp and the player, one touch apart** (`android/core` `Siblings.kt`): on the MR 780's app, the input linked to
  this player opens this app, at the address the amp found; "‹ MR 780" goes back, with a fade, as if both were one
  app. Started on its own, the app offers "MR 780 ›" across to the amp's.
- **No standby:** the power key switches the mains, so the bridge is off with the player. The app says so and opens
  the panel by itself when the bridge answers again.
- **With the MR 780** (`android/core`, `AmpGate.kt`): while the player is held, the line under the display says what
  the amp is doing and counts its warm-up down, read from the amp. Before a play with the amp on another input, the
  app asks the Oceano whose groove-rig reads the amp whether anything plays there: nothing, and it switches the amp to
  the CD and plays; something, and it says so and leaves it; no such Oceano, and it asks the person. Only with the
  amp's "Switch to its input" on (the MR 780 app, Source).
- **Updates:** of itself (releases `app-cds300-<n>`, `python3 tools/publish_app.py --app cds300`) and of the bridge
  (releases `cds300-<version>`, `tools/send.py --publish`), offered at the top of the panel.
- **To check on the device:** which of the display's other icons (PROG, A-B...) are lit. The bridge reads only ▶, ❚❚ and CD
  (`firmware/vfd.py`), so the app draws the others unlit.

## Documents

| Document | Contents |
|---|---|
| [`docs/plan.md`](docs/plan.md) | Safety, the wiring, the decisions, what is open, the ideas |
| [`docs/research.md`](docs/research.md) | What the service manual and the photos say: display, connectors, power supply, microcontroller, remote codes |
| [`docs/measurements.md`](docs/measurements.md) | The bench measurements and the log of what was done |
| [`docs/protocol.md`](docs/protocol.md) | The display bus as captured with the logic analyzer, and the icon map |
| [`docs/measurement-guide.html`](docs/measurement-guide.html) | The illustrated bench guide (published as an artifact), with photos in `docs/guide/` |

The service manual stays in the local copy only, in `docs/manual/` (copyrighted, not on GitHub).

## Photos (`docs/images/`, 2026-11-16)

| Photo | Shows |
|---|---|
| `20261116_082804.jpg` | The front board from behind, with the flat cable's silkscreen next to `CB701`, and part of the power supply |
| `20261116_082821.jpg` | Corner of the power supply, with `CB807` (4 wires to the front board: VFD filament and −27 V) |
| `20261116_082833.jpg` | The power supply: rectifiers, capacitors and the transformer connector |
| `20261116_082851.jpg` | Rear: analogue, coaxial and optical outputs |
| `20261116_082858.jpg` | Rear: label (230 V, 50 Hz, 13 W) and the 2-pin power inlet |
| `20261116_082908.jpg` | Front, left: power button, USB, CD/USB, PURE DIRECT |
| `20261116_082914.jpg` | Front, centre: tray and display |
| `20261116_082918.jpg` | Front, right: the transport keys |
| `20261116_083847.jpg` | `CB304` on the main board, close up: one window per line, contact visible |
| `20261116_083859.jpg` | `CB304` from the other side, with the flat's blue stiffener and the connector's joints |
| `20261116_084546.jpg` | The 15 joints of `CB701` behind the front board, and the display's series resistors |
| `20261116_084556.jpg` | The silkscreen naming the 15 lines on the front board, and `W702` (filament and −27 V) |
| `20261116_084609.jpg` | Behind the front board, around `IC702`, with the insulating plastic sheet |
| `20261116_084629.jpg` | Main board: `IC2` (LC786922) and the optical pickup connector |
| `20261116_084644.jpg` | Main board: power connector `CB301` with its names, `IC7`, `IC303`, and `CB304` with the line names |
| `20261116_084657.jpg` | The analogue output board (the two NJM2068) |
| `20261116_111148.jpg` | The display lit, without the front panel: the 12 characters, the icons and the glass's pins |
| `20261116_111152.jpg` | The USB and PURE DIRECT boards, with their LEDs and keys |
| `20261116_111202.jpg` | Overview without the front panel (chassis stamped 18 AUG 2017) |
| `20261116_111455.jpg` | Behind the PURE DIRECT board: `W701A`, `W703`, `D702` |
| `20261116_111459.jpg` | Behind the display: the traces from the glass |
| `20261116_111503.jpg` | Behind the IR receiver: the 3 legs of `U701` and the `IC702` gate |
| `20261116_111509.jpg` | Behind `CB701`: the display resistors `R701` to `R704` |
| `20261116_111519.jpg` | Behind `CB701` with the labels, `W702` (high voltage) next to it, and `CB301` on the main board |

## Folders

- `firmware/`: the Pico's program; `ponte.py` starts it. The player's own files: `device.py` (`/device`), `display.py`
  (the PIO sniffer), `vfd.py` (the display's text and the player's state), `skip.py` (when the music was sent elsewhere), `ir.py` and `ir_codes.py` (the remote),
  `control.py` (`/control`, `/ir`).
- `tools/`: the tests, `send.py`, and `fl_decode.py` (reads logic-analyzer captures). `test_ir.py` compares the codes
  with `~/Projects/groove-rig`.
- `captures/`: logic-analyzer captures (`.lac`), and what the display showed through skips, modes and holds
  (`2026-12-28-skips.json`, replayed by `test_skip.py`).

Which files are copies of the shared base, how to test, install over USB and update over Wi-Fi:
[`firmware-base/README.md`](../../firmware-base/README.md).
