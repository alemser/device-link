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

**Reviewed on 2026-12-12 against the 600 dpi page images**, connection by connection (schematic, block diagram,
pin table, board drawing). What that changed: the key matrix is now read; the microcontroller's outputs are open
drain with pull-ups; pin 25 is not a logic level; the arm's direction is on pins 15 and 16; the 5 V rail's margin is
smaller than first written; the main board's layout is known.

## Summary

- **What it is.** A jacket-size, linear-tracking, belt-drive automatic turntable (about 1982): 31.5 × 8.8 × 31.5 cm,
  3.2 kg, 7 W, T4P plug-in cartridge. The arm rides inside the lid, moved by its own DC motor through a worm gear and
  a rope. It finds the record, its size and its speed by itself.
- **No remote, no display.** Four soft-touch keys (start, stop, cueing, repeat), a 33/auto/45 slide switch, a power
  switch, a power LED and a repeat LED. So there is no IR line to borrow and no display bus to listen to.
- **One 4-bit microcontroller runs it all**, `IC301`, a Panasonic **MN1421FPC** (28 pins, +5 V). Every state the
  turntable has is on one of its pins, as plain logic.
- **The keys are a scanned matrix**, not keys to ground: pressing one for the turntable means joining a scan line to
  an input line, not pulling a line low. Which lines each key joins is in "The keys" below.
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

**That 80 mA is the ceiling, not the budget** (review, 2026-12-12). Two things were left out:

- `Q1`'s base current comes out of the same zener bias. At 140 mA and a gain of 100 to 200 (the 2SD638's class is
  not known) the base takes 0.7 to 1.4 mA, which is all the bias there is at a 6.5 V collector. The rail starts to
  sag before 141 mA. **Budget: the collector never under 7.5 V**, which is 115 mA in all and **about 50 mA for the
  Pico**, updates included.
- **Reset.** `IC301`'s reset comes from the 12 V (through `D301`, 7.5 V) with a 3.3 ms delay (`R331` 1 kΩ, `C308`
  3.3 µF) and does not look at the 5 V. Today the 5 V rail has 47 µF on it (`C304`) and is up long before reset
  lets go. A 470 µF capacitor on the rail makes it rise ten times slower, through the 39 Ω, and reset could let
  go with the 5 V still climbing. Whether it does is a bench test, not a sum: twenty times off and on (below).

A Pico 2 W with Wi-Fi: roughly 30 to 50 mA idle and connected, near 100 mA under continuous traffic (an update over
Wi-Fi), bursts of 250 mA or more while transmitting. Those figures are from memory, not measured here. So the
average fits and the bursts do not: unbuffered, a burst pulls the 5 V down for milliseconds, and the turntable's
microcontroller shares that rail. (Its reset watches the 12 V through a zener, not the 5 V, so a dip would not
reset it cleanly: it could just misbehave.)

**The start is worse than the bursts** (2026-12-26, read after the rail was found held at 1.70 V, `measurements.md`). The Pico 2 W's
converter is an RT6154 (Pico 2 W datasheet, 3.4); it wakes as its input passes 1.7 V (1.6 to 1.8), lets go at 1.6 V, and starts with a
current limit of 1 A (Richtek DS6154AB-05, "Soft-Start", "Undervoltage-Lockout"). The rail can give at most (12 − 1.7) ÷ 39 = 264 mA there.
So the converter can hold the rising rail at its own threshold for ever: inferred, it fits the reading. Its enable, hole 37, has
100 kΩ to VSYS. And with the Pico's 3.3 V missing, its pins take 3.63 V, not 5.5 V (RP2350 datasheet, "Fault Tolerant"): the turntable
is not to be run on a full 5 V with the Pico wired and unpowered.

**`Q1`'s collector is a free ammeter**: total current = (12 − collector volts) ÷ 39. One meter reading with the
Pico running says whether this works (`plan.md`, step 2).

What widens the margin at no cost:

- **Firmware.** The shared base turns Wi-Fi power saving off (`wifi.py`, `pm=0xA11140`, "answers faster"). For this
  bridge: power saving on, a lower CPU clock, lower transmit power.
- **The firmware again**: Wi-Fi started a few seconds after power-on, nothing bulky sent unless the arm is at
  rest, and the rail watched by the Pico itself through pin 17's divider (`plan.md`, "Power").
- **A salvaged electrolytic**, 470 µF at 10 V or more, straight across the Pico's `VSYS` and ground pads, **only if
  the tests ask for it**: it feeds the bursts, which the rail cannot. It also slows the 5 V at switch-on (the
  reset point above), so the turntable is switched off and on twenty times with it in place; if it ever comes up
  wrong, 220 µF. The owner wants nothing added to the Pico (`plan.md`), so the first try is without it.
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
| 2 | CO9 | **Cueing**: drives `Q303` (pull-up `R320` 2.7 kΩ) | H while the stylus is going down and down | 0 (0.7 to 0.8 V when H: it feeds a transistor's base) |
| 3 | CO8 | Cueing pulse: drives `Q304` (pull-up `R323` 5.6 kΩ) | H for about 1 s as the stylus goes down (1.6 V) | 0 |
| 4, 5, 6 | CO7, CO6, CO5 | **Key scan outputs**, pulled up to 5 V by `R319` 3.3 kΩ, `R318` 3.3 kΩ, `R317` 1 kΩ | H pulses, 0.6 ms, 4.5 to 5 V | |
| 7, 8, 9, 10 | AI3, AI2, AI1, AI0 | **Key scan inputs**, each with 33 kΩ to ground (`R316`, `R315`, `R314`, `R313`) | H: a key on that line is pressed | |
| 11 | BI3 | `S306`'s other contact: 5 V with **no** record, as pulses (the fault-finding chart prints "5 V pulse"; below) | | 0 (a record was on) |
| 12 | BI2 | **Record size**, from `S307` through `CN304` | H: a 17 or 25 cm record | 5.0 (the manual drew a small record) |
| 13 | BI1 | **Rest**, from `S601` through `CN301` | H: the arm is at rest | 5.0 |
| 14 | BI0 | **Record present**, from `S306` | H: a record is on the platter | 5.0 |
| 15 to 18 | EO0 to EO3 | **Arm motor** (table below), pulled up to 5 V by `R302` to `R305`, 1 kΩ each | | 4.9, 4.9, 2.2, 2.2 |
| 19 | TEST | Grounded | | 0 |
| 20 | RST | Reset | L: reset | 4.3 |
| 21 | SNS0 | Offset angle (the arm's tracking sensor, 2 ms pulses) | | 3.0 |
| 22 | SNS1 | **Arm position**: the Hall IC's pulses, one per turn of the arm motor's magnet (`R339` 4.7 kΩ to 5 V, `R340` 15 kΩ to ground) | 4.5 V pulses, 23 ms apart at full speed | 4.5 |
| 23 | DO0 | **Speed**: drives `Q301`'s base (pull-up `R301` 27 kΩ) | H: 45 rpm. L: 33 rpm | 0 at 33, 0.7 at 45 |
| 24 | DO1 | **Repeat LED** `D302`, through `R308` 330 Ω from the 5 V | L: lit | 3.6 (off: the LED lets the pin float up) |
| 25 | DO2 | **Synchro-rec**: drives `Q309`'s base through `R349` 1 kΩ (pull-up `R345` 4.7 kΩ) | H: on (stylus down) | 0 (**about 1.4 V when H**, not 5 V) |
| 26 | DO3 | **Platter**: drives `Q307`, `Q101` | L: turning. H: stopped | 0.7 |
| 27 | VDD | +5 V | | 5.0 |
| 28 | OSC | Oscillator | | |

The pin numbers of 2 to 14 run right to left under the chip on the schematic (14 is `BI0`), with the notch between
pins 28 and 1; the board drawing agrees. To check against the chip's notch before any wire.

**Every output is open drain**: the chip only pulls low, and a resistor to the 5 V makes the high. So a pin that
feeds a transistor's base never gets above 0.7 V (pins 2, 23, 26), pin 25 stops at about 1.4 V, and pins 17 and 18
at 2.2 V. Only pins 15, 16, 22 and the inputs 11 to 14 swing the full 0 to 5 V.

### The arm motor (block diagram, "E port")

| | 15 | 16 | 17 | 18 |
|---|---|---|---|---|
| Stop | H | H | H | H |
| Lead-in (moving inward) | L | H | L | H |
| Return (moving outward) | H | L | H | L |

Pins 15 and 16 go through `IC401` (AN6554) to the bridge's upper transistors (`Q401`, `Q402`), 17 and 18 straight
to the lower ones (`Q403`, `Q404`). The troubleshooting page gives 0.2 V for L, and the schematic marks 0.2 V on
pins 15 and 17 in lead-in and on 16 and 18 in return, which agrees with the table.

**To read the direction: pins 15 and 16**, not 15 and 17. Pin 15 low is lead-in, pin 16 low is return, both high is
stopped, and both are clean 4.9 V and 0.2 V levels. Pins 15 and 17 go low together (both say lead-in, neither
says return), and 17 and 18 only reach 2.2 V. While playing, the tracking servo steps the arm inward: short low
pulses on pin 15 are expected through a side.

### What the pins add up to

| State | From |
|---|---|
| Playing (stylus on the record) | `Q309`'s collector low (`FC301` pin 1, the synchro-rec line) |
| Paused (cueing up, away from rest) | Not playing, pin 13 L, arm not moving |
| Stopped | Pin 13 H (rest) |
| Arm moving in or out | Pin 15 L (in), pin 16 L (out) |
| Speed 33 or 45 | Pin 23, as an analogue reading (0 V or 0.7 V) |
| Record on the platter, and its size | Pins 14 and 12 |
| Repeat | Pin 24 |
| **Where the arm is across the record** | Counting pin 22's pulses, up while pin 15 is low, down while pin 16 is low, zero at rest |

The last one is the nearest thing to a display the SL-3 can have: how far into the side the stylus is.

**Four of these are not logic levels.** Pins 2, 23 and 26 feed transistor bases, so their H is 0.7 V, and pin 25's
is about 1.4 V. How to read them without ever putting 12 V near the Pico:

- **Playing: at `Q309`'s collector** (`FC301` pin 1 on the main board), not at pin 25. It is an open collector with
  nothing pulling it up: the Pico's own pull-up makes it 3.3 V, and the stylus going down makes it 0 V.
- **Speed: pin 23 itself, into one of the Pico's analogue pins.** 0 V or 0.7 V is easy to tell apart there.
- **Not the collectors of `Q301`, `Q303` or `Q307`**, as first written here: they sit at 12 V (`Q301`'s is marked
  12.0 at 33 rpm, the plunger's line goes 12, 1 and 9 V). A Pico pin does not survive 12 V.

## The keys (schematic, PDF page 18)

`S301` start (◁), `S302` stop (▷), `S303` cueing, `S304` repeat, and the speed selector `S305` (33 / auto / 45) sit
in a matrix: three scan outputs (pins 6, 5, 4) and two of the four inputs (pins 8 and 7). Each output is open
drain with a pull-up to the 5 V (`R317` 1 kΩ, `R318` and `R319` 3.3 kΩ) and reaches the keys through a diode
(MA150), anode at the pin. Each input has 33 kΩ to ground. The scan is a walking high pulse of 0.6 ms: a pressed
key passes that pulse, less the diode's 0.6 V, to its input (about 4 V there).

Read from the 600 dpi schematic on 2026-12-12 and checked against the block diagram, which draws the same thing:

| | Input `AI2` (pin 8) | Input `AI3` (pin 7) |
|---|---|---|
| **`CO5`** (pin 6) through `D305` | **Start** `S301` | **Stop** `S302` |
| **`CO6`** (pin 5) through `D303` | **Cueing** `S303` | **Repeat** `S304` |
| **`CO7`** (pin 4) through `D304` | Speed selector at **33** | Speed selector at **45** (auto: neither) |

So the four keys hang on four nets only: the two diodes' cathodes (called `K5` and `K6` here) and the two input
lines. `D308` joins `CO5` to `AI0` (pin 10) for good: an option strap the chip reads, not a key. `AI1` (pin 9) has
only its resistor. `CO5` also goes through `R325` 10 kΩ to `Q305`, which pulses the tracking sensor's LED: that
line is to be listened to only, never loaded.

The record detection, size and rest switches are **not** in the scan, as first written here: each one joins the
5 V to its own input (pins 14 and 11, 12, 13), which has 3.3 kΩ to ground (`R342`, `R341`, `R343`, `R335`).

Second reading, 2026-12-20. The record detector is the raised piece on the platter and turns with it; its switch
`S306` and the lever that works it stand still on the main board (service manual, Fig. 9: a cover clipped to the
board, the switch soldered). The fault-finding chart (pages 26 and 27) prints a "5 V pulse" on pin 11 with no
record and 0 V with one, and a "0 V pulse" on pin 12 with a 30 cm record. Taken together, and not measured: the
detector meets the lever once a turn when no record holds it down, which is the clicking the owner's manual
describes, and the microcontroller learns "no record" only by turning the platter. With the platter still, pin 14
then reads high with or without a record. The size switch `S307` is not on this board: it is under a cover at the
back of the cabinet, with the synchro-rec jack (Fig. 11 and 12), and its lever stands at the platter's rim, rear
right. Why pin 12 pulses with a 30 cm record is not understood. At 600 dpi `S306`'s line to pin 11 crosses the
speed selector's common line without a dot: they are not joined.

Still to see on the logic analyzer (`plan.md`, step 3): how often the scan comes round, and that the idle level is
low. To confirm with the beeper, power off: each key's two pads against pins 8 and 7.

Not known: **what voltage the inputs take as high.** A real key gives them about 4 V. The MN1400 family's data
sheet was not found; a bench test settles it (`plan.md`, "The keys"), and the keys' way with no parts depends on
it.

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

`Q309` (2SD636), open collector, with `C309` 1 nF across it, on the jack through `FC301` (pin 1 the collector,
pin 2 ground). Pin 25 H turns it on through `R349` 1 kΩ: the troubleshooting page says the jack reads **short with
the stylus down** and open otherwise. The operating instructions connect it to a Technics cassette deck with the
synchro-rec facility, and warn not to plug the phono ground wire into it.

It is a ready-made "playing" signal: an open collector to the turntable's ground with no pull-up of its own, which
a Pico pin with its pull-up reads directly, from `FC301` pin 1 on the main board, at the microcontroller's end of it.

The service manual says the jack is not fitted in some areas. If this unit has no jack, look whether `Q309` is on
the board all the same. If it is not, pin 25 swings the full 0 to 5 V (nothing clamps it) and is read at the pin.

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

### The main board, seen in place (review, 2026-12-12)

From the service manual's photo of the open cabinet (printed page 5), its board drawing (printed pages 21, 22) and
the operating instructions' top view, which agree:

- The board lies **components up, solder side down**, and fills the front compartment: about 220 × 70 mm of the
  315 mm front (scaled from the photo).
- **From above, front towards you: the power end is on the left** (`S1`, `CN1`, the rectifier, `IC1` on its heat
  sink, `Q1`, `BT101`, then `IC401` and the arm motor's bridge). **The microcontroller is on the right**: `CN301`
  near the middle, the record detector's lever, then `CN303`, `IC301`, `C304` and `VR301`, and at the far right
  `Q309` and `FC301`. The keys run along the front edge: repeat, cueing, start, the speed selector, stop, left to
  right.
- **The service manual's board drawing is the solder side**: `IC301`'s pin 1 is at the top right of it. It is what
  the board looks like turned over, with the stop key on the left. Everything on it is mirrored against the view
  from above.
- **Withdrawn on 2026-12-23** (scaled from the board drawing by `IC301`'s own 2.54 mm pitch, which makes the board about
  235 mm; not measured on the unit): the signals are not all near `IC301`. From the right-hand end: `FC301` 1 cm, `R301` 3,
  `R302` to `R304` 4 to 5, `R317` to `R319` 10 to 11, `R308`, `R315` and `R316` 12 to 13, `R335`, `R342` and `R343` 13 to 14,
  `R339` 15 to 16, `Q1` 19 to 20, `C4`'s − 23. As first written:
- So every signal the bridge wants is within about 6 cm of `IC301` at the right-hand end, and the power is at the
  other end, about 15 cm to the left.

**Where to solder: never on `IC301`'s own legs.** The chip is a mask-programmed part nobody makes any more, and
its legs are 2.54 mm apart. Every pin wanted has a resistor, a diode or a connector on the same net, with pads
further apart: solder there, on the solder side, at the end that beeps to the pin (`plan.md`, "The wiring").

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
  harness. Not seen well enough to rule in or out. What could still take a Pico there: the corner to the right of
  the board (the board stops about 4 cm short of the cabinet's side, but a round moulding stands in that corner),
  or the space over the board's right-hand end if the cover stands more than about 8 mm above the tallest part.
- The arm's compartment in the lid is full of mechanism and next to the cartridge's leads: no.

| Place | For | Against |
|---|---|---|
| **The floor right of the spindle, under the platter** | Clearly the most room; the harness to the main board already runs past it, so the wires follow it; on the far side from the transformer | The height is to be measured; a die-cast aluminium platter sits over the antenna, so Wi-Fi leaves through the plastic sides and floor only: to test before gluing anything |
| Front, by the main board's right-hand end | Centimetres from `IC301`; plastic all round and over it, so the best place for Wi-Fi; nothing turns there | Looks full: to measure with the cover off |
| Rear, by the jacks | Next to the synchro-rec jack | Next to the phono outputs and the transformer: the worst place for hum and for Wi-Fi bursts getting into a 2.5 mV signal |

**The height test, before anything is bought or soldered** (`plan.md`, step 1): a ball of modelling clay or
Blu Tack about 15 mm high on the floor where the Pico would go, platter back on and turned one full turn by hand,
platter off again: what is left of the ball is the gap. The Pico needs 4 mm of it, 6 mm with wires and tape.

**The order to try them in (review, 2026-12-12): the front first, if it has the room.** It wins on everything but
room: shorter wires, no aluminium over the antenna, and no belt or platter to foul. If it has no pocket of
55 × 25 × 8 mm, then the floor under the platter, at its front end, just behind the compartment's wall on the
right: the wires still come to under 15 cm.

Wherever it goes, **the listening test comes before the glue**: amplifier on phono at a loud setting, stylus up and
then down on a silent groove, while the bridge takes an update over Wi-Fi. Any ticking or buzzing that comes and
goes with the transfer means the Pico moves further from the lid's cables, which run down the right-hand side.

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

## What the service video adds (2026-12-21)

"Technics SL-3 (Linear Tracking): Full Service", Turntable Guy (`https://www.youtube.com/watch?v=1ZamEY3J-CQ`),
watched with its narration transcribed. It is another unit, so details may differ. Seen and said in it:

- **Dust cover:** four push-in clips, no tools. Two small ones, one on each side level with the front edge of
  the tonearm cover; two larger ones at the back corners, each with a rubber grommet. The side wall of the
  acrylic is eased outward and the clip pulled with the fingers (32:10 to 34:20). Refitting is not shown.
- **Tonearm cover** (the black bar with the scale): held by three screws on the inner face of the lid. The
  service manual only says "pull out"; pulling without removing them would break it (36:00).
- **The arm's rail:** the factory grease on the rod turns to glue, the usual cause of a slow or stuck arm. The
  rod comes out by one screw at its middle post; a rubber grommet sits on its end. The small belt at the arm
  motor also wears out (37:00 to 52:00). None of this is part of the cleaning; the guide offers it as a choice.
- **Size lever:** closing the lid pushes the lever at the back right of the platter, which swings a feeler out
  to the record's edge; touching a record means 30 cm (58:35). So the size line is only meaningful with the
  lid closed.
- **45 adaptor:** two prongs, one on each side, pressed in. The platter motor does not run with the lid open
  or with the record detector up; the repeated click with no record is the unit looking for one.
- **Spindle bearing:** packed with factory grease that had hardened; opening it means the earth wire, the heat
  sink (two screws, one longer), the bearing cap and an E-clip (11:15 to 24:30). Not planned here.
- **Floor under the platter:** ribs, small posts, and the wiring loom clipped along the right edge. The free
  rectangle for a Pico is between them, to be measured.

Frames from the video are in `docs/restore-guide/video-fig/` (local copy only, like the manual figures).

## Where a record's music is

From the tables of old standards at `https://www7a.biglobe.ne.jp/~yosh/recspecs.htm` (a private page; the standards themselves
were not read). On a 30 cm record the music begins inside a radius of 146.5 mm (JIS S8502) and ends no nearer the spindle
than 57.5 mm (DIN), 57.6 (JIS) or 60.3 (RIAA).
