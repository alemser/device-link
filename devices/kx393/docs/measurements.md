# Measurements

The bench measurements on this unit, and the log of what was done. Expected values come from the service manual
(`docs/research.md`) once it is here.

## `CB8` (front board, from behind; 2026-11-17)

Looking at the front board from behind (photo `docs/images/cb8-closeup.jpg`): the top row has 14 joints, the bottom row
13. Positions count from the left.

**The left end is line 1.** The three left joints of the bottom row run down to `SW2` and `R168`/`R169` (the key
ladder). The top row's 4th to 11th joints run up to the 8 square pads (the display: `F`, `F`, `P10` … `P5`).

| Joint | Line | Measured (deck unplugged) |
|---|---|---|
| top 1 | 1 `G` | 0 Ω to the chassis (flat in) |
| bottom 1 | 2 `KEY1` | Flat out, against top 1: open, 1.17 kΩ with STOP, 2.92 kΩ with PLAY |
| top 4 | 7 `F` | Held about 1.6 V for a while after unplugging (the FL POWER capacitors) |

STANDBY/ON is not on the front board (`SW1` → `CB5`, main board): with the flat out it doesn't reach `CB8`.

With the flat in, the volts (deck plugged in, against top 1):

| Joint | Line | Standby | On |
|---|---|---|---|
| bottom 1 | `KEY1` | 4.86 V | 4.86 V |
| top 2 | `KEY2` | 4.86 V | 4.86 V |
| bottom 2 | `REM` | 4.74 V | 4.74 V |
| bottom 3 | `+5V` | 4.90 V | 4.90 V |

So `+5V` lives in standby, as the schematic says, and the deck works with the flat back in.

**Don't trust ohms here with the deck unplugged.** With the flat in, lines 2 to 4 read about 30 Ω to ground (and
`+5V` 1.41 kΩ), yet they sit at 4.8 V once powered. The meter's current finds paths through the unpowered chips.
Check the lines in volts.

## `IC12` legs and `P10`, before the state wires (2026-12-09)

DC volts against the chassis (the screw by `µ-COM`), deck in standby unless said.

| Where | Standby | On | Note |
|---|---|---|---|
| Leg 1 (`KEY1`) | 4.71 V | | The count check |
| Leg 22 (`REM`) | 3.68 V | | The count check (3.66 V on 2026-11-18) |
| Leg 25 (not used) | 0 V | | The count check |
| Leg 7 (reel pulse) | 4.49 V | | |
| Leg 21 (bias) | 4.5 V | | 4.4 V in play on the schematic |
| Leg 23 (capstan motor) | 0 V | | 4.8 V in play on the schematic |
| Leg 32 (rec/PB select) | 4.94 V | | 4.8 V in play on the schematic |
| `P10` (`CB8` top 6) | −20 V, moving around −19 to below −20 | 4.6 V | **No wire to the Pico**: the display line is pulled to the −21 V supply when off |

So legs 7, 21, 23 and 32 take plain wires (0 to 5 V on and in standby). On or standby needs another source than `P10`.

## State wires on `IC12`, soldered underneath (2026-12-09)

Soldered on the solder side of the main board, on the joints of `IC12`. The silkscreen there numbers the legs
(1, 5, 10 … 26 on one row, 27, 30, 35 … 52 on the other). Plain wires, no resistors.

| Wire | `IC12` leg | Signal | Pico pin | GPIO |
|---|---|---|---|---|
| Purple | 7 | Reel pulse | 17 | GP13 |
| Yellow | 21 | Bias (low: on) | 14 | GP10 |
| Brown | 23 | Capstan motor | 11 | GP8 |
| Grey | 32 | Rec/PB select (high: play) | 16 | GP12 |

The brown wire first went on leg 23 with too much solder and bridged legs 22–23: `REM` idles high, so the motor ran
in standby (leg 23 at 2 to 2.5 V). The owner took the wire off and cut the bridge with a knife. Bridge test after
that, 200 Ω range: 20–21 58.6, 21–22 59.2, 6–7 57.7, and 22–23, 23–24, 29–30, 30–31, 31–32, 32–33, 7–8 all out of
range. No bridges. The brown wire went back on leg 23 with a short tinned end and no new solder.

This yellow wire is not the `KEY1` wire from `CB8`, which is yellow too and goes to Pico pin 10.

The first try, the same day, was on the legs' shoulders from the component side (1.78 mm pitch) and bridged legs
7–8 and 20–21: the deck would not switch on, the mechanism ran by itself and the display blinked. With the wires off
and the bridges cleaned the deck worked again and played a tape. To look for a bridge: board unpowered, the meter's
200 Ω range, a pair of neighbours reads the same as the probes held together (1.0 on the owner's meter) when bridged,
and 56 or more, or out of range, when free. The 2M range shows 0.00 for anything under about 1 kΩ and tells nothing.

## The four lines through the Pico, first pass (2026-12-09)

Firmware `lines.py` (`GET /lines`), keys sent through the bridge, a tape in the deck.

| Mode | Motor | Bias | Rec/PB | Reel pulse |
|---|---|---|---|---|
| On, stopped | high for the first 40 s after the Pico's boot, low after later stops | high | high | none |
| Play | high | high | high | 3 Hz |
| Fast forward | high | high | high | 35 Hz |
| Rewind | high | high | high | 11 Hz for a second, then none (the tape was at its start) |
| Stop after winding | high for about 4 s, then low | high | high | none |
| Standby and back on (`power_toggle` twice) | low, no change | high, no change | high, no change | none |

The motor line drops for about 100 to 200 ms as a mode starts. No line tells on from standby. Rec pause and rec
not tried yet.

**The motor column above was wrong while stopped: the Pico was holding the line.** The RP2350's pads leak while
their input buffer is on (erratum RP2350-E9), and a line the deck lets go of stays near 2.2 V. The motor line, once
high, stayed high through stop and standby, which holds the capstan motor's driver on. Since firmware `483f5346`
the three level pins keep their input buffer off except for the instant of each reading (`lines.py`, `listen()`),
and the motor line reads low stopped and in standby, at once after STOP and after the tape runs out in rewind.
Rewind runs at 48 to 65 pulses a second.

The state reader (`deck.py`, firmware `f30657c5`) publishes power and transport in `/state`: playing, stopped
(0.6 s after STOP), fast forward, rewinding, and standby after the bridge's own STANDBY/ON, checked on the deck.
**The counter is two reel pulses a step.** After `counter_reset`, 60 s of play from the tape's start gave 176
pulses and the display read 0086. Checked with firmware `ea65e574`: reset, 30 s of play, 6 s of fast forward and 2 s
of rewind; the bridge said 0090 and the display 0089.

## Log

| Date | What |
|---|---|
| 2026-11-17 | Project started away from the deck: research from the owner's manual and the published remote codes, the bridge base and the IR sender |
| 2026-11-17 | Service manual found (audiocircuit.dk) and read: the microcontroller drives the display directly; the mode pins, the 27-way flat, STANDBY/ON on `KEY1`, the full remote table (custom 7F) |
