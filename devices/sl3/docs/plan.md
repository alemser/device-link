# Plan

The fifth modified device, after the SP103, the MR 780, the CD-S300 and the KX-393, and the same path: look and
measure first, then capture, and only then solder. The service manual has the schematic and the microcontroller's
pin table (`docs/research.md`), so the bench work checks what they say.

Written on 2026-12-12, away from the turntable: after reading both manuals, before any photo or measurement.
Reviewed the same day against the schematic at full resolution: the wiring below is the result, and it replaces
what the first draft said about pin 25, pins 15 and 17 and the transistors' collectors.

**Parts and the Pico-only path (owner's rule of 2026-12-20, replacing the stricter one of 2026-12-12).** Resistors,
capacitors, optocouplers or a small chip may be proposed where they add safety or reliability. Wherever possible
each comes with a path that uses the Pico and its wires only, with the protection in the firmware and the bench
tests, and the risks of both are set out plainly. The owner chooses. The build below is the Pico-only path. It was
chosen on 2026-12-12, when the owner ruled out even a capacitor because there is nowhere neat to put parts, and it
stands until he reopens a choice. What it gives up is said where it applies. Some risk is accepted, within limits.

## Safety

- The SL-3 plugs straight into the mains and **its transformer is always connected**: the power switch is on the
  low-voltage side. Unplug it before opening it and before touching anything inside.
- **12 V and 21 V live on the main board**, next to the 5 V logic. A slipped probe or a solder bridge from either
  to a microcontroller pin, or to a Pico pin, kills it. Solder with the plug out and check each joint against its
  neighbours with the beeper (meter on the 200 Ω range).
- **No Pico wire ever goes on a 12 V point.** Not on a transistor's collector (`Q301`, `Q303`, `Q304`, `Q307`,
  `Q308`), not on the cueing plunger's line, not on the arm motor's bridge. Everything the bridge needs exists at
  5 V or less ("The wiring").
- **The logic is 5 V**, and the wires are direct, as on the CD-S300 and the KX-393. The RP2350's pins tolerate 5 V
  only while the Pico itself is powered; the Pico is fed from the same rail, so both come and go together within
  a millisecond or so. **The three analogue pins do not tolerate it at all** (GP26, GP27 and GP28, holes 31, 32
  and 34: ordinary pads, 3.3 V to work and 3.8 V at the very most; RP2350 datasheet, pin types and absolute maximum
  ratings, read on 2026-12-20). A wire on one of them goes only on a point measured under 3.3 V in every state of
  the turntable. With no series resistors nothing cushions a slipped wire or a solder bridge: every joint is
  checked against its neighbours with the beeper before the power goes on.
- **Direct-wire inputs on a Pico 2 keep the pad's input buffer off except while reading** (the RP2350-E9 latch,
  found on the KX-393: a released line stuck near 2.2 V and kept a motor line high). Here that is every level
  input; only the lines listened to all the time (pins 15, 16, 22 and the two scan lines) keep it on, and those
  are driven hard.
- **Never drive a line the microcontroller drives.** The state wires are inputs, always, with no pulls (but the
  synchro-rec line, which needs the Pico's pull-up). A state pin turned into an output by mistake would fight
  `IC301`'s output with nothing in between: the firmware never makes one an output, and the tests say so.
- **The two key lines (pins 7 and 8) are the delicate ones.** They are held low by 33 kΩ only, so a leaking pad
  can lift them: that is start, cueing and stop pressed by nobody. Their two Pico pins are either
  high or released, **never low**, with the input buffer off from the start of the program but for the instant the speed
  selector is read (`firmware/keys.py`).
  Checked on the bench before a record goes on: under 0.1 V on both with the bridge running.
- **Never solder on `IC301`'s legs.** Each wire goes on the pad of a resistor, diode or connector on the same net
  (`research.md`, "The main board, seen in place"). The chip cannot be bought.
- **The stylus.** Every test of a key runs first with no record (start does nothing then) or with a record that
  can take a scratch, and with the stylus guard in mind when the lid is open.
- **Leave the tonearm, its board and its rope alone** (`research.md`): nothing here needs them.
- Pico wires only on existing through-hole joints (resistors, diodes, connector pins), on the solder side, each
  held with hot glue or kapton tape. Nothing removed: to undo, unsolder the wires.
- **Nothing loose under the platter**: if the Pico goes there, it and every wire are fixed to the floor, clear of
  the belt (left) and of the platter's underside.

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

The power switch cuts everything, the microcontroller included. So the bridge cannot switch the turntable on. On a
supply of its own ("Open decisions") it stays on the network with the switch off, and says `standby`.

**Planned: leave the power switch in.** The turntable then idles stopped (7 W at most, the power LED lit) and the
bridge is always there.

**The Pico's power: from the turntable's own 5 V, nothing added.** Two wires, the 5 V (`C304`'s +, fed by `Q1`'s emitter) to `VSYS` and
`IC1` pin 2 to ground, both from the regulator's end of the board (the left, from above) so that the Pico's current
never shares a track with the microcontroller's.

This is the one place where the SL-3 is not like the other devices, and it has nothing to do with burning the
Pico. On the others the Pico hangs on a 5 V regulator with current to spare. Here the 5 V is a zener and a
transistor behind 39 Ω: about 50 mA for the Pico for good (`research.md`, "What the 5 V rail can spare"), against
some 250 mA for a fraction of a millisecond each time it transmits. Each burst pulls the rail down for as long as
it lasts, and `IC301` is on that rail. How far, and whether `IC301` minds, the manual cannot say: it may well
work, and only the turntable can tell.

What the firmware does about it, at no cost (the update guard and the lower clock are not written):

- **Wi-Fi starts three seconds after power-on**, when the turntable's own start is over.
- **Power saving on, a transmit power that is never passed** (4 dBm: `Wifi(max_dbm=4, delay_s=3, pm=PM_SAVE)`), not
  even while connecting; `main.py`'s rescue holds to the same, from `radio.json`. How much current 4 dBm saves is not
  known. The price: out of reach, the bridge is off the network and only USB brings it back, so its reach is tried on a
  USB charger, lying in its place, before any wire goes on. A lower clock is left for later: a small gain.
- **No update and nothing bulky unless the arm is at rest** (pin 13). While the stylus is down the bridge only
  answers short requests.
- **Hole 32 watches `R304`'s point** (pin 17: 2.2 V with the arm stopped, 0.2 V moving in). It was the rail's meter; with
  the Pico off that rail, its highest reading on `/lines` is there because the fault-finding chart (service manual,
  pages 26 and 27) prints 4.9 V on pin 17 during the return, and an analogue pin takes 3.3 V ("Safety"). Not seen so far:
  2.27 V at most (`measurements.md`, 2026-12-26).

**Passing** is the rail never under 4.5 V with the Pico joining the network, idle, and taking an update, and the
turntable behaving through all of step 2. A wrong behaviour during the tests cannot burn anything by itself, but
`IC301` confused could leave the arm motor's bridge on (its fusible resistor `RF1` is there for that): the tests
run with no record on, a hand on the power switch, and off at the first odd movement.

**If it does not pass**, the choices then, in order: a salvaged capacitor (470 µF, 10 V or more) soldered straight
across the Pico's own `VSYS` and ground pads, which feeds the bursts (and then the turntable is switched off and on
twenty times again, because `IC301`'s reset does not wait for a slower 5 V); or a salvaged car USB charger fed
from the 12 V. Neither is built unless the test asks for it.

**Rule, as on the other devices:** with the 5 V wire on VSYS, never plug the Pico into a computer's USB: USB would
feed the turntable's logic. Updates go over Wi-Fi.

### 2. The keys: a matrix

A key joins a scan line to an input line (`research.md`, "The keys"):

| Key | Joins |
|---|---|
| Start | `K5` (the cathode of `D305`, from pin 6) to `AI2` (pin 8) |
| Stop | `K5` to `AI3` (pin 7) |
| Cueing | `K6` (the cathode of `D303`, from pin 5) to `AI2` |
| Repeat | `K6` to `AI3` |

Four keys, four nets. **The way with no parts: follow the scan.** The Pico listens to the two scan outputs (pins
6 and 5) and, to press a key, drives that key's input line (pin 8 or 7) high only while the key's scan output is
high: a PIO program of a few instructions, which reacts in under a microsecond to a pulse of 64. Between pulses
and between presses the pin is released, and the 33 kΩ brings the line back. The real keys keep working: the
diodes keep the two apart.

The inputs take the Pico's 3.3 V as high (a real key gives them about 4 V): measured on 2026-12-27
(`measurements.md`). No chip is needed.

What this way gives up against a switch across each key: nothing stands between the Pico and the two input lines,
so their good behaviour is the firmware's ("Safety"), and a long wire on a line held by 33 kΩ sits beside a Wi-Fi
transmitter. Both are tested with no record on: the bridge started, updated and restarted twenty times, and an
update sent during play, with no key pressing itself.

Holding a key is part of the remote: start held searches inward, stop held outward.

### 3. The state: one wire a fact

Read at 5 V or less, by direct wires (`research.md`, "What the pins add up to"). In order of worth:

| Wire | Gives |
|---|---|
| `FC301` pin 1 (`Q309`'s collector) | Playing: low while the stylus is down |
| Pin 13 | At rest (stopped): high |
| Pin 15 and pin 16 | The arm moving in (15 low) or out (16 low) |
| Pin 22 | The arm's position, by counting |
| Pin 14 | A record is on: high |
| Pin 24 | Repeat: low while the LED is lit |
| Pin 23, into an analogue pin | 33 (0 V) or 45 (0.7 V) |
| Pin 12 | A 17 or 25 cm record: high. Optional |

Nine wires for everything; the first two alone already tell playing from stopped, and the last three (record,
size, speed) can wait or be left out.

**The Pico goes inside from the start** (the owner, 2026-12-26): no version outside the cabinet, on the synchro-rec
jack. "Playing" is read on the main board, at `FC301` pin 1.

## The wiring

Every connection, as reviewed on 2026-12-12. "Solder at" names a part on the same net as the pin, on the solder
side; **which of its two pads is the one that beeps to the pin, with the power off** (meter on 200 Ω, within about 0.5 Ω of the probes touching, which read 0.7 to 1.0 on this meter).
The Pico's pins are a first allocation: the three arm lines are kept next to each other for one PIO program.

### State (direct wires)

| Signal | `IC301` pin | Solder at | Levels | Pico pin |
|---|---|---|---|---|
| Playing | (25, after `Q309`) | `FC301` pin 1, or `Q309`'s collector | Open, 0 V with the stylus down | 4 (GP2), pull-up on |
| Rest | 13 | `R335` | 5 V at rest, 0 V away | 5 (GP3) |
| Arm in | 15 | `R302` | 4.9 V, 0.2 V moving in | 6 (GP4) |
| Arm out | 16 | `R303` | 4.9 V, 0.2 V moving out | 7 (GP5) |
| Arm pulses | 22 | `R339` (its junction with `R340`) | 0 and 4.5 V, 23 ms apart at full speed | 9 (GP6) |
| Record on | 14 | `R342` | 5 V with a record (terminal table); perhaps 5 V with none too while the platter is still ("What the owner's manual adds") | 10 (GP7) |
| Repeat | 24 | `R308` (the pad on the pin's side) | 3.6 V off (held only through the LED itself), about 0.3 V lit | 11 (GP8) |
| Size | 12 | `R343`, or `CN304` pin 2 | 5 V with a small record | 12 (GP9) |
| Speed | 23 | `R301` | 0 V at 33, 0.7 V at 45 | 31 (GP26, analogue) |

Not used, and why: pins 17 and 18 (2.2 V, and they say nothing 15 and 16 do not), pins 2, 3 and 26 (0.7 V; the
state does not need them), pin 25 at the pin (1.4 V worked out from the schematic; the fault-finding chart prints
0.7 V), every collector at 12 V. Kept in reserve: pin 2 (0.8 V while the stylus is down) into the last free
analogue pin (34, GP28), should this unit have no `Q309`.

### Keys (following the scan)

| Net | `IC301` pin | Solder at | Pico pin | The Pico's side |
|---|---|---|---|---|
| `CO5` | 6 | `R317` | 14 (GP10) | Input, listened to: the scan of start and stop |
| `CO6` | 5 | `R318` | 15 (GP11) | Input, listened to: the scan of cueing and repeat |
| `AI2` | 8 | `R315` | 16 (GP12) | High or released: start (with `CO5`), cueing (with `CO6`) |
| `AI3` | 7 | `R316` | 17 (GP13) | High or released: stop (with `CO5`), repeat (with `CO6`) |

The two scan wires go on the microcontroller's side of the diodes (the pins themselves, at `R317` and `R318`), not
on `K5` and `K6`. Keep the wires on `AI2` and `AI3` as short as the Pico's place allows.

**Nearer pads for the key wires, found on 2026-12-23** on the board drawing (service manual, pages 21 and 22). `R315` to
`R319` sit 10 to 13 cm in from the board's right-hand end; the same nets reach pads much nearer to it: `CO5` at `D305`'s
anode (1 to 2 cm), `CO7` at `D304`'s anode (1 to 2 cm), `CO6` at `D303`'s anode (7 cm), `AI3` at the stop key `S302`
(1 to 2 cm), `AI2` at the start key `S301` (4 to 5 cm). These are the first choice, the resistors the second. The beeper
to the `IC301` pin tells the anode from the cathode, and the input side of a key from its scan side.

**Optional, proposed on 2026-12-20: the speed selector.** The selector (`S305`: 33, auto, 45) is the third row of the
same matrix. Read from the schematic at 300 dpi: its common goes through `D304` to `CO7` (pin 4), its 33 contact
to `AI2` and its 45 contact to `AI3`; `R319` (3.3 kΩ) ties pin 4 to the 5 V rail. The four key wires above listen
to `CO5` and `CO6` only, so the bridge cannot tell where the selector stands, nor choose a speed. One more
listen-only wire does both:

| Net | `IC301` pin | Solder at | Pico pin | The Pico's side |
|---|---|---|---|---|
| `CO7` | 4 | `R319` (the pad that beeps to pin 4) | 1 (GP0), the end furthest from the antenna | Input, listened to: the scan of the speed selector |

With it, and the selector left on auto, the bridge holds `AI2` (33) or `AI3` (45) high during every `CO7` pulse for
as long as the speed is to be forced, and reads the selector's own position by sampling `AI2` and `AI3` during
that pulse while it drives neither. The microcontroller takes it
(2026-12-27). Not known: what it does if the real selector and the Pico disagree, so the bridge forces a speed only while it reads the selector on auto. The owner decides whether the
wire goes in; the solder page (`docs/restore-guide/pico-solda.html`) carries it as an optional seventeenth wire.

**What the owner's manual adds about the keys** (read on 2026-12-20):

- A press under one second is a key; held longer it is a search. Stop under a second returns the arm and cancels
  repeat. The bridge's short press must be well under a second.
- A start or stop held for more than two seconds (the "Functions" page says one) lifts the stylus by itself and
  moves the arm, slowly for about a second and then fast; released, the arm stops with the stylus up, and cueing
  lowers it there. The search only runs between the lead-in and the innermost groove of the record the turntable
  detected: with a 17 cm record it cannot bring the arm back to its rest.
- **With the stylus up, a short stop is not a stop** (owner's manual, pages 5 to 7, second reading on 2026-12-20).
  After cueing or a search, a short press of stop moves the arm one step outward, "approximately 1 mm", and a short
  press of start one step inward; "pressing the stop switch will only cause play to stop if the switch is pressed
  for less than 1 second during play (when the stylus is in the grooves)". The manual's way back to the rest from
  there is cueing, to lower the stylus, and then stop. So the bridge's `stop` is one press while `playing` and
  **two while `paused` or after a search** (cueing, a wait for the stylus to land, stop), and the stylus touches the
  record for a moment in between. How long the wait must be: the bench.
- **25 cm records and 17 cm ones that are not standard**: the 25 cm adaptor holds the size lever, the turntable
  acts as with a 30 cm record (33 by itself), and a plain start would put the stylus down outside the record:
  start is held until the arm is over the lead-in, then cueing. Too small a 17 cm one: the search and cueing, no
  adaptor. **Repeat does not work for any of these.** The selector cannot stand in for the adaptor: it sets the
  speed, the lever sets the size, and the search stops at the edge of the size detected.
- Repeat may be pressed before or during play.
- Power switched off during play: the stylus lifts and the arm stays; switched on again, the arm goes back to its
  rest by itself.
- Start pressed during play returns to the lead-in and plays again, **and the repeat LED flashes while it does**:
  the repeat line is not "repeat on" during that return.
- Keys are not to be pressed for about two seconds after power-on.
- With no record, a start turns the platter a few times, clicks and stops; the arm does not move.
- Opening the upper cabinet with the power on sends the arm back to its start, and "do not press controls until
  upper cabinet is closed"; opened during play and closed again at once, the stylus may drop onto the record. No
  pin in the terminal table is named for the cabinet: which line changes is to be seen on `/lines`. Until one is
  found the bridge cannot know the cabinet is open, and a key pressed from the app is pressed blind.
- The fault-finding chart (service manual, pages 26 and 27) gives pins 11 and 12 as pulsed in some states (pin 12 a
  0 V pulse with a 30 cm record, pin 11 a 5 V pulse with none; with a record on, pin 11 at 0 V). The record
  detector is the raised piece on the platter and turns with it, while its switch (`S306`, common to 5 V, one
  contact to pin 14 and the other to pin 11) stands still on the main board: the likely reason for the pulses, and
  for the turntable finding "no record" only after it has turned the platter a few times. Read this way, and not
  measured: pin 14 is high whenever the platter is still, record or not, and `record.on` is known only after a
  start. At 600 dpi `S306`'s line to pin 11 crosses the selector's common line with no dot: the two are not joined,
  as an earlier reading here had it. Step 3's capture includes pins 11, 12 and 14 with no record, a 17 cm and a
  30 cm one, platter still and turning, before the state reader is written.
- The size switch (`S307`) is not on the main board: it sits under a cover at the back of the cabinet with the
  synchro-rec jack (service manual, Fig. 11 and 12), wired to `CN304`; its lever stands by the platter's rim at
  the rear right, and the owner's manual says not to touch it.
- The groove scale on the arm's cover is "graduated in 1 mm": a ruler already on the turntable for step 6's
  millimetres per pulse.

### Power

| Wire | Solder at | Pico pin |
|---|---|---|
| 5 V | `C304`'s + (the same net as `Q1`'s emitter; first choice since 2026-12-26: beside the Pico, large pads) | 39 (VSYS) |
| Ground | `C304`'s −, the pad beside it | 38 (GND) |
| Rail meter (for the tests) | `R304` (pin 17's net) | 32 (GP27, analogue) |

The tracks between `Q1` and `C304` then carry the Pico's current too: their drop is not measured; the power test reads the
rail at `C304`. Second choice: `Q1`'s emitter (its neighbour is the 9.6 V collector) and `C4`'s −, about 35 cm away.

Thirteen joints for the state and the keys, and these two. Fifteen thin wires in all, and the test wire. Nothing else.

## What the bridge publishes

`firmware/table.py` decides the state and `control.py` the keys; both work on the turntable since 2026-12-27
(`measurements.md` has what was tried and what was not). `/lines` shows the
raw levels, the last changes and hole 32's highest voltage. `arm.seek` says that `POST /arm` is there. The app's
pictures are drawn from this description (`android/sl3/src/test/resources/sl3-device.json`).

`/state` and `/events`, every field `null` until it is read:

| Field | Values | From ("The wiring") |
|---|---|---|
| `transport` | `stopped` (arm at rest), `starting` (on its way to the record), `playing`, `paused` (cueing up), `searching` (stylus up, the arm sent elsewhere on the record: "Tracks" below), `returning` | Rest, playing, arm in, arm out |
| `power` | `on`, or `standby` with the turntable's switch off | Arm in and arm out: both low only without power |
| `record.on` | `true`, `false`; `null` until a start has turned the platter | Record on |
| `record.size_cm` | `30` or `17` (a 25 cm record in its adaptor reads as 30) | Size |
| `speed_rpm` | `33` (for 33⅓) or `45` | Speed |
| `speed_select` | `33` or `45` while the bridge holds that speed, else `auto`: the turntable's own selector decides | The bridge itself |
| `repeat` | `true`, `false` | Repeat |
| `arm.radius_mm` | The stylus's distance from the spindle | Arm pulses, counted up going in and down going out, zero at rest (`table.py`: `REST_MM`, `MM_PER_PULSE`). `null` until the arm has been at rest since the bridge or the turntable came on. The millimetres are inferred from an LP's usual size, so the drawing may be off by some; the count is exact, and a place found by its count needs no millimetres |
| `arm.pulses` | The arm's pulses from its rest, told with `arm.radius_mm`: the place a listener may remember (the contract's `position`) | The same count. `null` unless the stylus is down, playing, and has been for 4 s (`table.py`, `ARM_SETTLE_MS`): the count goes up by as much as 5 as it lands |
| `arm.seek` | `true` once the bridge can send the arm to a radius ("Tracks" below) | The key lines and the arm pulses, both working |
| `media.elapsed_s` | Seconds the stylus has been down on this side (the contract's field for a CD's time) | The bridge's own clock, running while `playing` |
| `stylus.down_s` | Seconds the stylus fitted now has been down on a record; the owner sets it (below) | `firmware/stylus.py`, counting while `playing` |
| `stylus.total_s` | The same count since the bridge went in, never set back: an odometer | The same |

`/control` (`firmware/control.py` has what each does and what it refuses):

| Key | The turntable's key | Group |
|---|---|---|
| `play` | Start; with the stylus up, cueing, because a short start there is only a step | `transport` |
| `stop` | Stop; with the stylus up, cueing, a wait for it to land, then stop | `transport` |
| `cue` | Cueing (labelled "Cueing") | `transport` |
| `repeat` | Repeat | `modes` |
| `step_in`, `step_out` | With the stylus up, a short start or stop: about 1 mm | `arm` |
| `search_in`, `search_out` | Start or stop held, until `search_end` or 10 s | `arm` |
| `speed_auto`, `speed_33`, `speed_45` | The selector, only while the turntable's own stands at auto | `speed` |

**The stylus's hours** (`firmware/stylus.py`, tested by `tools/test_stylus.py`). The Oceano already follows a stylus's wear, but works it out from the records it recognises
(groove-catalog, `docs/stylus-policy.md`); the turntable's own "playing" line gives the real time, to the second, with
nothing else switched on. So the bridge counts it by itself:

- `stylus.down_s` is for the owner, in the SL-3's app: the hours on this stylus. A route of the bridge's own, outside
  the contract (`docs/contract-v2.md`, "A device's own page"), sets it: **`POST /stylus?hours=N`**, `0` for a new
  stylus or the hours a used one came with; `400` for anything that is not a number from 0 to 100000.
- `stylus.total_s` is for groove-catalog, should it come to use the turntable's count instead of its estimate: the
  difference between two readings is exact wear over that time, whatever was set here in between. Which stylus is
  mounted, its rated life and its history stay there (the owner's mount history is the source of truth); the
  turntable only counts.
- Kept in `stylus.json` on the Pico, which updates leave alone; written when the stylus lifts and every five minutes
  while it is down, because the power switch cuts the Pico without warning: a cut loses five minutes at most.

What the bridge could add that the turntable lacks, noted on 2026-12-20 and not planned: repeat for a 25 cm record
(the bridge knows the radius the stylus went down at, and can send the arm there again when it comes home), a
count of repeats, and a guard that ends a pause left with the platter turning (cueing, then stop).

**Tracks: the arm sent to a place on the record** (asked for by the owner on 2026-12-12; in the app,
not in the firmware). A turntable has no "next track": what it has is the search (start held moves the arm towards
the spindle, stop held away from it) and a count of where the arm is. Three parts, each knowing one thing:

- **The bridge moves the arm, and knows nothing of music.** A route of its own, like the stylus's:
  **`POST /arm?radius_mm=N`** (`control.py`, `seek()`) holds start or stop, which lifts the stylus, until the pulse count
  says N, lets go and lowers the stylus, **once**: wherever it lands, it plays (the owner's rule, 2026-12-28: the arm is
  never lifted again to correct). It answers as the arm sets off, and `transport` is `searching` until it is there. It
  refuses unless the stylus is over a record (`playing` or `paused`) and the arm's place and the record's size are known,
  and keeps N over the size's music. `stop` on the way ends it; so does an arm that stands still, with the stylus left up.
  **`?pulses=N`** instead goes to a place by its count, as `arm.pulses` told it, and needs no millimetres.
  `arm.seek` says the route is there. As the arm sets off the bridge announces `skip` (`docs/contract-v2.md`,
  Announcements), once per journey: the music that follows does not continue what was playing, and a listener hears only
  a silence. A search by hand moves the music as well, and is announced too; cueing in one place, start and stop are not
  (`skip.py`). How the arm moves and stops: `measurements.md`, 2026-12-28.
- **A "now playing" provider knows the music.** The Oceano is the first (`turntable/Provider.kt`), read as it is
  today with nothing changed there: groove-catalog's `GET /status` on port 7073, open on the home network with no
  key (it is what the groove apps read), gives the track, `position_ms`, `duration_ms`, `media_format` and
  `track_position` ("A1": the side is its letter), and `playing_edition` once it has settled which pressing is on the
  platter; that pressing's track list is behind `GET /internal/v1/tracklists`, a route of the Oceano's own services
  that may change (`{}` for a pressing with no list). The app looks for it and asks, every three seconds,
  **only while the turntable's `transport` is `playing`** and the app is on show (the owner's rule, 2026-12-27: then what the
  speakers play is most likely the SL-3). With the stylus up it keeps the last answer; at rest it forgets it.
  **Nothing is set**: the app finds the Oceanos by itself (`android/core`, `OceanoFinder.kt`), the way the Groove app does:
  each announces itself on the Wi-Fi as plain HTTP (`_http._tcp`), so whatever does is asked for `/status`, and what
  answers with `catalog_schema_version` is one. Their addresses are kept between runs and dropped after three
  missed answers. With more than one board, the one naming a record is heard. All that shows of it is a lamp and
  its name beside the record it names: the record's sleeve on a plate of the panel's silver (the cover, from `artwork_url`; the
  track, the side, a line that fills as it plays) and the side's tracks under it. Without an Oceano there is no
  sleeve and no tracks, and the rest of the app is as it was. What the Oceano names counts as this turntable's record only
  when the format is not a CD's or a tape's: the Oceano hears the whole system. It names a track
  some seconds after it starts (7 to about 20), and has to hear the music again after the arm moves.
- **Where the arm stood on earlier plays is kept in the Oceano**, per pressing: groove-rig tells it `arm.pulses` while a record
  plays, and the app asks for it (`GET /catalog/device-positions`) once a record and once a track. A place from a track's first
  minute gives the pulse the track begins at, at 3.2 s a pulse; of several plays the middle one counts, rounded down. The arm
  is then sent to that pulse (`?pulses=`), with nothing worked out from where it is now.
- **For a track with no such place, the app joins the two** (`android/sl3`, `turntable/Tracks.kt`). A track's beginning becomes a radius counted
  from where the stylus is now, by how many seconds of music lie between, at so many millimetres a second. That figure,
  the pitch, is a typical one that leans to the side's own as more of it is seen (where the music was, from the
  provider, against where the stylus was, from the bridge). The arm is sent a little before the place (six seconds). With
  no track list the side is partial: only the track that plays (back to its beginning) and the next can be reached.
- **"Previous track" and "next track"** in the app: twenty seconds into a track "previous" is its beginning, before that
  the track before; for a side's first track it is the turntable's own start. Touches within a second add up to one
  journey. The app keeps nothing between plays.

Tried on 2026-12-12 on a Galaxy S26: the app found both boards of the house by itself within twelve seconds of
opening. On 2026-12-13, with a record playing on the owner's turntable, the app showed what the Oceano named, and
the board's answers were captured: `playing_edition`, the pressing's eight tracks on sides A and B with their
lengths, and a cover. Those answers are now a test (`ProviderTest`, "a record as the board said it"). The sleeve
drawn from them has been seen only in the app's pictures, with a made-up record, not yet on a phone.

How close it lands when the place is worked out: five jumps measured on the turntable, on one side (`measurements.md`, 2026-12-28), came down from 18 s
before the track to 17 s into it, the furthest off being a jump of two tracks and one back. Other records are not measured yet. One pulse is some 3 s of music, so nothing can be closer. With a place kept
from an earlier play, five jumps on one side came down from some 5 s before the track to 5 s into it (`measurements.md`, 2026-12-30).
**Open**: a jump back to a side's first track landed 43 s into it. A touch on the track list works its place out, where "previous" presses start; the app's and the bridge's limits at the record's edge both lie inside that track (issue 17).

## Steps

1. **Does a Pico fit, and photos.** Check the turntable plays a side first (a 40-year-old belt-drive: the platter
   belt and the arm's belt may be tired, and that is a repair before it is a modification; the service video in
   `research.md` shows both). Then, unplugged, platter off: the height test with modelling clay on the bare floor
   right of the spindle (`research.md`, "Room for a Pico 2 W"), and a ruler in a photo of that floor. Then the
   control knob cover off (`research.md`, "The boards and the way in") and photos of the main board on both sides,
   `IC301` close up with its notch, the keys' joints, the connectors, the back panel. Look for the synchro-rec
   jack, and for `Q309` at the board's right-hand end. **Measure the front for the Pico too**: the free corner to
   the right of the board, and the height between the board's tallest part and the cover (clay again, cover back
   on). Photos to `docs/images-original/`, reduced copies to `docs/images/`.
2. **The multimeter guide** (an illustrated page, as for the CD-S300 and the KX-393): the 21 V, 12 V and 5 V; `Q1`'s
   collector (the ammeter: (12 − volts) ÷ 39); the pins of `research.md`'s table, stopped and playing; `FC301`
   pin 1, open and closed; each solder point of "The wiring" found with the beeper, power off, and marked on a
   photo of the solder side. No probe on the 12 V collectors with the power on: nothing needs them. `Q1`'s
   emitter is proved at 5.0 V with the power on before the 5 V wire is soldered there (its base is 5.6 V and its
   collector 9.6 V), and after soldering the wire must not beep to either. The rail meter's pad is measured in its
   three states first ("Power"). Then **the
   power test**, the Pico on the 5 V rail by power, ground and the rail meter's wire only, no record on:
   - `Q1`'s collector with the Pico idle on Wi-Fi, and during an update over Wi-Fi: **never under 7.5 V**. The 5 V
     rail itself (`Q1`'s emitter): never under 4.8 V on the meter, and **never under 4.5 V on the bridge's own
     `/rail` page**, which sees the bursts the meter cannot.
   - **Twenty times off and on** with the power switch, a few seconds apart (every sixth start in a row with under a
     minute on the network is `main.py`'s rescue: no `/rail` then, and the next start is the program's): every time the turntable comes up as
     it does without the Pico (LED on, arm at rest, the keys answer).
   - A whole side played with the keys used, an update sent over Wi-Fi in the middle of it.
   - **The listening test** (`research.md`, "Room for a Pico 2 W"), with the Pico lying where it is meant to go.
     It can be measured as well as heard: on the KX-393 (2026-12-21, `devices/kx393/docs/measurements.md`) each
     transmission at full power put a click in the sound as high as the music's peaks, from 8 dBm up, and none
     at 7 dBm and below. The cartridge's signal is as small as a tape head's, so here the test is: the amplifier
     on PHONO, the stylus up and then in a silent groove, REC OUT recorded by the Oceano board while requests go
     to the bridge in blocks, at the power the bridge will use and at full power. The shared base now has the
     setting (`Wifi(quiet_dbm=4)`, `GET /wifi/radio`, a trial with `POST /wifi/radio`). As written it goes back to
     full power while it connects and when the router is heard badly, which this turntable's 5 V rail may not
     take: the SL-3 has a limit that is never passed instead (`max_dbm`, 2026-12-23).
   - After an hour, the 39 Ω resistor and the regulator's heat sink by hand.

   Any of these failing means the capacitor on the Pico's pads, and failing that the salvaged step-down from the
   12 V ("Power"). Results into `docs/measurements.md`.
3. **The logic analyzer on the matrix**: the three scan outputs and the two inputs, idle and with each key pressed,
   and each position of the speed selector. The schematic already says which lines each key joins: the capture
   confirms it and gives the timing. On pins 7 and 8, check that the keys still behave with the analyzer
   connected. Then **the 3.3 V test** of "The keys": no record, arm at rest, a touch of under a second (pin 7 held
   high is stop, repeat and the selector's 45 at once). Captures into `captures/`.
4. **Decide** the Pico's place, its power, and the key interface, with the owner.
5. **The bridge on the bench**: `mpremote fs cp firmware/*.py :`, Wi-Fi set up from the app, before it goes inside.
6. **State wires**, the first two, then the rest; a `/lines` page with the raw levels, as on the KX-393; then the
   state reader and its tests. With the repeat wire on, the repeat LED must stay fully dark when repeat is off:
   that line is held high through the LED alone. For the arm's position: the pulses from the rest to the lead-in groove of a 30 cm
   record and to its run-out, against a ruler, give the millimetres per pulse and the rest's radius.
7. **Keys**, with no record on: first the two scan wires alone, and the scan seen by the bridge; then the two
   input wires, and before any press the meter on pins 7 and 8 (under 0.1 V with the bridge running, restarting
   and updating). Then each key, short and held.
8. **The app**: the contract first (the DeviceLink app builds the screen by itself). Its own app, drawn like the
   turntable, was written on 2026-12-12 ahead of the bridge (`android/sl3`, "What the bridge publishes"): here it
   meets the real turntable, and its drawing (the colours, the rest's place, the lamps) is checked against it.
9. **groove-rig**: a model for the SL-3, so the rig can play vinyl. Not changed from this repository. To raise
   there with it: groove-catalog taking the stylus's wear from the SL-3's `stylus.total_s` when this turntable is the
   one playing ("What the bridge publishes"), in place of its estimate.

## Open decisions

- Where the Pico goes: at the front by the main board's right-hand end if step 1 finds 55 × 25 × 8 mm there
  (signal wires of 12 to 27 cm, power about 35 cm); otherwise under the platter, at the front end of the bare floor
  (16 to 27 cm, power about 35 cm). Drawn in `pico-placement.html`. The wiring is the same for both.
  **2026-12-26: the front is out** (the owner, with the cover off). Recommended: the floor right of the spindle, USB to
  the front (`images/2026-12-26-pico-piso.jpg`), if the clay leaves 8 mm (the owner's foam tape
  takes 2; no header, wires soldered straight on). The owner skipped the reach test before soldering (2026-12-26): the
  signal is read in step 2's power test, platter on, with the listening test.
- **The Pico's power, open again (2026-12-26): not from the 5 V rail as it was.** Fed from it, the Pico holds it at 1.70 V, and at
  1.68 V with 4.7 µF on hole 37; on a supply of its own both work (`measurements.md`; why: `research.md`, "The start is worse than the bursts").
  Proposed: a 7805 (linear, so no switching noise; 0.33 µF in, 0.1 µF out) from the 12 V at `TP3`, for the Pico alone, into the red wire's Pico
  end; the rail's end stays insulated. Second choice: a Traco TSR 1-2450. To settle before it goes in: its output alone on the meter, that it starts
  as fast as the rail does (the pins' limit with the 3.3 V missing), its heat after an hour (0.35 W at 50 mA, derived), its noise by ear.
  Until then a phone charger on the Pico's USB: **charger on first and off last**, never left on unattended. Nothing is taken from the mains inside.
- Whether to keep the power switch in for good.

Settled on 2026-12-12: the Pico alone with direct wires and nothing added (the owner's choice; parts can be offered again beside it, as said at the top); the keys by
following the scan if the 3.3 V test passes; the arm's position is worth its wires (the same three give the
arm's movement, which the state needs anyway).
