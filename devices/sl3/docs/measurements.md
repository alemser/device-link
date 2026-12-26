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
