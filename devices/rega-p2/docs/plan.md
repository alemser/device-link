# Plan

Each figure is **measured** on the turntable, **photo** (read off the owner's photos of 2026-12-29, `images/`, within
about 3 mm), from a **maker** or seller, **calculated**, **assumed** or **not known**. So far only the gap under the
platter was measured.

## Safety

- **Nothing touches the arm while a record plays**, nor the audio cables. The arm is lifted only on its own cue, and
  pushed only while lifted.
- **No magnet near the arm**: it would change the bias and the tracking force, and the counterweight is steel.
- Everything stays clear of the platter, the belt and the arm's whole travel, the lift included. Checked by hand with
  the motor off and the stylus guard on.
- Only removable fixing, tried first where it does not show: the walnut finish may mark.
- The motors move slowly, and are switched off once they arrive: still, they make no noise and no vibration. A weak
  spring limits how hard the arm can be pushed. The arm's own damped cue lowers the stylus, never a motor. A press on a button, or the arm taken by hand, stops
  everything with the arm lifted.
- The arm rest's clip stays open while the turntable is worked from the app. Closed by hand to carry it.
- The Pico and the motors have their own 5 V supply. Nothing is joined to the turntable's 24 V AC or to its ground.

## Wi-Fi and the phono signal

Several Wi-Fi devices already work near this turntable with no interference heard (the owner, 2026-12-29), so there is
no noise test. The Pico goes behind the turntable, not on the plinth, within its left quarter (the owner, 2026-12-29).

## Sizes

| What | Figure | How |
|---|---|---|
| Gap between plinth and platter | 14 mm | Measured |
| Arm: pivot to spindle, effective length | 222 mm, 236.5 mm | Maker (Rega, RB220) |
| Arm's angle from its rest: lead-in, end of an LP | 28°, 50° | Calculated, 146 and 60 mm of radius |
| Pivot from the plinth's right and back edges | 52 mm, 87 mm | Photo |
| Counterweight | 37.6 mm across, steel (retailers); 19 mm thick, from 23 to 42 mm behind the pivot, its underside at 22 mm | Photo |
| Arm's base | Pillar 30 mm across and 28 mm high; three lobes reach about 22 mm from the pivot | Photo |
| Cue lever, the grooved silver rod | Turns on a left-to-right axis 31 mm ahead of the pivot and 10 mm up; leans out and back, its tip at 34 mm to the right and 33 mm up | Photo; the axis's direction is inferred |
| The cue lever's travel | About 115°: lying forward is down, up and back is lifted | Photos of 2026-12-29, `cue-lever-down` and `cue-lever-up` |
| What it does at the top | It **catches and holds the arm up**. Short of the top it goes down by itself, slowly | The owner, on the turntable, 2026-12-29 |
| Leaving the catch | Pushed from about 32° behind the vertical to about 16°, it goes on by itself: some 6 s to about 60° ahead of the vertical, where it stops. It lies flat only when pushed there | The owner's video, 2026-12-29, within a few degrees |
| How hard it is to pull | "Some resistance, not much" by hand. More than 5 g: a stylus scale went past its range. About 15 g is a guess, **not measured** | The owner, 2026-12-29 |
| Slit under the closed lid | None; the lid comes off easily and can rest on thin wires without forcing anything | The owner, 2026-12-29 |

The counterweight's place changes with the cartridge and the tracking force.

## The motor: a smart plug

The Rega's supply goes into a **Shelly Plus Plug UK** (type G; not the "Plug S Gen3", which has the European plug), and
the Rega's own switch stays on. It has an official local HTTP API (`/rpc/Switch.Set?id=0&on=true`,
`/rpc/Switch.GetStatus?id=0`), so the Pico asks it over the home Wi-Fi, no cloud.

- Set to come back **off** after a power cut.
- The motor is cut only with the arm on its rest: the plug stops the platter, not the stylus.
- It has Wi-Fi of its own: kept away from the arm and the phono cables. Its relay may click in the sound.
- Whether it measures the supply's few watts well enough to tell the Rega's switch is **not known**.

## Working the arm

The owner turned down the first design on 2026-12-29 (two boxes ahead of the arm and a printed lever over the wood):
what is added must be **delicate and discreet**. The look of the design below is approved (the owner, 2026-12-29). It is drawn and
calculated; nothing is printed, and none of it has been tried on the turntable.

**One low black piece behind the arm**, about 65 × 77 mm: 13 mm high under the counterweight, 20 mm at the back.
It follows the arm's round base, and from the front the arm hides most of it. Out of it come only black steel wires:

| Wire | Does |
|---|---|
| Finger A, left of the counterweight | Pushes its side, with the arm lifted, from the rest to the lead-in, or on to a later track |
| Finger B, right of it | Pushes it out: to an earlier track, or home at the end |
| The pull, 1 mm, to the cue lever | Pulls it back to its catch, and knocks it off the catch to lower the arm |

- **One geared stepper works both fingers.** It turns a small drum; a thread goes from it to a pulley on each finger's
  shaft, wound opposite ways. Turned one way it pulls finger A, the other way finger B. In the middle a light return
  spring holds each finger against its stop, clear of the counterweight through the arm's whole travel, so by hand the
  turntable works as before.
- **A weak extension spring in each thread**, wound with a preload, limits the force: closed while the finger carries
  the arm, it opens when something holds it.
- A stepper does not know where it is when it wakes: a small switch at the drum tells it the middle.
- Each finger is one bent 1.5 mm wire, with a silicone sleeve where it touches.
- **A servo works the cue lever**, through a small black clip on its slim part that comes off without a mark. The
  clip has a peg, because with the lever lying forward a wire on the lever itself would pull along it and not turn it.
  The wire ends in a slot as long as the peg's travel. Pulled, it takes
  the lever to its catch, and the servo's signal is cut: the catch holds the arm. Pushed past its parked place, the
  slot's other end knocks the lever about 2 mm off the catch, and the arm goes down on its own damping. Parked, the
  lever is free by hand.
- A thin flat cable leaves over the back edge; the closed lid rests on it (the owner, 2026-12-29).

Calculated by `model/linkage.py`, on the sizes above:

| What | Figure |
|---|---|
| Where finger A can take the arm, and finger B | From the rest to 50°; from 50° to the rest |
| The nearest a parked finger comes to the counterweight, whole travel | 2.3 mm |
| Where the fingers touch the counterweight, from the pivot | 25 to 41 mm |
| At the stylus, over the record, for one full step of the motor | Finger A 0.33 to 0.42 mm, finger B 0.35 to 0.48 mm |
| Force on the counterweight at which the spring opens | 0.15 N (chosen: 2.5 times what carrying needs) |
| The most it can push with the arm blocked and the motor going on to its end | Finger A 0.30 N, finger B 0.21 N, with springs of 0.1 N/mm |
| The pull's travel, parked to the catch | 12 mm; 3 mm more the other way to let go |

`model/clashes.py` finds no two solids running into each other through the cycle.

**The stepper** is a GM15BY-VSM1527-100-10D, sold as DFRobot FIT0503: 15 mm across, 20 mm long and a 10 mm shaft, 18°
a step through 100:1 gears, two windings of 30 Ω, at least 0.5 kgf·cm (49 mN·m) at 12 V, up to 900 steps a second
(maker). DFRobot gives 5 to 12 V. It lies where the first drawing had a servo, so the piece is no larger. From the rest
to the lead-in is about 520 steps, so 4 s is an easy pace.

**Force.** Carrying takes about 2 mN·m, 0.06 N on the counterweight (calculated: 2 g of tracking force resting on the
cue's bar, 35 mm from the pivot, friction 0.5 assumed). The spring opens with 2.4 mN·m at the drum, or 4.3 for finger
B: a small part of what the motor gives, also at 5 V, where its torque is **not known**.

The cue lever: through this crank and clip a 3.7 g servo gives about 0.7 N at the lever's tip at the worst angle, some
70 g (calculated from the seller's torque, stalled). That is over four times the owner's guess of 15 g, and twice 35 g,
so the small servo is the choice, and it is tried on the lever before the parts are printed.

**Precision.** A side of about 22 minutes over 86 mm is about 15 s of music a millimetre. So a full step is 5 to 7 s
and a half step half of that, before the errors of the gears, the thread, the pivots and the landing, which are **not
known**. The thread stays pulled, which takes up the gears' play, and the finger always arrives from the same side. An
LP's lead-in is a few millimetres wide, and missing it outwards drops the stylus off the record: the landing is tried
many times with the stylus guard on, and the arm's sensor confirms the place before the arm goes down.

**Changing tracks** is the same movement: lift, finger A inwards or finger B outwards, back to the middle, lower. It
comes in three stages, and only the first is counted on: play and return; land near a track, some seconds to tens of
seconds off; land on its beginning, if the tests show it can. It also needs to know where the tracks are, and where the
arm is: step 3.

The cycle: the plug starts the motor; the arm is lifted; finger A carries it and goes back to the middle; the arm is
lowered. At the end of the side the arm is lifted, finger B brings it home and goes back, the arm is lowered onto its
rest, and the plug stops the motor. Anything unexpected stops it with the arm up.

## The sensors

A **VCNL4040** module twice (Adafruit 4161): infrared light and how much comes back, 0 to 200 mm (maker). It has no
scale in millimetres, so it is calibrated in place. Both have the same address: each on its own I²C bus.

| Sensor | Where | Tells |
|---|---|---|
| Platter | On the plinth under the platter, at the back, centred, near the rim (the owner, 2026-12-29); looks up at a small removable mark | One pulse a turn: turning or not, 33 or 45 |
| Arm | In the piece behind the arm, looking up through a window | The counterweight comes over it as the side plays, from its edge at 28° to nearly its middle at 50° (calculated) |

Whether the arm's reading is fine and steady enough for a place in the record is **not known**; the end of the side is
the least it must give. Which track is playing is a fair aim, the second is not: on the SL-3 one rate for the whole
side was up to 16 s wrong, because the groove's pitch is not even (`devices/sl3/docs/measurements.md`).

## What the bridge would say

| Platter | Arm | State |
|---|---|---|
| Still | Any | Stopped |
| Turning | On its rest | Turning, not playing |
| Turning | Over the record, not moving in | Stylus up, or not known yet |
| Turning | Over the record, moving in slowly | **Playing** |
| Turning | At the end, not moving in | End of the side |

"Playing" needs the movement when the arm was placed by hand, because with the lift up it is also over a turning
record; that takes time. When the bridge placed the arm itself, it knows.

From there: the announcement to the amplifiers, and the stylus's real hours. The arm's reading would go out as the
contract's `position` (`docs/contract-v2.md`, "Position"), `null` unless the state is "playing". It is of use to a
listener only if the same groove gives the same reading another day (step 3). The SL-3 already counts hours
(`devices/sl3/firmware/stylus.py`) and works out tracks from a position; what both use is shared, not copied.

## Parts

Prices are Amazon.ie's on 2026-12-29 unless said.

| Part | Qty | State | For |
|---|---|---|---|
| Raspberry Pi Pico 2 **W**, no headers | 1 | Bought | Step 2 |
| 5 V supply, 2 A, and its cable | 1 | Step 2 can use a phone charger from home | Steps 2 and 5 |
| Adafruit VCNL4040 (4161) | 2 | In the basket, €12.69 each | Steps 2 and 3 |
| STEMMA QT to male headers, 150 mm, pack of 2 | 1 | In the basket, €7.59; too short alone, extended with the owner's Dupont jumpers | Steps 2 and 3 |
| Removable mounting tape, a bit of white tape | | At home | Steps 2 and 3 |
| Shelly Plus Plug UK | 1 | About €24 to €30 | Step 4 |
| Geared stepper, DFRobot FIT0503 (100:1) | 1 | To be bought once the sizes are measured (step 1); A$9.16 at Core Electronics, no price here yet | Step 5 |
| Its driver, with a current limit | 1 | Not chosen | Step 5 |
| Servo for the cue lever | 1 | A 3.7 g one. Pololu 1053, which the drawing uses, is discontinued; Pololu names the FEETECH FS0307 instead, its size and price not checked. The ES08MA II pack in the basket (€16.99) is not needed | Step 5 |
| Two weak extension springs, two light return springs, thread, a small switch | | Not chosen | Step 5 |
| 470 µF 16 V capacitor, across the motors' supply | 1 | At home | Step 5 |
| Black steel wire, 1 and 1.5 mm; silicone sleeve, 3 mm outside; thin flat cable | | Not priced | Step 5 |
| Printed parts: the piece behind the arm, the platter sensor's cradle, the Pico's box (60 × 30 × 14.6 mm) | | Not ready to print | Step 5 |

## Steps

1. **Measure** what "Sizes" lists as photo.
2. **The platter's sensor**, held with tape. Does it count every turn at 33 and 45?
3. **The arm's sensor**, held with tape. The same place gives the same reading, there and back, by day and by lamp?
   Then a whole side recorded against the music, as on the SL-3.
4. The bridge's program for watching, and **the plug**.
5. **The arm**: the drawing corrected to the measured sizes, the motors chosen, the parts printed and tried by hand,
   then the lift alone, then the carrying, then the change of track, the
   platter still and the stylus guard on.
6. The app.

## Open

| Question | How it closes |
|---|---|
| Does a 3.7 g servo pull the cue lever to its catch with ease? | Step 5, first of all: the servo and a wire, held by hand |
| Is the VCNL4040 fine and steady enough under the counterweight? | Step 3 |
| Does the plug hear the Rega's switch? | Step 4 |
| Do the fingers land the stylus in the lead-in every time? How near a track? | Step 5 |
| Can the stepper be heard, or felt at the stylus? | Step 5; it only turns with the arm lifted |

## Looked at and left out

| Idea | Why not |
|---|---|
| A magnet on the arm or the counterweight, with a magnetometer | See "Safety" |
| VL53L1X looking sideways at the tube | An error of 3 mm (assumed) is 2 to 3 minutes of music, and the target is a thin round tube |
| Accelerometer for the motor | A quiet motor; loudspeakers and footsteps shake the plinth too |
| A detector on the cartridge's signal | Touches the audio path |
| Battery | With the Wi-Fi always on, 1000 to 1500 mAh would last a day or two (estimate) |
| A Tapo smart plug | Its local protocol is encrypted and only reverse-engineered |
| A servo to carry the arm | Half a degree of dead band is about 1 mm at the stylus, it moves in small jumps, and blocked it pushes with about 2 N |
| Pushing the rod behind the counterweight | Only about 8 mm long: a parked finger ran into the counterweight |
| Holding or pushing the arm while it plays | A risk for the stylus |

## Sources

- Arm: [Rega RB220](https://rega.co.uk/products/rb220); the turntable's
  [manual](https://rega.co.uk/download/Planar-2---User-Manual-Multilingual---Ver-6.pdf)
- Counterweight: [Audio Advisor, Rega RB220 counterweight](https://www.audioadvisor.com/products/rega-rb220-counterweight)
- Plug: [Shelly Plus Plug UK](https://www.shelly.com/products/shelly-plus-plug-uk)
- Sensor: [Adafruit's VCNL4040 guide](https://learn.adafruit.com/adafruit-vcnl4040-proximity-sensor)
- Geared stepper: [DFRobot FIT0503](https://core-electronics.com.au/micro-metal-geared-stepper-motor-12v-0-6kg-cm.html), and the maker's sheet linked there
- Small servo: [Pololu 1053](https://www.pololu.com/product/1053)
