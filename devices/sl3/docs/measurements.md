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
with the Pico in its place: **passed**, 2026-12-27 ("Log" below).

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
| 14 | Record present (`S306`, one contact) | 5.0 V with a record | | |
| 11 | Record present (`S306`, the other contact) | 0 V with a record | | |
| 12 | Size (`S307`) | 5.0 V with none, a 17 or a 25 cm record; a 30 cm one: see below | | |
| 15 | Arm motor | 4.9 V | | |
| 16 | Arm motor | 4.9 V | | |
| 17 | Arm motor | 2.2 V | | |
| 18 | Arm motor | 2.2 V | | |
| 22 | Hall pulses | 4.5 V | | |
| 23 | Speed | 0 V at 33, 0.7 V at 45 | | |
| 24 | Repeat LED | 3.6 V (off) | | |
| 25 | Synchro-rec | 0 V | | 0.7 V in the fault-finding chart, about 1.4 V worked out from the schematic (5 V if `Q309` is not fitted) |
| `FC301` pin 1 | Synchro-rec, `Q309`'s collector | open (no voltage; the 200 Ω range shows no continuity to ground) | | under 0.2 V, continuity to ground |
| 26 | Platter | 0.7 V (stopped) | | 0 V expected |
| 2 | Cueing | 0 V | | 0.7 to 0.8 V expected |

Moving, which a meter only half sees (the logic analyzer shows them properly): pin 15 drops to 0.2 V while the
arm moves in, pin 16 while it moves out; pin 22 pulses between 0 and 4.5 V while it moves.

**Pins 17 and 18 in three states, before the rail meter's wire is soldered** (`plan.md`, "Power"). An analogue pin
of the Pico takes 3.3 V at most, so the wire goes only on a pad that stays under it. No record, upper cabinet
closed, meter on 20 V DC at the resistor's pad that beeps to the pin.

| Pad | Arm stopped | Arm moving in (start held) | Arm returning | Measured: stopped / in / returning |
|---|---|---|---|---|
| `R304` (pin 17) | 2.2 V | 0.2 V | 2.2 V on the schematic, **4.9 V in the fault-finding chart** | |
| `R305` (pin 18) | 2.2 V | 2.2 V in the chart | 0.2 V | |

**The record and size lines, which the fault-finding chart (pages 26 and 27) shows pulsed.** A meter shows a pulsed
line as a low or unsteady figure: write what it shows, and the logic analyzer settles it in step 3.

| State | Pin 14 | Pin 11 | Pin 12 | Measured: 14 / 11 / 12 |
|---|---|---|---|---|
| No record, platter still | not given (5 V if the detector's switch rests on that contact) | not given | 5 V | |
| No record, platter turning after start | not given | 5 V pulses | 5 V | |
| 17 cm record on, after start | 5 V | 0 V | 5 V | |
| 30 cm record on, after start | 5 V | 0 V | 0 V pulses | |

## The solder points (power off, 200 Ω range)

For each wire of `plan.md`, "The wiring": the pad that beeps (within about 0.5 Ω of the probes touching) to the `IC301` pin, marked on the photo of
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
| `CO7` (optional wire) | 4 | `R319` | |
| Rail meter | 17 | `R304` (never its other pad: that one is the 5 V rail) | |
| 5 V | 27 | `Q1`'s emitter (5.0 V with the power on; the base is 5.6 V, the collector 9.6 V) | |
| Ground | 1 | `C4`'s −, or `IC1` pin 2 (its neighbours are 21 V and 12 V) | |

## The keys (plan, "The keys")

| Test | Expected | Result |
|---|---|---|
| The Pico's 3.3 V (pin 36) through about 1 kΩ, touched for under a second on pin 7's net, turntable on, no record, arm at rest | The repeat LED changes: 3.3 V counts as high | |
| The repeat LED with the repeat wire soldered and repeat off | fully dark | |
| Cueing during play, then a short stop | the arm moves one step outward, about 1 mm, and does not go home (owner's manual) | |
| From there: cueing, then a short stop | the arm goes back to its rest | |
| Pins 7 and 8 with the bridge running, restarting and updating, no key pressed | under 0.1 V | |
| The scan on pins 6 and 5 (logic analyzer) | High pulses of 0.6 ms, one line at a time, low between | |

## Log

- 2026-12-12: both manuals downloaded and read; the device's folder created. Nothing opened yet.
- 2026-12-12: the schematic reviewed at full resolution; the wiring fixed in `plan.md`. Still nothing opened.
- 2026-12-20: the turntable has arrived. Eight photos of it closed, before any cleaning, in `docs/images/2026-12-20-*.jpg`
  (full size in `docs/images-original/`): front, top, three-quarter, the arm and scale, the power end and the keys,
  the left side, the back. What they show: a silver (champagne-tinted) SL-3, not the black SL-3K; red power and
  repeat LEDs; the tonearm cover (the bar with the groove scale) is black with light print, not silver; the rating
  plate says 220 V, 50 Hz, 7 W, made in Japan. A dealer's sticker (De Kloet) sits on the deck at the front right.
- 2026-12-20: the restore guide was reviewed against both manuals (no reading taken). Corrected there: the dust
  cover's rivets (the manual says "right and left", Fig. 13 shows two on a side, the parts list has two pairs of
  latches, items 53 and 54: taken as four until the unit shows otherwise); the cabinet is never cleaned with
  alcohol, benzine or thinner (owner's manual); no oil on the spindle (neither manual asks for any). Added to
  `plan.md` ("The wiring"): the speed selector on `CO7`, an optional seventeenth wire, and what the owner's manual
  says of the keys. To capture in step 3: pins 11, 12 and 14, which the fault-finding chart shows pulsed.
- 2026-12-20, the owner, by eye, no timing taken: with a key held, the arm starts moving slowly and after "a few seconds" moves faster. This is the search as the owner's manual gives it (slow for about one second, fast after two); which key he held and the exact times are not recorded. To time in step 7, since `POST /arm` depends on the two speeds and on how far the arm runs on after release.
- 2026-12-20: the restore guide and the solder page were reviewed a second time against both manuals, figure by
  figure and wire by wire (no reading taken). The seventeen solder points and the Pico's pin numbers agree with
  the schematic. Corrected: a short stop with the stylus up is a step of about 1 mm, not a stop (the way home is
  cueing, then stop); the 25 cm adaptor cannot be replaced by the speed selector, and repeat does not work with
  it; the size lever and its switch are in the cabinet, not in the upper cabinet; the 45 adaptor comes out by
  pushing its flange and lifting (Fig. 3); each step of the guide now shows its own figure. New for the bench: the
  Pico's analogue pins take 3.3 V only, and the chart prints 4.9 V on pin 17 during the return, so the rail
  meter's pad is measured in three states before its wire goes on (table above); the record and size lines by
  state (table above). The fault-finding chart and the schematic disagree on pin 17 (returning) and on pin 25
  (0.7 against 1.4 V): the turntable decides.
- 2026-12-21, the owner, first full play test, by eye and ear, nothing opened and no reading taken. Power lamp
  lights. Start and stop work. Cueing works, and the arm moves both inward and outward. Repeat: its lamp
  lights and stays lit; at the end of the side the arm rises, the platter stops, the arm goes back to the
  lead-in, the platter turns again and play restarts. Speed: with the selector on auto a 30 cm LP played at 33
  (as it had with the selector on 33); a 30 cm record cut at 45 was not recognised on auto and played right
  with the selector on 45, which is what the manuals describe (auto goes by size, not by the record). Sound
  clean, the stylus seems good. Not tried yet: a 17 cm record on auto, the 1 mm steps (cueing, then short
  presses), the search limits, power off during play.
- 2026-12-23: the solder page reviewed a third time, against the schematic at 600 dpi and, for the first time, the board
  drawing (no reading taken). The seventeen nets and the Pico's holes hold. Corrected: the wire lengths, too short for
  most state wires with the Pico at the front (`research.md`, "The main board, seen in place"); nearer pads for the key wires
  (`plan.md`, "Keys"); the beeper's limit, which this meter's leads alone can exceed; `Q1`'s emitter is told by the beeper to
  pin 27, power off. The first wires waited for the firmware (next entry).
- 2026-12-23: the firmware of the power stage written (`rail.py`, `Wifi(max_dbm, delay_s, pm)`), every test passing on the
  computer, not run on a Pico. The restore guide has the order of the work and a form for the points and voltages (its
  section 5B). The owner cleans and measures first; nothing is soldered yet.
- 2026-12-26, the owner, opened for cleaning: platter and belt off, cartridge out, the key cover still on. **The cartridge's
  mounting screw was missing** (it came out by pulling): to be looked for inside the cabinet before the next power-up, and
  replaced before regular use (parts list, from the OCR, to be checked on the page: screw `SFPEV00502`, nut `SFXN623-1`).
  Five photos in `docs/images/2026-12-26-*.jpg` (full size in `docs/images-original/`, local only):
  - `aberto-geral`: everything from the front. White beads, which look like packing foam, by the phono sockets, by the
    harness and behind the record detector; those by the sockets and the detector are gone in the later photos.
  - `placa-motor`: the platter motor's board (`SFDP C02N02`), `CN101`, `VR101` (33) and `VR102` (45). Brown deposit on the
    pulley and specks around it.
  - `trafo-fusivel`: the transformer (`SLT48DT15E`), rust along its core; the fuse board, marked T400mA.
  - `saida-rca`: the phono sockets' solder side and the small green board beside them.
  - `centro-piso`: spindle plate, the floor to its right with the harness in its clips (a candidate place for the Pico), the
    main board's back edge with `CN303`, `C304` and `BT101`. Orange, aged-looking grease on the record detector.
  Seen on photos only: no reading taken.
- 2026-12-26, the owner: the key cover is off. **Two more screws hold it from under the turntable, near the front**, which
  the service manual (Fig. 6) does not show. Photo of the main board in place, `docs/images/2026-12-26-placa-principal.jpg`
  (`SFDPC02N01(A)`, `IC301` MN1421FPC, `IC1` AN78M12): all the parts of the seventeen points are where the board drawing
  has them, by their printed names, `FC301` under the harness; the guide's map (section 5B) is now this photo. No beep and no
  reading yet. `C4`'s negative lead is hardly visible from above, so the guide takes ground at the aluminium heat sink,
  after a beep to `IC301` pin 1. Where Fig. 8 draws the board's screw 6 (front left) the photo seems to show an empty post:
  asked. A white bead, like packing foam, sits by `C4`.
- 2026-12-26, the owner, with a bare Pico 2 W laid in three places (photos only, nothing measured): the front, by the keys, has
  no room. `images/2026-12-26-pico-piso.jpg`: on the floor right of the spindle, USB to the front, it lies clear, about 1 cm
  from the harness (scaled from the Pico's own width). `pico-lateral`: between the harness and the outer wall it also fits, but
  every wire would cross the harness. `pico-sobre-placa`: across the main board, for size only. Still to do: the clay.
- 2026-12-26, the owner, photos of the underside (`images/2026-12-26-fundo.jpg`, `-tomada-ac`, `-tomadas-phono`; the serial
  number is covered in the repository's copy), nothing measured. The model is SL-3-EH, 220 V 50 Hz. The ground is a plug-in
  socket, the round hole beside the left phono jack (owner's manual: "ground socket"); the synchro-rec jack is there, beside
  the right one. In the photo of 2026-12-20 the red wire seems to leave from the synchro-rec side, which the owner's manual
  warns against: to be checked. The rear foot on the synchro-rec side differs from the other three: a disc with a hole
  inside it, white crumbs round its edge. A torn metal foil under the motor's side; none under the Pico's place.
- 2026-12-26, the owner, first readings: unplugged, 200 Ω range, main board in place, key cover off. Probes together 00.7.
  `IC301` pin 1 to the aluminium heat sink 02.2; pin 1 to the silver screw of `IC1` 01.4, so 0.7 Ω over the leads. Both are
  joined to ground; the screw is the reference for the readings that follow (a contact through metal, not a solder point).
- 2026-12-26, the owner, the seventeen points (guide, section 5B). Unplugged, 200 Ω, main board in place, from above, front
  towards the owner; "left" and "right" are as seen **from above** (mirrored on the solder side). Probes together 0.8. The leg
  that reads low to its `IC301` pin; the other leg read `1` wherever both were noted:

  | Pico hole | Part | Pin | Leg | Reading |
  |---|---|---|---|---|
  | 32 | `R304` | 17 | left | 00.7 (first written "0.07"; the owner: a slip) |
  | 7 | `R303` | 16 | left | 01.0 |
  | 6 | `R302` | 15 | left | 00.8 |
  | 9 | `R339` | 22 | left | 01.6 |
  | 11 | `R308` | 24 | left | 00.9 |
  | 12 | `R343` | 12 | right | 00.8 |
  | 5 | `R335` | 13 | right | 00.9 |
  | 10 | `R342` | 14 | right | 01.2 (02.9 the first time, a poor contact) |
  | 31 | `R301` | 23 | right | 01.1 (`1` on both legs the first time; the owner wrote "D301", taken as `R301`, the part asked for) |
  | 15 | `D303` | 5 | rear | 01.0 |
  | 1 | `D304` | 4 | right | 00.9 |
  | 16 | `S301` | 8 | left | 01.0 |
  | 17 | `S302` | 7 | left | 01.0 |
  | 14 | `D305` | 6 | right | beeps, as the schematic has it (the anode); the first note, "left 01.0", is **withdrawn** |
  | 38 | `C4` − | 1 | | 01.2 |

  Not found, left for the solder side: `Q1`'s emitter (pin 27), legs out of reach from above; `FC301`,
  `Q309`'s middle leg out of reach. 5 V to ground: ".781 on 2000k, or 2k with the diode sign" (the range is not certain; not a
  short; the figure to compare after soldering, same range, same way round). Lengths: 18.4 cm is the owner's
  shortest Dupont wire, meant for every point, not a measured path; `C4` − 27 cm.
  With the power on, arm at rest: the 5 V 4.93 V, `R304` 2.25 V. `Q1`'s collector out of reach.
- 2026-12-26, the Pico on the bench, unplugged, its 17 wires soldered (holes checked on photos), free ends apart. After holes 38,
  39, 32 and 31 were redone: 38 to 39, at the wires' free ends, `1` on 200 Ω, no short; the wire in 39 holds when pulled. The
  other neighbours were not measured. 3M VHB tape is on the underside, its red film still on.
- 2026-12-26, the same Pico (chip `eb47379c67372305`, `DeviceLink-SL3-A81B`) on USB, nothing wired to the turntable: official
  MicroPython 1.29.0 flashed, file system formatted, the 17 files of `firmware/` copied and identical by SHA-256. It started
  without an error in 40 s of its serial output and opened its set-up network. Then, still on USB:
  on the home Wi-Fi at the 4 dBm limit; found by name (`sl3.local`) and by discovery; largest free piece of memory 235 KB; the
  whole program (15 files) sent over Wi-Fi with `send.py --force`, on trial and confirmed, the previous one kept (the same
  version, `e7b7564a`, so a going back to a different one is not shown). Not tried yet: the reach under the platter, `/rail`.
- 2026-12-26, the main board out, photo of the solder side (names printed). On this unit six screws held it, not seven: Fig. 8's
  screw 6 was absent. `FC301`'s cable is soldered to the board. Read off the photo, to be proved with the beeper: `C304`'s + and
  − pads are on the 5 V and the ground. The green varnish is scraped across several tracks between `Q304`, `R321` and `S306`;
  whether any copper is cut is not known, nor when it was done.
- 2026-12-26, photos of the wires soldered to the main board (turntable not yet powered with the Pico in it). Seen on the pads
  planned: 39, 38, 4, 1, 14, 17, 16, 10, 5, 12, 9, 11, 32 and the two greens (6, 7; which is which not seen). Not seen: 31 and 15.
  No joint proved with the meter yet. To redo, from the photos: 39 (loose strand, spike), 38, 9 and 4 (beside `FC301`'s other
  lead). 32 is on `R304` before its reading with the arm moving: not to be powered so.
- 2026-12-26, after the joints were redone, power off: 39 to 38 `1` on 200 Ω, no short on the 5 V. Photo of the board back in
  place: the white wire of `R304` still goes to the Pico (hole 32). Holes 31 and 15 now seen on their pads.
  A loose brass washer turned up: where it belongs is not known. (Withdrawn: that it came from under screw 5.)
- 2026-12-26: the owner can't solder hole 32 again; its wire stays, uncut. Inferred: pin 17 is open drain, so its high comes only
  from `R304` (1 kΩ to the 5 V) into 470 Ω and `Q403`'s base, the same with the arm stopped (2.25 V, measured) and returning. The
  chart's 4.9 V would need that path open. Before the power: 32 to 39 must not read as joined (`R304`'s other pad is the 5 V).
  At the first power-up, hole 32 is read with the arm moving in and returning; over 3.3 V, the wire is cut.
- 2026-12-26, power off, 200 Ω, at the Pico: 32 to 39 `1`, 32 to 31 `1`. No bridge from hole 32 to the 5 V or to 31.
- 2026-12-26: photo of the red-varnished screw 5 out of the set: the ring seen under its head is its own flange, and it carries a
  toothed washer. Another screw stands in its place on the heatsink; which one is not known.
- 2026-12-26: the board is back on its six screws, and the record detector on its own (no washer, as in the morning's photos). The brass washer is still unplaced.
- 2026-12-26: shorts between neighbouring wires, power off, 200 Ω, board in place, read from above at the parts' legs
  (probes together 01.1). All `1`: `C309` left (4) to `C309` right (ground, inferred from the tracks), 4–5, 5–6, 6–7, 9–10,
  10–11, 11–12, 14–15, 15–16, 16–17. This shows no bridge; it does not prove each wire's joint at the Pico.
- 2026-12-26, **first power-up with the Pico wired: fault.** Seen by the owner: the platter's drive keeps turning, stop does not
  stop it; with the cover closed a clack about once a second, which ends when the cover is opened. The Pico was not found on the
  network by name or by discovery (the three other bridges answered). Cause not known. To be checked first: whether the Pico has
  its ground and its 5 V. An unpowered RP2350 may load the lines wired to it.
- 2026-12-26, after the fault, power off, 200 Ω: the Pico's USB shell to the aluminium plate 01.3. Its ground wire is good.
- 2026-12-26, after the fault, power off, 200 Ω: hole 39 on the Pico to `R302`'s right leg (the 5 V) 01.0. The 5 V wire is good too, so an unpowered Pico is no longer the likely cause; the voltage there with the power on is not measured.
- 2026-12-26, after the fault, power off, arm at rest, 200 Ω: `R335`'s right leg (pin 13) to `R302`'s right leg (5 V) 06.8 (probes
  about 01.1). The rest switch, its cable and `CN301` conduct; a little high, perhaps a dirty contact (inferred). The owner adds
  that the platter's drive starts by itself 2 to 4 s after the power key, with no key pressed.
- 2026-12-26, power on, Pico wired, cover open: the 5 V at `R302`'s right leg **1.70 V, steady** (4.93 V the same day without the
  Pico). Under the 1.8 V the Pico needs, so it can't have run, and too low for `IC301`: enough to explain both the drive that
  starts by itself and the missing Pico (inferred). Not known: whether something shorts the rail, or the Pico's converter, starting
  as the rail rises, asks for more than `Q1` and its 39 Ω can give and holds it there. Not to be powered again before that is known.
- 2026-12-26, after that, power off a minute, 200 Ω: `R302`'s right leg (5 V) to the aluminium plate `1`. No short on the rail with the Pico wired: the 1.70 V needs the power on.
- 2026-12-26: the 39 Ω resistor by `TP3` looked at after the 1.70 V: no darkening, no crack (the owner's eye, not measured).
- 2026-12-26: a 4.7 µF 50 V electrolytic soldered on the Pico from hole 37 (+) to 28 (−), its stripe on 28's side (photos). Power
  off, 200 Ω: across its legs `1`; its 28 leg to the USB shell 01.2. Hole 37's joint is under tape, not seen or proved.
- 2026-12-26, power on, with that capacitor: the 5 V at `R302` 1.68 V. **It did not cure it.** Either hole 37's joint is bad, or the converter still pulls the rail down once it wakes, or the load is not the Pico at all: none of the three is excluded.
- 2026-12-26, power on, same state: `R3` (39 Ω) 12.08 V on the `TP3` side, 3.8 V on `Q1`'s collector. So (12.08 − 3.8) ÷ 39 =
  **212 mA**, against 62 mA by the manual's voltages: the 5 V is overloaded, its supply is not dead, the 12 V is good. The rail reads
  open (over 200 Ω) with the power off, so the load is an active one; the Pico's converter fits (inferred, the rail was right
  before the Pico). `R3` dissipates 1.76 W in this state, for 1 W: seconds only.
- 2026-12-26, power off, 200k: the capacitor's hole 37 leg to `R302`'s right leg `1`, where the Pico's 100 kΩ from VSYS should show. First read as a joint at 37 that never took; **that conclusion is withdrawn the same day**: a wrong range or a probe not touching gives the same `1`, and the owner sees a good joint.
- 2026-12-26, **the Pico on a supply of its own**: its red wire (hole 39) cut midway, the Pico on a phone charger by its USB, every other
  wire on. On the Wi-Fi within seconds, no crash noted. Its USB shell to the plate about 01.3 (200 Ω, power off): the ground wire survived the cut.
- 2026-12-26, the first try in that state: 0 V at `R302`, and hole 32 never rose either. The turntable most likely had no power (inferred: the
  power LED was not looked at; `R302`'s right leg to the plate `1` afterwards, so no short).
- 2026-12-26, second try, arm at rest, no key pressed: the power LED lit, the platter's drive still, **the 5 V at `R302` 4.92 V**. Hole 32, read by the
  Pico, 2.25 V and steady for a minute (2.25 V by the meter before the Pico). So the turntable's 5 V is good, and it was the Pico fed from it that held it
  at 1.7 V; the drive that started by itself came with the low rail. Not read yet: hole 32 with the arm moving; the keys and the other wires.
- 2026-12-26: the 4.7 µF capacitor on holes 37 and 28 taken off by the owner; the Pico starts and joins the Wi-Fi without it.
- 2026-12-26, provisional supply: the Pico on a 5 V 2 A phone charger through a USB cable lengthened by a splice (red to pink, black to light blue; the
  pink measured as + with the meter), out by the opening in the bottom, away from the mains inlet. Turntable on, no platter, arm at rest: hole 32
  2.24 to 2.25 V over a minute, no restart, no Wi-Fi drop. One switch-off and on by the power key inside that minute: hole 32 under 1 V for about 1.2 s, then
  back. `/rail` counts a turntable that is off as "the arm is moving in" (`arm_blocks`): it can't tell the two apart.
- 2026-12-26, from a photo: brown and blue go from the mains inlet straight to the transformer, so its soldered terminals are live whenever the lead is
  in, with the power key off too (inferred, not measured). A thin thread between the two, probably dried glue, was removed by the owner.
- 2026-12-26, 23:36 to 23:38, **the turntable used normally with the Pico wired and on the charger**: the owner tried its functions and reports that
  all worked as expected. Hole 32 watched through `/rail` about twice a second: 2.21 to 2.27 V, or under 1 V for spells of up to some 18 s (the arm driven in, or
  the turntable switched off: not told apart); **never near the chart's 4.9 V**. `/rail` gives a smoothed level, so a peak well under a second would not show.
  `drop_v` 2.08 there is most likely the edge of such a spell, not the rail (inferred). The Pico: no restart, no Wi-Fi drop. Noise in the sound: not reported on yet.
- 2026-12-27, night: **the bridge reads the turntable and presses its keys.** Program `dac56312` over Wi-Fi, the Pico on the
  charger, a 30 cm record on, the amplifier off, nobody at the turntable: all of this was read through the bridge itself.
  - **The inputs take the Pico's 3.3 V as high.** Start, stop, cueing, repeat, the steps and the searches both ways did what
    they should; the speed line followed 33 (0.02 V) and 45 (0.67 V) held by the bridge, with the platter still.
  - **The key scan**: pulses of 64 us, `CO5`, `CO6`, `CO7`, 25 us apart, every 0.55 ms; a pulse with a key down lasts 79 us.
    `AI3` is low again within 2 us of its pulse.
  - **A key let go in the middle of a pulse was another key**: repeat also cancelled itself (a stop) in 5 of 23 presses that lit
    it. Its release came too late; since the fix (`keys.py`, `RELEASE`), none in the 15 seen.
  - **Times**: start to the arm moving 6 s, to the stylus down 7.5 s; from the middle of a side 8 and 10 s. Stylus up to the
    arm going home 1.6 s. Cueing to the stylus down 2.0 to 2.9 s. Cueing pressed 0.5 and 1.0 s after the stylus is up is
    ignored; at 2.0 and 2.8 s it is taken. Repeat's lamp blinks 0.5 s once as a side starts again.
  - **The arm is driven in bursts**, many of about 20 ms, up to 0.7 s apart. Recorded:
    `captures/2026-12-27-start-cue-start-stop.json`.
  - **The arm's pulses** (hole 9), counted from the rest: 14 to 16 at the lead-in, 461 where this record's side ended by itself,
    and 1 left on the way back at the rest. A step is 2 or 3. About 0.2 mm each, **inferred** from an LP's usual size, not
    measured: the groove scale would give it.
  - Hole 32: 2.29 V at most. No restart and no Wi-Fi drop but for the updates.
  - Not tried: a 17 cm record, no record, repeat at the end of a side, the sound, the app on a phone.
- 2026-12-27, evening: **the listening test is done and the sound is fine**, reported by the owner: the Pico in its place, on the phone
  charger. How it was done (volume, stylus up or in a silent groove, an update running) was not noted.
- 2026-12-27, evening: **start pressed on the turntable with nothing on the platter** (the owner; program `3bfd10b3`). It clicked and stopped.
  The record line went low once, for about 60 ms (looked at every 20 ms), and the state became "no record". The arm did not move: no drive in
  or out, no pulse, the rest line high all along. With the platter still again the line is high, as it is with a record on: at rest it tells nothing.
- 2026-12-28, morning: **the arm against the music**, a whole side read once a second (program `3bfd10b3`; The Police, *Synchronicity*, side B;
  the starts are the Oceano's, a few seconds uncertain). No reading failed, and the count never went back while it played.
  - Pulses at the start of B1 to B4: 16, 98, 188, 287; the music ended at 363, 18 min 33 s after B1 began (the lengths add up to 18 min 35 s).
    Then the arm ran in to 392 or more and went home by itself.
  - A pulse is 3.0, 3.3, 3.2 and 3.4 s of music in the four: the groove's pitch is not even. With one rate for the whole side, B2, B3 and B4
    come out 16, 6 and 11 s wrong.
  - The first 45 s played four times more: the stylus down at pulse 12 or 13, and pulses 15 to 30 reached within 3 s of each other every time.
    Whether the count repeats further in is not known.
  - The millimetres are still inferred.
- 2026-12-28, 12:10 to 12:34: **where real jumps land** (program `de4d8d2f`, side A of a 30 cm record, the amplifier at its lowest volume,
    `POST /arm` with the app's sums done by a script). The arm came down within 1.1 mm of the radius asked for, in nine. Against the
    beginning asked for, five could be measured by the music itself (the Oceano, which was made to name it afresh by keeping the
    stylus up for 17 s after the jump): track 1 to 2, about +2 s (by the arm's place, 135.3 mm, where the track begins when played
    through); 2 to 4, +17 s; 3 to 4, -3 s; 4 to 3, -7 s and -18 s. After a jump shorter than some 12 s the Oceano went on counting
    the old track, for as long as it was watched (45 s): the app goes by the arm then. Every transport told through these jumps:
    `captures/2026-12-28-jumps.json`.
- 2026-12-28, 11:41 to 11:53: **how the arm stops after a search** (program `3bfd10b3`, a 30 cm record, the amplifier in standby; read over Wi-Fi every
  0.03 to 0.5 s, so each figure is only as fine as that). Nine searches inward of 1.7 to 9.2 s and four outward of 2.5 to 3.6 s, from the groove.
  - **Run-on: none seen.** The count at the first reading after the key was let go (0.07 to 0.5 s later) was the final one, in twelve; in one outward, one pulse from it.
  - From the key going down to the arm moving: 1.0 to 1.7 s, the stylus lifting first. Inward about 6 pulses a second for 2.5 s, then 12; outward about 11.
    Faster than that was not seen, nor tried for longer.
  - Cueing to `playing`: 2.3 to 2.9 s. Four seconds after that the count was 0 to 3 higher after a search inward, music included, and
    **4 or 5 higher after one outward**: 39 to 44, 70 to 74, 64 to 68, 45 to 49. Most likely slack in the drive (inferred): the bridge takes 4 off.
  - Over Wi-Fi an answer took up to 2.6 s: a search that has to end at a pulse must be ended by the bridge itself.
- 2026-12-29, 10:21 to 10:25: **the arm's place as told** (program `e6f9e733`; side B of a 30 cm record, the amplifier at its lowest volume;
  `/lines` read every 0.2 to 0.5 s). A start and four `POST /arm?radius_mm=`, three inward and one outward.
  - From `playing` on, the count went 12 to 14 in 1.6 s, 149 to 150 in 2.8 s, 269 to 270 in 1.3 s, 245 to 247 in 2.3 s (the one outward) and
    290 to 291 in 2.8 s. After that it rose only with the music, a pulse in some 3 s. So the 4 s before `arm.pulses` is told are enough here.
  - `arm.pulses` was `null` before that and while searching, paused and returning. Then it was the count, or one behind it for up to 0.5 s.
  - `/state` was 311 bytes, with the turntable stopped.
  - The Oceano kept one place for each play but the first, which the next jump cut 14 s in: B2 155 at 168.0 s, B3 272 at 233.2 s and 249 at
    163.2 s, B4 299 at 19.6 s. B3's two are 3.04 s a pulse apart; the whole side of 2026-12-28 gave 3.2 for it.
- 2026-12-30, 17:46 to 17:58: **three jumps to B2 in use** (INXS, *Kick*, side B; the app's worked-out places; read afterwards from the Oceano's
  logs, where the music itself was heard). From B1 the stylus came down some 15 s before B2; from B3, some 9 s before it. Both times
  the Oceano named B1 from the seconds before the track, and went on with it into B2. A third, sent some 9 s into B2, came down within
  about 2 s of its beginning, and was named right 12 s later.
  - The places the Oceano kept: B2 84 at 19.2 s and 88 at 32.4 s, 3.3 s a pulse apart, so B2 begins at about 78; B3 146 at 15.4 s.
  - **Withdrawn**: B1 81 and 90, both at 186.8 s. They were most likely read in B2 (inferred), with the Oceano's clock standing at the end of B1.
- 2026-12-30, 21:23 to 21:27: **six jumps with app 310**, which goes by the places the Oceano kept (the same side; read afterwards from the Oceano's logs,
  to a second or two: the sound is heard a little after the stylus is down). The app does not log what it sent: that it went by the kept
  places for B2 and B3 is inferred, as they were there to be had.
  - To B2: some 5 s before its beginning (from B4), then 1.5 s into it (from B1) and 1 s before it (from B3). To B3, twice: 3 and 5 s into it.
    The owner finds this precise enough.
  - **Back to B1, from B3: 43 s into it.** Its one kept place, 62 at 147 s, is too far in to be used, so the place was worked out (issue 17).
  - Every one of the six was named right, 7 to 13 s after the music was heard.
  - Places kept that evening: B2 89 at 27.8 s and 83 at 23.1 s, B3 147 at 10.0 s, B4 220 at 22.0 s. At 3.2 s a pulse the four of B2 put its
    beginning at 76 to 80.
