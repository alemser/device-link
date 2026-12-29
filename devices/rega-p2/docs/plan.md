# Plan

Written on 2026-12-28, away from the turntable; on 2026-12-29 the owner sent photos with a ruler (`images/`) and asked
for the arm to be worked too. Each figure is from a **maker's page**, **calculated**, **assumed**, **read off a
photo** or **not known**. Only the gap under the platter was measured on the turntable itself.

## Safety

- **Nothing touches the arm while a record plays**, nor the audio cables. Since 2026-12-29 the arm is moved, but only
  lifted on its own cue and pushed while lifted (see "Working the arm"); during play nothing is in contact.
- **No magnet near the arm** (bias and tracking force). The magnetometer idea of 2026-12-29 would have broken it; the
  owner dropped it the same day: there is a screw right under the arm and the parts look like metal, and Rega's
  counterweight is milled steel (below).
- Sensors and wires are fixed clear of the platter, the belt and the arm's whole travel, the lift included. Checked by
  hand with the motor off and the stylus guard on.
- Only removable fixing, tried first where it does not show: the walnut finish may mark.
- The servos are moved slowly, and their signal is cut once they arrive: still, they make no noise and no vibration.
  The lift is lowered by the arm's own damped cue, never by a servo. A press on a button, or the arm taken by hand,
  stops everything; the arm is left lifted, not dropped.
- The arm rest's clip stays open, the arm only lying on the rest. Closed by hand to carry the turntable.
- The Pico has its own USB supply. Nothing is joined to the turntable's 24 V AC supply or to its ground.

## The largest risk: Wi-Fi in the phono signal

The cartridge gives a few millivolts, and its wires leave by the arm's base, where the arm's sensor goes. It has
happened twice here: a board's Wi-Fi in the SP103's phono stage (`devices/sp103/docs/measurements.md`) and the Pico's
in the KX-393's playback (`devices/kx393/docs/measurements.md`). Both followed the transmit power.

So the Pico goes **behind the turntable, not on the plinth**, towards the left, within the left quarter (the owner, 2026-12-29), only the sensors go on it, and the bridge transmits low
from the start (the base's `quiet_dbm`). The sensors' own pulses and wires are a second possible source.
**This is tested before anything else is built.**

## The sensors

The same one twice: a **VCNL4040** module (Adafruit 4161). It lights the target in infrared and measures how much comes
back, 0 to 200 mm (Adafruit). It has no scale in millimetres: it is calibrated in place. Both have the same address, so
each goes on its own I²C bus of the Pico.

| Sensor | Where | Tells |
|---|---|---|
| Platter | On the plinth, under the platter at the back, centred on the plinth's width, near the platter's rim (the owner, 2026-12-29); looking up at a small removable mark on its underside | One pulse a turn: turning or not, 33 or 45 |
| Arm | On the plinth by the arm's base, **looking sideways** at the tube, about 60 mm from the pivot | The arm's angle (2026-12-28; see "The arm's sensor" for the options of 2026-12-29) |

### What the arm's angle can give

Calculated from Rega's figures for the RB220 (222 mm pivot to spindle, 236.5 mm effective length) and a usual LP's
music, from 146 to 60 mm of radius:

- The arm turns **22.3°** over a side. At 60 mm from the pivot the tube moves **23 mm**.
- On a 20-minute side, that is 1.2 mm a minute: **1 mm of error is about 50 s of music**.

Which track is playing is a fair aim; the second is not. The SL-3 counts its arm motor's pulses, and one rate for the
whole side was still up to 16 s wrong, because the groove's pitch is not even (`devices/sl3/docs/measurements.md`).
How fine the VCNL4040 is on this tube is **not known**.

## Measured and seen, 2026-12-29

From the owner's photos (`images/2026-12-29-*.jpg`). The ruler's figures are read off the photos, with their
parallax: **within a few millimetres**, to be measured again with a calliper before anything is printed.

| What | Figure | How |
|---|---|---|
| Gap between plinth and platter | 14 mm | Measured on the turntable |
| Underside of the counterweight over the plinth | about 22 mm (top about 57 mm), arm on its rest | Read off `counterweight-height` |
| Counterweight | about 35 mm across; 37.6 mm and about 130 g, **milled steel** (retailers' listings of Rega's part) | Read off `counterweight-height` |
| Pivot from the plinth's right edge | about 52 mm | Read off `arm-from-above-ruler` |
| Pivot from the plinth's back edge | about 87 mm; the counterweight's end about 35 mm | Read off `arm-from-above-ruler` |
| Lid closed over the counterweight | about 10 mm to spare | Read off `side-lid-closed` |
| Tube over the platter | about 10 mm over the glass | Read off `tube-over-platter`; parallax too large to trust |

Seen:

- The arm is an **RB220** as far as the photos go: the bias slider marked 0, 1, 2 on the arm's rest, the clip on the
  tube.
- **The cue is the silver rod with three grooves** at the arm's base (the owner, 2026-12-29). How far it turns between
  down and up is **not known**: to measure.
- Free plinth around the arm's base, behind it and to its right: room for the servos' box, under the lid's 10 mm.

So the platter's sensor fits (module 4.6 mm thick, Adafruit, under 14 mm), and so does a sensor under the
counterweight (22 mm).

## The motor: a smart plug

The Rega's power supply goes into a **Shelly Plus Plug UK** (type G; not the "Plug S Gen3", which has the European
plug), and the Rega's own switch stays on. The plug has an official local HTTP API (`/rpc/Switch.Set?id=0&on=true`,
`/rpc/Switch.GetStatus?id=0`), so the Pico asks it over the home Wi-Fi, no cloud. A Tapo was left out: its local
protocol is encrypted and only reverse-engineered.

- The plug is set to come back **off** after a power cut.
- The motor is cut only with the arm on its rest (see below): a plug only stops the platter, with the stylus in the
  groove if it was there.
- It has Wi-Fi of its own: kept away from the arm and the phono cables, and heard as in step 1. Its relay may click
  in the sound.
- Whether it measures the supply's few watts (24 V AC, 100 mA, Rega) well enough to tell the Rega's switch is **not
  known**.

## Working the arm

Two micro servos (ES08MA II size, 12 g), each in a small printed box taped to the plinth by the arm's base: the lift's
to the right of the pillar, the carry's ahead of it and to its left. The parts were drawn and their cycle simulated on
2026-12-29 ("The printed parts", below).

The ES08MA II, from the seller's sheet (2026-12-29; not measured): 23 × 11.5 × 24 mm, 12 g, 4.8 to 6 V, analog, metal
gears; 1.6 kgf·cm and 0.12 s for 60° unloaded at 4.8 V; horns and screws in the pack. So:

- **Torque** is far beyond what the cue and a lifted arm need, so the printed parts, not the servo, set how hard
  anything can push: a finger that slips or bends before it strains the cue (chosen).
- **Speed:** 0.12 s for 60° would throw the arm. The program moves it in small steps, a few degrees a second
  (chosen; set on the turntable).
- **Analog** servos hold by pulsing their motor and can hum while the signal lasts: one more reason to cut it once
  they arrive.
- **Precision:** a cheap analog servo's dead band is a few microseconds of pulse, about half a degree (typical, not on
  this sheet). At the stylus, 236.5 mm out, 1° of arm is about 4 mm (derived), and an LP's lead-in is only a few
  millimetres wide. If step 7 shows it is not enough, first the arm's sensor closes the loop (the lever moves the arm
  until the sensor reads the lead-in), then a digital micro servo with a smaller dead band.
- **Height:** 24 mm plus the horn's few millimetres, against the 66 mm or so under the lid (read off the photos).

| Servo | Does | How |
|---|---|---|
| Lift | Lifts and lowers the arm | A printed finger on its horn, with two prongs either side of the cue's grooved rod, turns the rod up; going back, the servo turns slowly and the cue's own damping lowers the stylus. Never fixed to the cue: by hand it works as before |
| Carry | Takes the arm from its rest to the lead-in, and back | A printed lever with two upright pins, each in a silicone sleeve, either side of the tube near the pivot. Pin A pushes the arm out to the lead-in, pin B brings it back. It moves the arm only while lifted, then steps back 2°. While the arm plays from 28° to 50° both pins stay clear of it (calculated) |

The sequence: the plug starts the motor, the lift raises the arm, the lever carries it over the lead-in (calculated
from the RB220's figures, 146 mm of radius for an LP), steps back, the lift lets it down. At the end of the side
(the arm's sensor), the lift raises it, the lever brings it to the rest, the lift lets it down, the plug stops the
motor. The arm's sensor checks each place before the stylus goes down; anything unexpected stops with the arm up.

The lead-in groove is a few millimetres wide, so a hobby servo's repeatability is enough (assumed; checked on the
turntable). The servos' own magnets stay a few centimetres from the cartridge.

Not done: a servo that holds the arm while playing, or anything that pushes it during play.

### The printed parts

Drawn on 2026-12-29 in the owner's 3D model, with the turntable as a simplified stand-in, and the cycle run in its
physics simulation. Not printed. Places are from the arm's pivot on the plinth's top: x to the right, y to the back.
What is **assumed** is marked; everything else is Rega's figures, the seller's sheets or calculated.

| Part | Qty | Size (mm) | Material, on the bed | Held by |
|---|---|---|---|---|
| Lift servo's box, with room ahead for the capacitor and the joints | 1 | 56 × 17 × 16, shaft at (40, −43.8) | PLA, standing as fitted | Removable tape on the plinth |
| Carry servo's box | 1 | 38 × 17 × 16, shaft at (−39, −89) | PLA, standing as fitted | Removable tape |
| Cap over each servo, the shaft through a 9 mm hole | 2 | 56 or 38 × 17 × 9 | PLA, upside down | Pressed on its box |
| Lift finger: two 3 mm prongs, 5.5 mm apart, round the cue's rod | 1 | 37 × 23 × 21 | PETG, 4 walls, 60 %, upside down | The servo's horn screws |
| Carry lever: pins A (15.7, −66.9) and B (−9.42, −33.37), 4 mm, up to 55.5 mm over the plinth | 1 | 67 × 68 × 28 | PETG, 4 walls, 60 %, pins up | The servo's horn screws |
| Sensor cradle: a 25.8 × 18.2 mm pocket for the VCNL4040, a notch for its cable | 2 | 30 × 22, 3.5 high under the platter, 11.5 under the counterweight | PLA, flat | Removable tape; the board on a bit of tape |
| The Pico's box (in "Parts") | 1 | 60 × 30 × 14.6 | PLA | Stands behind the turntable |

About 37 g of PLA and 6 g of PETG; none needs supports on the bed as listed (the model's check). Each servo hangs
from its tabs on top of its box, with its own two screws in 1.6 mm pilot holes.

The carry lever is calculated (2026-12-29) so that turning it **+39.5°** takes the arm from its rest to 28° (the lead-in,
146 mm of radius), **−2°** parks it clear, and **−1.5° from where it began** brings the arm back from 50° (60 mm of
radius) to the rest. In the simulation, carrying the arm needed at most **0.15 N·m**, against the servo's 0.16 N·m
(1.6 kgf·cm, seller): the margin is small, checked on the turntable before anything else. The finger turns the cue's
rod 15° for 10° of servo (the prongs 20 mm out along the rod and 30 mm from the servo, calculated).

Assumed, to be measured with a calliper before printing:

| What | Used | Changes |
|---|---|---|
| The cue's rod: its pivot, direction, height and travel | pivot 20 mm right of the pillar, pointing ahead and right, 13 mm high, ±15° | The finger's place and length |
| The tube's height at the pivot | 40 mm | The pins' height |
| The servo horn's holes | 4 and 7.5 mm from its centre | The holes in the finger and the lever |
| The plinth's thickness and feet | 30 and 15 mm | Only where the Pico's box stands |

## The arm's sensor

Three ways, to be chosen:

| Way | Where | Tells | Against |
|---|---|---|---|
| VCNL4040 sideways (2026-12-28) | By the arm's base, looking at the tube | The angle, about 50 s of music per mm (calculated) | Seen; how fine on a round tube is not known |
| VCNL4040 looking up (2026-12-29) | On the plinth under the counterweight, 22 mm below it; drawn on a cradle 11.5 mm high under where the counterweight is at the end of a side, about (30.9, 25.4) | Lifted or down (the counterweight drops a few mm as the arm lifts); the end of the side, or the rest, if put under where the counterweight is then | The counterweight moves sideways only 10 to 15 mm over a side (calculated, its distance to the pivot assumed), so the place in the record is coarse |
| ~~Magnetometer~~ (2026-12-29, dropped) | MLX90393 (Adafruit 4022) or TLV493D (Adafruit 4366) under the counterweight; a 3 × 1 mm magnet under the counterweight | The angle and the lift in one, finer than the optical ways (not measured) | A magnet on the arm (see "Safety" and below); 22 mm is far for such a magnet, so the sensor sits on a small printed riser |

What the magnet would do (calculated; the counterweight's centre assumed about 40 mm behind the pivot):

- **Tracking force:** 0.05 g at 40 mm behind the pivot, against 236.5 mm to the stylus, takes about **0.01 g** off,
  0.5 % of a usual 1.75 to 2 g. Reset with the counterweight and a stylus scale.
- **The arm's inertia:** 0.05 g at 40 mm adds about 0.08 g·cm², nothing beside the arm's own.
- **Pull on steel nearby:** the reason it was dropped. The bearings, the base's screws and perhaps the counterweight are
  steel; the servos' box has magnets and steel too. Tried before use: the arm balanced to float (no tracking force),
  with and without the magnet; if it drifts or swings to one side with it, the magnet is out.
- **The cartridge** is some 25 cm away: no effect.

## What the bridge would say

| Platter | Arm | State |
|---|---|---|
| Still | Any | Stopped |
| Turning | On its rest | Turning, not playing |
| Turning | Over the record, not moving in | Stylus up, or not known yet |
| Turning | Over the record, moving in slowly | **Playing** |
| Turning | At the end, not moving in | End of the side |

"Playing" needs the movement, because with the lift up the arm is also over a turning record. It may take some 30 s
to be sure (0.6 mm of movement, calculated), so the `playing` announcement would come late.

With the arm worked, the bridge also knows what it did itself: lifted, carried, lowered.

From there: the announcement to the amplifiers, and the stylus's real hours. The SL-3 already counts hours
(`devices/sl3/firmware/stylus.py`) and works out tracks from a position; what both use is shared, not copied.

## Looked at and left out

| Idea | Why not |
|---|---|
| A distance sensor under the arm, looking up | The arm moves sideways, so its height hardly changes. At most it sees the lift |
| VL53L1X looking sideways | An error of 3 mm (assumed) is 2 to 3 minutes of music, and the target is a thin round tube |
| Accelerometer for the motor | A quiet motor; loudspeakers and footsteps shake the plinth too |
| A detector on the cartridge's signal | Touches the audio path |
| Battery | With the Wi-Fi always on, 1000 to 1500 mAh would last a day or two (estimate) |
| A magnet on the arm | See "Safety"; back as an option on 2026-12-29 ("The arm's sensor") |
| A magnetometer with a magnet on the counterweight (2026-12-29) | A steel counterweight and a steel screw right under the arm: a magnet there could pull the arm sideways |
| A Tapo smart plug | Its local protocol is encrypted and only reverse-engineered |
| Moving the arm with a motor along a track, or holding it while playing | Not simple, and a risk for the stylus |

## Parts

Prices seen on 2026-12-28 at The Pi Hut (UK), without postage or import charges. The owner bought on Amazon.ie on
2026-12-29 (prices there below).

| Part | Qty | Price each | For |
|---|---|---|---|
| Raspberry Pi Pico 2 **W**, no headers | 1 | bought (2026-12-29) | Step 1 |
| USB phone charger and micro-USB cable | 1 | at home, or £7.70 for a micro-USB supply | Step 1 |
| Adafruit VCNL4040 (4161) | 2 | in the basket, €12.69 each on Amazon.ie (2026-12-29) | Steps 3 and 4 |
| STEMMA QT / Qwiic cable (JST SH 4-pin), 300 mm and 500 mm | 1 each | £1.50 | Steps 3 and 4: one plug cut off, its four wires soldered to the Pico. From the Pico's place the platter's sensor is about 20 cm away and the arm's about 40 cm (read off the drawing) |
| Removable mounting tape; a bit of white tape for the mark | | at home | Steps 3 and 4 |
| A 150 mm STEMMA QT to male headers cable (Adafruit 4209, or Briny River on Amazon.ie) | 1 pack of 2 | in the basket, €7.59 (2026-12-29) | Fits the sensor, but too short from the Pico's place; or extended with the owner's Dupont jumpers (2026-12-29): each joint taped or in heat-shrink, the four wires kept together and away from the phono cable |
| Shelly Plus Plug UK | 1 | about €24 to €30 | Step 6 |
| Micro servos, ES08MA II size (a pack of 4: two used, two spare) | 1 pack | in the basket, €16.99 (Greluma, 2026-12-29) | Step 7 |
| 470 µF electrolytic capacitor, 10 V or more, across the servos' supply | 1 | at home: 470 µF 16 V, 8 × 12 mm, from the owner's assortment (2026-12-29) | Step 7 |
| A printed box for the Pico, 60 × 30 × 14.6 mm, PLA: the board held on printed pegs through its 2.1 mm holes and pressed by the lid, no screws and no metal by the antenna; drawn on 2026-12-29, not printed | 1 | in the same print order | Step 1 |
| Printed parts: two servo boxes and caps, the finger, the lever, two sensor cradles ("The printed parts") | 1 set | €10 to €25 printed by a service | Step 7 |
| Silicone tube, 4 mm bore, 6 mm outside: two pieces of 22 mm for the lever's pins | 1 | not priced | Step 7 |
| For the magnetometer way only: MLX90393 or TLV493D, a 4209 cable, 3 × 1 mm magnets | 1 | not priced | Step 4 |

A 5 V, 2 A supply then feeds the Pico and the servos; the servos are not fed from the Pico's 3.3 V.

## Steps

1. **The noise test**, Pico only. In its place behind the turntable, Wi-Fi transmitting; stylus up, the amplifier on
   this input, the volume raised with care. Pico off, on at full power, on at 4 dBm. Noise that stays at low power, with
   the Pico moved as far as its wires allow, ends the project.
2. **Measure and photograph**: the gap between plinth and platter, the tube's height over the plinth, the free space
   by the arm's base through its whole travel.
3. **The platter's sensor**, held with tape. Does it count every turn at 33 and 45? The noise test again.
4. **The arm's sensor**, held with tape. The same place gives the same reading, there and back, by day and by lamp?
   Then a whole side recorded against the music, as on the SL-3. The noise test again.
5. The bridge's program for watching.
6. **The plug**, tried from the phone first, then from the Pico. The noise test with the plug in place.
7. **The arm**, once the cue and the clearances are measured with a calliper: the printed parts drawn and tried by
   hand, then the servos, first the lift alone, then the carry, the motor off and the stylus guard on.
8. Only then a neat mount and an app.

## Open

| Question | How it closes |
|---|---|
| Is the noise heard? | Step 1 |
| Does the platter's sensor fit in the gap? | Step 2 |
| Is the arm an RB220? | The photos of 2026-12-29 say so |
| How far does the cue (the grooved silver rod) turn, and where does it pivot? | Measured with a calliper; the finger is redrawn to it |
| Is 0.16 N·m enough to carry the arm (0.15 needed in the simulation)? | Step 7, the lever turned by the servo with the motor off |
| The arm's sensor: sideways at the tube, or under the counterweight? | Step 4 (the magnet was dropped on 2026-12-29) |
| Does the plug hear the Rega's switch? | Step 6 |
| Are the servos repeatable enough for the lead-in, and quiet? | Step 7 |
| Is the VCNL4040 fine and steady enough on this tube? | Step 4 |

## Sources

- Arm: [Rega RB220](https://rega.co.uk/products/rb220); the turntable's
  [manual](https://rega.co.uk/download/Planar-2---User-Manual-Multilingual---Ver-6.pdf)
- Counterweight: [Audio Advisor, Rega RB220 counterweight](https://www.audioadvisor.com/products/rega-rb220-counterweight)
- Plug: [Shelly Plus Plug UK](https://www.shelly.com/products/shelly-plus-plug-uk)
- Sensor: [Adafruit's VCNL4040 guide](https://learn.adafruit.com/adafruit-vcnl4040-proximity-sensor)
- Prices: [sensor](https://thepihut.com/products/adafruit-vcnl4040-proximity-and-lux-sensor-stemma-qt-qwiic-ada4161),
  [cable](https://thepihut.com/products/stemma-qt-qwiic-jst-sh-4-pin-cable-400mm-long),
  [supply](https://thepihut.com/products/raspberry-pi-zero-uk-power-supply),
  [Pico](https://thepihut.com/collections/raspberry-pi-store)
