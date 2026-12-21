# MR 780: the fault-finding log, 2026-12-15 to 2026-12-21

**Solved.** The result is in `../repair-2026-12.md` and the circuit in `../circuit.md`; read those. This is the bench log as
it was written, kept because it holds every reading with its conditions. Many of its hypotheses, estimates and next
steps turned out wrong, and later entries withdraw earlier ones. Don't follow it as instructions.

Picture and file paths are relative to `docs/`. The readings before 2026-12-14 are in `bench-log-2026-11.md`; every
reading, sorted by place, is in `../measurements.md`.

### 2026-12-15, the main board on the bench after the two smokes (amp unplugged)

The owner's readings, by multimeter, original flat from the display straight to CN8, no interposer. Photos of the
day in `docs/img/` (`2026-12-15-*`), with `main-board-before-bridge.jpg` as the "before" of the same board.

| What | Reading | Before | Meaning |
|---|---|---|---|
| Cable 5, 2nd joint (line 18, 5 V) against 3rd (GND), beep | The owner "saw the beep"; whether it stayed silent was not said | silent (2026-11-18) | **Open**: ask again before trusting the joints |
| Line 4 (LIGA joint, VFD row) to GND, Ω | climbs slowly from 6 to ~8.1 kΩ, still rising | 6.98 kΩ (flat in), 8.78 kΩ (flat out) | No short on line 4; a capacitor charging |
| Line 4 to either tab of L200 ("330"), beep / Ω | silent, 5.2 (taken as kΩ: 5.2 Ω would have beeped) | — | Line 4 is not U200's output rail directly |
| L200's two tabs to GND, Ω | one stays at "1" (over range), the other 0.49 | — | The two ends of one coil should read the same |
| L200 tab to tab, beep | silent | — | **L200 open, or a probe not on a terminal.** Not settled: the owner's description of the points was unclear |

To settle L200 (not done yet): the end of D200 (SS34) that does not beep with GND, against each tab of L200; a good
coil beeps on both.

What the photos of the board out of the amp show:

- Nothing visibly burnt on the top side: U200, L200, D200, EC200, EC201, EC22 and the row Q12, Q15, Q14, Q13, Q11
  by CN8 look as in the "before" photo. The glue around EC22, EC200 and EC201 is the factory's (it is in the "before"
  photo too).
- The connectors' silk, now readable:
  - CN3, **"TO Source PCB"**: `D+5V`, `APD`, `SYS_M`, `BYPASS`, `CLK`, `DA`.
  - CN4, **"TO AMP PCB"**: `DGND`, `HP_RELAY`, `OH2`, `OH1`, `PROTECT`, `POP_M`, `SP_RELAY`.
  - CN5: `D5V`, `VCC`, `VCC`, `DGND`, `DGND`, `−12V`, `AGND`, `+12V`, `ACC`.
  - A 5-pin connector on the right edge, also "TO Source PCB", with `GND` three times: the DAC's audio out.
  - CN8 "TO DISPLAY PCB"; CN6 (5 pins, by U200) empty from the factory; CN10 (2 pins) by CN8.
- So the analogue inputs live on the **Source PCB**, and the main board reaches it through CN3: a 5 V (`D+5V`), a
  mute (`SYS_M`), the DIRECT switch (`BYPASS`) and a serial pair (`CLK`, `DA`), most likely the volume and the input
  selector. This is the path by which a fault on the main board can silence CD and tape. `HP_RELAY` is an output
  to the amp board, not the headphone detection: where the detection comes in is not known.
- Parts read off the close-up: D200 = SS34, L200 = "330 B25C1", U200 = XL2596S-ADJE1, U19 = FT24C04A (EEPROM),
  U25 a 3-pin regulator beside the MS8416T.
- The bottom side has two patches where the mask looks dull or wrinkled: one about under U200, one near the centre
  of the board (about under U23). Lighting or heat, not told apart by this photo: a close-up with raking light is
  needed.

The board under the main board, same day (`2026-12-15-amp-*.jpg`): its silk reads `MR780_AMP`, P/N 0021-0131-…,
2017-10-21, so it is the **AMP PCB** (power stage and the linear supplies), not the inputs. Along the rear wall
stands a third board, `MR780_AUDIO`, P/N 0021-0171-0000, 2017-06-06, with the yellow film capacitors: most likely
the "Source PCB" of CN3 (not confirmed: no cable followed yet). On the AMP PCB: two glass fuses FH2 and FH3,
`T6.3AL 250V`, both with the wire whole in the photo (not beeped); a relay; and the supply connector whose cable
goes to the main board's CN5, its silk (blurred) reading about `…5V`, `VCC`, …, `−12V`, `AGND`, `AGND`, `+12V`,
`ACC16.5V`. So CN5's rails are made on the AMP PCB and enter the main board there.

The AMP PCB's supply connector, read sharp (`2026-12-15-amp-board-cn12-silk.jpg`): **CN12**, ten pins, `D+5V`,
`VCC`, `VCC`, `DGND`, `DGND`, `−12V`, `AGND`, `AGND`, `+12V`, `ACC16.5V`; its cable is the main board's CN5. Beside
it a 4-pin connector `L_O`, `GND`, `GND`, `R_O` (an audio pair). The mask below CN12's `+12V`/`ACC16.5V` end, right
of EC5, shows a brownish patch in this photo: heat or the light on the textured mask, not told apart; there is a
pale residue left of CN12 too. VCC's value and what `ACC16.5V` is (an AC feed or a 16.5 V rail) are not measured.

The owner, looking at the AMP PCB itself right after: the brownish patch and the pale residue by CN12 are
reflections; nothing burnt or whitened is to be seen there. Dropped as suspects.

**L200 settled, the same day, board in hand:** its two terminals beep with each other. The coil is whole; the
earlier "silent" and the "1" to GND were a probe off a terminal. Nothing on the main board is proven faulty yet.

**D200 (SS34) settled, the same day,** on the meter's diode range (Ultrics UT0021YB, the `▶| 2k` position; probes
together read 005): red on the GND end, black on the coil end, **0.256**; the other way "1". A good Schottky, not
shorted and not open. Which end is which, by beep: the end away from L200 is GND (beeps with the USB socket's
shell), the end next to L200 beeps with L200's near terminal. Two first readings of "1" both ways were a probe off
the metal. So L200 and D200 are both good.

U200's legs, numbered 1–5 from the left in `2026-12-15-guide-u200-legs.png` (the chip's text upside down): D200's
coil end beeps with **leg 4 only**. So leg 4 is the chip's output (datasheet pin 2), leg 5 its input (pin 1), leg 3
GND, leg 2 feedback, leg 1 ON/OFF; and the internal switch is not shorted input to output.

Legs against GND (the USB socket's shell), beep: **1 and 3** beep, 2, 4 and 5 do not. As a healthy XL2596 circuit
reads: GND and ON/OFF tied low, no short from the input or the output to GND. Every unpowered check of the U200
block passes (L200, D200, no input-output short, no short to GND); whether the chip regulates can only be seen
powered. What smoked on 2026-12-14 is still not found.

Q11 (legs in `2026-12-15-guide-q11-legs.png`: 1 the lone one, 2 and 3 on the other side), beep: no leg to GND, no
leg to U200's output node. So Q11 is not a switch to ground and is not fed straight from U200's output. Q12, Q15
and Q14 are marked `1P`; the marks on Q13 and Q11 are not readable in the close-up.

Q11 against CN5's `D5V` pin, beep: no leg. Three rails ruled out for Q11 (GND, U200's output, D5V). The five stages
by CN8 look alike (a transistor with a 10 k, a 4.7 k and a 10 k), and none of Q11's legs sits on GND: that reads
more like a row of level shifters for the display's lines than like a power switch. So "Q11 is line 4's switch"
(from one beep on the 1.0 mm legs, 2026-12-14) is doubtful; where line 4's 5 V comes from is **not known**. To find
it, start from line 4 itself (the original flat seated in CN8, its free end as the probe point).

The flat's free end as a probe point was tried and dropped: the beeps on its 1.0 mm contacts did not give the
expected GND pattern (5, 17, 19, 20) and could not be checked by message.

**Powered, the same evening** (board back in the amp, original flat to the display, no interposer, black probe on
PHONO GROUND, 20 V DC): **U200's output at L200's terminal away from D200: 0 V in standby, 5.03 V on.** U200
regulates; its rail is a 5 V that exists only with the amp on.

**Line 4 at the display (the LIGA joint on the VFD row), amp on, original flat, no interposer: 2.19 V** (was 4.78 V
before 2026-12-14; U200's rail reads 5.03 V at the same moment). The VFD stays dark, no smoke, no smell. So the
display's logic supply is far too low, and the fault is between a good 5 V and CN8's line 4, or a load dragging
line 4 down. Claude's reading, a hypothesis: line 4 is no longer fed at all, and the 2.19 V is what leaks into it
from lines 1–3 through the VFD chip's input protection while the main board sends screens. It fits 2026-12-14:
line 4 read 0 V while an idle capture showed no transfers, and read "high" on the Pico's digital pin (anything over
about 2 V) once the screens were back. To find the open part: from the LIGA joint (a sure probe point for line 4,
flat in place), by beep and ohms, to the legs of Q11–Q15 and their resistors, amp unplugged.

Amp unplugged, beep, from the LIGA joint (line 4): **Q11's lone leg (leg 1) beeps**, legs 2 and 3 do not. So line 4
does end on Q11's lone leg, as the beep of 2026-12-14 said: Q11 is in line 4's path after all. Its other two legs
are not on GND, not on U200's output and not on D5V (beeps above), so what feeds Q11 is still open.

Ω from U200's output (L200's terminal C) to Q11: leg 2 6.02 kΩ, leg 3 5.72 kΩ (leg 1, line 4, read 5.2 kΩ earlier).
No leg of Q11 is tied to U200's 5 V, even through a small part. The silk by the SMPS connector next to this row
reads `M+5V`, `POW/OF`, `DGND`: the standby 5 V enters the main board there, a few millimetres from Q11 and U3. The
next candidate for Q11's feed is that `M+5V` (the 4.8 V at U3's input), not U200.

Q11's legs 2 and 3 against U3's three legs (a, b, c in `2026-12-15-guide-u3-q11-legs.png`), beep: none. Four
rails now give no beep to Q11's two other legs (GND, U200's output, CN5's D5V, U3's legs). Either Q11's feed comes
from somewhere else, or the path that feeds it is open, which would be the fault itself. The voltages on legs 2
and 3 with the amp on tell which: a feed present reads about 4.8 V (the standby 5 V) or 5.03 V (U200's).

**Q11's legs, amp on:** leg 2 **3.27 V**, leg 3 **2.73 V**, leg 1 (line 4) 2.19 V. Each step is about 0.54 V, one
junction drop. Read as a PNP switch: emitter (leg 2) 3.27, base (leg 3) one drop below, collector (leg 1, line 4)
1.08 V below the emitter, so it conducts but is not saturated. No leg carries anything near 5 V: **the feed that
should put about 5 V on leg 2 is not arriving**, or arrives through something that drops it to 3.27 V. Next: the
voltages on both ends of R142, R147 and R150 (`2026-12-15-guide-q11-resistors.png`).

R142, amp on: **3.28 V on both ends** (A1 by Q11's leg 2, A2 the far end). No current through it, and 3.28 V is the
3.3 V rail (U3's output read 3.29 V). So Q11's leg 2 is held at 3.3 V through R142 and draws nothing: a gate.

That changes the reading of the whole row (Claude, a hypothesis until R147 and R150 are measured): **Q11 is not a
power switch but a level shifter** of the usual kind, an N-MOSFET with its gate on 3.3 V, its source on the
microcontroller's side (leg 3, 2.73 V) and its drain on the display's 5 V side (leg 1, line 4, 2.19 V, one body-diode
drop below the source). Four alike stages (Q12, Q14, Q13, Q11) would be the display's four logic lines: the three
data lines and line 4. So **line 4 would be a logic line** (low in standby, high when on: a reset or enable of the
VFD), pulled up to 5 V by a resistor, not the display's supply; the VFD's own 5 V would then be line 18, which also
ends on the VFD's pin row. Today line 4 gets no pull-up to 5 V: only what comes through Q11 from the 3.3 V side.
If so, two things follow for the interposer: U1 was powered from a line that can only give a fraction of a
milliamp, which alone would hold line 4 low and the display dark; and the TP8–TP9 jumper tied the standby 5 V to a
logic line the microcontroller pulls low in standby.

R147, amp on: B1 (by Q11's leg 3) given as 3.74, taken as **2.74** (leg 3 read 2.73 a minute before; not confirmed
by the owner); B2 **3.28 V**. R150: C1 **2.18 V** (line 4), C2 **4.8 V**.

So, measured: Q11's gate sits on 3.3 V through R142; R147 pulls Q11's microcontroller side up to 3.3 V; **R150
(marked 103, 10 kΩ) pulls line 4 up to the standby 5 V**. Line 4 is a level-shifted logic line with a 10 kΩ
pull-up, not a supply. The main board's side of it is whole: the pull-up and its 4.8 V are there. What is wrong is
that **something on line 4 now draws about 0.3 mA or more and holds it at 2.18 V**; before 2026-12-14 the same line
stood at 4.78 V, 20 mV under the rail, so the display took next to nothing from it. With no interposer in the amp,
that load is on the display board. Claude's reading, a hypothesis: the VFD's own logic supply is missing on the
display board, and line 4 leaks into it through the chip's input protection (the 8.78 kΩ to GND read on the
display's pin 4 on 2026-12-14). Next: the voltages on the VFD's pin row with the amp on, from a photo of the
display board's back.

Consequence for the interposer, now measured and not a guess: **U1 is powered from line 4, a line that reaches
5 V only through 10 kΩ.** Any load of a fraction of a milliamp pulls it down; U1 alone would hold the display's line 4
low. That is a design error of the board (Claude's): line 4 was taken for a switched supply from its two voltages
(0.02 V standby, 4.78 V on) and never checked for what it can deliver.

Photos added the same evening: `2026-12-15-display-board-front.jpg`, `2026-12-15-display-board-back.jpg`,
`2026-12-15-main-board-top-2.jpg`, `2026-12-15-main-board-bottom-2.jpg`, `2026-12-15-amp-board-overview.jpg`, and
two older ones from before the bridge, `main-board-before-bridge-2.jpg` and `main-board-before-bridge-right-half.jpg`.

Seen in `2026-12-15-display-board-back.jpg` (Claude, from the photo only, not confirmed by eye): next to cable 5's
joints, a wide trace shows **bare copper along its edges and a notch**, with rough solder mask around it
(`2026-12-15-guide-display-line18-joint.png`, dashed box). It could be a trace that overheated on 2026-12-14, damage
from pulling the seven wires off, or light on the mask's edge. Next: line 18's voltage on cable 5's 2nd joint, on
the display board, and a look at that trace.

Cable 5's 2nd joint (line 18) on the display board, amp plugged in, standby: the owner answered **"0"**. Taken as
0 V on that joint, **not yet confirmed** (it was the answer to two questions at once, and bad probe contact gave
false readings twice today). Line 18 read 4.8 V there in standby on 2026-11-18. Control asked for: R150's end C2
on the main board, same conditions.

Confirmed by the owner: 0 V on cable 5's 2nd joint (line 18, display board) in standby, and **0 V on R150's end C2
in standby** too (the same point read 4.8 V with the amp on a little earlier). On 2026-11-18 line 18 read 4.8 V in
standby and on. So either the rail behind line 18 is no longer there in standby, which would be a new fault on the
main board's side, or the two readings share a mistake (black probe, meter). Not known which. Next: the same joint
on the display board with the amp on.

Correction by the owner: the black probe had come off the ground post. Measured again, **4.8 V in standby** (which
of the two points was not said; taken as the display board's joint). The two 0 V readings above are void: line 18
is there in standby as before. Guide for the next step: the VFD's soldered joints lettered A to M from the left
(`2026-12-15-guide-vfd-row-joints.png`), to find by beep which one is line 18 and which is line 4.

Beep, amp unplugged: cable 5's 2nd joint (line 18, 5 V) against the VFD's soldered joints A to M: **only G beeps**.
Line 18's 5 V reaches the VFD's own pin; the display board's path for it is whole. Next: which letter is line 4.

The joint the owner uses for line 4 (the "LIGA joint", where the 2.19 V was read) is **letter I** in
`2026-12-15-guide-vfd-row-joints.png`; from it, no other lettered joint beeps. So on the VFD's row: **G = line 18
(5 V), I = line 4**, separate nodes. Claude's count from the photo (K) was wrong.

Reading (Claude, a hypothesis): on 2026-12-14 line 4 read 8.78 kΩ to GND on the display board with the flat out.
A 10 kΩ pull-up to 4.8 V into 8.78 kΩ gives 2.24 V, and 2.19 V was read. So the display board itself now presents
about 9 kΩ to ground on line 4, where before the same pull-up held 4.78 V. With the VFD's 5 V present on its pin G,
the suspect is what hangs on joint I: the VFD's own logic input, or a part on that trace. Not known which.

Amp on, room dark: the owner sees **no glow at all** on the VFD's filament wires. Not conclusive by itself (many
VFDs run their filament below visible glow), but the filament and the high voltage do not come through the flat:
they come from the transformer's yellow pair to the display board (research.md). In
`2026-12-15-display-board-back.jpg` the yellow pair's 2-pin plug is seen hanging loose near the small board at the
lower right. Asked: is that plug seated when the amp is powered?

The yellow pair's plug is seated (owner).

**VFD row, amp on, V DC (200 range), black on the ground post, letters as in `2026-12-15-guide-vfd-row-joints.png`:**

| A | B | C | D | E | F | G | H | I | J | K | L | M |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4.7 | 1.4 | not given | not given | 0 | 0 | 4.7 | 3.1 | 2.2 | 3.6 | 0.40 | 0.04 | not given |

G (line 18) and I (line 4) repeat the earlier values, so the ground was good. H, J, K look like the three data
lines (2026-11-18, amp on: 3.64–4.0, 4.0–4.58, 0.20). **No joint read so far carries more than 5 V or a negative
voltage**: the VFD's high voltage and filament have not shown up yet; C, D and M are still to read.

VFD row, the rest: **D = 0, M = 0** (V DC, amp on). B and C are one double joint (1.4 V). So all thirteen joints of
the VFD read between 0 and 4.7 V DC: no high voltage on any pin. A DC reading cannot see an AC filament supply, so
D, E, F, L, M at 0 says nothing about the filament. **There is no earlier reading to compare with**: before
2026-12-14 only lines 4, 18, 21 and the three data resistors were ever measured on this board, never the VFD's own
supply (owner's point, checked in this file). Next: DC across the three large capacitors of the display board's
supply (C21, C22, C23).

**The display board's three large capacitors, amp on, V DC (20 range), joints as in
`2026-12-15-guide-display-caps-joints.png`:** 1a 0.01, 1b 0.01, 2a 0.01, 2b 0.03, 3a 0, 3b 0.03. All six at zero:
no DC on any of them. No control reading was taken in that run (the black probe came off once today), so G on the
VFD row is asked again before this is trusted. If it holds, the display board's own supply (fed by the yellow pair)
makes no voltage at all, which alone keeps the glass dark; whether its AC arrives is the next thing to find out.

Control: G = 4.8 V, then 1b = 0.01 V, same run. **The zeros hold: the display board's three large capacitors carry
no DC with the amp on.** The display board's own supply is making nothing. Not known yet: whether the AC from the
yellow pair arrives at the board (then a part of that supply is open or shorted), or does not (then the fault is
upstream: the pair, its plug, a fuse or the winding). Next: a photo of where the yellow pair plugs in, then its AC
voltage.

The yellow pair plugs into the white right-angle connector at the left end of the VFD's glass, front side
(`2026-12-15-display-board-front-yellow-connector.webp`; two pins fitted), and the owner confirms it is seated.
Closer view of the front's supply section: `2026-12-15-display-board-front-supply.webp` (CN12, Q6, C21–C23, D2–D4,
DW1, the 47 µF 50 V capacitor, the 3-pin regulator between R18/R19 and D3).

Display board taken out of the chassis, yellow plug off. Ω (200 range) across the yellow plug's two contacts, amp
unplugged: the owner read **"0.07"** (probes-together value not given; taken as well under 1 Ω). The yellow pair is
a closed, low-resistance loop, as a transformer secondary is: not open. That the pair comes from the toroidal
transformer is from the 2026-10 photos (research.md), not traced by beep.

Ω across the two pins of the display board's yellow connector, board out of the amp: the owner read **"0.8"**. The
range and the probes-together value are not confirmed (the yellow plug was given as "0.07", which the 200 Ω range
cannot show), so whether this is under 1 Ω (a short across the AC input, or two pins tied by design) or a few
hundred ohms on a higher range is not known yet. Asked: the selector's position and the probes-together reading.

Range confirmed by the owner: **200 Ω**. So the display board's yellow connector reads **0.8 Ω pin to pin**, leads
included (probes-together value still not given). Reading (Claude, a hypothesis): that is close to a short across
the display board's AC input; a VFD filament alone would be expected to read several ohms cold. A short there would
pull the yellow pair's voltage to nothing, which fits the dead capacitors and the dark filament. It could also be
by design (not known: no schematic). Until this is understood, the amp should not be powered with the yellow plug
seated.

Read again from the display, 200 Ω range: probes together **00.6**; the display board's yellow connector, pin to
pin, **07.2** (the earlier "0.8" is void: a slip or a reading as typed). So about **6.6 Ω** across the board's AC
input: a whole filament, **no short**; the hypothesis of a short there is dropped, and with it the caution about
powering with the yellow plug seated. The yellow plug's "0.07" is then 00.7: about 0.1 Ω, the winding.

Standing: yellow pair whole, filament whole, yet C21–C23 read 0 V DC with the amp on. Whether those capacitors are
fed from the yellow pair at all is not known; CN12 (2 pins, white pair, next to Q6 and C22) may be that supply's
input. Next: where CN12's white pair goes.

**CN12's white pair goes to the headphone board** (`MR780-HEADPHONE`, P/N 0021-0117-0002, the small board by the
display; `2026-12-15-headphone-board-connectors.jpg`), to a 2-pin connector on it. The same board has a 4-wire lead
(white, black, black, red) that runs back along the chassis to a connector next to a yellow relay
(`2026-12-15-headphone-board-wiring-and-yellow-pair.jpg`; which board that is, the owner is not sure). So CN12 is
not the VFD supply's input: most likely the headphone jack's switch, on its way to the flat. Worth remembering for
the other fault (headphones not detected, almost no audio). The same photo shows the yellow pair coming straight
out of the toroidal transformer.

Back of the display board, right end (`2026-12-15-display-board-back-right-end.jpg`): the two rough stacked joints
near the top right edge marked Y1 and Y2 (`2026-12-15-guide-display-yellow-joints.png`), taken from the photo to be
the yellow connector's. Beep from M (last joint of the VFD row) to Y1 and to Y2: **neither beeps**. Either M is not
on the filament's circuit or Y1/Y2 are not the yellow connector's joints; next, Ω between Y1 and Y2 (7.2 expected
if they are).

The meter's 200 Ω range gave "1" for a while (also across Y1–Y2 and on the connector's own pins) until it was
switched off and on; those "1" readings are void. After that: probes together 00.6, the yellow connector's pins
07.2, and **Y1 to Y2 = 07.2**: Y1 and Y2 are the yellow connector's joints, as marked. M against Y1 and Y2 by beep
(the beep was working) stays as read: no beep, so M is not tied straight to either.

Beep from the yellow connector's joints to the VFD row (A to M): **Y1 beeps with B only; Y2 also beeps with B
only** (B and C are one double joint). No other VFD joint beeps with either. So one side of the yellow input lands
on B–C, and the other reaches B through something low (the filament, or a resistor: two resistors sit next to the
connector on the front). The filament's far end is not among the row's other soldered joints by beep. Next: the
two values in Ω.

Ω, 200 range: **Y1 to B about 1 to 2** (unsteady: mostly 00.8–01.5, jumping to 9–12 at times; taken as a direct
trace read through a poor probe contact, not confirmed), **Y2 to B = 06.9**. So the yellow input is: Y1 straight to
the VFD's B–C joint, Y2 to the same joint through about 6.3 Ω, the filament (its other end not on the soldered row;
most likely the tube's end lead next to the connector). **The filament circuit is whole from connector to tube.**

What stands now, all measured: the yellow winding is continuous, the plug was seated, the filament is whole, and
with the amp on the filament did not glow and C21–C23 had no DC. One thing would explain both and has never been
measured: **no AC on the yellow pair with the amp on**, that is, the toroidal transformer not giving output. The
same would take away the ±12 V and the amplifier's rails, which fits the other fault (almost no sound on any input).
A hypothesis only (Claude); the AC on the yellow plug with the amp on tells.

**AC on the yellow plug, amp on, plug off the board (200 V~ range): 03.8 V.** The toroidal transformer delivers the
filament's supply; the hypothesis of a dead transformer is dropped. With 3.8 V AC and a whole 6.3 Ω filament, the
filament is being heated (no visible glow is then normal for this tube, as far as can be told).

Left unexplained on the display: line 4 at 2.2 V where it was 4.78 V; C21–C23 at 0 V DC (their role and their
source are not known: 3.8 V AC is too little to be the source of a high voltage); and whether this tube needs a
voltage above 5 V at all (no pin carries one, and none was ever measured before the incident).

Display board alone (flat off it, yellow plug off, amp unplugged), 20k range, joint I (line 4) against cable 5's
GND joint: **"1" (over 20 kΩ)**; taken as both directions, to be confirmed. So the display board, unpowered, does
not put 9 kΩ on line 4: whatever holds line 4 at 2.2 V does so only when powered, or sits on the flat or the main
board's side of the line. (The 8.78 kΩ "flat out" of 2026-12-14 must have included something else.)

Diode position, display board alone, joint I against cable 5's GND joint: "1" (whether in both directions was not
answered). Beep from cable 5's GND joint to the VFD row: **D, E and M beep** (first given as "C, D and the last
one", corrected with the lettered picture). So the GND reference is good and D, E, M are the tube's ground pins.

So far the display board alone shows no path from line 4 to ground. Candidates left for what sinks about 0.3 mA
from line 4 when powered: the tube's logic when it has its 5 V; **the flat itself** (a leak between conductor 4 and
conductor 5, GND, next to it; the flat went through the 2026-12-14 events); or the main board's side of the line.
Next: the same reading with the flat plugged into the display board only.

Later the same night: the owner said the flat had been in the display board all along (free only at the main
board's end), so the two "1" readings of joint I against GND cover **display board and flat together**: no leak in
the flat. **A against GND: a continuous beep** (owner), although A read 4.7 V with the amp on; in Ω (200) the same
pair then read "1", and the 200 Ω range has stuck at "1" before, so neither reading is trusted yet. Open.

### 2026-12-16, the tube's marking and what a tube of this kind needs

Diode position, display board alone: A against GND "1", G against GND "1" (red on the joint): neither is shorted to
ground; the "continuous beep" on A did not repeat as a number and is dropped.

Marking on the frame inside the glass: **`CIG20-●1611NX`** (`2026-12-16-vfd-marking-cig20-1611nx-a.jpg`, `-b.jpg`);
along the glass edge something like `…E0823070…` (`2026-12-16-vfd-front-pins-and-parts.jpg`). No datasheet found
under that marking (two web searches). For comparison only, Samsung's 16T202DA1J, a 2×16 5×7 VFD *module*
(datasheet rev 1.0, dtsheet.com): its block diagram feeds the tube from a DC/DC converter that makes **Vbb (the
display voltage) and the filament supply** from 5 V, and its logic takes VIH ≥ 0.7×Vcc (3.5 V at 5 V). That is a
different part with a parallel bus, so only the general point carries over: a dot-matrix VFD needs a display
voltage well above its logic supply, and a logic high of 2.2 V would not count as high.

Reading (Claude, a hypothesis): the MR 780's display board makes that voltage itself, in the section with D2, D3,
D4, C21–C23, the 47 µF 50 V capacitor, DW1 and the 3-pin part (a multiplier off the yellow pair's 3.8 V AC would
fit the three diodes and three capacitors). With C21–C23 at 0 V and no VFD pin above 4.8 V, that supply is not
working, which keeps the glass dark by itself. Next: D2, D3, D4 in the diode position, board out, unpowered.

Display board's diodes, diode position, amp unplugged, yellow plug off (earlier tries with the yellow pair seated,
or one direction only, are void). **D3: "1" one way (red on the left leg), .784 the other: good.** Probes together
000. D4 and D2 to be done the same way.

**D4: .776 one way (red on the left leg), "1" the other: good. D2: "1" (red on the left leg) and .776: good.** All
three diodes of the display board's supply section test good in circuit. Next: the voltages on C22, C23 and C21
from the front, on the capacitors' own legs, amp on (the 2026-12-15 zeros were taken on back-side joints picked from
a mirrored photo, so they are checked again where the parts are labelled).

**C22, C23, C21 on their own legs, front side, amp on, yellow plug and flat seated, V DC (200 range):** 22+ 0.35,
22− 0; 23+ 0.26, 23− −0.06; 21+ −0.05, 21− −0.05 (a second pass gave slightly less on 23 and 21). G was not read
as a control. Near zero again, now on labelled parts: the 2026-12-15 zeros stand, and the three capacitors of the
display board's supply section do not charge. Its diodes are good; what feeds it is not known. Next: by beep, which
of the section's points the yellow connector's two pins reach.

### 2026-12-16, where it stands, and where to pick up

Written at the end of the bench night of 2026-12-15/16, for whoever continues. Readings marked void above stay
void; this section is the one to trust.

**Physical state when the owner stopped.** Amp unplugged. The display board is out of the chassis and loose, still
wired (flat, cable 5, CN12; the yellow plug was put back for the last powered reading and may still be seated). The
interposer is out of the amp; the original flat runs straight from the display to CN8. Nothing was soldered.

**What is established (measured, with a control or repeated).**

| Where | Finding |
|---|---|
| Main board, U200 (XL2596S-ADJ) | Good: 0 V standby, 5.03 V on. L200 and D200 good. No short on its legs. |
| Main board, line 4 | **A logic line, not a supply.** Q11 is a level shifter: gate on 3.3 V through R142, the microcontroller's side pulled to 3.3 V by R147, line 4 pulled to the standby 5 V by **R150, 10 kΩ**. Q12–Q14 are the same stage for the data lines. |
| Line 4, amp on | **2.19 V** at the display (was 4.78 V on 2026-11-18). On Q11: 3.27 / 2.73 / 2.19 V. About 0.3 mA is being drawn from line 4 on the display's side of Q11. |
| Line 18 | 4.8 V in standby and on, at the main board and on the display board. Reaches the tube's joint G. |
| Display board + flat, unpowered | No path from line 4 (joint I) to ground: over 20 kΩ, and "1" in the diode position (one direction confirmed, the other never answered). |
| Tube's row, amp on (V DC) | A 4.7, B–C 1.4, D 0, E 0, F 0, G 4.7, H 3.1, I 2.2, J 3.6, K 0.40, L 0.04, M 0. D, E, M are ground; G is line 18; I is line 4; B–C is one end of the filament; H, J, K the data lines. **No pin above 4.8 V.** A, F and L are not identified. |
| Filament | Whole: 6.3 Ω, from the yellow connector (Y2) through the tube to B–C (Y1). The toroid gives **3.8 V AC** on the yellow plug. |
| Display board's supply section (D2–D4, C21–C23, 47 µF 50 V, DW1, a 3-pin part, Q6 near it) | **C21–C23 stay at 0 to 0.35 V DC with the amp on**, read twice, the second time on the capacitors' own legs. D2, D3, D4 test good. What feeds this section is not known. |
| CN12 | Goes to the headphone board (`MR780-HEADPHONE`, 0021-0117-0002), not to a supply. |
| Tube | Marking `CIG20-●1611NX`; no datasheet found. |

**What the dark glass most likely comes down to (Claude; hypotheses, in order).**

1. **The display voltage is missing.** A dot-matrix VFD needs a voltage well above its 5 V logic; no pin of the
   tube carries one and the supply section's capacitors are empty. This alone keeps the glass dark. Weak point:
   nobody measured that voltage before 2026-12-14, so that it ever existed here is inferred from the parts (a 50 V
   capacitor, three diodes, three electrolytics), not seen.
2. **Line 4 too low to count as high.** If line 4 is the tube's reset or enable, 2.2 V is under the usual 3.5 V
   threshold. Cause or consequence is not known: something powered on the display board draws 0.3 mA from it and
   nothing unpowered shows why. A transistor's base behind a resistor (line 4 switching the supply section on) and
   an input leaking into an unpowered supply pin both fit, and both are invisible to an ohmmeter. If line 4 is what
   switches the supply section on, 1 and 2 are one fault.
3. **The tube itself**, by the pull on the wire soldered to its pin I, or electrically. Nothing measured points
   at it yet. The getter spot (the round patch inside the glass at one end) looks dark in the photos, which is the
   healthy look; a milky white one means the vacuum is lost. Worth one sharp photo.

**Did the interposer cause it? What can and cannot be said.**

- *A design error that is certain* (Claude's): rev 2.2 powers U1 from line 4, taken for a switched 5 V supply from
  its two voltages and never checked for current. A line behind 10 kΩ cannot power anything. With the interposer
  in, U1 has no supply, cannot pass lines 1–3 to the display, and drags line 4 down: **the glass is dark with the
  board in, by design**. This does no damage by itself (microamps), and it does not explain the glass staying dark
  with the original flat alone.
- *The first plug-in (flat seated wrong).* No standby and the Pico off the network fits the standby 5 V onto a
  ground neighbour; later one conductor of the short flat (pads 16–18) burnt end to end. That is amperes through
  line 18. The standby supply survived (4.8 V). Which path carried it is not known: a shifted flat, or the bare VSYS
  tail on the board's back against the iron bracket (the question about the insulating sheet was never answered).
  None of this path goes through the display board's supply section.
- *The TP8–TP9 jumper* (Claude's suggestion, wrong). It tied the standby 5 V hard to line 4. In standby the
  microcontroller holds its side of Q11 low and Q11 conducts, so the jumper pushed the standby 5 V through Q11
  into a microcontroller pin for as long as the amp sat in standby. Q11 still behaves as a level shifter today.
  **Not checked since: line 4 in standby** (0.02 V before); if it no longer goes to about zero, that pin was hurt.
  On the display's side the jumper only put 5 V on a 5 V input. What smoked near U200 that night is still not
  known; U200 works.
- *The seven wires pulled off the display board* (the owner's own suspect, and a fair one). It happened before
  the first power-up with the interposer, and the glass has not been seen lit since, so the two causes cannot be
  told apart by the dates. The LIGA wire sat on joint I, the tube's own pin; A, B, C on the three upright resistors;
  5 V, GND and IR on cable 5. A pull can crack a joint, lift a pad, or stress the tube's pin. Found so far: 5 V
  still reaches G, the data lines still carry signal, joint I still reaches Q11, and a trace beside cable 5 shows
  bare copper and a notch in the photo (`2026-12-15-guide-display-line18-joint.png`), never looked at by eye.
- **Verdict today: not known.** The interposer has one sure design fault that darkens the glass while it is in,
  and two events (wrong flat, jumper) that stressed line 18 and line 4. Neither is yet tied to a measured broken
  part. The dead supply section on the display board is the first measured fault, and nothing links it to either
  cause so far.

**The other fault (almost no sound, headphones not detected): not worked on.** Open and cheap to measure: the
rails at CN5 with the amp on (D5V, VCC, VCC, −12 V, +12 V, ACC16.5V; `2026-12-15-guide-cn5-d5v-pin.png` shows the
connector). The toroid works (3.8 V AC on the filament winding), so "transformer dead" is out. The headphone
switch most likely runs headphone board → CN12 → display board → flat, so it shares the display board with the
other fault.

**Next steps, in order.**

1. Step 69, left unanswered: amp unplugged, yellow plug off, beep from each pin of the yellow connector to D3, D4,
   D2 (both legs) and to 22+, 23+, 21+ (`2026-12-16-guide-display-caps-front.png`). Tells whether the supply
   section is fed by the yellow pair. If not, find its input: CN9, CN10, CN11, CN13 and cable 5's second group of
   three joints have never been traced.
2. Line 4 in standby at joint I (expect about 0.02 V), and its second direction in the diode position.
3. Where line 4 goes on the display board besides joint I: beep from I to the legs of Q4, Q5, Q6 and the 3-pin
   part by D3.
4. What F, L and A on the tube's row are: beep to the supply section's parts.
5. The rails at CN5, for the sound.
6. A sharp photo of the tube's getter spot and of the trace beside cable 5.

**Working with the owner on the bench.** One measurement per message. Every probe point on a photo: the whole
board with the region boxed, then the zoom (SVG over the photo, rendered with `qlmanage`, square canvas). Ask for
the display as shown ("07.2"), not a typed number. Take a control reading before trusting a zero or a "1": the
black probe has slipped off the ground post, and the meter's 200 Ω range has stuck at "1" twice (off and on fixes
it). Probe points picked from a mirrored photo have been right (the capacitors, Y1/Y2) and wrong (joint counts on
the tube's row): have them confirmed by a beep. The owner's rules stand: no soldering on the amp, repairs go to a
technician, nothing on the interposer ever feeds or bridges an amp line.

### 2026-12-16, desk review overnight (nothing measured): what the tube needs, one reading that joins two faults, the next readings

Done by Claude alone while the owner slept: the notes, the photos, the owner's own messages of 2026-12-14/15 and
two web searches. Nothing below is a measurement; what is sourced says so, the rest is Claude's reading.

**The tube and its controller (sourced).**

- Maker: Zhejiang BOE Display Technology (ZBOE, Shaoxing). Its site lists a module `VFM162-CIG20-1611N-5SPI` and a
  "CIG VFD" family (`CIG20-1608N`, `CIG25-1605N`, …). No datasheet and no pinout for the bare `CIG20-1611NX`.
- The frames in `protocol.md` match the OKI/LAPIS **ML9203 / ML9204** command table bit for bit, LSB first:
  `0x10|addr` and `0x90|addr` write the two lines' character RAM, `0x20`/`0xA0` write custom characters, `0x50` +
  one byte is the 10-bit duty (brightness), `0x60|K` the number of digits, `0x70` normal display, `0xF0` standby.
  `0x6C` and 17 data bytes a line fit the ML9204 better than the ML9203; the exact chip is not established.
  RESET is active low; after reset the duty is 0 and all lights are off.
- That family takes 5 V logic and a **positive display supply of +20 to +60 V** (absolute maximum +70 V). The
  comparable chip-in-glass tubes (Futaba 16-BT-131INK, Noritake DN1625L) run at +28 to +34 V, 6 to 12 mA, with the
  filament at 3.5 to 4 V and a cathode bias of 1.0 to 3.0 V. The 1.4 V DC on B–C fits a cathode bias. A filament at
  its rated voltage is not expected to glow visibly.
- Sequencing in all three datasheets: logic supply first, display voltage second. A display voltage present with
  the logic supply absent can destroy the chip; the reverse (what this amp has now) does no harm.
- No service manual or schematic for the MR 780 or its sister models is public. Magnat's service partner is
  Siegmann + Schröder (sisc.de/magnat). Forum cases that resemble this one: faint sound at "10 %" with unlit valves,
  traced to the power supply (audio.com.pl, 2020); a display dead after a firmware update with the amp otherwise
  playing (same forum, 2022, no resolution). None names a component.

**Read off the photos.**

- The display board carries no inductor, so its display voltage is not made by a boost converter. The only
  supplies entering the board are line 18 (5 V) and the yellow pair (3.8 V AC).
- The back of the display board has the parts' symbols printed in white, so the supply section's joints can be
  named without the mirrored front: `2026-12-16-guide-display-supply-points.jpg` numbers 23 of them (1–2 C26, the
  47 µF 50 V; 3–5 the 3-pin part; 6–7 the unlabelled glass diode, drawn there as a zener; 8–9 C24; 10–11 DW1;
  12–13 D2; 14–15 D3; 16–17 D4; 18–23 C21, C23, C22). Read from the photo: to be confirmed by a beep.
- Arithmetic, not a source: a three-diode multiplier off 3.8 V AC gives about 14 V unloaded, 19 V if it stands on
  the 5 V rail. That is under the controller family's 20 V minimum, so whether D2–D4 and C21–C23 are a multiplier
  off the yellow pair is still open.
- Main board, the corner beside CN4: EC22 (in the factory's glue), R42, Q7, Q8, R117, R134, R136, R137, D2, D3, C94.
  Compared before and after the second smoke: the silk around Q8/R117 looks browner afterwards, but the "before"
  photo has that area in shadow. Inconclusive; still the best candidate for what smoked.

**A reading that joins line 4 and the dead supply (Claude; a hypothesis).** The current drawn from line 4 is
(4.8 − 2.19)/10 kΩ through R150 plus R147's share, about 0.32 mA. A 4.7 kΩ resistor in series with one silicon
junction, fed 0.32 mA, sits at 0.32 × 4.7 + 0.65 = 2.2 V. A transistor on the display board whose base is driven
from line 4 behaves so when its **collector supply is missing**: with no collector voltage the base supplies the
whole emitter current. With the collector supply alive the same base draws microamps and line 4 stays at 4.78 V,
which is what 2026-11-18 showed. Neither the 20 k range nor the diode position can see a resistor behind a
junction, which fits the two "1" readings. If this is right, **line 4 at 2.2 V is a consequence of the dead supply
section, not a second fault**. Test: Ω (20 k) from joint I to points 3–7; about 4.7 k to one of them confirms.
The other candidate stays: the headphone board, through Q6 and CN12 (the owner tested with headphones plugged in on
2026-12-15, and not on 2026-11-18). Test: line 4 with CN12's plug off.

**The sound fault was only ever seen with the interposer in.** From the owner's messages: faint speakers at a
volume that should be loud, no cut when the headphones went in and nothing in the headphones, on 2026-12-14 at
23:30 and on 2026-12-15 at 07:48, both with the interposer installed (the bridge was reading the screen). The
interposer came out at 18:57 that evening; no sound test is recorded after that. With the interposer in, line 4
sat at 0.02 V. So whether the sound fault exists with the original flat is **not known**; it is the first thing to
check, and costs nothing.

**Where the faults probably are (Claude's estimates, not computed).** Dark glass: the display board's supply
section 45 %, the tube 25 %, the yellow AC not reaching the section with the plug seated 10 %, the main board's
side of line 4 10 %, the flat or CN8 5 %, something else 5 %. Sound: the main board's corner by CN4 30 %, no fault
left once the interposer is out 25 %, the rails from the AMP PCB or the valves' high voltage 20 %, the AUDIO PCB
10 %, the headphone path 5 %, something else 10 %.

**The next readings** are on a page with a photo for every point, four blocks, about 35 minutes:
`history/diagnosis-guide-2.html` (published as "Medições decisivas do MR 780",
https://claude.ai/artifact/3ipxGbChaj1fojk1xbfNEm; its images are `2026-12-16-guide-display-back-regions.jpg`,
`-display-supply-points.jpg`, `-main-connectors-where.jpg`, `-main-connector-pins.jpg`, `-display-cn12.jpg`).

1. Display board, unplugged: which of points 1–23 beep with Y1, with M (ground), and which of 1–11 with the tube's
   F, L and A; Ω from I to points 3–7.
2. Display board, powered: G and I in standby and on; I with headphones in and with CN12's plug off; AC between Y1
   and Y2 with the plug seated (never measured); DC on points 1–11; AC on points 12–17.
3. Main board, powered: CN5 (D5V, VCC, −12 V, +12 V, ACC in DC and AC), CN3 (D+5V, SYS_M), CN4 (HP_RELAY, PROTECT,
   POP_M, SP_RELAY, the two relay lines again with headphones in).
4. No meter: the sound in the headphones with the original flat; the getter spot; the headphone switch by beep on
   CN12's plug.

A test left to a technician, not for the owner: once the tube's display-voltage pin is known (F or L, by step 1),
a current-limited bench supply at 24 V on that pin, with the amp on so the logic supply is up first, shows whether
the tube still lights. It is the one test that tells a dead tube from a dead supply section.

### 2026-12-16, morning: the owner's two objections, and what they change (nothing measured)

**"I never measured 20 V anywhere during the first install, and the point that reads 2.2 V today had a wire to the
Pico, with everything working."** Both true, and in this file: before 2026-12-14 the only powered readings were
lines 1–3 (at the upright resistors), 4, 18, 21 (2026-11-18) and 6 (2026-12-02), all 5 V logic, the same points
the seven wires went to. None is a place the display voltage would pass. So the absence of a 20 V reading then says
nothing either way; the tube's other pins and the supply section had never been probed. What it does establish:
**joint I (line 4) is the one point of the display with a before and an after, 4.78 V → 2.19 V**, with a wire to a
Pico input on it the whole time it worked. The overnight review ranked that reading below the missing display
voltage, which is inferred; the order of cause and consequence between the two is **not known**, and the report
now says so.

**"The amp had been off for hours and I switched it on briefly several times during the test: were the capacitors
expected to hold charge?"** Yes, if the probe was on the capacitor while the amp was on: a supply capacitor charges
within a second of the toroid being energised, and may empty within seconds of power-off. Both runs are logged as
"amp on" (the first with a control, G = 4.8 V; the second with none), but with short on-periods it cannot be
shown that every reading fell inside one. **C21–C23 at 0 V is downgraded from established to "repeat"**: switch on,
wait 10 s, read G, read the capacitor, only then switch off. The tube's row (no pin above 4.8 V, G and I repeating
as controls) does not depend on it.

**Sourced this morning, from the datasheets saved overnight.**

- OKI ML9204 (PEDL9204-01): VSEG/VCOM 20 to 60 V recommended, 70 V absolute maximum; VIH 0.7 × VDD (3.3 V at
  4.7 V); RESET low initialises everything: all segment outputs low, duty 0, lights off. So **line 4 at 2.19 V, if
  it is the tube's RESET, is below a valid high and can keep the glass dark by itself.**
- Futaba 16-BT-131INK (a 16-digit chip-in-glass tube with the same kind of interface; another maker, so an
  indication only): VH 28 to 34 V, VDD 5 V, filament 3.6 to 4.4 V, cut-off bias 2 to 3 V. Its extended pins run
  F−, …, TSB, TSA, DA, CP, CS, RESET, OSC, VDD, VH, PGND, LGND, …, F+. Read backwards against the MR 780's row:
  filament (B–C), ground (D), ground (E), **VH ↔ F (0 V)**, VDD ↔ G (4.7 V), then the logic pins, and at the far
  end TSA (leave open) ↔ L (0.04 V) and TSB (tie to logic ground) ↔ M (ground). The two ends match; the middle
  does not (here the three data lines are H, J, K with line 4 on I between them). **F is the pin to investigate as
  the display-voltage pin**; not confirmed.
- The tube is 16 characters × 2 lines of 5 × 7 dots (front photo).
- The supply section has more than three diodes and three capacitors: DW1, an unlabelled glass diode, C10, C24,
  C25 and C26 sit there too (`2026-12-15-display-board-front-supply.webp`). How many multiplier stages it has is
  not known, so the overnight arithmetic ("14 V, 19 V on top of the 5 V") is a lower bound for a three-stage
  circuit, not a limit.

**What sinks line 4: the candidates, restated.** The Q11 readings (3.27 / 2.73 / 2.19 V: the microcontroller's side
one junction above line 4) put the sink on the display's side; the display board and flat unpowered show nothing.
(a) The tube's own RESET input, damaged (the LIGA wire was soldered to and later pulled off that very pin). (b) A
stage on the display board driven from line 4 whose supply is gone (the overnight hypothesis; no such transistor
has been found on joint I's trace). (c) The headphone path through Q6 and CN12. (d) A small part on that trace.
If nothing but the tube's pin hangs on joint I's trace, it is (a).

**Estimates, now as ranges (Claude's judgement).** Dark glass: the display board's supply section 35–45 %; the tube
25–35 %; the yellow AC not reaching the board with the plug seated 10–15 %; a part on line 4 outside the supply
section or the headphone path 10–15 %; main board or flat up to 5 %. Sound: unchanged in order, 20–30 % that no
fault is left without the interposer.

**Order of the next readings, revised.** (1) Sound with the original flat, no meter. (2) AC between Y1 and Y2 with
the plug seated. (3) DC with the 10-second rule: G, then **F**, then points 1–11. (4) Line 4 in standby, on, and
on with CN12 unplugged. (5) Unplugged: beeps from Y1, M and F to points 1–23; Ω from I to points 3–7 and to Q6's
legs. (6) Only if the sound is still faulty: CN5, CN3, CN4. The guide page (`history/diagnosis-guide-2.html`) carries the
10-second rule and the F reading since this morning.

A report for the owner, in Portuguese, with the photos: `report-2026-12-16-pt.pdf` (source
`report-2026-12-16-pt.html`; the two crops `2026-12-16-main-board-cn4-corner-before.jpg` / `-after.jpg` were added
for it).

### 2026-12-16, later: an outside review of the report (ChatGPT, pasted by the owner), and revision 3

Nothing measured. What the review changed, and one correction it did not ask for:

- **The display-voltage pin is not identified: F or L.** Revision 2 called F "likely" from the Futaba pin order.
  Against it, from the photos: seen from the back the supply section lies to the right of M, so C26 (47 µF 50 V),
  R20 and C27 sit at the **M / L end** of the row, where the Futaba's own example circuit puts the VH feed (a small
  series resistor and a capacitor to power ground); the filament end B–C is the far end. L reads 0.04 V, F 0 V; F
  does not beep with ground. The ML9204 also has two driver supplies (VSEG, VCOM); whether this tube brings them
  out on one pin is not known. What settles it, unplugged: beep from C26's two joints (points 1 and 2) to F and
  to L. **No voltage is to be applied to any pin before that**; the bench-supply test is the technician's, after
  tracing.
- **Line 4's current is abnormal for certain**: the ML9204 gives ±1 µA for RESET; here about 300 µA. Either the
  chip's input is damaged or another part on the display board loads the line. The board is investigated before
  the tube is condemned.
- **A, 4.7 V**: if it is the oscillator pin (on the Futaba, OSC has a resistor to VDD), a steady 4.7 V would mean
  the oscillator is stopped, as in reset. Speculation.
- **The supply is to be traced as a circuit** (a static diode test does not prove it works). Reading the copper
  from the back photo with the shadows lifted was tried and is not reliable. Left to beeps, unplugged: Y1, Y2 and
  M against points 1–23.
- **The review asked for a scope on the bus to see whether the microcontroller initialises the display. That is
  already known** from the Pico's captures after the incident (`interposer.md`, the install of 2026-12-14): a
  screen every 26 ms on the evening of 2026-12-14, the start-up frames on the morning of 2026-12-15. Not known:
  the levels at the tube's pins with the original flat, which is the scope's job.
- **Sound**: the checks never made are on the AMP PCB (output-stage rails, FH2/FH3 by beep, DC at the speaker
  outputs, relay contacts, signal at the power stage's input, headphone detection) and go to the technician.
  Three tests need no open chassis: DC on the speaker terminals before connecting speakers, the listening test
  with the original flat, and REC OUT into another input (tells whether the fault is before or after the volume).
  Also free: the rear NORMAL/SERVICE switch on NORMAL.
- **Powered readings by the owner are now optional** (the review advises leaving them all to a technician). The
  plan has four parts: A closed chassis, B unplugged with the display board in hand, C optional powered readings on
  the display board only, D the technician. The guide page and the report (revision 3, same file names) follow it.

### 2026-12-16, REC OUT carried its normal level while the sound fault was present (the owner, and the Oceano's log)

The owner: REC OUT works, since it triggered the music recognition (the Oceano box listens on REC OUT). The
Oceano's own journal (`groove-identity` on oceano-8c72, read only) dates it and gives the level:

| When (GMT) | What played | Identified | Signal level in the verify probes (rms) |
|---|---|---|---|
| 2026-12-14 12:50–13:10, before the install | cassette, Steve Winwood | yes | mean 0.026, peak 0.051 (26 probes) |
| 2026-12-14 23:13–23:40, interposer in, the night the faint sound was found (reported 23:30) | the same cassette, side 1 ("Hold On", "Time Is Running Out", "Midland Maniac") | yes, scores 0.91–0.97 | mean 0.028, peak 0.051 (67 probes) |
| 2026-12-15 07:30–08:10 | USB from the Oceano (a digital input) | nothing on the line input | noise floor only |

The identifications of 2026-12-15 18:06 onwards are the SP103, which the owner had put in the MR 780's place.

So on the night of the fault the analogue signal went in, through the selector and out of REC OUT at the same
level as before. **Inputs and selector are good; the sound fault, if it still exists without the interposer, is
downstream of the REC OUT tap**: volume, preamp, muting, power stage or relays. A faint residue at full volume is
what a mute held on lets through, which moves the mute and relay lines (`SYS_M` on CN3; `POP_M`, `HP_RELAY`,
`SP_RELAY`, `PROTECT` on CN4, the corner that seems to have smoked) to the top of the list. Whether the digital
inputs reach REC OUT on this amp is not known. Report at revision 3.1.

### 2026-12-16, the owner, amp reassembled with the original flat (no interposer): REC OUT loud and clear, headphones silent, relay clicks back

As the owner wrote it: REC OUT into a JDS Atom Amp 2 plays "loud and clear"; with headphones plugged into the
Magnat there is still no music; "but now I hear the relay clicks that were not there before".

- REC OUT good is now heard directly, not only logged: inputs and selector are good.
- The headphone output is still silent **without the interposer**. So "no sound fault left once the interposer
  is out" is ruled out for the headphones, with one reserve: the display is dark and no bridge is reading the
  bus, so the volume setting and the mute state are **not known** (on 2026-12-14/15 the bridge read the volume up
  to +06 dB with the same silence, so the fault was real then).
- The relay clicks: taken as the clicks on plugging and unplugging the headphones, which did not happen with the
  interposer in (no `PHONES`, speakers not cut). **To be confirmed by the owner.** If so, the headphone detection
  works again without the interposer, i.e. that part of the fault was the interposer's, and the detection reaches
  the main board through the flat.
- Not tested: the speakers.

Asked next: when exactly the relay clicks; the headphones with VOLUME ▲ held on the remote and MUTE tried both
ways (headphones off the ears); DC on the speaker terminals before any speaker is connected.

Confirmed by the owner the same day: **the relay clicks when the headphones go in and when they come out.** So,
with the original flat, the main board sees the headphone jack and switches the relay: the headphone detection
and the relay command work, and their failure on 2026-12-14/15 was the interposer's doing (which flat line the
detection uses is not known). What is still missing in the headphones is the audio itself, downstream of
REC OUT and upstream of the relay: volume, preamp, muting or power stage; the volume setting and mute state
are still unknown with the display dark. Worth checking with it: whether line 4 (joint I) reads differently with
the headphones in and out (2.19 V was read on a bench day when the headphones were in use; the guide page has
both rows).

The owner, same session: **the display is still dark** with the amp reassembled and the original flat. So removing
the interposer brought back the headphone detection and the relay, and nothing else: the dark glass and the
missing audio after REC OUT remain.

The owner, same session: VOLUME ▲ on the remote and MUTE on and off were already tried with the headphones in,
on the Bluetooth input: nothing changed ("unless the volume was very, very low"). Operating blind is hard: it took
a while to land on the Bluetooth input with no display. Taken as: **the headphone output is silent at any
volume without the interposer**, as on 2026-12-15 when the bridge read +06 dB. Which source fed the Atom on
REC OUT (an analogue input or Bluetooth) was not said.

### 2026-12-16, the owner: block 1 of the page (display board, amp unplugged)

Control, probes together on 200 Ω: 00.6. Whether the flat was seated during these readings was not said (the page
allowed it to stay).

| Test | Result |
|---|---|
| Beep, Y1 against points 1–23 | none |
| Beep, M (ground) against points 1–23 | **6, 8, 11, 12, 23** |
| Beep, F against points 1–11 | **1** (one joint of C26, the 47 µF 50 V) |
| Beep, L against points 1–11 | not reported |
| Beep, A against points 1–11 | none |
| 20k, joint I against points 3, 4, 5, 7 | "1" on all four |
| 20k, joint I against point 6 | 4.35 kΩ |
| Loupe on the tube row and the three upright resistors | "nothing abnormal", seen through a phone, not sharp |
| Joint I against Q6's legs | not done: the front of the board is not reachable now |

Measured: **F is tied to C26**. With F at 0 V on 2026-12-15 (amp on, G at 4.7 V in the same pass), the tube was
getting no display voltage on the pin its 50 V capacitor hangs on. That F is the display-voltage pin is still an
inference (C26's rating, and the Futaba order VDD–VH), but L's claim rested only on standing next to C26.

Measured: ground at 6 (one end of the glass zener), 8 (C24), 11 (DW1), 12 (D2), 23 (C22). Point 2, C26's other
joint, did **not** beep with ground: where it goes is open. With D2's anode on ground (the silk, and the diode test
of 2026-12-15) the section reads as a positive multiplier from ground (D2–D4, C21, C23 floating, C22 to ground as
the reservoir), then the 3-pin part with the glass zener as reference, C24 and DW1 to ground, then C26 and F.
Claude's reading of the beeps and the silk, not traced.

Measured: no numbered joint is directly on the yellow pair. What drives the section is still not known (a series
resistor or a capacitor outside the 23 joints would not beep).

**The 4.7 kΩ hypothesis of the overnight review is down as stated**: line 4 does not reach any leg of the 3-pin
part or the zener's far end under 20 kΩ. The 4.35 kΩ at point 6 is line 4 against ground, since point 6 is ground;
the page's rule marked it as confirming the hypothesis, which was wrong (the rule did not expect a ground joint
among 3–7; fixed). With the flat seated, 4.35 kΩ is in the family of the 6.98 kΩ read on 2026-12-14 through the main
board (opposite probe polarity). With the flat off it would contradict the "1" of 2026-12-15 (also opposite
polarity), which would point to a junction from ground to line 4 on the display board. Asked: flat on or off;
then, flat off, the diode position from M to I, H, J and K in both directions, to compare line 4's input with its
sister pins.

Added to the page's block 1: point 2 and F against M (20k); the diode comparison; a beep between each pair of
neighbouring tube joints (expected only B–C and D–E); 20k from Y1 to points 13–22. Block 2 now says what was
already read on 2026-12-15.

The owner, on the block 1 readings above: **the flat was seated at both ends.** So the 4.35 kΩ from joint I to
point 6 (ground) includes the main board (R150 to the standby rail and what hangs on it), like the 6.98 kΩ of
2026-12-14. It says nothing new about the display board, and the "1" of 2026-12-15 with the board alone stands.

The owner, same block: **L does not beep with any of points 1–11.** So L is not on C26, and its candidacy for the
display-voltage pin (which rested only on standing next to C26 on the board) is dropped: **F is the display-voltage
pin** by connection. Where C26's other joint (point 2) goes is still open: not ground by beep, not L.

### 2026-12-16, the owner: the rest of block 1 (flat off at the main board's end for the diode readings)

| Test | Result |
|---|---|
| 20k, M to point 2 (C26's other joint) | "0" |
| 20k, M to F (red on F) | climbs and ends at "1" |
| Diode position, red on M, black on I / H / J / K | .663 / .611 / .685 / .674 |
| Diode position, black on M, red on I / H / J / K | "1" on all four |
| Beep between neighbouring tube joints | only D–E (B and C are one double joint, so there is no B–C pair to test) |

- **No short on the display-voltage pin**: F to ground is a capacitor charging, then over 20 kΩ. With F tied to C26
  and at 0 V when powered, the voltage is not being delivered to the tube; the tube is not dragging it down.
- Point 2 reads 0 on the 20k range but did not beep in the M sweep. Either the beep was missed or a few tens of ohms
  sit between point 2 and ground (0.00 on 20k is anything under about 10 Ω, and the owner may have rounded). Asked
  again on the 200 Ω range. Either way C26 stands between F and ground, or nearly: the display voltage's reservoir.
- **Line 4's input on the tube looks like its sister inputs** with the board unpowered: the same protection-diode
  drop as the three data pins (.61 to .69), open the other way. No gross damage on that pin. It does not clear the
  pin: whatever draws 0.3 mA from line 4 does so only when powered, and neither the ohm range nor the diode
  position can show that. Left: something powered on the display board or the headphone path (Q6, CN12), or the
  tube's input misbehaving only with its 5 V present.
- No solder bridge between neighbouring joints of the tube row.

Still open in block 1: 20k from Y1 to points 13–22 (where the supply section gets its energy).

The owner sent a close-up of the row's left end, "between D and E" (`2026-12-16-vfd-row-joints-a-to-g-closeup.jpg`):
A, the double joint B–C, an empty hole, D, a small hole with an unsoldered tube pin, E and F side by side, another
small hole with a pin, G. No solder joins D to E: they beep because both are ground through the copper (each beeped
with cable 5's GND joint on 2026-12-15). The unsoldered pins in the small holes are there in the photo of 2026-11-17
too (`display-board-back-1.jpg`). E's and F's blobs sit very close; the readings say they are not joined (E–F did
not beep, F to ground climbs to "1"). Asked for one direct reading, E to F on 200 Ω, because F is the
display-voltage pin and E is ground.

The owner, closing block 1 (amp unplugged):

| Test | Result |
|---|---|
| 20k, Y1 against points 13–22 | "1" on all |
| 200 Ω, point 2 against M | unstable with black on M, "1" with red on M |
| 200 Ω, E against F | "1" |

- **E and F are not bridged**, read directly. Nothing shorts the display-voltage pin.
- **Point 2 is not ground** (the "0" on the 20k range was a transient or a slip): a reading that wanders one way
  and is open the other is a capacitor or a junction, not copper. So C26 hangs between F and a node that is not
  ground; "C26 is the reservoir between F and ground" (written above) is withdrawn. What that node is: not known.
- **None of the numbered joints takes energy from the yellow pair**, directly or through a resistor under 20 kΩ.
  The reading of D2–D4/C21–C23 as a multiplier off the 3.8 V AC loses its feed: a multiplier's pump capacitors
  would have one plate on the AC, and both plates of C21 and C23 are among the joints swept. What drives this
  section is open again: CN12's white pair, something on the flat, or a part outside the 23 joints.

Block 1 is complete. What it settled: F is the display-voltage pin and has no short and no bridge; L is out;
line 4 does not enter the 3-pin part; line 4's tube input looks like the data inputs unpowered. What it did not:
the source of the section's energy and the far side of C26. Next asked: sharp close-ups of the back (as the
owner's photo of the row), from the tube row to the supply section and CN12, to follow the copper by eye.

### 2026-12-16, the display supply read off the owner's original photos (Claude; traced, not measured)

The owner's originals (6240×4160, `IMG_2347`–`IMG_2351` on his Desktop: display board front and back, main board
top and bottom, AMP PCB) resolve the copper of the display board's back where the chat copies (2212 px at most) did
not. What follows is read from `IMG_2348` (back) and `IMG_2347` (front), checked against today's beeps.

Parts, from the front: the 3-pin part is a **2SC1627A** (marked `C1627A`, rank Y; an NPN, 80 V class, by memory of
its data, not looked up). Next to it the unnamed glass zener, C24 (22 µF), C10; R18 and R19 (larger, beige, the
bands look red-red-red); D3, D4, JP2; D2; C22, C23, C21 (left to right on the front); C26 (47 µF 50 V), R20, C27;
Q6 and CN12 further left.

Copper, from the back (medium confidence where not marked otherwise):

- A three-diode voltage multiplier. Node P: D2's cathode (13), C21+ (18), C23− (21), D3's anode (14). Node W:
  D3's cathode (15), D4's anode (17), C22+ (22). Node Q: D4's cathode (16), C23+ (20), the lower ends of R18 and
  R19. D2's anode (12) and C22− (23) are ground (beep). W's membership is the least sure.
- **Its input is C21's negative leg, joint 19 (good confidence).** A trace about 1 mm wide leaves joint 19, runs
  diagonally up past the mounting hole, then straight across the board **between the top and bottom joints of the
  three upright resistors of lines 1–3** (where the Pico's wires were soldered and later pulled off), and ends at
  the top joint of a wire jumper near the flat connector (the right-most of three jumpers; "P1"). The jumper's
  other joint ("P2") sits on a wide trace that runs to the flat connector, landing around pins 16–18 (pin pitch
  counted on the photo; ±1 pin), and also on towards the left of the board. Its origin is **not settled**.
  Picture: `2026-12-16-guide-display-supply-feed-trace.jpg`.
- The regulator after the multiplier (2SC1627A, zener to ground, C24, then R20/C26 to F) is inferred from the
  parts and the ground beeps; under the transistor's silk the copper cannot be read.

What it means. A multiplier needs an alternating voltage on its input capacitor. Measured today: joint 19 has no
continuity with Y1 (no beep; "1" on 20 k), and C21's legs read about 0 V DC with the amp on (2026-12-15). So either
the feed is not the yellow pair, or the path to joint 19 is open somewhere, which alone would leave C21–C23 and F
at 0 V. Candidates for the feed that fit the photo, none established: the filament's AC reaching P2 from the left
(then a break lies between P2 and 19); line 18 (ruled out as a DC-only feed by C21's leg at 0 V, unless the path is
open); line 17, which beeps as ground from the main board but is not continuous with joint 19 on the display board
(M sweep, flat seated). If line 17 were not a ground but a low-resistance AC feed (the AMP PCB's `ACC16.5V`?), the
interposer, which bonds lines 5, 17, 19 and 20 to its ground, would have shorted it: **a hypothesis to test, not a
finding.**

Tests asked (page, block 1, complement 5; unplugged, beep): 19–P1, P1–P2, 19–P2 (the path), P2–Y1, P2–G, P2–M
(the origin, flat loose), and P2–M again with the flat seated.

### 2026-12-16, the owner: complement 5, the traced feed (unplugged, beep, flat loose at the main board)

| Pair | Result |
|---|---|
| 19 – P1 | no |
| P1 – P2 | **beeps** |
| 19 – P2 | no |
| P2 – Y1 | no |
| P2 – G (5 V) | no |
| P2 – M (ground), flat loose | no |
| P2 – M, flat seated at both ends | no |

- The jumper is whole. **Joint 19 is not continuous with P1**, where the photo had the trace ending.
- P2's net is not the yellow pair, not line 18 and not ground, on its own or through the main board. So it is one of
  the flat's signal lines (around pin 16, an encoder contact by the table), which is no feed for a multiplier.
- Two readings, not yet told apart: (a) the trace from joint 19 is interrupted; (b) the photo was misread at its
  left end (a gap in the copper between the trace and P1's pad that the photo does not show), and the trace goes
  on somewhere else. P2 being a signal line favours (b): had the trace been meant to reach P1, an encoder line
  would be feeding the supply. **The trace's far end is therefore unknown again**; its run from joint 19 to under
  the three resistors is still the best-read part. The line-17/`ACC16.5V` idea written above has nothing left to
  stand on (P2 is not on line 17).
- Also read from the November front photo (`display-board-front-vfd.jpg`): the 3-pin part's designator is **Q1**.

Asked: a beep sweep from joint 19 over the tube row A–M, the six joints of the three resistors and the other two
jumpers (page, complement 6), and one close-up photo of the back around P1.

### 2026-12-16, the owner: complement 6, where the supply's input (joint 19) goes (unplugged, beep)

| One probe on joint 19, the other on | Result |
|---|---|
| Tube row, A to M | none |
| The six joints of the three upright resistors | none |
| The jumpers left of P1 | **both long jumpers beep** (the owner: "the two on the right in the photo, closer to each other than the ones on the left") |

- **The trace from joint 19 is whole**: it ends at the two long jumpers next to P1 (JP7 and JP8 by the front silk,
  J3 and J4 in `img/2026-12-16-guide-display-left-edge-joints.jpg`), not at P1 (JP6). The photo reading of the trace
  was off by one jumper at its left end; the "interrupted trace" reading of complement 5 is withdrawn.
- Which joints exactly beeped is the owner's description, not yet matched to the names in the new picture.
- Read from the photo (not measured): the long jumpers' lower joints sit at the top of the board's narrow leg
  (the one that carries the K2 to K4 buttons on the front), and traces run down that leg under the foam pad.
  Where the feed comes from past the jumpers is **unknown**.
- Board-edge joints on the back, matched to the front silk by position: 4 joints = CN11, 3 joints = CN9,
  3 joints in a row near the jumpers = CN10 (labelled R1–R4, S1–S3, T1–T3 in the picture).

Asked next (page, complement 7): joint 19 against the named jumper joints and the three small cables' joints,
J3b against ground on the 200 Ω range; then, powered, AC between joint 19 and ground (block 2).

### 2026-12-16, the owner: complement 7, and a correction to the entry above

| One probe on joint 19, the other on | Result |
|---|---|
| J1, J2, J3, J4, J3b, J4b, P1 (named in `img/2026-12-16-guide-display-left-edge-joints.jpg`) | **only P1 beeps** |
| The small cables' joints R1–R4, S1–S3, T1–T3 (CN11, CN9, CN10) | none |
| J3b against ground (M), 200 ohm range | "1" (open) |

- **Correction (Claude):** the complement 6 answer ("the two on the right in the photo, closer to each other than
  the ones on the left") meant the two joints of the right-hand, short jumper, P1 and P2, not the two long jumpers.
  The entry above read it wrongly. The long jumpers J3 and J4 (JP7, JP8) are **not** on joint 19's net, and the
  photo trace of the feed (joint 19 to P1) was right.
- That leaves one contradiction in the owner's own readings: 19–P1 and 19–P2 "no" in complement 5, "beeps" in
  complements 6 and 7. The later two were taken with clearer pictures; a repeat with a value on the 200 ohm range
  is asked.
- With 19 on P1/P2, the wide trace at P2 is the feed's way in, and the photo puts it at the flat connector around
  lines 16 to 18. Line 18 is the 5 V rail and P2 did not beep with G. Line 17 beeps as ground from the main board
  (November, against the chassis), yet joint 19 is not ground with the flat seated (M sweep). So either P2 is on
  another line, or line 17 was a low-resistance feed that is open now. The earlier sentence "the line-17 idea has
  nothing left to stand on" was a wrong inference from P2–M not beeping and is withdrawn; the idea is **untested**.

Asked next (page, complement 8, flat seated on the display and loose at the main board): 19–P2 with a value; the
free-end contact that beeps with G (line 18, as the counting reference); the free-end contact that beeps with P2;
which of contacts 15–20 beep with M.

### 2026-12-16, the owner: complement 8, which flat line feeds the display supply (unplugged)

Flat seated on the display board, loose at the main board; probes on the flat's free-end contacts.

| Reading | Result |
|---|---|
| Joint 19 – P2, 200 ohm range | **01.1** (probes together: 00.6) |
| G (5 V) against the free-end contacts | one contact beeps: line 18, the counting reference |
| P2 against the free-end contacts | **contact 17**, the neighbour of the one that beeps with G |
| M (ground) against contacts 15–20 | 18, 19 and 20 |

- **Measured: the multiplier's input (joint 19, C21's negative leg) is on flat line 17**, through P1, the jumper
  JP6 and P2. The 19–P1/19–P2 "no" of complement 5 is overruled by three later readings, one with a value.
- **Measured: line 17 is not ground on the display board** (contact 17 does not beep with M; joint 19 did not beep
  with M in the first sweep either).
- Contact 18 beeping with M does not fit G reading 4.7 V with the amp on (2026-12-15). A probe tip bridging
  contacts 18 and 19 at the flat's pitch would do it; G against M with a value is asked.
- Set against the log of 2026-11-07: from the main board side line 17 beeped with the chassis, continuously, and
  was written down as GND. A ground cannot pump a multiplier, so what beeped there is more likely a
  low-resistance source, such as a transformer winding with one end on ground (**inferred**). The AMP PCB's supply
  connector has a pin named `ACC16.5V` that reaches the main board on CN5; whether that pin is line 17 is **not
  measured**.
- The interposer rev 2.2 has lines 5, 17, 19 and 20 on its ground net (`interposer.md`, the nets table). With line
  17 a live feed, the board shorted it to ground whenever the amp was on. This is the first mechanism found that
  fits the smoke and the missing display voltage with no further assumption; **what it damaged is unknown**.
- Open: with the flat seated at both ends joint 19 did not beep with ground today, while line 17 beeped with the
  chassis in November. If both hold, the path opened somewhere between the winding and the flat.

Asked next (page, complement 9): joint 19 – M with the flat seated at both ends (value); G – M (value); CN8 leg 17
against the chassis; CN5's ACC pin against the chassis; ACC against CN8 leg 17. Then, powered, AC at joint 19.

### 2026-12-16, the owner: complement 9, first two readings (unplugged, 200 ohm range)

- Joint 19 – M with the flat seated at both ends: over range (typed "-1"). **Line 17, seen from the display through
  the seated flat, does not reach ground today**; on 2026-11-07 it beeped continuously with the chassis.
- G – M: "1" after the display wandered between 06 and 0: a capacitor charging, **no short on the 5 V rail**. The
  beep of contact 18 with M in complement 8 was the probe on two contacts, or that charge.
- The three main-board readings were not understood from the text. Replaced by two that use points he knows: CN5
  pin 10 (`ACC`, numbered in `img/2026-12-16-guide-main-connector-pins.jpg`) against the chassis, and the same pin
  against P2 with the flat seated at both ends.

### 2026-12-16, the owner: CN5's `ACC` pin and flat line 17 (unplugged)

- First try: CN5 pin 10 (`ACC`) against the chassis "1", against P2 "-1" (over range).
- Control: CN5 pins 4 and 5 (`DGND`) against the chassis beep, about 02.0 ohm. The probing through the housing works.
- Repeated: **P2 and CN5 pin 10 beep** (flat seated at both ends). The first "-1" was a missed contact.
- **Measured: flat line 17 is the `ACC16.5V` pin of CN5**, which comes from the AMP PCB's CN12. So the display
  supply's input is that feed, and interposer rev 2.2 held it on ground through its line 17 pad.
- Pin 10 against the chassis read "1" on the first try, when the pin 10 – P2 reading was a missed contact; it has to
  be repeated before it counts. Joint 19 against M with the flat seated read open the same day.
- Still unknown: whether `ACC16.5V` is present with the amp on, and where the path that made line 17 beep with the
  chassis on 2026-11-07 opened. The AMP PCB photo of 2026-12-15 shows a brownish patch on the mask at the
  `+12V`/`ACC16.5V` end of its CN12 (heat or light, not told apart).

- Repeated with good contact (2026-12-16): CN5 pin 10 (`ACC`) against the chassis = "1" (open), while pins 4 and 5 read 2.0 ohm. **The feed that read as ground on 2026-11-07 no longer has a low-resistance path to the chassis, seen from the main board's CN5**: the opening is on the source side (CN5 cable, AMP PCB or transformer winding), not on the main board, flat or display board.

- **Correction, same day:** the owner had pulled the CN5 cable off to reach the pins. With the cable off, pin 10 open against the chassis says nothing about the source, which is on the cable side. The conclusion in the entry above ("the opening is on the source side") is **withdrawn**. What stands: pin 10 – P2 beeps (line 17 is `ACC`), pins 4/5 reach the chassis without the cable. Whether the cable was seated during the joint 19 – M reading with the flat seated is not known. To repeat with the CN5 cable seated: joint 19 – M unpowered, then AC and DC at joint 19 with the amp on.

- With the CN5 cable and the flat seated (2026-12-16, unplugged): joint 19 – M = "1" (open). On 2026-11-07 line 17 beeped continuously with the chassis. Joint 19 to CN5 pin 10 is whole, so **the path that changed lies upstream of CN5 pin 10** (CN5 cable, AMP PCB, transformer winding). Powered AC/DC at joint 19 not yet taken.

- **Powered, amp fully on, CN5 cable and flat seated (2026-12-16): joint 19 against M reads 00.4 V AC and 00.4 V DC** (200 V ranges). The `ACC16.5V` feed is absent at the display supply's input. With joint 19 – CN5 pin 10 whole, the feed is missing at CN5: the fault is on the AMP PCB side (cable, AMP PCB, winding). This accounts for the dark display (F at 0 V, C21–C23 near 0 V on 2026-12-15).

### 2026-12-17, display-fix guide step 1 (the owner, unplugged, CN5 cable off, readings on its loose plug, 200 Ω)

| Reading | Display |
|---|---|
| Probes touching | 00.7 |
| Plug contact 4 – contact 5 (DGND pair) | 00.6 |
| Plug contact 10 (`ACC16.5V`) to ground, lowest of 4, 7 and chassis | 1 (over range) |

- 4–5 low confirms the count from the right end (counted from the other end they would be −12V and AGND, which do
  not join) and that the cable reaches the AMP PCB on those two wires.
- Contact 10 open fits the 0.4 V at joint 19: the break is in the ACC wire, CN12's contact, or the source on the AMP
  PCB / transformer. **To be confirmed**: the owner was not sure how to probe. Asked: 10 against 4, 7 and the
  chassis one by one with the probe tip on the contact's metal, then the lowest again on the 20k range.
- **Void, same day:** the owner had measured on CN5's pins on the main board, not on the loose plug. Repeated there:
  10 against 4, 7 and the chassis all "1". With the cable off, that is the main board's side, already known open to
  ground; it says nothing about the source. The 4–5 reading was on the board too, so it does not check the count
  on the plug. Step 1 is still owed, on the plug's contacts.
- **On the loose plug, same day (200 Ω):** contact 10 against 4, against 7 and against the chassis: all "1". So the
  `ACC16.5V` wire, seen from its loose end, has no path back to ground: the break is in that wire, CN12's contact,
  or on the AMP PCB / transformer side. Not yet confirmed on the plug itself: 4–5 low (the count) and a control
  pair showing the probes reach the metal; the 20k reading of 10 against the chassis. Next: step 2 of the guide
  (main board out).
- **Confirmed on the loose plug, same day:** 4–5 = 00.7 on 200 Ω (probes touching 00.7: the count and the probe
  contact are right); 10 against the chassis on 20k = "1". So no path under 20 kΩ: an open, not a low-value part in
  series. Step 1 is closed. Next: step 2 (main board out, BL3 discharge check), then step 3 (wire end to end, CN12
  `ACC16.5V` to ground).

### 2026-12-17, display-fix guide steps 2 and 3 (the owner, unplugged, main board out, CN5 end loose)

| Reading | Display |
|---|---|
| BL3 + to the far leg, V DC 200 | 0 |
| `ACC16.5V` wire, CN12 contact to loose plug contact 10, 200 Ω | 00.7 (probes touching 00.7) |
| CN12 `ACC16.5V` to ground, lowest of DGND, AGND, chassis, 200 Ω | 1 |

- **Measured: the cable's ACC wire is whole**, and the probe reached the CN12 contact (the same contact gave 00.7
  through the wire). So the CN12 "1" is real: **the break is before CN12**, on the AMP PCB or in the transformer
  (winding, its plug, or the board's track/part between the plug and CN12).
- Next: step 4 (transformer plugs out: 4a windings at the loose plugs, 4b CN12 `ACC16.5V` to the empty socket pins).
  Worth a look meanwhile: the brownish patch on the mask at CN12's `+12V`/`ACC16.5V` end seen on 2026-12-15.

### 2026-12-17, guide step 4a (the owner, unplugged, the three transformer plugs out)

- CN12 `ACC16.5V` against each of the 10 pins of the three empty transformer sockets (A: 3 pins, CN7, green plug;
  B: 2 pins, brown plug; C: 5 pins, blue plug; photo `history/display-fix-guide/sockets-top.jpg`), 200 Ω: **all "1"**.
  Whether the 20k pass was done is not said.
- Reading, with the CN12 contact proven by the cable's 00.7: the AMP PCB does not join `ACC16.5V` to any
  transformer pin under 200 Ω. Either the path is open on the board (track or a series part such as a fusible
  resistor), or the feed does not come from these three sockets. Not yet checked: the 20k pass, a control showing
  the probe reaches the socket pins (a `0` pin against CN12 DGND/AGND), and whether another connector feeds it.
- Same session: control, CN12 DGND (4) / AGND (7) against the sockets' `0` pins: low (the probe reaches the
  socket pins). CN12 `ACC16.5V` against the 10 pins on 20k: all "1". The owner asked how to be sure the probe was on
  CN12 contact 10; suggested repeating from the loose plug's contact 10 (cable proven whole at 00.7), which is easier
  to hold.
- **Confirmed (guide 4c), same session:** fixed probe on the loose plug's contact 10, held by hand. Before: to CN12
  `ACC16.5V` 01.7. The 10 socket pins: all "1". After, probe not moved: 01.7 again. So **`ACC16.5V` has no path under
  20 kΩ from CN12 to any pin of the three transformer sockets.** The break is on the AMP PCB (a track or a series
  part between CN12 and the winding's pin), unless the feed comes from a connector other than these three (not
  ruled out). Next: sharp close photos of the AMP PCB's top around CN12 and towards socket C, to find the series part.
- Photos of the AMP PCB's top, same evening (owner): nothing visibly burnt around CN12 or socket C. Socket C (5 pins,
  silk 0/AC/AC/0) feeds a small supply: bridge BL1 (2W06), diode D13, C12/C13 (104J100), white-bodied resistors R46,
  R47 and two more, EC7 (3300 µF 35 V). R84 (white body) sits by CN12. Hypothesis, from the photos only: `ACC16.5V`
  is taken from socket C's AC through a fusible resistor that opened. Next (guide 4d): fixed probe on the loose
  plug's contact 10, the other on every leg of R84, the four white resistors, D13 and BL1, noting which legs read low.
- Guide 4d, same evening (owner): top legs of R84 and of the four white resistors near socket C, both legs of D13,
  against the loose plug's contact 10 (ACC side) and against socket C's two AC pins: **all "1"** (owner: "unless I
  measured wrong"; no control taken on these legs). BL1 not measured (legs hidden under the body). So none of these
  parts sits between `ACC16.5V` and socket C's AC pins, as far as these readings go. The ACC path is not traceable
  from the top side: next is the AMP PCB's copper side (board out, photos), or a technician.
- Owner: all three sockets had plugs before 4a (socket C was in use; Claude's reading of a photo as "empty" was
  wrong). Choice put to the owner: take the AMP PCB out and photograph the copper side to trace CN12 `ACC16.5V`, or
  hand over to a technician.
- A "4e" (other plugs still seated, one with thick red wires) was added to the guide from a photo and withdrawn the
  same evening: the owner's wider photo shows those plugs were loose cable ends lying on the AMP PCB (the main board
  is out), not sockets on it. No socket on the AMP PCB was missed by 4a. Many wire jumpers on the top side: the
  board is most likely single-sided, copper underneath only.

### 2026-12-18, AMP PCB out (the owner)

- The owner took the AMP PCB out with both heatsinks attached, transistors left in place, and sent the top side and
  three photos of the copper side. Board: MR780_AMP, P/N 0021-0131-0003, KB-5150, single-sided (wire jumpers on top).
  Socket C's silk read sharp: 0, AC, AC, 0, AC. A second bridge, BL2, sits near CN6/C35 (not in 4d).
- From the photos: no broken or burnt tinned track seen. Thin tracks run under the black solder mask and cannot be
  followed by eye at this resolution. The probable CN12 row (10 pads) is upper left on the copper side (mirrored).
- Next (guide 5c): fixed probe on the loose plug's contact 10, find the ACC pad in the row by reading, then follow
  its track joint by joint until it reads "1".

### 2026-12-18, 5c result (the owner)

- Fixed probe on the loose plug's contact 10, 200 Ω. Probes shorted first read 3.4 (bad contact); reseated, back to 00.7.
- Plug contact 10 to CN12 ACC: 00.7. First two joints along the ACC track on the copper side: 00.6.
- The next point reads 1: the track ends at a pad with a standing-resistor footprint (circle silk), and the track
  carries on from the other pad. The owner thinks the part on top is R46.
- Inferred: R46 is open, probably a fusible resistor in the ACC16.5V feed that opened during the interposer short.
  This fits 4d (R46's top lead read 1 against ACC). Not yet measured leg to leg; value not yet read.
- R46 leg to leg from the copper side: 1 on 200 Ω, 20k and 2M. **R46 is open (measured).**
- R47, its sibling, leg to leg in circuit: about 01.8 on 200 Ω, unsteady (probes 00.7), so about 1 Ω.
  Inferred: R46 is the same low-value fusible resistor, about 1 Ω. Value and wattage not yet read from the body.
- Photo of R45, R46, R47 (top): grey bodies with dark bands, standing, next to BL1 (2W06). Under indoor light the
  bands read dark brown/black with a lighter last band: inferred brown-black-gold-gold = 1 Ω, matching R47's reading.
  Not certain from the photo. Size not yet measured. No crack or burn visible on R46's body.
- R45 leg to leg in circuit: 10.4, steady after re-checking the probes ("escala 20"; scale to confirm: 200 Ω would
  mean about 10 Ω, i.e. brown-black-black-gold). So R45 is not the same value as R47; R46's value stays unknown.
- Scale confirmed: 200 Ω. R45 is about 10 Ω (10.4 minus probes 0.7), matching brown-black-black-gold.
- Flash photos (white light): R45 reads brown-black-black-gold = 10 Ω, matching its 10 Ω reading. R46 shows the same
  band pattern (reddish-brown, black, black, gold from the free end) on a body darkened grey between the bands, unlike
  R45's clean white body. Inferred: R46 is 10 Ω, same part as R45, and overheated before it opened. Size and the
  short check after R46 are still to do.
- R45 body length, by tape in a photo (the owner's estimate): a little under 1 cm. Inferred: about 1 W fusible.
  Replacement for R46: fusible resistor 10 Ω, 5%, 1 W, axial, mounted standing like the original. Short check after
  R46 still to do.
- Short check after R46: R46's far pad to a 0 pin of the socket, 20k: 1 (no short). Same check on R45 and R47: 1.
- Guide: step 6 is now "Trocar o R46" (10 Ω, 5%, 1 W fusible). The owner asked whether R46 was the smoke seen on
  2026-12-14: its darkened coating fits one smoke event; whether it explains both, and the missing sound, is unknown.
- Correction: the grey-body look matches ordinary 1 W carbon film resistors (10.5 x 3.6 mm), so "fusible" was a
  guess from the look, not a fact. The owner found 1 W 10 Ω 5% carbon film (sourcing map, 10.5 x 3.6 mm): accepted as a
  like-for-like replacement; a flameproof/fusible 1 W 10 Ω would also do.
- 2026-12-18: R46 removed by the owner. Body length by caliper: 10.77 mm (1 W size, matches the 10.5 mm part
  ordered). Body discoloured brown-grey along its length. Out-of-circuit reading and pad photos still to come.
- R46 out of circuit, leg to leg: 1 (open), confirmed. Pads after removal: both intact and flat; the body pad
  (circle) has an open hole, the looped-lead pad's hole is closed with solder. Track to the oval pad intact.
  Replacement (10 Ω 1 W carbon film) arriving 2026-12-19.
- CN12 from the top (photos): housing, plug and wires clean, no melt or browning. Insulation test of the cable
  (ACC against the other nine, 20k) and the CN5 end still to do.
- The owner asked about R97 (grey 1 W type, bands red-red-black-gold = 22 Ω likely, darker smudge mid-body). It sits
  next to BL2, the bridge fed from CN6 (socket B, brown plug), between EC8 and the large reservoir caps: a different
  supply from ACC16.5V (BL1, socket C, R46). Leg-to-leg reading still to do.
- R97 leg to leg in circuit, 200 Ω: unstable between 00.8 and 02.0 (probes 00.7). Not open. The low reading means
  either a low value or a parallel path; the drift fits probe contact on old solder and/or the large reservoir caps
  nearby charging from the meter. Value not verifiable in circuit; no action.
- Cable insulation, with the cable still on CN12 (it is not removable there) and R46 out: loose plug ACC contact
  against each of the other nine, 20k: all 1. No leak between ACC and its neighbours in the cable, plug or CN12.
- Main board photos (owner): CN5 housing clean. Yellow glossy film around the base of the large electrolytic near
  R42 / Q8 / R117 (next to CN4 "TO AMP PCB": DGND, HP_RELAY, OH2, OH1, PROTECT, POP_M, SP_RELAY), spreading onto
  those SMD pads. Top of the cap not bulged. Unknown: glue/flux vs electrolyte leak. Asked for a toothpick test,
  smell, a side photo of the base and the cap's marking. If it is a leak, it sits on the relay/protect side, a
  candidate for the missing sound, not for the display.
- Resolved: toothpick test rubbery, and the "before" photo (2026-12-16-main-board-cn4-corner-before.jpg, taken
  before the interposer) already shows the same film around EC22 reaching R42/R117. It is the factory's glue, as
  noted on 2026-12-15. Not a leak, not heat.

### Photos of the display repair, 2026-12-17 and 18

All the owner's photos from these two days are kept in `docs/img/repair-2026-12/`, full size, named by date and
subject (no location data in any of them). 2026-12-17: the CN12 area, five top-side photos of the AMP PCB (sockets,
BL1 area), the R84 area, the AMP centre with the loose cable ends and a wider view, the tube board. 2026-12-18: the
AMP PCB top and three copper-side views, the R46 pads, R45/R46/R47 top and flash close-ups of the bands, R45 size,
the removed R46 on the caliper, the pads after removal, CN12 from the top, R97, and the main board's EC22 glue and
CN4/CN5 corner. Cropped copies used in the guide are in `docs/history/display-fix-guide/`.

## 2026-12-18: interposer rework on both rev 2.2 boards (bench, no power)

Guide: `docs/interposer-fix-guide/` (artifact "MR 780: consertar o interposer"). Meter on 200 Ω; probes shorted read 00.7
at first, 0.1 later the same day; through-paths read 1.2–1.5 against that (flat contacts and connector included).

- **Line 17 off the board GND, both boards.** J1 leg 17 and J2 leg 5 lifted, joined by an insulated wire, pads covered
  with electrical tape. Measured: J1 17 ↔ J2 5 through the wire low; 17 to J1 20 (GND) "1"; 17 to 16 and 18 "1";
  J2 5 to 4 and 6 "1"; J1 16 ↔ J2 6 and J1 18 ↔ J2 4 low. Measured again through a flat plugged into each connector.
  The first "all 1" readings were bad probe contact (flux on the legs).
- **U1 pin 16 off line 4, both boards.** Pin 16 lifted. The 100 nF is a 0.1 µF 50 V electrolytic (owner's kit), not
  a ceramic, and it sits about 4 cm from U1 on two wires (to pin 16 and pin 15) on both boards: the owner found
  soldering it at the pins too hard. On one board it rests near the LM75 under tape. Decoupling is weaker than
  designed; move it to U1 if writing glitches.
- **Line 18 to U1.** One board: a wire from TP9 around J2 to the capacitor/pin 16, **no 47 Ω yet** (the resistor the
  owner had was 47 kΩ, not usable; 47 Ω to be bought). That board's nine checks all as expected, twice: contact 4,
  17, 18 to 20 all "1"; 17 to J2 5 low; TP9 to 18 low; 18 to pin 16 low (will be ~47 with the resistor); pin 16 to
  pin 15 "1"; pin 16 to contact 4 "1"; TP9 to TP8 and TP10 "1". That is the finished board (the orange-wire U1 corner
  photographed with the blob by R49 is this same board; its checks passed). **The spare board lost U1 pin 16**: the
  leg broke off while being lifted. Without pin 16, U1 cannot be powered, and lines 1-3 pass only through U1, so the
  spare cannot be installed (display would be dark). Kept as a reserve; it needs a new 74HCT157 (SOIC-16) to be used.
- Not done: the 47 Ω, insulating the remaining bare ends (nail polish suggested), lines 5/19/20 measured on the amp,
  the full acceptance test (every line 4–21 end to end, every J1 leg to GND, neighbours).
- Photos of the rework, full size, in `docs/img/interposer-2026-12/` (no location data): `main-*` is the finished
  board, `spare-*` the one that lost U1 pin 16, `board-before-rework` the board as delivered.

## 2026-12-19 to 2026-12-21: R46 replaced, the display supply is back, line 4 still low

Written on `main` on 2026-12-21. The notes of 2026-12-19 were first written on the branch `mr780-interposer-mount`
(commit 64a6b0b); the review is copied just below.

### 2026-12-19: review before soldering R46 (nothing measured)

The owner remembered the smoke as coming from under a board on the right side of the amp, and asked whether
anything else could be wrong. Checked against the 2026-12-14 session:

- **Smoke 1** (18:52, on pressing ON): the owner smelled it near CN8. Fits the burnt flat conductor (line 17) and R46.
  At 21:21–21:25 the amp ran several minutes with the interposer still tying line 17 to ground and nothing smoked,
  so R46 had most likely already opened in smoke 1 (inferred).
- **Smoke 2** (21:42, TP8–TP9 wire, line 18 to line 4): the owner pointed at the main board's corner in the zoom photo
  sent at 21:48, kept as `img/2026-12-14-main-board-second-smoke-corner.jpg` (whole board:
  `img/2026-12-14-main-board-after-second-smoke.jpg`, rear panel at the top). Seen from the amp's front that corner is
  on the right: U200, L200, D200, EC200, CN5, U27–U29 beside CN5's ±12 V pins, EC15–EC20, a TO-220 regulator on the
  board edge, and R138. (Found on 2026-12-21: the part that burnt was **Q20**, left of CN4, on line 4.)
- R46 sits on the AMP PCB by BL1, left of centre seen from the front (inferred from the photos). So the owner's
  "right side" memory points at smoke 2, not at R46.
- An independent review (fresh agent, raw facts only) agreed on R138, the regulator and U27–U29 as candidates, and
  proposed CN5's ±12 V pins to AGND both ways.

### 2026-12-19 (the owner, unplugged)

- Heatsink thermistors on the AMP PCB: right 0.94 kΩ, left (RT1) 0.92 kΩ on the bare leg (a first "1" was the leg's
  sleeve). Both fine.
- Guide step 6b, the corner of the second smoke: R138 leg to leg 10.4 on 200 Ω (not open); it sits on CN5 pin 9
  (`+12V`). CN5 `+12V` (9) and `−12V` (6) against AGND (7), 20k, both directions: all "1". Nothing seen or smelt.
  The cause of the second smoke is still **not known**.

### 2026-12-19/20, interposer rework (board on the bench, not installed)

- 47 Ω fitted (yellow-violet-black-gold, read 46.9). TP9's pad lifted (TP9 to contact 18 = "1"), so the resistor
  hangs from D1's anode end (the end towards C3; that end to contact 18 = 01.0). Chain: D1 anode, orange wire, 47 Ω,
  yellow wire looped over J1, capacitor node, orange wire under tape, U1 pin 16. The 0.1 µF electrolytic's polarity
  was checked by eye at assembly (owner), not verifiable by meter.
- With the display board on J2, at the J1 flat's free end: 17–20 "1" (200 Ω), 4–20 about 10.06 kΩ, 18–4 "1".
- Acceptance anchors (guide `interposer-fix-guide`, step 5.1): J1 flat position 18 beeps with D1's end; on the J2
  flat it is **position 4** that beeps with D1 and position 3 with GND (J2 is reversed: pad k carries line 22 − k).
  J1 4 to J2 18 low, J1 4 to J2 4 "1". Steps 5.2 to 5.4 (every line) not reported yet.
- Left to do on the board: trim and insulate the wire tip under D1, tape the yellow loop, insulate bare ends.

### 2026-12-21, R46 replaced (the owner)

- New part: 10 Ω (brown-black-black-gold), read 10.4, body 10.4 mm (the original 10.77 mm): 1 W class.
- After soldering, legs cut, joints smooth, clearance to the neighbour confirmed by eye: joint A to joint B 10.4;
  loose plug contact 10 to joint A 10.6, to joint B 00.8 (leads 00.7). Photos `img/repair-2026-12/2026-12-21-r46-*`.

### 2026-12-21, bare main board, flat in CN8 (interposer guide step 5.5; all cables off, 200 Ω)

- Counted from the flat's printed "1": the 17th contact beeps with CN5 pin 10 (`ACC`). 19 to CN5 pin 4 (DGND) 00.8;
  20 to pin 4 00.8; 19 to 20 01.1; 17 to pin 4 "1".
- **Contact 5: "1" to CN5 pin 4, to pin 7 (AGND), to contact 19 and to every pin of the "TO SMPS PCB" connector.**
  The flat table's "5 = GND (beep)" of November does not hold on the bare main board. Why it beeped with the chassis
  then is not known. Readings taken the same day on the display board's side were on the wrong contacts and are
  withdrawn. Line 5 on the display board is **not measured**. The interposer bonds line 5 to its ground: it stays
  out until line 5 is understood.

### 2026-12-21, amp reassembled, first power-up after the repair

- Unplugged, CN5 cable off, original flat and display seated: CN5 pin 10 to chassis "1"; control pins 4–5 00.7; pin
  10 to pin 4 "1". No short on ACC.
- Powered, no speakers or headphones: red standby LED, a click at power-on, a second click about 30 s later, valves
  lit, no smell or noise. **The display stayed dark.**
- Loose CN5 plug, contact 10 to contacts 4 and 7 with the transformer plugs seated: "1". Not informative: on
  2026-12-18 R46's far pad read "1" to a `0` pin, and where R46 leads after that was never traced. (Claude had given
  "low" as the expected value; wrong, and guide step 7 was corrected.)
- **Powered, fully on: joint 19 against M reads 14 V AC, 0 V DC** (200 V ranges; 00.4 / 00.4 on 2026-12-16).
  `ACC16.5V` is an AC feed and it is back.
- Powered, 200 V DC against M, display supply section: point 22 **34.5**, point 20 **50.8**, point 1 (C26, tied to
  the tube's pin F) **35.5**. The display voltage reaches the tube. Filament glow not seen (not expected to show).
- **Line 4 (joint I) against M, fully on: 2.19 V**, read four times that afternoon (2.19, 2.19, 2.19, 2.18); H 3.15.
  The hypothesis that line 4 was low because the supply section was dead is down.
- With the white pair unplugged at the headphone board: joint I 2.19 V, display dark. The CN12 path is not the sink.
- Flat off CN8: the amp does not leave standby (the ON/STBY key reaches the main board through the flat). Q11 leg 2
  0.09 V, leg 1 0.10 V: standby values, no use. With the flat seated and the CN5 cable off the owner had read leg 2
  at 3.27/3.28 V. A powered test of line 4 with the display disconnected is therefore not possible as tried. (Claude
  then suggested tape over flat contact 4; the owner refused it, rightly. Not to be proposed again.)
- Unplugged, flat off CN8, 20k, tube row against M: black on M, red on H / I / J / K: "1" on all four; red on M,
  black on H / I / J / K: 9.68 / 10.11 / 10.42 / 10.44. Pin I looks like its sister inputs.
- Unplugged, 20k, joint I to the three back joints of Q6 (a, b, c in `history/display-fix-guide/q6-back.jpg`; that these
  are Q6 is read from the photos): a "1", **b 17.67 kΩ**, c "1".
- Powered, fully on, 20 V DC against M: Q6 a 0, **b 1.99**, c 0.12 (joint I 2.18 in the same pass). Across 17.67 kΩ
  that is about 0.01 mA: the Q6 branch does not hold line 4 down. R150 alone feeds 0.26 mA into the line.

### Where it stands, 2026-12-21 evening

- Repaired and measured: R46, the ACC feed, the display board's supply (35.5 V on F).
- Open: **what draws about 0.3 mA from line 4 when powered.** Cleared: the main board's pull-up and microcontroller
  side (readings of 2026-12-15), the headphone path, the Q6 branch, the display supply. Claude's estimate, by
  elimination, nothing measured on it: the tube's own pin I (RESET) conducting only when powered 60–75 %; another
  branch on line 4's trace on the display board 10–20 %; main board (Q11's drain, CN8) or flat 5–15 %.
- Not yet tried: whether the amp comes back on by itself after a mains cut (it would allow reading Q11 with the flat
  off); a sweep from joint I for further branches; the four joints of the remote receiver's cable against their
  neighbours (open since November; exposed copper and rough solder there, already present on 2026-12-15).
- Sound fault (headphones silent, speakers faint, REC OUT fine) and the second smoke: not worked on. DC at the
  speaker terminals has still not been measured: do it before any speaker or headphone is connected.
- Amp left assembled, original flat, interposer out. Guides: `display-fix-guide` (steps 7 to 11 hold today's
  readings; step 10 is marked invalid), `interposer-fix-guide`, `reassembly-photos` (new). All uncommitted on `main`.

### 2026-12-21, later: line 4's sink is on the main board's side (the owner)

This withdraws the estimate above that put the tube's pin I first.

Unplugged (points in `history/display-fix-guide/joint-i-parts.jpg`; leads 01.0 on 200 Ω):

- 20k, flat off CN8: I–H **17.5** both ways; I–G **9.72**; H–G **7.89** (they add up: I and H each have a resistor
  to the 5 V on G). I to J, K, L, M: "1".
- 200 Ω: I to the unsoldered tube pins on either side: "1" (contact not proven, see the note on flux below).
- 200 Ω: I to points 2, 3, 4: 01.0, 01.0, 00.9 (one node). I to 5: **32.6**. M to points 1 and 6: 01.1. So line 4
  reaches I through a resistor of about 32 Ω (3–5), and two capacitors (1–2 and 4–6) stand from I to ground.
- Inferred from the traces: H is not a data line; the three upright resistors go to J, K and L.

Powered, fully on, flat in CN8, 200 mV DC range, across that 32 Ω resistor: red on 5, black on I **−08.3**; leads
swapped **+08.3**. So about **0.26 mA flows from the display board to the main board**, which is what the 9.72 kΩ to
5 V gives with I at 2.19 V. **Whatever holds line 4 low is on the main board's side of point 5** (main board, CN8 or
flat); the tube and the two capacitors are not the sink. With R150's 0.26 mA the total is 0.5 to 0.65 mA.

Headphone board, unplugged, 20k: R6 and R7 (1 kΩ) read 0.9-something each with the probes on the leg tips; the "1"
read on the solder was contact (flux film) or a bad joint, not told apart. Neither resistor is open.

Unplugged, flat off CN8, 20k, lone legs to ground (`history/display-fix-guide/q11-sisters.jpg`), all still climbing when the
probe moved on: Q11 10 to 13.60, Q13 13 to 14.11, Q14 13.3 to 14.00, Q12 11.12 to 13.00. Q15 steady at 5.6 (a
different stage, not a sister). **Unpowered, line 4 on the main board looks like its three sisters**: no leak there
that an ohmmeter can see.

Hypothesis (Claude, not measured): line 4 is not a steady 2.19 V but is **pulsed** by the microcontroller, and the
meter shows the average. It would explain Q11's odd voltages (microcontroller side 2.73 above line 4's 2.19, which a
steady sink through Q11 cannot give) and why nothing shows unpowered. Alternative: a leak at CN8 with the flat
seated, or one that needs voltage. Next: AC volts on joint I, with G as the control.

Powered, fully on, 200 V AC range, black on M: I 03.9, G 09.5; leads swapped 0. **Not informative** (Claude's test was
wrong): on this meter the AC range shows about twice a steady DC voltage, so it cannot tell pulses from a steady level.

Powered, 20 V DC, joint I against M: **standby 0.15 V** (0.02 on 2026-11-18). On power-up it goes straight to
**2.19–2.20 V** and stays there through the countdown and the last click; it never reaches 4.7. So the line is wrong
in both states: not pulled as low in standby, not released high when on. Next: Q11 legs 1 and 3 in standby and on.

Powered, 20 V DC, Q11: standby leg 1 **0.14**, leg 3 **0.74** (0.75); fully on leg 1 **2.19**, leg 3 **2.74**. With leg 2
from before (standby 0.09, flat off; on 3.27):

| | leg 1 | leg 2 | leg 3 |
|---|---|---|---|
| Standby | 0.14 | 0.09 | 0.74 |
| On | 2.19 | 3.27 | 2.74 |

Reading (Claude, inferred): **Q11 is an NPN, not a MOSFET** (its sisters are marked 1P, the usual MMBT2222A code): leg 1
collector = line 4, leg 2 emitter = microcontroller, leg 3 base through R147 (4.7 k). Standby is a normal saturated
transistor. On, the microcontroller's side is properly high (3.27), so Q11 should be off, and the 0.55 V from leg 3 to
leg 1 is the base-collector junction feeding line 4 because line 4 is too low. So Q11 and the microcontroller behave
normally, and the pulse hypothesis above is dropped (leg 2 would average well under 3.27). **The sink is something else
on line 4's copper on the main board.** Next: unplugged, flat off, Q11 leg 1 to Q15's three legs.

Unplugged, 20k, Q11 leg 1 to Q15: lone leg 16.9 climbing, leg 3 side 19.35 climbing, leg 2 side 15 to 17 climbing.
No direct link: Q15 is not on line 4. Q11 is marked 1P like its sisters (owner's close-up; also legible in
`img/main-board-before-bridge.jpg`). **Q13's black, rough top is not new**: `img/main-board-before-bridge-2.jpg`, from
before the interposer, shows the same dark patch with a grey rim. Next: clean CN8, Q11 and R150 with isopropyl
alcohol, then joint I again.

The −8.3 mV reading leaves everything from point 5 towards the main board as a suspect, so the display board's own flat
connector and the flat count too. Display board out of the amp (owner's close-ups, unplugged): connector pins 1 to 11
separate, no bridge. CN11 (the remote receiver's cable): a thin metal-looking sliver lies between the IR joint (line 21)
and the 5 V joint (line 18), with bare copper around them. Not on line 4. CN11's neighbours on 200 Ω, board
out: 1–2, 2–3 and 3–4 all "1" (no short). A sharper photo suggests the "sliver" is the scraped edge of
the 5 V trace itself (inferred), not a loose piece. 200 Ω, leads together 01.7: pin 2's solder to itself and along that
edge about 01.7; anywhere further out, nothing, including the bare spot towards the board's edge as far as the owner
could tell (the spot was hard to identify). Being cleaned with isopropyl alcohol; joint I not read again yet.

Display board out, flat off, 20k: point 5 to pin 3 "1", point 5 to pin 5 "1". Side-lit photos: line 4's trace can be
followed from pin 4 to point 5, the resistor and joint I, with no break or bridge seen. Bumpy surface under connector
pins 12 to 18 (flux or lifted lacquer, not known), not on line 4.

Flat out at both ends: the owner calls the flats perfect (no figures given; by eye or by meter not said). In the
photos of two ends the 21 contacts are whole and separate, no crease or burn. The "1" printed on the flat is the end of
"VW-1", not a mark for contact 1: count from the edge on the side of CN8's "1" on the main board, away from Q11.
Then flat in CN8 only, 20k, free end, counted from both edges because the owner was not sure which is 1:

| Counted from | 3 to 4 | 4 to 5 |
|---|---|---|
| one edge | 19.32 | 16, then "1" |
| the other edge | 1.2, climbing past 2 | 13.5, climbing |

Inferred: the first edge is contact 1. 19.32 is what two 10 kΩ pull-ups in series give (lines 3 and 4), and line 5 was
already open on the bare main board. From the other edge the contacts are 19, 18 and 17: ground to the 5 V line with
its capacitors charging. **So no leak from line 4 to its neighbours through CN8 and the flat, unpowered.** Next:
reassemble clean and dry, no speakers or headphones, power on, joint I against M.

Display board, unplugged: Q6's joint c beeps with the resistor joint beside it. Normal as far as the photos show: one
trace outline runs around both, with no gap between them.

Reassembled after the cleaning, original flat, powered, fully on: **joint I against M still 2.19 V.**

Same power-up: **the headphones play again** (silent since 2026-12-16). What cured it is not known: the display board and
its cables were taken out, cleaned and reseated, nothing was replaced. DC at the speaker terminals,
20 V range: **00.01 on one channel, 00.02 on the other** (the second typed "0002"). Normal. Sound on speakers not confirmed.

Powered, fully on, 20 V DC, black on ground, lone legs (`history/display-fix-guide/q11-sisters.jpg`): **Q11 2.19, Q13 4.04,
Q14 0.39, Q12 3.66.** The three data lines are right (calculated from `protocol.md`, 4.8 V swing, 6.25 ms of screen in
each 26 ms): chip select high 76 % of the time gives 3.66 (Q12); the clock, resting at 1, about 4.0 (Q13); the data,
resting at 0, a few tenths of a volt (Q14). So the microcontroller is sending screens and only line 4 is wrong. (Claude
had asked for 3.6 to 4.6 on all three; wrong for the data line.) Next: unplugged, flat off, diode position, same legs.

Unplugged, flat off CN8, diode position, the same lone legs:

| | Q11 (line 4) | Q13 | Q14 | Q12 |
|---|---|---|---|---|
| black on ground, red on the leg | "1" | "1" | "1" | "1" |
| **red on ground, black on the leg** | **0.505, repeated .474** | "1" | "1" | "1" |

**First difference between line 4 and its sisters with the amp unplugged.** Something with a junction to ground hangs on
line 4 on the main board. (With the display connected all four would read about .66, so the flat was off.) Not known:
which part, and whether it was there by design or is damage. Q11 alone cannot be the sink, its other legs being at higher
voltages. Next: continuity from Q11's lone leg to the legs of U15 and U17.

Continuity from Q11's lone leg, same state (control: R150's near end beeps): **none of U15's 16 legs; none of U17's legs on
its four sides, by beep or by a low figure.** So line 4 does not reach the shift register or the microcontroller other
than through Q11. Next: the pins of the board's cable connectors (another board may share line 4).

Same state, Q11's lone leg to the wires of CN10, CN3, CN4 and CN7 through the plugs' openings: no beep. The screen was not
watched, and contact with the crimps was not proven, so this makes a direct link unlikely, not excluded. Next: main
board out, side-lit photos of its underside, to follow line 4's copper and look at CN8's joints.

The photos of 2026-12-15 (`img/2026-12-15-main-board-bottom*.jpg`) already show the underside: only resistors and
capacitors there, CN8's joints separate, no heat mark at that resolution. So the board stays in. Same state, Q11's lone
leg to Q19, U3, Q15, Q14, Q13 and Q12: no beep. Next: diode position again, all the main board's cables unplugged at once,
to tell this board from the others.

Diode position, red on ground, black on Q11's lone leg: PHONO GROUND .471 (repeat); the USB socket's metal .465 (200 ohm from
there to PHONO GROUND: 01.4; earlier "1" readings on the USB, RCA and antenna metal were poor contact or not proven).
**With the six cables CN10, CN3, CN4, CN2, CN7 and CN5 unplugged and the flat off: still .464.** So the junction to ground is
on the main board itself; the other boards and the display are out. Next: the same reading on Q11's other legs.

Same state, red on the USB metal: Q11's leg by R142 .985, the other "1": both higher than the lone leg, so the junction is
not reached through Q11. Beep from the lone leg: U200's five legs and tab none (screen "1"); Q9 none; Q7 and Q8 none, but
contact not certain (factory glue over Q8). The flat was then found seated in CN8, so it was taken out of CN8 and the
reading repeated: **.467**. The junction is on the main board. Working hypothesis (Claude, not measured): a transistor
with its drain or collector on line 4, leaking to ground when powered. Next: the transistors not swept yet.

**Found: Q11's lone leg beeps with Q20's lone leg** (Q20: small transistor left of CN4, beside Q18 and R19). Line 4 has a
second branch on the main board, ending at Q20. Whether Q20 is damaged or is being driven on is not known. Next: its
other two legs.

Unplugged, six cables and flat off. Q20's upper right leg beeps with the USB metal (screen 0.23 as given): ground. Its lower
right leg reads 108 there. **200 ohm between those two legs: 86.2, and 86.5 with the probes swapped** (one "1" in between, a
missed contact). R19 beside it is marked 473 (47 k; `img/repair-2026-12/2026-12-18-main-cn4-cn5-area.jpg`). About 86 ohm
both ways between control leg and ground is not a healthy junction: **Q20 very likely damaged** (inferred; the alternative is
something conducting between those pads or on the control net). Control: Q18's same
two legs read "1" both ways.

**Seen: Q20's body is burnt and cracked** (`img/repair-2026-12/2026-12-21-main-q20-burnt-1.jpg`, `-2.jpg`), its lone leg's
joint browned. In the photos from before the interposer (`img/main-board-before-bridge*.jpg`) it looks whole at that
resolution. Inferred, not measured: an NPN with its emitter on ground that pulls line 4 low; Q18 (marked 2A, the usual
MMBT3906 PNP code) drives it through R11 (10 k), R19 (47 k) is its pull-down. The jumper of 2026-12-14 put the standby 5 V
on line 4 while this stage held it low, which would burn exactly this part: the likely source of that
smoke, which was the second one. The first (interposer in, line 17 on ground) fits R46 and the flat's burnt conductor. Q20's own marking is not legible; a likely replacement is MMBT2222A in SOT-23 (code 1P, as Q11 to
Q15), to be confirmed before buying. 
**Q20 removed** by the owner (soldering iron, amp unplugged): `img/repair-2026-12/2026-12-21-main-q20-removed.jpg`. The three
pads look present and separate, with flux residue; some copper is bare where line 4's trace meets its pad. 

**With Q20 off, diode position, red on the USB metal, black on Q11's lone leg: "1"** (.46 to .47 before), the same as its three
sisters. The junction on line 4 was Q20. Then the six cables and the flat went back.

**Powered: the display works again and the sound works (the owner).** Repair so far: R46 replaced, Q20 removed and not
replaced. Not measured: joint I after the repair (4.7 V expected). Open: Q20's exact job (inferred: pulls line 4 low, in
parallel with Q11), its replacement, sound on loudspeakers (which output the owner heard was not
said). The interposer stays out: its rev 2.2 powers U1 from line 4.

Photos of EC22/Q8 and CN8 the same evening: the yellow film and the line across Q8 are in the photo from before the
interposer too (factory glue); CN8 shows no burn or bent contact that the photo can resolve.
