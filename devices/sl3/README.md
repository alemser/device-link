# SL-3 (devices/sl3)

The fifth modified device, after the SP103 (`devices/sp103`), the MR 780 (`devices/mr780`), the CD-S300
(`devices/cds300`) and the KX-393 (`devices/kx393`): the **Technics SL-3**, a jacket-size linear-tracking automatic
turntable. A Raspberry Pi Pico 2 W inside it will publish the turntable's state on the network and press its keys
over Wi-Fi.

It joins the **DeviceLink contract** (`api` 2, `device-link/docs/contract-v2.md`) as a `turntable`: found on the
network, it describes itself, and its own app (`android/sl3`) is drawn from what it says it has.

## Status (2026-12-12)

**Started away from the turntable**: both manuals read, no photos or measurements yet.

| Requirement | Status |
|---|---|
| A Pico 2 W fits inside | Very likely: a service video shows about 40 × 90 mm of bare floor under the platter, right of the spindle. First choice is the front, by the main board's right-hand end, if it has the room; both are measured on opening (`docs/research.md`, "Room for a Pico 2 W") |
| Know the state | Planned, and the wiring reviewed against the schematic: nine direct wires at 5 V or less (playing, rest, arm in and out, the arm's position, record, repeat, size, speed). The synchro-rec jack gives "playing" with no soldering |
| Control over Wi-Fi | Planned: start, stop, cueing, repeat, with no parts: the Pico follows the key scan and drives the key's input line during its pulse (the matrix is read from the schematic: four keys on four nets). One bench test decides it: whether the inputs take 3.3 V as high |
| Power over Wi-Fi | Not possible: the power switch cuts everything. The switch stays in and the turntable idles |
| Easy to undo | Planned: the Pico and fifteen wires on existing joints, nothing added and nothing removed |
| DeviceLink | In code, not on a Pico yet: `/device`, discovery, Wi-Fi setup and updates from the shared base. No state field and no key until the wires are in |

Next: `docs/plan.md`, step 1 (does it play, does a Pico fit, the photos).

## Its own app

`android/sl3` is the SL-3's own app ("SL-3" on the phone), written on 2026-12-12 **ahead of the bridge**: against the
state and the keys the bridge will publish once the wires are in (`docs/plan.md`, "What the bridge publishes"), and
never yet run against a turntable. Where the other devices' apps are black front panels, this one is the silver
turntable seen from above:

- **The record** is there when the turntable's sensor finds one, at the size it measured, and turns at the speed in
  use. What is drawn on its label means nothing: the turntable only knows the size.
- **The arm** reaches forward from the black upper cabinet to where the stylus is, with the red pointer above it in
  the groove scale's window. Off the record (at rest, on its way, cueing up) it throws a shadow.
- **The upper cabinet's printing** says what the turntable is doing (no record, ready, starting, playing, stylus up,
  returning), the record's size and speed, and how long this side has played.
- **The front edge**, under it: the power switch (only shown: it cuts the bridge too) and repeat, cueing, start and
  stop in the turntable's order, with repeat's lamp. A key is out of reach until the bridge lists it.
- **The stylus's hours**, counted by the bridge from the turntable's own "playing" line (`firmware/stylus.py`): to
  the second, and without the Oceano, which estimates the same from the records it recognises. "New stylus" sets
  them to zero, "Correct" to the hours a used stylus came with.
- **The record's tracks**, when a "now playing" provider names the record: the side's tracks with the one under the
  stylus lit, and a touch on a track sends the arm to where it begins. "Forward" and "Back" move the arm a step by
  hand, "Next" to whatever follows this track; the three stay on the page like the turntable's own keys, dimmed
  while the arm cannot be sent. Where a track begins is worked out from the tracks' lengths and from
  where the stylus is, so the arm lands a little early (`docs/plan.md`, "Tracks"). The bridge's part (`POST /arm`)
  waits for the wires; until then this works in the demo, whose record is its own.
- **The provider** is an Oceano on the Wi-Fi (its `GET /status`, as it is today), and the app finds it by itself:
  nothing to set, no screen for it. The record it names shows as a sleeve (cover, track, side, how far into it) over
  the side's tracks, with a lamp and "Oceano" beside the heading; without one the app is the same, less the record.
  In the demo that record takes the place of the demo's made-up one.
- **Switched off** is what the app shows when the bridge does not answer; it opens by itself when it does.
- **A demo**, from the page that looks for the turntable ("See a demo"): the app over an SL-3 inside it
  (`turntable/Demo.kt`), for seeing it before the turntable is wired. Its keys do what the turntable's do, a side
  lasts three minutes so that its end is seen (the screen stays on while the record turns), and a plate at the top
  says it is a demo and changes what is on the platter. The app opens on it until it is left; when the real turntable answers on the Wi-Fi, the plate offers it.
- **The amp and the turntable, one touch apart** (`android/core` `Siblings.kt`): the MR 780's phono input, linked to
  this turntable, opens this app; "‹ MR 780" goes back.
- **Updates:** of itself (releases `app-sl3-<n>`, `python3 tools/publish_app.py --app sl3`) and of the bridge
  (releases `sl3-<version>`). Its own update needs no turntable: the search, the demo and "switched off" offer it
  too, so the app is brought up to date over the internet before the bridge exists.

`android/gradlew -p android :sl3:testDebugUnitTest` draws its pages to `android/sl3/build/pictures/`, without a phone
and without the turntable. On a phone it runs against `tools/simulator.py`, an SL-3 on the computer that serves what
the wired bridge will (`python3 tools/simulator.py --port 8783 --fast 20`, then `adb reverse tcp:8783 tcp:8783` and
`127.0.0.1:8783` typed into the app): tried that way on a Galaxy S26 on 2026-12-12, every key and the stylus's hours,
and the demo on the same phone (the keys, a whole side to its end, a single, an empty platter).
The colours (a silver cabinet, red lamps) and the sizes in the drawing come from the manuals' photographs, to be
checked against the turntable when it arrives.

## Documents

| Document | Contents |
|---|---|
| [`docs/plan.md`](docs/plan.md) | The plan, the safety rules, **the wiring** (every connection, where to solder it, which Pico pin), the open decisions |
| [`docs/research.md`](docs/research.md) | What the manuals say: the power supply, the microcontroller's pins, the keys, the synchro-rec jack, the boards and the way in, room for the Pico |
| [`docs/pico-placement.html`](docs/pico-placement.html) | The two places for the Pico drawn from above, with the wires' routes and lengths, and the power question (in Portuguese, for the bench; published at https://claude.ai/artifact/Sd1cF46Ssw3eDmD5d4DdLJ) |
| [`docs/measurements.md`](docs/measurements.md) | The bench measurements (expected values for now) and the log of what was done |

The manuals stay in the local copy only, in `docs/manual/` (copyrighted, not on GitHub): the service manual
`sl-3-service-manual.pdf` and the operating instructions `sl-3-owners-manual.pdf`, each with archive.org's OCR text
beside it. Both from archive.org (`manual_SL3_SM_TECHNICS`, `manual_SL3_OM_TECHNICS_EN`).

## Folders

- `firmware/`: the Pico's program (MicroPython).
  - This project's: `ponte.py` (the program), `device.py` (`/device`), `rail.py` (`/rail`: the weak 5 V, watched by
    the Pico) and `stylus.py` (the stylus's hours counter,
    not used by the program until the "playing" wire is in).
  - **Copies of the shared base** (`firmware-base/` at the repository's root): `wifi.py`, `web.py`, `ota.py`,
    `udp.py`, `listeners.py`, `backlog.py`, `waits.py`, `pio_ring.py` and `main.py`. Change them there and copy with
    `python3 firmware-base/copy_base.py --all` from the repository's root, never here.
  - `main.py` (the update gatekeeper) only goes to the Pico by USB; everything else goes over Wi-Fi.
- `tools/`: `simulator.py` (above), the tests on the computer and `send.py` (update over Wi-Fi; `--publish` makes the GitHub release the app
  updates from). All but `test_device.py`, `test_rail.py` and `test_stylus.py` come from the base.
- `captures/`: logic-analyzer captures, when there are any.

## Test on the computer

```sh
for t in wifi listeners backlog web device rail stylus; do python3 tools/test_$t.py; done
python3 ../../firmware-base/copy_base.py --check    # are the base copies up to date?
```

## Install on the Pico (by USB, once)

```sh
mpremote fs cp firmware/*.py : + reset
```

With no saved network, the Pico opens the `DeviceLink-SL3-XXXX` network (key `amplink-setup`): join it and open
`http://192.168.4.1/`, the Pico's own setup page (each device's app finds the bridge on the Wi-Fi from then on). From then on, updates go over Wi-Fi: `python3 tools/send.py`, or from the app once a
release is published (`python3 tools/send.py --publish`).
