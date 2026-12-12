# Measurements

The bench measurements on this unit, and the log of what was done. Nothing measured yet (2026-12-12): the tables
below hold what the service manual expects (`docs/research.md`), with the measured column to fill in.

Meter ranges, said every time: 20 V DC for volts, 200 Ω for bridges and continuity.

## Room for the Pico (plan, step 1)

A Pico 2 W needs 51 × 21 × 4 mm; a step-down module about 20 × 11 × 5 mm.

| Place | Free length × width | Height (the clay test) | Note |
|---|---|---|---|
| Front, by the main board's right-hand end (needs 55 × 25 × 8 mm) | | | First choice if it fits |
| Floor right of the spindle, under the platter, front end | about 90 × 40 mm (from the video) | | |

Wi-Fi from under the platter (the bridge on the bench first, then lying there with the platter on): 

Synchro-rec jack on this unit: yes / no. `Q309` and `FC301` on the main board (right-hand end): yes / no.

Listening test (amplifier on phono, loud, stylus up and then on a silent groove, an update over Wi-Fi running),
with the Pico in its place: 

## Power supply

DC volts against the chassis, power switch in, turntable stopped.

| Point | Expected | Measured |
|---|---|---|
| `CN1` (AC range) | 17.5 V AC | |
| `IC1` pin 1 (in) | 21 V | |
| `IC1` pin 3 (out) | 12 V | |
| `Q1` collector | 9.6 V | |
| `Q1` emitter (the 5 V rail) | 5 V | |
| `Q1` collector with the Pico idle on Wi-Fi | above 7.5 V | |
| `Q1` collector during an update over Wi-Fi | above 7.5 V | |
| `Q1` emitter during an update over Wi-Fi | above 4.8 V | |
| The rail's lowest point on the bridge's `/rail` page: joining the network | above 4.5 V | |
| The same, idle on Wi-Fi for ten minutes | above 4.5 V | |
| The same, during an update over Wi-Fi | above 4.5 V | |
| Twenty times off and on, the Pico connected | comes up right every time | |

Current through the 39 Ω = (12 − `Q1` collector) ÷ 39. Without the Pico: about 62 mA. The limit: 115 mA.

## `IC301` pins

| Pin | Signal | Expected, stopped | Measured, stopped | Measured, playing |
|---|---|---|---|---|
| 27 | VDD | 5.0 V | | |
| 1 | VSS | 0 V | | |
| 13 | Rest | 5.0 V | | |
| 14 | Record present | 5.0 V with a record | | |
| 11 | Size | 0 V | | |
| 12 | Size | 0 V with a 30 cm record | | |
| 15 | Arm motor | 4.9 V | | |
| 16 | Arm motor | 4.9 V | | |
| 17 | Arm motor | 2.2 V | | |
| 18 | Arm motor | 2.2 V | | |
| 22 | Hall pulses | 4.5 V | | |
| 23 | Speed | 0 V at 33, 0.7 V at 45 | | |
| 24 | Repeat LED | 3.6 V (off) | | |
| 25 | Synchro-rec | 0 V | | about 1.4 V expected (5 V if `Q309` is not fitted) |
| `FC301` pin 1 | Synchro-rec, `Q309`'s collector | open (no voltage; the 200 Ω range shows no continuity to ground) | | under 0.2 V, continuity to ground |
| 26 | Platter | 0.7 V (stopped) | | 0 V expected |
| 2 | Cueing | 0 V | | 0.7 to 0.8 V expected |

Moving, which a meter only half sees (the logic analyzer shows them properly): pin 15 drops to 0.2 V while the
arm moves in, pin 16 while it moves out; pin 22 pulses between 0 and 4.5 V while it moves.

## The solder points (power off, 200 Ω range)

For each wire of `plan.md`, "The wiring": the pad that beeps (under 1 Ω) to the `IC301` pin, marked on the photo of
the solder side.

| Net | `IC301` pin | Part | Pad found |
|---|---|---|---|
| Rest | 13 | `R335` | |
| Arm in | 15 | `R302` | |
| Arm out | 16 | `R303` | |
| Arm pulses | 22 | `R339` | |
| Record on | 14 | `R342` | |
| Repeat | 24 | `R308` | |
| Size | 12 | `R343` | |
| Speed | 23 | `R301` | |
| Playing | none (`Q309`'s collector) | `FC301` pin 1 | |
| `AI2` | 8 | `R315` | |
| `AI3` | 7 | `R316` | |
| `CO5` | 6 | `R317` | |
| `CO6` | 5 | `R318` | |
| 5 V | 27 | `Q1`'s emitter | |
| Ground | 1 | `IC1` pin 2 | |

## The keys (plan, "The keys")

| Test | Expected | Result |
|---|---|---|
| The Pico's 3.3 V (pin 36) through about 1 kΩ, touched on pin 7's net, turntable on and stopped | The repeat LED changes: 3.3 V counts as high | |
| Pins 7 and 8 with the bridge running, restarting and updating, no key pressed | under 0.1 V | |
| The scan on pins 6 and 5 (logic analyzer) | High pulses of 0.6 ms, one line at a time, low between | |

## Log

- 2026-12-12: both manuals downloaded and read; the device's folder created. Nothing opened yet.
- 2026-12-12: the schematic reviewed at full resolution; the wiring fixed in `plan.md`. Still nothing opened.
