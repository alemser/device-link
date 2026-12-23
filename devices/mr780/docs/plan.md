# Plan: decisions that stand, and what is open

The goals of 2026-11-07 are met: the bridge knows the amp's state, writes on its display and controls it without the
remote. How it got here: `history/plan-2026-11.md`. Before any new connection to the amp, read `circuit.md`, "Traps".

## Safety

- The MR 780 plugs straight into the mains (230 V) and has valves: **high voltages inside**, also for a few minutes
  after switching off. Always: rear switch off, cable out of the socket, wait about 5 minutes.
- Don't touch the standby supply (`MR780-SMPS-D`) or the valve board.
- The Pico's 5 V comes from the amp's line 18: **never plug the Pico's USB into a computer while it is in the amp**.

## Decisions that stand

| Decision | Why |
|---|---|
| No Raspberry Pi Zero inside the amp (2026-11-08) | A new supply, and a computer's noise next to valves and phono |
| Nothing on the amp is cut or desoldered for a modification (2026-11-18). A repair may solder, and take out a failed part (2026-12-17) | Easy to undo |
| No more boards are made (2026-12-23) | `interposer-rev3.md` stays for others |
| MONO is never pressed (2026-12-22) | The owner has no use for it |
| Bass, mid, treble and balance stay on their knobs | Analogue, in the signal path. DIRECT already switches the tone control off |

## Open: the display and the meters

**Closed by the owner on 2026-12-23**: the device is complete as it is. What follows, here and in the
next section, is known and left undone; none of it is planned.

Found by a review of the firmware on 2026-12-23, **by reading the code; none was reproduced**. They need the amp to be
tested. Seven others of the same review are fixed (8f3a21a).

| # | Where | What happens |
|---|---|---|
| 1 | `glass.py` | DIM pressed on the panel while the meters run does nothing on the tube, and the press can be lost |
| 2 | `glass.py` | DIM from the app while the meters run is answered "the display did not take it" about once in ten, though it did |
| 3 | `glass.py` | The meters' timer sends even when the display is not the Pico's: wrong characters are possible |
| 4 | `glass.py` | After a pause of the bus (tuner settling, warm-up) the Pico's idea of who has the display can be wrong until it restarts. Can happen without the meters |
| 5 | `writer.py` | A memory collection can delay a send into the next screen. Only if it takes over about 12 ms: not measured |
| 6 | `glass.py` | After a wrong read-back the names stop, as designed, but the meters start again, without end |

Seen once in the demo of 2026-12-23: the meters stopped for 2.3 s, once in 553 updates. Cause not known.

## Open: the rest

- **The meters with real music on the present firmware.** They worked with music on 2026-12-22, and in the demo on
  2026-12-23 (`measurements.md`). The switch is off in the amp's settings.
- **Setup network:** it opens by itself after 2 minutes without the home Wi-Fi, its key is public, and it takes
  firmware. All bridges (`firmware-base/`).
- **Q20**, removed in the repair, has no replacement yet (`repair-2026-12.md`).
- **An intermittent contact** in the headphone or speaker path was seen on 2026-12-22; the VOLUME knob was found
  pushed too far onto its shaft that evening. Not seen again; cause not known.

## Ideas, not planned

Offered on 2026-12-23 and not wanted by the owner now: the song on line 2; the amp's remote driving the linked devices;
a volume per input; dimming the display after a while; the sleep timer and heat warnings on the display.
