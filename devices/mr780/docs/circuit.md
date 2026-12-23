# MR 780: the circuit, as far as it is known

No service manual or schematic of the MR 780 is public. This page is what the owner's readings on this one amp
established between 2026-11-07 and 2026-12-23. Read it before touching or connecting anything.

Every statement is one of:

- **Measured**: read on this amp.
- **Inferred**: from a photo, a marking, a similar part or arithmetic.
- **Not known**: nobody measured it.

Every reading behind it, by place, with its date and conditions: `measurements.md`.
Picture paths are relative to this folder.

## Traps

1. **Line 4 is not a supply.** It reads 4.78 V with the amp on, but through 10 kΩ resistors. It can feed nothing, and
   nothing may drive it.
2. **Line 17 is not ground.** It beeped with the chassis in November, and it carries the display supply's **14 V AC**.
3. **Line 5 is not ground on either side** (main board and display board, measured apart), although it also beeped with the chassis with everything connected.
4. A beep with the chassis does not make a line a ground, and 5 V on a line does not make it a supply. Look at the
   name at its connector, and at what it can deliver.

## Boards

| Board | Marking | What it does |
|---|---|---|
| Main | `MR780_Main_PCB`, 0021-0100-2000 | Microcontroller (U17), digital audio, the display's lines |
| Display | `MR780-DISPLAY-D.DDB`, 0021-0101-0002 | The tube, its own supply, buttons, remote receiver's cable |
| Amplifier | `MR780_AMP`, 0021-0131-0003 | Power stage and the linear supplies, including the display's AC feed (R46). Single-sided |
| Audio | `MR780_AUDIO`, 0021-0171-0000 | Most likely the "Source PCB" of the main board's connectors (inferred) |
| Headphone | `MR780-HEADPHONE`, 0021-0117-0002 | Jack, a pair to the display board's CN12, a 4-wire lead to a board with a relay |
| Standby supply | `MR780-SMPS-D` | The 5 V that is always on. **Mains voltage: do not touch** |
| Valves | `TUBE PAMP PCB` | **High voltage: do not touch** |

The main board lies over the amplifier board's CN12, BL3 and transformer plugs.

## The display flat, 21 lines

1.0 mm pitch. Seen from behind the display board, pin 1 is the right-hand end. On the main board (CN8), pin 1 is the
left end with the amp's front towards you, the side away from Q11. The original flat doesn't reverse the count. The
"1" printed on the flat is the end of "VW-1", not a mark for contact 1.

| Line | What it is | Standby | On | Status |
|---|---|---|---|---|
| 1 | Display data | ~0.1 V | averages 0.39 V | Measured (capture through the interposer, 2026-12-14) |
| 2 | Display clock | ~0.1 V | averages 4.04 V | Measured, same capture |
| 3 | Display chip select | ~0.1 V | averages 3.66 V | Measured, same capture |
| 4 | Display enable or reset, a logic line | 0.02 V | 4.78 V | Level measured, role inferred. See "Line 4" |
| 5 | Return of ON/STBY's button (it beeps with that button) | | | Beeped with the chassis fully assembled; **open on the bare main board and on the display board**. Where it meets ground: not known |
| 6 | High only in standby, probably the standby LED | 3.17 V | 0.12 V | Level measured, role inferred |
| 7 | ON/STBY button | | | Measured |
| 8 | ►► button | | | Likely |
| 9 | MONO button | | | Likely |
| 10 | ◄◄ button | | | Measured |
| 11 | DIM button | | | Measured |
| 12 | DIRECT button, straight to ground when pressed | | | Measured |
| 13, 14 | VOLUME, a two-contact encoder | | 0.3 to 3.2 V | Measured through the interposer |
| 15, 16 | SOURCE, a two-contact encoder | | both high at rest | Measured |
| 17 | **`ACC16.5V`, the display supply's AC feed** | | 14 V AC, 0 V DC | Measured |
| 18 | 5 V, always on: tube logic, remote receiver | 4.8 V | 4.8 to 5.0 V | Measured |
| 19, 20 | Ground | 0 | 0 | Measured |
| 21 | Remote receiver's signal, idles high | 3.46 V | 3.46 V | Measured |

- The averages of lines 1 to 3 are meter readings on Q14, Q13 and Q12 while screens are being sent. The match of
  transistor to line is by calculation from `protocol.md`.
- The other buttons go through series resistors. Unpowered, each has its own line.
- The ON/STBY key reaches the main board through the flat: **with the flat off, the amp can't leave standby**.
- Around power-on, lines 2 and 3 are already high for about 0.8 s before line 4 rises. At power-off, lines 1 to 3
  keep running for about 2.9 s after line 4 falls (captures, 2026-12-02).

## Line 4

```
              standby 5 V                                          standby 5 V (line 18)
                  │                                                     │
             R150 10 kΩ                                              ~9.7 kΩ
                  │                                                     │
 Q11 collector ───┼─── CN8 pin 4 ═══ flat ═══ point 5 ── ~32 Ω ── joint I (the tube)
                  │                                          │
 Q20 collector ───┘                              two capacitors to ground
 (removed 2026-12-21)
```

- **Q11** (SOT-23, marked `1P`, the usual MMBT2222A code; an NPN, inferred). Lone leg = line 4. The
  leg by R142 is the microcontroller's side, held at 3.3 V when on; the third is the base, fed from 3.3 V through R147.
  The microcontroller pulls line 4 low in standby and releases it when on.
- **Q12, Q13, Q14** are the same stage for chip select, clock and data. Q15 looks alike but is something else.
- **Q20** (SOT-23, left of CN4) was a second transistor able to pull line 4 low. Lone leg = line 4 (beep). Upper leg
  of the pair = ground (beep). Lower leg = its control, with **R19** (47 kΩ) beside it. **Q18** (marked `2A`, the
  usual MMBT3906 code) and R11 (10 kΩ) probably drive it. What for is **not known**; blanking the display when the
  power goes is a guess.
- Reference, unpowered, flat off CN8, diode position, red on ground and black on the lone leg: **over range on Q11, Q12,
  Q13 and Q14 alike**. Before Q20 came off, Q11 alone read .46 to .50.
- Line 4 does not reach U15 or U17 directly (beep).

## The display board

**The tube.** A 2 × 16 dot-matrix VFD with its controller inside, marked `CIG20-●1611NX` (Zhejiang BOE, inferred). The
commands in `protocol.md` match the OKI/LAPIS ML9203/ML9204 family: RESET active low, inputs high from 0.7 × VDD (about
3.4 V), display voltage 20 to 60 V. The exact chip is not known, and no datasheet of the tube was found.

The tube's soldered joints, lettered from the left on the back (`img/2026-12-15-guide-vfd-row-joints.png`):

| Joint | What it is | Reading, amp on | Status |
|---|---|---|---|
| A | Not known | 4.7 V | |
| B–C | One end of the filament | 1.4 V DC | Measured |
| D, E, M | Ground | 0 | Measured |
| **F** | **The tube's display voltage**, on C26 | **35.5 V DC** | Measured 2026-12-21; the role is inferred |
| G | Line 18, 5 V logic supply | 4.7 V | Measured |
| H | Not known; about 7.9 kΩ to the 5 V on G | 3.1 V | |
| **I** | **Line 4** | 4.78 V healthy | Measured |
| J, K, L | The three data lines, by the traces to the three upright resistors | 3.6, 0.40, 0.04 V | Inferred. L's reading fits no data line: not settled |

- **Filament**: the yellow pair straight from the toroid, 3.8 V AC, 6.3 Ω cold. No visible glow is normal.
- **Display supply**: line 17 (14 V AC) → jumper JP6 → C21 → a multiplier (D2, D3, D4, C21 to C23) → Q1 (2SC1627A)
  with a zener → C26 → joint F. The path to C21 is measured; the rest is read from the parts and the copper.
- Reference, amp on, DC against M, points numbered in `img/2026-12-16-guide-display-supply-points.jpg`:
  point 22 **34.5 V**, point 20 **50.8 V**, point 1 **35.5 V**; point 19 **14 V AC**.
- **CN11** is the remote receiver's cable. From the top, seen from behind: signal (21), 5 V (18), ground, one more.
- **CN12** goes to the headphone board, not to a supply. The headphone detection comes back through the flat;
  through Q6 is likely, and which line it uses is not known.

## The display's AC feed

transformer → amplifier board, **R46** → CN12 `ACC16.5V` → cable → main board CN5 pin 10 → CN8 pin 17 → display board.

- **R46**: 10 Ω, 5 %, 1 W, standing, next to bridge BL1 (2W06). R45 beside it is also 10 Ω; R47 reads about 1 Ω in circuit.
- Not known: what R46 connects to on the transformer's side. Its far end reads open to the ground pins, unpowered.

## The main board

| Part | What it is | Reading |
|---|---|---|
| U17 | Microcontroller, LQFP-64, 25 MHz crystal | Marking not read |
| U200, L200, D200 | XL2596S-ADJ buck regulator, 33 µH, SS34 | 0 V in standby, **5.03 V on** |
| U3 | 3.3 V regulator from the standby 5 V | 3.29 V |
| U10 | WM8740 DAC | |
| U25 / MS8416T | Digital audio receiver and its regulator | |
| U19 | FT24C04A EEPROM | |
| U27, U28, U29 | N5532 op-amps by CN5 | |
| R138 | On CN5's +12 V | 10.4 Ω |
| CN6 | Empty from the factory | |

The yellow film around EC22, over Q8 and R117, is the factory's glue. Not a leak and not heat.

| Connector | To | Pins, in order |
|---|---|---|
| CN5 | Amplifier board's CN12 | `D5V`, `VCC`, `VCC`, `DGND`, `DGND`, `−12V`, `AGND`, `AGND`, `+12V`, `ACC` |
| CN4 | Amplifier board | `DGND`, `HP_RELAY`, `OH2`, `OH1`, `PROTECT`, `POP_M`, `SP_RELAY` |
| CN3 | Source board | `D+5V`, `APD`, `SYS_M`, `BYPASS`, `CLK`, `DA` |
| Right edge, 5 pins (CN2, inferred) | Source board | Analogue audio, with three `GND` |
| By CN8 | Standby supply | `M+5V`, `POW/OF`, `DGND` |
| CN8 | Display board | The 21-way flat |

Voltages at CN5, CN4 and CN3 were never measured.

## Sound

- REC OUT is before the volume: with the display dark and the headphones silent it still played normally.
- DC at the speaker terminals, amp on, no speakers: **0.01 and 0.02 V** (2026-12-21).
- The relay clicks when the headphones go in and come out, and the display shows `PHONES` when they go in.
- Power-on: one click, then a second after about 30 s.

## Measuring on this amp

- Unplug, wait five minutes. The transformer is live in standby.
- Main board ground when its cables are off: the metal of the USB socket (1.4 Ω to PHONO GROUND).
  Press firmly: poor contact there reads as open.
- Display board ground: joint M.
- The capacitors make unpowered resistance climb. Let it settle, or use the diode position.
- Compare a line with its sisters (Q11 with Q12, Q13 and Q14) before deciding what is normal.
- The meter's AC range shows about twice a steady DC voltage: it can't tell pulses from DC.

## Not known

- Q20's exact part and purpose. Its marking burnt off.
- Where line 5 meets ground.
- Tube joints A, H and L.
- R46's connection on the transformer's side.
- What the buttons' lines carry with the amp on.
- What `D5V` and `VCC` read, and how much current line 18 can give beyond the Pico it already fed.
- Line 4's voltage since the repair (4.7 V expected).
