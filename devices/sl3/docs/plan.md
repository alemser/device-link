# Plan

The fifth modified device, after the SP103, the MR 780, the CD-S300 and the KX-393, and the same path: look and
measure first, then capture, and only then solder. The service manual has the schematic and the microcontroller's
pin table (`docs/research.md`), so the bench work checks what they say.

Written on 2026-12-12, away from the turntable: after reading both manuals, before any photo or measurement.

## Safety

- The SL-3 plugs straight into the mains and **its transformer is always connected**: the power switch is on the
  low-voltage side. Unplug it before opening it and before touching anything inside.
- **12 V and 21 V live on the main board**, next to the 5 V logic. A slipped probe or a solder bridge from either
  to a microcontroller pin, or to a Pico pin, kills it. Solder with the plug out and check each joint against its
  neighbours with the beeper (meter on the 200 Ω range).
- **The logic is 5 V.** The RP2350's pins tolerate 5 V only while the Pico itself is powered. The Pico and the
  logic share the power switch, so they come and go together.
- **Direct-wire inputs on a Pico 2 keep the pad's input buffer off except while reading** (the RP2350-E9 latch,
  found on the KX-393: a released line stuck near 2.2 V and kept a motor line high).
- **Never drive a line the microcontroller drives.** The state wires are inputs, always, with no pulls.
- **The stylus.** Every test of a key runs first with no record (start does nothing then) or with a record that
  can take a scratch, and with the stylus guard in mind when the lid is open.
- **Leave the tonearm, its board and its rope alone** (`research.md`): nothing here needs them.
- Pico wires only on existing through-hole joints (the microcontroller's legs, connector pins), on the solder side,
  each held with hot glue or kapton tape. Nothing removed: to undo, unsolder the wires.

## Goals

To confirm with the owner:

1. **Know the state**: stopped, moving to the record, playing, paused (cueing up), returning; the speed; whether a
   record is on and its size; repeat; and how far across the record the arm is.
2. **Control over Wi-Fi**: start, stop, cueing and repeat, with nothing pressed by hand.
3. **Easy to undo**: nothing removed.

Alongside: the DeviceLink contract `api` 2 (`device-link/docs/contract-v2.md`), `kind` `turntable`, and what
groove-rig needs to drive a vinyl side without the owner.

What automation cannot do on this turntable: put a record on, turn it over, or switch the power on (below).

## Three things this turntable does differently

### 1. Power: no standby

The power switch cuts everything, the microcontroller included. So the bridge cannot switch the turntable on, and
is itself off whenever the switch is.

**Planned: leave the power switch in.** The turntable then idles stopped (7 W at most, the power LED lit) and the
bridge is always there. `power` in the state is simply `on` while the bridge answers.

**The Pico's power: from the turntable's own 5 V, if one test passes.** The owner wants nothing bought. The rail has
about 80 mA to spare (`research.md`, "What the 5 V rail can spare"): enough for the Pico's average, not for its
transmit bursts unbuffered. So: an economical firmware (Wi-Fi power saving on, lower clock, lower transmit power),
a salvaged capacitor at the Pico if there is one, and the test of step 2 before any signal wire. The fallback that
still costs nothing is a salvaged car USB charger from the 12 V.

### 2. The keys: a matrix

A key joins a scan output to a scan input. Two ways to press one from the Pico:

| Way | How | Parts |
|---|---|---|
| **A. A switch across each key** | An analogue switch (one 74HC4066 or CD4066 holds four: exactly start, stop, cueing, repeat) or four optocouplers, each across one key's two pads | One chip or four optos |
| **B. Follow the scan** | The Pico listens to the key's scan output and drives the key's input line high only while that output pulses (a PIO program: a few instructions, nanoseconds of delay) | None, two wires a key at most; the lines are shared, so four keys may need only five or six wires |

**B first, if the capture allows it** (step 3): it needs the scan's polarity and timing, and the input pins must
take the Pico's 3.3 V as high. The real keys keep working either way.

Holding a key is part of the remote: start held searches inward, stop held outward.

### 3. The state: one wire a fact

Read from the microcontroller's pins (`research.md`, "What the pins add up to"). In order of worth:

| Wire | Gives |
|---|---|
| Pin 25, or the synchro-rec jack | Playing |
| Pin 13 | At rest (stopped) |
| Pins 15 and 17 (one each of the motor's two pairs) | The arm moving in, or out |
| Pin 22 | The arm's position, by counting |
| Pin 23 (after `Q301`) | 33 or 45 |
| Pin 14 | A record is on |
| Pin 24 | Repeat |

Seven wires for everything; the first two alone already tell playing from stopped.

**The synchro-rec jack needs no soldering at all**: a mono cable from the jack to a Pico pin and ground reads
"playing". Good for a first test from outside the cabinet, if this unit has the jack.

## Steps

1. **Does a Pico fit, and photos.** Check the turntable plays a side first (a 40-year-old belt-drive: the platter
   belt and the arm's belt may be tired, and that is a repair before it is a modification; the service video in
   `research.md` shows both). Then, unplugged, platter off: the height test with modelling clay on the bare floor
   right of the spindle (`research.md`, "Room for a Pico 2 W"), and a ruler in a photo of that floor. Then the
   control knob cover off (`research.md`, "The boards and the way in") and photos of the main board on both sides,
   `IC301` close up with its notch, the keys' joints, the connectors, the back panel. Look for the synchro-rec
   jack. Photos to `docs/images-original/`, reduced copies to `docs/images/`.
2. **The multimeter guide** (an illustrated page, as for the CD-S300 and the KX-393): the 21 V, 12 V and 5 V; `Q1`'s
   collector (the ammeter: (12 − volts) ÷ 39); the pins of `research.md`'s table, stopped and playing; the
   collectors of `Q301`, `Q303` and `Q307`; the synchro-rec jack, open and closed. Then **the power test**: the
   Pico on the 5 V rail by power and ground only, and `Q1`'s collector read with the Pico idle on Wi-Fi (above
   7.5 V), during an update over Wi-Fi (above 6.5 V), and a whole side played with the keys used. After an hour, the
   39 Ω resistor and the regulator's heat sink by hand. Results into `docs/measurements.md`.
3. **The logic analyzer on the matrix**: the three scan outputs and four inputs, idle and with each key pressed,
   and each position of the speed selector. That settles which lines each key joins, the polarity and the timing,
   and so way A or B. Captures into `captures/`.
4. **Decide** the Pico's place, its power, and the key interface, with the owner.
5. **The bridge on the bench**: `mpremote fs cp firmware/*.py :`, Wi-Fi set up from the app, before it goes inside.
6. **State wires**, the first two, then the rest; a `/lines` page with the raw levels, as on the KX-393; then the
   state reader and its tests.
7. **Keys.**
8. **The app**: the contract first (the DeviceLink app builds the screen by itself); its own app, drawn like the
   turntable, if the owner wants one.
9. **groove-rig**: a model for the SL-3, so the rig can play vinyl. Not changed from this repository.

## Open decisions

- Where the Pico goes: under the platter (wires of 15 to 20 cm, power about 30 cm) or at the front by the main board (5 to 15 cm, if there is room). Drawn in `pico-placement.html`.
- The Pico's power: the 5 V rail if the power test passes; otherwise a salvaged step-down from the 12 V.
- Keys by way A or B.
- Whether the arm's position is worth its two or three wires.
- Whether to keep the power switch in for good.
