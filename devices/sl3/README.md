# SL-3 (devices/sl3)

The fifth modified device, after the SP103 (`devices/sp103`), the MR 780 (`devices/mr780`), the CD-S300
(`devices/cds300`) and the KX-393 (`devices/kx393`): the **Technics SL-3**, a jacket-size linear-tracking automatic
turntable. A Raspberry Pi Pico 2 W inside it publishes the turntable's state on the network and presses its keys
over Wi-Fi.

It joins the **DeviceLink contract** (`api` 2, `device-link/docs/contract-v2.md`) as a `turntable`: found on the
network, it describes itself, and its own app (`android/sl3`) is drawn from what it says it has.

## Status (2026-12-27)

| Requirement | Status |
|---|---|
| A Pico 2 W inside | In, on the floor right of the spindle, all its wires soldered (`docs/plan.md`, "The wiring") |
| Its power | A phone charger, on first and off last, until the owner buys the parts of the regulator proposed for it (`docs/plan.md`, "Open decisions") |
| The sound with the Pico inside | Fine, by the owner's ear (2026-12-27) |
| Know the state | Works (2026-12-27, `docs/measurements.md`); an empty platter too; a 17 cm record not tried yet |
| Control over Wi-Fi | Works (2026-12-27): start, stop, cueing, repeat, the arm's steps and searches, the speed; from the app too, on the owner's phone |
| The arm's place, for a listener to remember | `arm.pulses` in the state works (2026-12-29, `docs/measurements.md`). `POST /arm?pulses=N` in use from the app (2026-12-30) |
| Previous and next track | The bridge's `POST /arm`, tried on the turntable (2026-12-28), and the app: jumps to tracks 2 and 3 of a side came down within some 5 s of their beginnings (2026-12-30, `docs/measurements.md`). A jump back to the first track lands some 40 s into it (issue 17). How: `docs/plan.md`, "Tracks" |
| A skip announced on the Wi-Fi | `skip` (`docs/contract-v2.md`, Announcements) as the arm sets off for another place on the record: sent from an app, or by hand with start or stop held (`firmware/skip.py`). Stop held on the turntable itself is told only once the arm stands still, some 2 s after it is let go: until then it looks like a return. Tested on the computer, on the transports of nine real jumps |
| Power over Wi-Fi | Not possible: the power switch cuts the turntable. The bridge says `standby` |
| Easy to undo | Wires on existing joints, nothing removed |
| Where the stylus is | Published from the arm motor's pulses, and drawn by the app; tested on the computer only |

## Its own app

`android/sl3` is the SL-3's own app ("Technics SL-3" on the phone), written against `docs/plan.md`, "What the bridge
publishes", and working with the turntable since 2026-12-27. Where the other devices' apps are black front panels, this one is the silver
turntable seen from above:

- **The record** is there when the turntable's sensor finds one, at the size it measured, and turns at the speed in
  use. What is drawn on its label means nothing: the turntable only knows the size.
- **The arm** reaches forward from the black upper cabinet to where the stylus is, with the red pointer above it in
  the groove scale's window. Off the record (at rest, on its way, cueing up) it throws a shadow.
- **The upper cabinet's printing** says what the turntable is doing (no record, ready, starting, playing, stylus up,
  returning), the record's size and speed, and how long this side has played.
- **The front edge**, under it: the power switch (only shown: no key can press it) and repeat, cueing, start and
  stop in the turntable's order, with repeat's lamp. A key is out of reach until the bridge lists it.
- **The speed**: auto, 33 or 45, held by the bridge while the turntable's own selector stands at auto.
- **The stylus's hours**, counted by the bridge from the turntable's own "playing" line (`firmware/stylus.py`): to
  the second, and without the Oceano, which estimates the same from the records it recognises. "New stylus" sets
  them to zero, "Correct" to the hours a used stylus came with.
- **The record's tracks**, when a "now playing" provider names the record: the side's tracks with the one under the
  stylus lit, and a touch on a track sends the arm to where it begins. "Forward" and "Back" move the arm a step by
  hand and, held down, search until the finger is off; "Next" goes to whatever follows this track; the three stay on the
  page like the turntable's own keys, dimmed while the arm cannot be sent. Where a track begins is known from where the arm
  stood on earlier plays, which the Oceano keeps; without that it is worked out from the tracks' lengths and from where the stylus is, less
  closely (`docs/plan.md`, "Tracks").
- **The provider** is an Oceano on the Wi-Fi (its `GET /status`, as it is today), and the app finds it by itself:
  nothing to set, no screen for it. It is looked for and asked only while the stylus is down on a record, when what
  the speakers play is most likely this turntable. The record it names shows as a sleeve (cover, track, side, how far into it) over
  the side's tracks, with a lamp and "Oceano" beside the heading; without one the app is the same, less the record.
  With the stylus up the record stays as it was last heard; at rest it is forgotten.
- **Switched off** is what the app shows when the bridge does not answer; it opens by itself when it does. A bridge that
  answers with the turntable's switch off says "Off, at its power switch".
- **The amp and the turntable, one touch apart** (`android/core` `Siblings.kt`): the MR 780's phono input, linked to
  this turntable, opens this app; "‹ MR 780" goes back.
- **Updates:** of itself (releases `app-sl3-<n>`, `python3 tools/publish_app.py --app sl3`) and of the bridge
  (releases `sl3-<version>`). Its own update needs no turntable: the search and "switched off" offer it too.

`android/gradlew -p android :sl3:testDebugUnitTest` draws its pages to `android/sl3/build/pictures/`, without a phone
and without the turntable. On a phone it runs against `tools/simulator.py`, an SL-3 on the computer that serves what
the bridge does (`python3 tools/simulator.py --port 8783 --fast 20`, then `adb reverse tcp:8783 tcp:8783` and
`127.0.0.1:8783` typed into the app): tried that way on a Galaxy S26 on 2026-12-12, every key and the stylus's hours.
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
  - This project's: `ponte.py` (the program), `device.py` (`/device`), `lines.py` (reads the wires; `/lines`),
    `table.py` (what the turntable is doing), `keys.py` (presses the keys, by PIO), `control.py` (`/control`, `/arm`, `/stylus`),
    `stylus.py` (the stylus's hours) and `skip.py` (when the music was sent elsewhere).
  - **Copies of the shared base** (`firmware-base/` at the repository's root): `wifi.py`, `web.py`, `ota.py`,
    `room.py`, `gatekeeper.py`, `flash.py`, `udp.py`, `listeners.py`, `backlog.py`, `waits.py`, `pio_ring.py`, `pads.py`, `boot.py`
    and `main.py`. Change them there and copy with
    `python3 firmware-base/copy_base.py --all` from the repository's root, never here.
- `tools/`: `simulator.py` (above), the tests on the computer and `send.py` (update over Wi-Fi; `--publish` makes the GitHub release the app
  updates from). `test_device.py`, `test_table.py`, `test_keys.py`, `test_control.py`, `test_stylus.py` and `test_skip.py` are this project's; the rest come from the base.
- `captures/`: what was recorded on the turntable: the lines through a start, cueing and a stop, and every transport the
  bridge told through real jumps (replayed by `test_skip.py`).

## Test on the computer

```sh
for t in wifi listeners backlog web device table keys control stylus skip timers; do python3 tools/test_$t.py; done
python3 ../../firmware-base/copy_base.py --check    # are the base copies up to date?
```

## Install on the Pico (by USB, once)

```sh
mpremote fs cp firmware/*.py : + reset
```

With no saved network, the Pico opens the `DeviceLink-SL3-XXXX` network (key `amplink-setup`): join it and open
`http://192.168.4.1/`, the Pico's own setup page (each device's app finds the bridge on the Wi-Fi from then on). From then on, updates go over Wi-Fi: `python3 tools/send.py`, or from the app once a
release is published (`python3 tools/send.py --publish`).
