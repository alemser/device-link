# Plan

Written on 2026-12-28, away from the turntable. Each figure is from a **maker's page**, **calculated**, **assumed** or
**not known**; none is measured on this turntable.

## Safety

- **Nothing touches the arm or the audio cables**, and no magnet goes near the arm: it could change the bias or the
  tracking force.
- Sensors and wires are fixed clear of the platter, the belt and the arm's whole travel, the lift included. Checked by
  hand with the motor off and the stylus guard on.
- Only removable fixing, tried first where it does not show: the plinth's finish may mark.
- The Pico has its own USB supply. Nothing is joined to the turntable's 24 V AC supply or to its ground.

## The largest risk: Wi-Fi in the phono signal

The cartridge gives a few millivolts, and its wires leave by the arm's base, where the arm's sensor goes. It has
happened twice here: a board's Wi-Fi in the SP103's phono stage (`devices/sp103/docs/measurements.md`) and the Pico's
in the KX-393's playback (`devices/kx393/docs/measurements.md`). Both followed the transmit power.

So the Pico goes **behind the turntable, not on the plinth**, only the sensors go on it, and the bridge transmits low
from the start (the base's `quiet_dbm`). The sensors' own pulses and wires are a second possible source.
**This is tested before anything else is built.**

## The sensors

The same one twice: a **VCNL4040** module (Adafruit 4161). It lights the target in infrared and measures how much comes
back, 0 to 200 mm (Adafruit). It has no scale in millimetres: it is calibrated in place. Both have the same address, so
each goes on its own I²C bus of the Pico.

| Sensor | Where | Tells |
|---|---|---|
| Platter | On the plinth, under the platter, looking up at a small removable mark on its underside | One pulse a turn: turning or not, 33 or 45 |
| Arm | On the plinth by the arm's base, **looking sideways** at the tube, about 60 mm from the pivot | The arm's angle |

### What the arm's angle can give

Calculated from Rega's figures for the RB220 (222 mm pivot to spindle, 236.5 mm effective length) and a usual LP's
music, from 146 to 60 mm of radius:

- The arm turns **22.3°** over a side. At 60 mm from the pivot the tube moves **23 mm**.
- On a 20-minute side, that is 1.2 mm a minute: **1 mm of error is about 50 s of music**.

Which track is playing is a fair aim; the second is not. The SL-3 counts its arm motor's pulses, and one rate for the
whole side was still up to 16 s wrong, because the groove's pitch is not even (`devices/sl3/docs/measurements.md`).
How fine the VCNL4040 is on this tube is **not known**.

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
| A magnet on the arm | See "Safety" |

## Parts

Prices seen on 2026-12-28 at The Pi Hut (UK), without postage or import charges.

| Part | Qty | Price each | For |
|---|---|---|---|
| Raspberry Pi Pico 2 **W**, no headers | 1 | from £6.70, stock not confirmed | Step 1 |
| USB phone charger and micro-USB cable | 1 | at home, or £7.70 for a micro-USB supply | Step 1 |
| Adafruit VCNL4040 (4161) | 2 | £5.90 | Steps 3 and 4 |
| STEMMA QT / Qwiic cable, 400 mm | 2 | £1.50 | Steps 3 and 4: one plug cut off, its four wires soldered to the Pico |
| Removable mounting tape; a bit of white tape for the mark | | at home | Steps 3 and 4 |

## Steps

1. **The noise test**, Pico only. In its place behind the turntable, Wi-Fi transmitting; stylus up, the amplifier on
   this input, the volume raised with care. Pico off, on at full power, on at 4 dBm. Noise that stays at low power, with
   the Pico moved as far as its wires allow, ends the project.
2. **Measure and photograph**: the gap between plinth and platter, the tube's height over the plinth, the free space
   by the arm's base through its whole travel.
3. **The platter's sensor**, held with tape. Does it count every turn at 33 and 45? The noise test again.
4. **The arm's sensor**, held with tape. The same place gives the same reading, there and back, by day and by lamp?
   Then a whole side recorded against the music, as on the SL-3. The noise test again.
5. Only then the bridge's program, a neat mount and an app.

## Open

| Question | How it closes |
|---|---|
| Is the noise heard? | Step 1 |
| Does the platter's sensor fit in the gap? | Step 2 |
| Is the arm an RB220? | The owner, or a photo |
| Is the VCNL4040 fine and steady enough on this tube? | Step 4 |

## Sources

- Arm: [Rega RB220](https://rega.co.uk/products/rb220)
- Sensor: [Adafruit's VCNL4040 guide](https://learn.adafruit.com/adafruit-vcnl4040-proximity-sensor)
- Prices: [sensor](https://thepihut.com/products/adafruit-vcnl4040-proximity-and-lux-sensor-stemma-qt-qwiic-ada4161),
  [cable](https://thepihut.com/products/stemma-qt-qwiic-jst-sh-4-pin-cable-400mm-long),
  [supply](https://thepihut.com/products/raspberry-pi-zero-uk-power-supply),
  [Pico](https://thepihut.com/collections/raspberry-pi-store)
