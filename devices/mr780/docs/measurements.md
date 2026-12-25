# MR 780: every reading on this amp

Every measurement taken on the amp since 2026-11-07, in one place and grouped by where it was taken.
Each row gives the date, the conditions, the reading as the meter showed it, and its standing:

- **Now**: taken after the repair, or on something the faults did not touch. Use it as a reference.
- **Fault**: taken between 2026-12-14 and the repair of 2026-12-21, while R46 was open and/or Q20 was damaged. True
  then; not a reference for the amp as it is now.
- **Before**: taken before 2026-12-14, on the amp as it came from the factory (with the first bridge's seven wires).
- **Void**: a slip, a missed contact or a wrong point, kept so nobody repeats it as if it were new.

What the readings mean is in `circuit.md`. The readings on the interposer board itself, off the amp, are in
`interposer.md` ("Readings on the board"). The logs these rows come from, in the order they were taken and with every
hypothesis of the time: `history/bench-log-2026-11.md` (2026-11-07 to 2026-12-13),
`history/fault-finding-2026-12.md` (2026-12-14 to 2026-12-21) and `history/bench-log-2026-12-22.md`. Picture paths are relative to `docs/`.

## Conventions

- Meter: Ultrics UT0021YB. `1` alone is over range. On 200 Ω the leads read 00.6 to 00.7 (once 01.0 to 01.7): subtract
  it. On the AC ranges the meter shows about twice a steady DC voltage, so it can't tell pulses from DC.
- **Unplugged**: amp out of the wall. **Standby**: plugged in, red LED. **On**: fully on, after the warm-up.
- Grounds used: PHONO GROUND on the rear panel (the chassis); on the main board the metal of the USB socket (01.4 Ω to
  PHONO GROUND); on the display board joint M of the tube's row, or CN11's ground joint.
- "Line *n*" is the display flat's conductor *n* (pin 1 on CN8 is the left end with the amp's front towards you).

## The amp's state, by date

| Dates | State |
|---|---|
| to 2026-11-18 | As from the factory |
| 2026-11-18 to 2026-12-13 | Seven wires of the first bridge soldered on display-board joints (`history/bench-log-2026-11.md`) |
| 2026-12-14 | The seven wires pulled off; interposer rev 2.2 in, with a flat seated wrong at first; smoke at ON; later a jumper TP8–TP9 and a second smoke. Board out by 18:57 the next day |
| 2026-12-15 to 2026-12-21 | Original flat, no bridge. R46 open, Q20 damaged (both found later) |
| 2026-12-21, afternoon | R46 replaced. Q20 still in |
| 2026-12-21, evening, to 12-22 | Q20 removed. **Display and sound work**, original flat |
| 2026-12-22 on | Interposer rev 2.2, reworked, in; the Pico in it since that afternoon, out for a few hours on 12-23 |

## The display flat, line by line

Unpowered resistances of 2026-11-07 were read from the flat pin to PHONO GROUND with everything connected, so they
group lines and are not exact values.

| Line | Unplugged | Powered | Status |
|---|---|---|---|
| 1, data | 13.53 kΩ to ground (11-07). 0 Ω only to the right upright resistor, wire C (11-18, read again 12-13) | Standby 0.11 V, on 0.20 V at that resistor's joint (11-18). On, Q14's lone leg on the main board: **0.39 V** average (12-21) | Before; the Q14 reading during the fault, data lines unaffected |
| 2, clock | 8.62 kΩ (11-07). 0 Ω to the middle resistor, wire B | Standby 0.10 V; on 4.0 to 4.58 V, oscillating (11-18). Q13: **4.04 V** (12-21) | Same |
| 3, chip select | 8.62 kΩ (11-07). 0 Ω to the left resistor, wire A | Standby 0.10 V; on 3.64 to 4.0 V (11-18). Q12: **3.66 V** (12-21) | Same |
| 4, display enable/reset | 6.98 kΩ (11-07). 8.78 kΩ at display pin 4, flat out of CN8 (12-14). 6 climbing to 8.1 kΩ (12-15) | Standby **0.02 V**, on **4.78 V** (11-18). On: 0 V for some hours with the interposer in (12-14). On **2.19 V**, standby 0.15 V (12-15 to 12-21) | Before / Fault. **Not read since the repair** |
| 5, ON/STBY return | Beeped with PHONO GROUND, all connected (11-07). ON/STBY's ground-side leg beeps with pin 5 (11-07). Bare main board: `1` to CN5 DGND, AGND, line 19 and every pin of the standby-supply plug (12-21) | Not measured | Before / Now. **Display side: `1` to M** (12-22), Now |
| 6, standby flag | 4.5 kΩ (11-07; a first 0 was a slip). Beeps with no display joint found (11-18) | Standby **3.17 V**; on **0.12 V**, also after DIM and with every key held (12-02) | Before |
| 7, ON/STBY | 3.00 kΩ. ON/STBY's signal leg reads very low to pin 7 (11-07) | Not measured | Before |
| 8, ►► | 6.0 kΩ; ►► pressed takes it from 8 to 6 kΩ (11-07) | Not measured | Before |
| 9, MONO | 10.4 kΩ; MONO pressed takes it from 10 to 7 kΩ or less (11-07) | Not measured | Before |
| 10, ◄◄ | 5.5 kΩ; ◄◄'s signal leg reads very low to pin 10 (11-07) | Not measured | Before |
| 11, DIM | 5.5 kΩ; DIM's signal leg reads low to pin 11; the value also moves with VOLUME (11-07) | Not measured | Before |
| 12, DIRECT | 8.74 kΩ; DIRECT pressed takes it **near 0** (11-07) | Not measured | Before |
| 13, VOLUME A | 0.1 kΩ at rest; moves with VOLUME (11-07). Never beeps while turning | Each line swings **0.3 to 3.2 V** as the knob turns, all four combinations (12-14, through the interposer's ADC) | Before / Fault (the knob is unaffected) |
| 14, VOLUME B | 8.74 kΩ; moves only with VOLUME (11-07) | Same as 13 | Same |
| 15, SOURCE A | 10.4 kΩ; moves with SOURCE; values by click 10, 5, 4, 3, 2, 5… inconclusive (11-07) | Not measured | Before |
| 16, SOURCE B | 8.74 kΩ; moves only with SOURCE (11-07) | Not measured | Before |
| 17, `ACC16.5V` | Beeped continuously with PHONO GROUND (11-07; the path through the transformer side, later opened by R46). Display side: contact 17 ↔ P2 ↔ joint 19, **01.1** (12-16). P2 ↔ CN5 pin 10 beeps (12-16). Bare main board: contact 17 ↔ CN5 pin 10 beeps; 17 to DGND `1` (12-21) | At joint 19: **0.4 V AC, 0.4 V DC** (12-16, R46 open). **14 V AC, 0 V DC** (12-21, after R46) | Now for 12-21 |
| 18, standby 5 V | 3.66 kΩ (11-07). Display joint G to M: `1` after the capacitors charge (12-16) | **4.8 V** standby and on (11-18). **4.82 V** standby, **5.03 V** on, unchanged under commands, Pico loaded (12-02). 4.8 V standby (12-15) | Before; 12-15 agrees |
| 19, 20, ground | Beeped with PHONO GROUND (11-07). Bare main board: each **00.8** to CN5 DGND, 19 to 20 **01.1** (12-21) | 0 | Now |
| 21, IR signal | 8.74 kΩ; no key moves it (11-07). Beeps with the IR receiver's leg 1 | **3.46 V** standby and on (11-18) | Before |

More on the flat:

- The 11-18 voltages of lines 1–3 were read on the three upright resistors' joints ("group 2", joints 1, 2, 3 from the
  left). Which joint is which line comes from the 12-13 reading and the 12-14 capture (inferred, consistent with the
  12-21 readings on Q12–Q14).
- No pair of lines among 1–4, 6–16, 18, 21 beeps with another (11-07, unplugged).
- Flat in CN8, display end free, 20k (12-21): contacts 3–4 **19.32 kΩ**; 4–5 16 kΩ then `1`. Counted from the other
  edge, 1.2 climbing past 2 and 13.5 climbing (contacts 19, 18, 17). No leak from line 4 to its neighbours.

## Captures of lines 1–4

Taken by the Pico, nothing probed; files in `captures/`. The protocol is in `protocol.md`.

| Date | What | Result | Files |
|---|---|---|---|
| 2026-11-23 | Lines 1–3 at rest, on, 2 MHz for 30 ms | Chip select: two lows of ~3.13 ms, 12.5 µs apart. Clock: 576 transitions (19.2 k/s), high 6–6.5 µs, low 13–14 µs. Data: rests at 0, highs ~20 µs | `on-idle-*` and the screens listed in `protocol.md` |
| 2026-12-02 | Power-on, power key, 6.5 s | Chip select and clock go high at 28 ms; line 4 rises at **852 ms**; lines driven with line 4 low for ~0.82 s; start-up transfers from 1515 ms | `power-on-liga-*` |
| 2026-12-02 | Power-off, power key, 6.5 s | Line 4 falls at **3232 ms**; screens go on until 6112 ms, ~2.9 s after | `power-off-liga-*` |
| 2026-12-14 | Through the interposer, VOLUME ▲ | Settles the order: line 1 = data, 2 = clock, 3 = chip select | `line4-low-volume-up-*` |
| 2026-12-14 | Idle, line 4 at 0 V (fault) | No transfers | `line4-low-on-idle-*` |
| 2026-12-14 | Evening, line 4 high again (fault) | A screen every ~26 ms, `TAPE` | `on-tape-interposer-*` |

## Display board

### The tube's row of joints

Letters from the left on the back: `img/2026-12-15-guide-vfd-row-joints.png`.

| Joint | What | Unplugged | Powered, on | Status |
|---|---|---|---|---|
| A | Not known | `1` to ground in the diode position (12-16) | 4.7 V (12-15) | Fault |
| B–C | One end of the filament (one double joint) | Y1 → B about 1 to 2 Ω, Y2 → B **06.9** (12-15) | 1.4 V DC (12-15) | Fault; DC not affected |
| D, E | Ground | Beep with CN11's ground. D–E beep (copper); E–F `1` on 200 Ω (12-16) | 0 | Now |
| F | Display voltage (C26) | Beeps with supply point 1. To M: climbs, then `1` (12-16) | 0 V (12-15, R46 open). **35.5 V** at point 1, tied to F (12-21) | Now for 12-21 |
| G | Line 18, logic 5 V | Only G beeps with CN11's 5 V joint (12-15). To M: `1` after charging (12-16) | 4.7 V, and 4.8 V as a control (12-15) | Now |
| H | Not known; ~7.9 kΩ to G | Diode, red on M: .611 (12-16). 20k, flat out of CN8: red on M **9.68 kΩ**, black on M `1` (12-21) | 3.1 to 3.15 V (12-15, 12-21) | Now |
| I | Line 4 | Diode, red on M: .663 (12-16). 20k, flat out: red on M **10.11 kΩ**, black on M `1`; I–H **17.5 kΩ** both ways, I–G **9.72 kΩ**, H–G **7.89 kΩ**; I to J, K, L, M `1` (12-21). To points 3, 4, 5, 7 of the supply section `1`, to point 6 (ground) 4.35 kΩ with the flat in (12-16). Display board alone, 20k: `1` (12-15) | 2.2 V (12-15), **2.19 V** four times (12-21, before Q20 came out). Standby 0.15 V (12-21) | Fault. **Not read since the repair (4.7 V expected)** |
| J, K, L | Data lines (by the traces to the three upright resistors; L's reading fits none) | Diode, red on M: J .685, K .674. 20k, flat out: J **10.42**, K **10.44 kΩ** (12-21) | J 3.6, K 0.40, L 0.04 V (12-15) | Fault |
| M | Ground | Beeps with CN11's ground | 0 | Now |

Around joint I (12-21, unplugged, 200 Ω, points in `history/display-fix-guide/joint-i-parts.jpg`): I to points 2, 3, 4
**01.0, 01.0, 00.9**; I to point 5 **32.6**; M to points 1 and 6 **01.1**. Powered, on, across the 32 Ω (point 5 to I):
**−08.3 mV**, +08.3 with the leads swapped: about 0.26 mA flowing towards the main board (fault).

Q6, joints a, b, c in `history/display-fix-guide/q6-back.jpg` (12-21): I to a `1`, to b **17.67 kΩ**, to c `1`. On: a 0,
b **1.99 V**, c 0.12 V (fault).

### Filament

| Reading | Value | Date |
|---|---|---|
| AC on the yellow plug, on, plug off the board | **3.8 V AC** | 12-15 |
| Yellow plug, pin to pin (the winding) | 00.7 (leads 00.6): about 0.1 Ω | 12-15 |
| The board's yellow connector, pin to pin | **07.2** (leads 00.6): about 6.6 Ω, the filament | 12-15 |
| Y1 to Y2 (its back joints) | 07.2 | 12-15 |

A first "0.8" across the board's connector was a slip; `1` readings that evening were the 200 Ω range stuck (void).

### The display supply

Points numbered in `img/2026-12-16-guide-display-supply-points.jpg`.

| Reading | Value | Date, status |
|---|---|---|
| **Joint 19 (C21's negative leg, the input), on** | **14 V AC, 0 V DC** | 12-21, Now |
| Point 22 / point 20 / point 1 (F), on, DC against M | **34.5 / 50.8 / 35.5 V** | 12-21, Now |
| Joint 19, on | 0.4 V AC, 0.4 V DC | 12-16, Fault (R46 open) |
| C21–C23, on, DC | 0 to 0.35 V | 12-15 and 12-16, Fault |
| D2 / D3 / D4, diode position, both ways | .776 / .784 / .776 one way, `1` the other: good | 12-16 |
| M against points 1–23 (beep) | 6, 8, 11, 12, 23 | 12-16 |
| Y1 against points 1–23 (beep); against 13–22 on 20k | none; `1` | 12-16 |
| A against points 1–11 / L against points 1–11 | none / none | 12-16 |
| Point 2 (C26's other joint) to M | unstable one way, `1` the other: not ground | 12-16 |
| Joint 19 to P1, through jumper JP6 to P2 | P1 and P2 beep; 19–P2 **01.1** | 12-16 |
| Joint 19 to M, flat and CN5 cable seated | `1` | 12-16, Fault |

### Other joints of the display board

- CN11 (remote receiver's cable): from the top, line 21, line 18, ground, one more (11-18). Neighbours 1–2, 2–3, 3–4 on
  200 Ω: `1`, board out (12-21).
- The flat connector's pins 1 to 11: separate, no bridge, by photo (12-21).
- Q6's joint c beeps with the resistor joint beside it (12-21): one trace, normal by the photos.

### Headphone board

- R6 and R7 (1 kΩ), 20k, probes on the leg tips: 0.9-something kΩ each (12-21). A `1` read on their solder was flux or
  a bad joint, not told apart.

## Main board

### Line 4's stage (Q11, R142, R147, R150) and its sisters

Legs in `history/display-fix-guide/q11-sisters.jpg`. Leg 1 is the lone leg.

| Reading | Value | Date, status |
|---|---|---|
| Q11, standby: legs 1 / 2 / 3 | 0.14 / 0.09 (flat off) / 0.74 V | 12-21, Fault |
| Q11, on: legs 1 / 2 / 3 | 2.19 / 3.27 / 2.73 to 2.74 V | 12-15 and 12-21, Fault |
| R142, on: both ends | 3.28 V | 12-15 |
| R147, on: by Q11's leg 3 / far end | 2.74 (typed 3.74) / 3.28 V | 12-15 |
| R150 (10 kΩ, marked 103), on: line 4 end / far end | 2.18 / **4.8 V** | 12-15, Fault / Now |
| Lone legs, on: Q11 / Q13 / Q14 / Q12 | 2.19 / 4.04 / 0.39 / 3.66 V | 12-21, Fault for Q11 |
| Lone legs, unplugged, flat off, 20k, to ground | Q11 10 to 13.60, Q13 13 to 14.11, Q14 13.3 to 14.00, Q12 11.12 to 13.00 kΩ, all climbing; Q15 5.6 kΩ steady | 12-21 |
| Lone legs, diode position, red on ground, flat off | Q11 **.505, .474, .464 to .471** (also with all six cables off); Q12, Q13, Q14 `1`. Black on ground: `1` on all four | 12-21, Fault |
| Same, after Q20 came off | **Q11 `1`**, like its sisters | 12-21, Now |
| Q11's leg by R142, red on USB metal, diode position | .985; Q11's third leg `1` | 12-21 |

Continuity from Q11's lone leg (unplugged, flat and cables off): none to U15's 16 legs, U17's legs, Q12–Q15, Q19, U3,
U200's legs and tab, Q7, Q8 (contact not certain), Q9; none to the wires of CN10, CN3, CN4, CN7 through the plugs
(screen not watched). **Beeps with Q20's lone leg** (12-21). Q11's legs 2 and 3: no beep to ground, to U200's output,
to CN5 `D5V`, or to U3's legs (12-15).

### Q20

| Reading | Value | Date |
|---|---|---|
| Upper right leg to USB metal | beeps (0.23 shown): ground | 12-21 |
| Lower right leg (control) to upper right leg (ground), 200 Ω | **86.2**, swapped **86.5** | 12-21 |
| Q18's same two legs | `1` both ways | 12-21 |
| R19 beside it | marked 473 (47 kΩ) | 12-21 |
| Body | burnt and cracked; **removed** | 12-21 |

### Supplies on the main board

| Reading | Value | Date, status |
|---|---|---|
| U200's output (L200, the terminal away from D200), standby / on | 0 / **5.03 V** | 12-15, Now |
| L200 terminal to terminal | beeps | 12-15 |
| D200 (SS34), diode position | 0.256 one way, `1` the other | 12-15 |
| U200's legs to ground | legs 1 and 3 beep; 2, 4, 5 do not. D200's coil end beeps with leg 4 only | 12-15 |
| U3's output | 3.29 V | 12-15 |
| U3's input (standby 5 V) | 4.8 V | 12-15 |
| R138, on CN5 pin 9 (`+12V`), leg to leg, in circuit, 200 Ω | 10.4 (about 9.8 Ω) | 12-19 |
| CN5 pin 9 (`+12V`) and pin 6 (`−12V`) to pin 7 (`AGND`), 20k, both ways | `1` | 12-19 |
| CN5 pins 4 and 5 (`DGND`) to the chassis | about 02.0 | 12-16 |
| CN5 pin 10 (`ACC`) to the chassis, cable off | `1` | 12-16 (says nothing about the source with the cable off) |
| CN5 pin 10 to the chassis and to pin 4, cable off, flat and display seated (control: pins 4–5 00.7) | `1`, `1` | 12-21, Now: no short on ACC on the main board's side |
| Loose CN5 plug, contact 10 to contacts 4 and 7, transformer plugs seated | `1` | 12-21: not informative (R46's far side was never traced) |
| USB socket metal to PHONO GROUND | 01.4 | 12-21 |

`D5V`, `VCC` and the ±12 V were never measured powered.

## Amplifier board

| Reading | Value | Date, status |
|---|---|---|
| **R46** leg to leg (old part) | `1` on 200 Ω, 20k, 2M; out of circuit `1` | 12-18, Fault |
| R46, body | 10.77 mm long, bands brown-black-black-gold (10 Ω), darkened | 12-18 |
| **New R46** (10 Ω 5 % 1 W carbon film): out of circuit / joint A to joint B soldered | 10.4 / 10.4 | 12-21, Now |
| Loose CN5 plug contact 10 to new R46's joint A / joint B | 10.6 / 00.8 (leads 00.7) | 12-21, Now |
| R45 leg to leg, in circuit | 10.4 (10 Ω, brown-black-black-gold) | 12-18 |
| R47 leg to leg, in circuit | about 01.8, unsteady (about 1 Ω) | 12-18 |
| R97 leg to leg, in circuit | 00.8 to 02.0, unsteady | 12-18 |
| R46's, R45's, R47's far pad to a `0` pin of the socket, 20k | `1` | 12-18 |
| `ACC` wire, CN12 contact to loose plug contact 10 | 00.7 (leads 00.7) | 12-17 |
| CN12 `ACC16.5V` to DGND, AGND, chassis | `1` | 12-17, Fault |
| CN12 `ACC16.5V` to the 10 pins of the three transformer sockets, 200 Ω and 20k | `1` (control: DGND/AGND to the sockets' `0` pins low) | 12-17, Fault |
| Loose plug contact 10 against the other nine wires of the cable, 20k | `1` | 12-18 |
| Along the ACC track on the copper side | 00.6, 00.6, then `1` at R46's pad | 12-18 |
| BL3, + to its far leg, DC | 0 | 12-17 |
| Heatsink thermistors: right / RT1 left, 20k, in circuit | **0.94 / 0.92 kΩ** | 12-19 |
| Fuses FH2, FH3 (`T6.3AL 250V`) | wire whole in a photo; not beeped | 12-15 |

## Sound and outputs

| Reading | Value | Date, status |
|---|---|---|
| DC at the speaker terminals, on, no speakers, 20 V range | **0.01** and **0.02 V** | 12-21, Now |
| Headphones | play again | 12-21, Now |
| Power-on | a click, a second one about 30 s later; valves lit | 12-21, Now |
| Relay | clicks when the headphones go in and come out | 12-16 on |
| REC OUT, the same cassette before and during the fault (the Oceano's log, rms) | mean 0.026, peak 0.051 before; mean 0.028, peak 0.051 at 23:13–23:40 on 12-14 | 12-14 |
| REC OUT into another amp, original flat | loud and clear | 12-16 |
| Headphones, any volume, Bluetooth input, original flat | silent | 12-16, Fault |
| Speakers with the interposer in | faint: −44 dB barely audible, 0 dB hardly louder | 12-14 and 12-15, Fault |
| Headphones, no speakers connected, original flat and interposer alike | left only; right comes and goes when an adapter plug is wiggled | 12-22, Fault |
| DC at the speaker terminals, on, no speakers, original flat | 0.00 and 0.00 V | 12-22 |
| Speakers, interposer in (rev 2.2 after the line 5 fix, Pico out), not muted | **silent, both** | 12-22, Fault |
| Headphones with both speakers connected, same | both channels, clean | 12-22 |
| Headphones, speakers taken off one by one, same | right speaker off: the right earphone crackles, comes and goes; then left speaker off too: right earphone silent. Speakers back on: right back | 12-22 |
| Speakers, original flat back in place of the interposer | **both, loud** | 12-22, Now |
| Headphones with the speakers connected, original flat | both channels; the speakers cut, as they should | 12-22, Now |

The faint or silent speakers with the interposer in are **not explained by the board**: with it in, both speaker terminals
carry the signal (below). Inferred: a contact that fails only under a load. The log of that day has every step:
`history/bench-log-2026-12-22.md`.

## The interposer, 2026-12-22 and 23

Rev 2.2 with the owner's rework (`interposer.md`). In the amp since 2026-12-22.

### Before it went in

| Reading | Result |
|---|---|
| Contact 5 of the flat to M, display side, with 19 to M as the control | **`1`**, twice: line 5 is not ground on the display side either |
| Every J1 position to ground, 2M | 4–12, 15–17, 21 `1`; 13 and 14 .296; 18 .028; 19 and 20 0 |
| Neighbours on J1, 2M | `1`, but 13–14 .593 |
| Lines 4 to 21 end to end, J1 *k* to J2 22 − *k* | all 01.1 (leads 00.8) |

Connection test (`connection-test-guide/`), unplugged, 200 Ω:

| Reading | Original flat | Interposer in, Pico out |
|---|---|---|
| Leads | 00.7 | 00.8 |
| R150 a to I / b to I | 34.4, reseated 32.7 / `1` | 32.8 / `1` |
| R150 a to G / b to G | `1` / 23.9, reseated 22.55 | `1` / 22.4 |
| Joint 19 to M (line 17 to ground) | 13 | 12.2 |
| 19–G, G–M, I–M, I–G | `1` | `1` |
| M to PHONO GROUND | 02.2 | 01.0 |
| Interposer GND to M / to PHONO GROUND | | 00.8 / 00.8 |

### In the amp

| What | Result | Firmware |
|---|---|---|
| Speaker terminals, no speakers, 50 Hz tone, 200 V AC, each channel | 01.1; 0 with the headphones in | no Pico |
| Line 18 with the Pico on it | 4.67 to 4.77 V (12-22); 4.73 to 4.82 V (12-23) | |
| Lines 13/14 (VOLUME) at rest | both high (3.15 V) or both low (0.3 V), by the detent | |
| Lines 15/16 (SOURCE) at rest | 1 / 1 | `d67dbb87` |
| Three texts written on the display | **seen by the owner**; the amp's own text back after each | `fe9888b1` |
| DIRECT's presser, 150 ms, twice | `Direct off`, then `Direct on` | `55e8b0e9` |
| DIM's presser, 150 ms, once | **no effect** | `b01d48c2` |
| Brightness written (`50 70`, `20`, `40`, `ff`) | the owner saw each level | `46953087` |
| Names on line 1, sent at any time | **many wrong characters**, though every read-back matched | `48d0c89f` |
| Names, each send in the gap after a screen | **clean on every input** | `ff62097f` |
| Meters with real music (`b1`, Bluetooth) | worked; the owner liked the bands | `76b0b347` |

**2026-12-23, firmware `92e577a7`, after the Pico was lost and recovered** (`history/pico-lost-2026-12-22.md`):

| What | Result |
|---|---|
| Start in the amp | reset by power, watchdog on, on the Wi-Fi, no damaged file name |
| Names, an input changed on the panel, DIM and DIRECT from the app | right, seen by the owner |
| **The meters' demo** (`POST /writer?demo=b1,b1,b1`: made-up music, the real timer) while the settings were saved over and over | **118 saves, at least 112 with the meters on the display; none failed**, no damaged name, no stall, every read-back right |
| The meters' pace in the second run | 553 updates in 30 s; one pause of 2.3 s, cause not known |
| First start with nobody watching, on PHONO | the stylus's wear on line 2: `Stylus  136h 14%` |
| The board's sensor over the first half hour on | 24.1 to 32.9 °C, still rising |

That demo is the test of the fault that lost the Pico: meters running while a file is saved.

**2026-12-24, firmware `fe720786`, meters with AirPlay playing** (`tools/vu_check.py`, the relay's log, the owner):

| What | Result |
|---|---|
| `b1`, the relay on the detector's PCM socket | **blank**; L and R arrive (21.6 frames a second), no bands: the detector silences that socket during a stream |
| `b1`, the relay on the live PCM socket | **works**, seen by the owner; 21.6 frames a second, all 16 bands there, no timeout in the relay's log in 4 minutes |

**2026-12-24, 19:53, choosing an input from the app** (firmware `fe720786`; the recorder: the bridge's presses, the
display's answers, the codes the amp's receiver hears):

| What | Result |
|---|---|
| The bridge's presses of the input keys, in the whole record | 55; the display answered 49 |
| Of the 31 with no other remote heard within 30 s | **all answered** |
| The 24 of this start of the Pico, most of them with another remote in use | **6 not answered**: PHONO chosen twice, the amp stayed on CD |
| The other remote's codes | 32 bits after a 4.5 ms mark and a 4.5 ms space: a Samsung television's form (inferred) |
| Display's answer to a press | within 0.25 s |
| A press 626 ms after the one that opens the selector | moved it, once |

Not known: how the other remote makes the amp miss them. Two of the six had a code of its within 300 ms, the others
none recorded that close.

The same evening, firmware `bb3ef5b8` (the select checks the display and steps again): CD, PHONO, CD, PHONO, AUX 1, CD,
**all right**, 2.8 to 4.1 s each, no press more than needed. No other remote was in use, so **the second try has not been
seen on the amp**, only in `tools/test_inputs.py`, which replays the misses above.

**2026-12-24, firmware `92e577a7` after 27 hours on, then `fe720786`** (the app stuttered, seen by the owner):

| What | `92e577a7` | `fe720786` |
|---|---|---|
| Silences over 5 s on `/events`, from the music board's log | 8 between 16:11 and 16:29, the amp in use | none in 22 minutes with music (16:55 to 17:17), few keys pressed |
| The recorder | 12,265 bytes waiting, no save working, 255 lines lost | saving, none lost |
| Largest free piece of memory | not readable on it (8 KB in the emulator) | 170 KB, the same after 33 minutes on |
| `/events` for 50 s, nothing playing | longest gap 1.2 s | longest gap 1.1 s |

On a Pico on the bench with its memory in small pieces, the old save of 12,265 bytes failed (`MemoryError`) and the new
one, line by line, took 72 ms. **Inferred, not measured**: that the memory in pieces caused the silences. **Not known**:
whether they stay away after a day or more on, since a restart alone also clears the memory.

**2026-12-25, mute, from the recorder** (firmware `bb3ef5b8`): muted and unmuted from the app on FM, line 2 went `Mute On`,
`Mute Off`, 2.9 s later `Mute On` for 57 ms, then the station, and `/state` said muted for hours of music
(`protocol.md`, "Screens seen"). Firmware `c386a87d` takes the station as the sound being on: right on the replay of that
record; on the amp it started well, and **the mute has not been tried on it yet**.

## Wi-Fi

- The first bridge, behind the display board, amp closed, standby: its network at **−44 dBm** (12-13).
- The Pico on the interposer, between the heatsink and the toroid: −44 dBm (12-14, evening).

## Void readings

Kept so they are not taken as new findings. Each was repeated and corrected the same day unless said otherwise.

- Line 18 at CN11's joint and at R150 = 0 V in standby (12-15): the black probe was off the ground post. Repeated:
  4.8 V.
- L200 "open" and one terminal `1` to ground (12-15): a probe off a terminal. Repeated: it beeps.
- The display board's yellow connector "0.8" (12-15): a slip. Repeated: 07.2.
- Joint A "continuous beep" to ground (12-15): did not repeat. Diode position `1`.
- Joint 19 to P1 and to P2 "no beep" (12-16, complement 5): overruled by three later readings, one of them 01.1.
- Point 2 to M "0" on 20k (12-16): a transient. Repeated on 200 Ω: not ground.
- The claim "the opening is on the source side" from CN5 pin 10 `1` to the chassis (12-16): taken with the CN5 cable
  off. Withdrawn.
- Line 5 readings on the display board's side (12-21): taken on the wrong contacts. Withdrawn; read
  properly on 12-22.
- Contact 18 beeping with M at the flat's free end (12-16): a probe across two contacts or a capacitor charging.
- R147's end by Q11 "3.74 V" (12-15): taken as 2.74, not confirmed.
- AC on joint I and G (12-21): `03.9` and `09.5` on the AC range. Not informative: the meter shows about twice a DC
  level there.
- "The buttons' lines rest between 3 and 10.5 V" (in `interposer.md` until 2026-12-21): no such reading exists. The
  figures were the November resistances to ground, 3.00 to 10.4 kΩ, read as volts. The buttons' voltages have never
  been measured.

## Not measured yet

- Line 4 at joint I since the repair, standby and on (0.02 V and 4.7 to 4.8 V expected).
- The second leg of DIM, MONO, ◄◄ and ►► against line 5 and against M.
- The buttons' and knobs' lines with the amp on, other than VOLUME.
- `D5V`, `VCC`, ±12 V, `ACC` at CN5 with the amp on; how much current line 18 can give beyond the Pico it fed.
- Tube joints A, H and L: what they are.
- R46's connection on the transformer's side.
- SOURCE's lines while the knob turns.
