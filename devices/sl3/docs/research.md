# SL-3: what the manuals say (2026-12-12)

Written away from the turntable: no photos or measurements yet. Sources, both in the local copy `docs/manual/` (not
on GitHub), both from archive.org:

- Technics' **service manual** for the SL-3 / SL-3(K), order no. SD82112334C8 (28 printed pages in a 20-page PDF,
  item `manual_SL3_SM_TECHNICS`). A scan; the `.txt` beside it is archive.org's OCR, good for searching only. The
  diagrams were read from the images.
- The **operating instructions** (10 pages, item `manual_SL3_OM_TECHNICS_EN`).

| Printed page | PDF page | Contents |
|---|---|---|
| 4 to 6 | 3 to 4 | Location of controls and of the parts inside |
| 7 to 9 | 5 to 7 | Disassembly |
| 10, 11 | 8, 9 | Adjustments and where they are |
| 15 | 12 (right edge) | **The microcontroller's pin table** |
| 16 to 18 | 13, 14 | Exploded view, parts list |
| 19, 20 | 15 | **Block diagram** |
| 21, 22 | 16 | **Circuit boards and wiring** |
| 23 to 25 | 17, 18 | **Schematic** |
| 26, 27 | 19, 20 | Troubleshooting, with the voltages to expect |

Where a value was read from a small part of the scan, it says so: to confirm on the bench.

## Summary

- **What it is.** A jacket-size, linear-tracking, belt-drive automatic turntable (about 1982): 31.5 × 8.8 × 31.5 cm,
  3.2 kg, 7 W, T4P plug-in cartridge. The arm rides inside the lid, moved by its own DC motor through a worm gear and
  a rope. It finds the record, its size and its speed by itself.
- **No remote, no display.** Four soft-touch keys (start, stop, cueing, repeat), a 33/auto/45 slide switch, a power
  switch, a power LED and a repeat LED. So there is no IR line to borrow and no display bus to listen to.
- **One 4-bit microcontroller runs it all**, `IC301`, a Panasonic **MN1421FPC** (28 pins, +5 V). Every state the
  turntable has is on one of its pins, as plain logic.
- **The keys are a scanned matrix**, not keys to ground: pressing one for the turntable means joining two of the
  microcontroller's pins while it scans, not pulling a line low.
- **The power switch is a real switch**, on the transformer's secondary. Off means nothing inside has power, the
  microcontroller included. There is no standby to wake it from.
- **It already has an output for automation**: the **synchro-rec jack** on the back closes to ground while the stylus
  is on the record (made to start a Technics cassette deck). The service manual marks the jack as absent in some
  areas' versions: to look for on this unit.

## Power supply

From the schematic (PDF page 17) and the troubleshooting page:

| Point | Value |
|---|---|
| Transformer `T1` secondary, at `CN1` | 17.5 V AC |
| Power switch `S1` | After the transformer, before the rectifier `D1` |
| Reservoir `C4` | 1000 µF 35 V, 21 V across it |
| Regulator `IC1` (AN78M12, 0.5 A) | 21 V in, **12 V** out |
| `Q1` (2SD638), an emitter follower | **5 V** for the logic. Collector 9.6 V, base 5.6 V, emitter 5.0 V |
| 39 Ω 1 W resistor (drawn as `R3`; the parts list has it as `R1`) | From the 12 V to `Q1`'s collector |
| Zener `D2` (MA1056, 5.6 V) | Biased through 680 Ω **from `Q1`'s collector**, to the base through 220 Ω |
| Power LED `D306` | On the 12 V through 1 kΩ, not on the 5 V |

The transformer is always connected to the mains (the areas with a voltage selector have it on the primary). `S1`
switches everything after it.

### What the 5 V rail can spare (2026-12-12, second look)

The owner does not want to buy a converter, so this is the question that matters. A first reading here said the rail
had no room; the numbers say otherwise.

- Today: (12.0 − 9.6) ÷ 39 = **62 mA** through the 39 Ω, of which about 6 mA is the zener's bias and the rest is
  the logic.
- The follower regulates while its collector stays above about 6.5 V: under that the zener's bias, which comes from
  the collector, falls below 1.5 mA and the 5 V starts to sag.
- At 6.5 V the 39 Ω carries (12 − 6.5) ÷ 39 = 141 mA. **About 80 mA continuous is free.**
- At 141 mA the 39 Ω dissipates 0.78 W of its 1 W: hot. At 62 + 40 mA, 0.41 W.

A Pico 2 W with Wi-Fi: roughly 30 to 50 mA idle and connected, near 100 mA under continuous traffic (an update over
Wi-Fi), bursts of 250 mA or more while transmitting. Those figures are from memory, not measured here. So the
average fits and the bursts do not: unbuffered, a burst pulls the 5 V down for milliseconds, and the turntable's
microcontroller shares that rail. (Its reset watches the 12 V through a zener, not the 5 V, so a dip would not
reset it cleanly: it could just misbehave.)

**`Q1`'s collector is a free ammeter**: total current = (12 − collector volts) ÷ 39. One meter reading with the
Pico running says whether this works (`plan.md`, step 2).

What widens the margin at no cost:

- **Firmware.** The shared base turns Wi-Fi power saving off (`wifi.py`, `pm=0xA11140`, "answers faster"). For this
  bridge: power saving on, a lower CPU clock, lower transmit power.
- **A salvaged electrolytic**, 470 µF or more at 10 V or more, across the Pico's `VSYS` and ground: it feeds the
  bursts.
- **A salvaged car USB charger** (a 12 to 24 V step-down to 5 V) from the 12 V or the 21 V, if the rail fails the
  test: it takes the Pico off the 5 V rail altogether.

On the 12 V side the extra 40 to 80 mA is small against the 78M12's 0.5 A, but it adds 0.4 to 0.7 W on its heat
sink and about a fifth to what the 7 W transformer delivers, and the turntable is to stay switched on. Hence the
hand-on-the-heat-sink check after an hour.

Not recommended: the Pico on an outside USB charger. Its ground joins the turntable's and can put the charger's
noise into a 2.5 mV cartridge signal, and either side could be powered with the other off.

## The microcontroller (`IC301`, MN1421FPC; printed page 15)

Drawn as a 28-pin dual-in-line package. Its clock is an RC oscillator trimmed by `VR301` (30 µs ± 1 µs at pin 6 with
pins 7 and 27 joined, the service adjustment).

The "stop" column is the schematic's boxed voltage with the turntable on and stopped, a record on the platter.

| Pin | Mark | Function | Logic | Stop |
|---|---|---|---|---|
| 1 | VSS | Ground | | 0 |
| 2 | CO9 | **Cueing**: drives `Q303` | H while the stylus is going down and down | 0 (0.7 to 0.8 V when H: it feeds a transistor's base) |
| 3 | CO8 | Cueing pulse: drives `Q304` | H for about 1 s as the stylus goes down (1.6 V) | 0 |
| 4, 5, 6 | CO7, CO6, CO5 | **Key scan outputs** | Pulses, 0.6 ms, 4.5 to 5 V | |
| 7, 8, 9, 10 | AI3, AI2, AI1, AI0 | **Key scan inputs**, each with 33 kΩ to ground | | |
| 11, 12 | BI3, BI2 | **Record size**, from `S307` (and the scan) | 11 and 12 L: 30 cm, 33 rpm. 11 L, 12 H pulse: 17 cm, 45 rpm | 0 and 5.0 (the manual drew a 17 cm record) |
| 13 | BI1 | **Rest**, from `S601` | H: the arm is at rest | 5.0 |
| 14 | BI0 | **Record present**, from `S306` | H: a record is on the platter | 5.0 |
| 15 to 18 | EO0 to EO3 | **Arm motor** (table below) | | 4.9, 4.9, 2.2, 2.2 |
| 19 | TEST | Grounded | | 0 |
| 20 | RST | Reset | L: reset | 4.3 |
| 21 | SNS0 | Offset angle (the arm's tracking sensor, 2 ms pulses) | | 3.0 |
| 22 | SNS1 | **Arm position**: the Hall IC's pulses, one per turn of the arm motor's magnet | 4.5 V pulses, 23 ms apart at full speed | 4.5 |
| 23 | DO0 | **Speed**: drives `Q301` | H: 45 rpm. L: 33 rpm | 0 at 33, 0.7 at 45 |
| 24 | DO1 | **Repeat LED** `D302` | L: lit | 3.6 |
| 25 | DO2 | **Synchro-rec**: drives `Q309` | H: on (stylus down) | 0 |
| 26 | DO3 | **Platter**: drives `Q307`, `Q101` | L: turning. H: stopped | 0.7 |
| 27 | VDD | +5 V | | 5.0 |
| 28 | OSC | Oscillator | | |

The pin numbers of 2 to 14 run right to left under the chip on the schematic (14 is `BI0`): read from the drawing, to
check against the chip's notch before any wire.

### The arm motor (block diagram, "E port")

| | 15 | 16 | 17 | 18 |
|---|---|---|---|---|
| Stop | H | H | H | H |
| Lead-in (moving inward) | L | H | L | H |
| Return (moving outward) | H | L | H | L |

Pins 15 and 16 go through `IC401` (AN6554) to the bridge's upper transistors (`Q401`, `Q402`), 17 and 18 straight
to the lower ones (`Q403`, `Q404`). The troubleshooting page gives 0.2 V for L.

### What the pins add up to

| State | From |
|---|---|
| Playing (stylus on the record) | Pin 25 H, or the synchro-rec jack closed |
| Paused (cueing up, away from rest) | Pin 25 L, pin 13 L, platter turning |
| Stopped | Pin 13 H (rest) and pin 26 H |
| Arm moving in or out | Pins 15 to 18 |
| Speed 33 or 45 | Pin 23 |
| Record on the platter, and its size | Pins 14, 11, 12 |
| Repeat | Pin 24 |
| **Where the arm is across the record** | Counting pin 22's pulses, up while pins 15 to 18 say inward, down while outward, zero at rest |

The last one is the nearest thing to a display the SL-3 can have: how far into the side the stylus is.

**Three of these are not logic levels.** Pins 2, 23 and 26 feed transistor bases, so their H is 0.7 V. Read those
after the transistor (the collector of `Q303`, `Q301` or `Q307`, at 12 V or 5 V levels: to measure), not at the pin.

## The keys (schematic, PDF page 18)

`S301` start (◁), `S302` stop (▷), `S303` cueing, `S304` repeat, and the speed selector `S305` (33 / auto / 45) sit
in a matrix: three scan outputs (pins 6, 5, 4, with `R317` 1 kΩ, `R318` and `R319` 3.3 kΩ) and four inputs (pins 10 to
7, 33 kΩ to ground each), with the diodes `D303` to `D305` and `D308` (MA150) keeping the lines apart. The record
detection and size switches (`S306`, `S307`) and the rest switch share the same scan.

**Which output meets which input at each key could not be read with confidence from the scan.** To trace on the
board with the beeper, power off, and to see on the logic analyzer (`plan.md`, step 3).

What the keys do, from the operating instructions:

| Key | Short press | Held |
|---|---|---|
| Start | Arm goes to the lead-in groove and plays. During play: back to the start and plays again. Nothing happens with no record | Arm moves inward (search) |
| Stop | Arm lifts and returns to rest; repeat is cancelled | Over a second: arm moves outward. With the cueing up, short presses step it outward |
| Cueing | Lifts the stylus; again, lowers it | |
| Repeat | LED on, the side repeats; again, off | |

Speed and size are automatic with the selector on auto. A transparent record or one of a non-standard size is not
detected: it is played with the search (hold start) and the cueing key.

## The synchro-rec jack

`Q309` (2SD636), open collector, with `C309` 1 nF across it, on the jack through `FC301`. Pin 25 H turns it on: the
troubleshooting page says the jack reads **short with the stylus down** and open otherwise. The operating
instructions connect it to a Technics cassette deck with the synchro-rec facility, and warn not to plug the phono
ground wire into it.

It is a ready-made "playing" signal with no soldering, 12 V away from nothing: an open collector to the
turntable's ground, which a Pico pin with its pull-up reads directly.

## The boards and the way in (printed pages 7 to 9, 21, 22)

| Board | Where | Carries |
|---|---|---|
| **Main** | Front of the cabinet, under the control knob cover | `IC301`, `IC401`, the regulators, the keys and LEDs, the arm motor's bridge, `VR301` |
| Drive | Under the platter | The platter motor, `IC101` (AN6610), `VR101` (33 rpm), `VR102` (45 rpm) |
| Arm position | In the lid, by the arm motor | The Hall IC `IC2` (DN6838), the rest switch `S601` |
| Offset angle | On the tonearm | The photo interrupter `PC501`, `VR501`, the cueing plunger's wires |

Connectors on the main board: `CN101` (drive board, 6-way), `CN301` (arm motor, Hall IC and rest switch, in the
lid), `CN303` (tonearm board, 4-way), `CN304` (size switch, 2-way), `FC301` (synchro-rec jack, 2-way), `CN1` (17.5 V
AC in).

To reach the main board: lift the mat, turn the 45 adaptor counter-clockwise and take it out, take the stopper ring
off the spindle, slip the belt off and lift the platter; then the control knob cover's four screws and four claws,
with the speed selector on auto. The board itself is five screws plus two on the heat sink.

**Leave the tonearm alone.** Taking off the offset angle board means redoing the servo gain and offset voltage
adjustments (1.8 V and 3.6 V at `CN303`), and the arm's rope has its own threading drawing. Nothing in this project
needs either.

## Room for a Pico 2 W

Asked by the owner on 2026-12-12: it has to fit inside. A Pico 2 W is 51 × 21 mm and about 4 mm thick without pin
headers (wires soldered straight to its pads), plus a step-down module of about 20 × 11 mm if the power comes from
the 12 V.

The manual gives no inside dimensions. The owner pointed to a service video, "Technics SL-3 (Linear Tracking): Full
Service" by Turntable Guy (`https://www.youtube.com/watch?v=1ZamEY3J-CQ`), which shows the cabinet from above with
the platter off (about 10:45 to 11:45 and 25:30 to 28:00) and the arm's compartment in the lid (from about 37:00).
It never takes the control knob cover off, so the main board is seen only through a gap. Sizes below are scaled from
its frames against the cabinet's 315 mm width: good to a centimetre, no better.

**By area, yes, easily. By height, very likely. Under the platter.**

- The cabinet is one moulded plastic tub with the 30 cm platter over almost all of it. With the platter off, the
  left half of the floor holds the transformer (rear left), the drive board with the motor (left) and the spindle's
  plate (centre). **The right half is bare floor**: flat panels between low ribs, about 40 × 90 mm of it clear to
  the right of the spindle's plate, with the wire harness to the front clipped along its outer edge.
- The height there is what the video cannot show. The underside of the platter is die-cast with radial ribs. But
  the drive board stands under the same platter with electrolytic capacitors and trimmers on it, around 10 mm tall,
  so the gap is not a few millimetres. A 4 mm board lying flat on the floor should clear.
- The front, around the main board under the control knob cover, looks full: the board, the keys' levers and the
  harness. Not seen well enough to rule in or out.
- The arm's compartment in the lid is full of mechanism and next to the cartridge's leads: no.

| Place | For | Against |
|---|---|---|
| **The floor right of the spindle, under the platter** | Clearly the most room; the harness to the main board already runs past it, so the wires follow it; on the far side from the transformer | The height is to be measured; a die-cast aluminium platter sits over the antenna, so Wi-Fi leaves through the plastic sides and floor only: to test before gluing anything |
| Front, by the main board | Centimetres from `IC301`; by the plastic front wall | Looks full |
| Rear, by the jacks | Next to the synchro-rec jack | Next to the phono outputs and the transformer: the worst place for hum and for Wi-Fi bursts getting into a 2.5 mV signal |

**The height test, before anything is bought or soldered** (`plan.md`, step 1): a ball of modelling clay or
Blu Tack about 15 mm high on the floor where the Pico would go, platter back on and turned one full turn by hand,
platter off again: what is left of the ball is the gap. The Pico needs 4 mm of it, 6 mm with wires and tape.

If the height or the Wi-Fi fails there, the fallbacks are the front after a look under the cover, or the Pico
outside on the back with a thin cable.

Nothing may touch the platter's underside or lie where the belt runs (around the platter's inner rim and the motor's
pulley, on the left).

## Service adjustments, for reference

| Item | Where | Value |
|---|---|---|
| Start position | Screw by the arm (fig. 22) | Stylus lands in the lead-in groove of a 30 cm record |
| Offset voltage | Hex screw on the tonearm | 1.8 V at `CN303` 3 (+) and 2 (−), arm at the centre |
| Servo gain | `VR501` | 3.6 V there, arm fully to the right |
| Clock | `VR301` | 30 µs ± 1 µs at `IC301` pin 6, pins 7 and 27 joined |
| Speed | `VR101`, `VR102` | 33 and 45 rpm |
| Hall IC to magnet | The board's screw | 0.8 mm ± 0.2 mm |
