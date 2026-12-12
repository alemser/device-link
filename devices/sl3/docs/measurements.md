# Measurements

The bench measurements on this unit, and the log of what was done. Nothing measured yet (2026-12-12): the tables
below hold what the service manual expects (`docs/research.md`), with the measured column to fill in.

Meter ranges, said every time: 20 V DC for volts, 200 Ω for bridges and continuity.

## Room for the Pico (plan, step 1)

A Pico 2 W needs 51 × 21 × 4 mm; a step-down module about 20 × 11 × 5 mm.

| Place | Free length × width | Height (the clay test) | Note |
|---|---|---|---|
| Floor right of the spindle, under the platter | about 90 × 40 mm (from the video) | | |
| Front, by the main board | | | |

Wi-Fi from under the platter (the bridge on the bench first, then lying there with the platter on): 

Synchro-rec jack on this unit: yes / no.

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
| `Q1` collector during an update over Wi-Fi | above 6.5 V | |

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
| 25 | Synchro-rec | 0 V | | 5 V expected |
| 26 | Platter | 0.7 V (stopped) | | 0 V expected |
| 2 | Cueing | 0 V | | 0.7 to 0.8 V expected |

## Log

- 2026-12-12: both manuals downloaded and read; the device's folder created. Nothing opened yet.
