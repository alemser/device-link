# SL-3 (devices/sl3)

The fifth modified device, after the SP103 (`devices/sp103`), the MR 780 (`devices/mr780`), the CD-S300
(`devices/cds300`) and the KX-393 (`devices/kx393`): the **Technics SL-3**, a jacket-size linear-tracking automatic
turntable. A Raspberry Pi Pico 2 W inside it will publish the turntable's state on the network and press its keys
over Wi-Fi.

It joins the **DeviceLink contract** (`api` 2, `device-link/docs/contract-v2.md`) as a `turntable`: found on the
network, it describes itself, and the DeviceLink app builds its screen from that description.

## Status (2026-12-12)

**Started away from the turntable**: both manuals read, no photos or measurements yet.

| Requirement | Status |
|---|---|
| A Pico 2 W fits inside | Very likely: a service video shows about 40 × 90 mm of bare floor under the platter, right of the spindle. The height under the platter and Wi-Fi under the aluminium are to be tested first (`docs/research.md`, "Room for a Pico 2 W") |
| Know the state | Planned: from the microcontroller's 5 V pins (playing, rest, arm moving, speed, record, repeat, the arm's position). The synchro-rec jack gives "playing" with no soldering |
| Control over Wi-Fi | Planned: start, stop, cueing, repeat. The keys are a scanned matrix, so the way to press them is settled after a logic-analyzer capture |
| Power over Wi-Fi | Not possible: the power switch cuts everything. The switch stays in and the turntable idles |
| Easy to undo | Planned: wires on existing joints, nothing removed |
| DeviceLink | In code, not on a Pico yet: `/device`, discovery, Wi-Fi setup and updates from the shared base. No state field and no key until the wires are in |

Next: `docs/plan.md`, step 1 (does it play, does a Pico fit, the photos).

## Documents

| Document | Contents |
|---|---|
| [`docs/plan.md`](docs/plan.md) | The plan, the safety rules, the open decisions |
| [`docs/research.md`](docs/research.md) | What the manuals say: the power supply, the microcontroller's pins, the keys, the synchro-rec jack, the boards and the way in, room for the Pico |
| [`docs/pico-placement.html`](docs/pico-placement.html) | The two places for the Pico drawn from above, with the wires' routes and lengths, and the power question (in Portuguese, for the bench; published at https://claude.ai/artifact/Sd1cF46Ssw3eDmD5d4DdLJ) |
| [`docs/measurements.md`](docs/measurements.md) | The bench measurements (expected values for now) and the log of what was done |

The manuals stay in the local copy only, in `docs/manual/` (copyrighted, not on GitHub): the service manual
`sl-3-service-manual.pdf` and the operating instructions `sl-3-owners-manual.pdf`, each with archive.org's OCR text
beside it. Both from archive.org (`manual_SL3_SM_TECHNICS`, `manual_SL3_OM_TECHNICS_EN`).

## Folders

- `firmware/`: the Pico's program (MicroPython).
  - This project's: `ponte.py` (the program) and `device.py` (`/device`).
  - **Copies of the shared base** (`firmware-base/` at the repository's root): `wifi.py`, `web.py`, `ota.py`,
    `udp.py`, `listeners.py`, `waits.py`, `pio_ring.py` and `main.py`. Change them there and copy with
    `python3 firmware-base/copy_base.py --all` from the repository's root, never here.
  - `main.py` (the update gatekeeper) only goes to the Pico by USB; everything else goes over Wi-Fi.
- `tools/`: the tests on the computer and `send.py` (update over Wi-Fi; `--publish` makes the GitHub release the app
  updates from). All but `test_device.py` come from the base.
- `captures/`: logic-analyzer captures, when there are any.

## Test on the computer

```sh
for t in wifi listeners web device; do python3 tools/test_$t.py; done
python3 ../../firmware-base/copy_base.py --check    # are the base copies up to date?
```

## Install on the Pico (by USB, once)

```sh
mpremote fs cp firmware/*.py : + reset
```

With no saved network, the Pico opens the `DeviceLink-SL3-XXXX` network (key `amplink-setup`): in the DeviceLink app,
"Set up a new device's Wi-Fi". From then on, updates go over Wi-Fi: `python3 tools/send.py`, or from the app once a
release is published (`python3 tools/send.py --publish`).
