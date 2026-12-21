# SP103: measurements

Readings taken on this unit, newest section last. Each says how it was taken and what it does not cover.

## Noise on the PHONO input, mostly in the right channel (2026-12-21)

The owner hears a lot of hiss on PHONO, mostly from the right speaker.

How it was read: the amplifier's REC OUT, as the Oceano board captures it (groove-detector's raw tap, 44.1 kHz,
16 bit, read over ssh; nothing on the amplifier was touched). Levels are fractions of the capture's full scale.
REC OUT is before the volume control.

### The turntable on the SP103's own PHONO input (11:02, 24 s)

Not known for this recording: whether the platter was turning and whether the stylus was on the record. The
level was steady from second to second, so no music was playing.

| | Left | Right |
|---|---|---|
| Level (rms) | 0.00087 | 0.00849 (20 dB more) |
| Under 100 Hz | | 0.0082 |
| 300 to 3000 Hz | | 0.0016 |

- Nearly all of it is a slow swing near 21 Hz, which wanders between 20.3 and 22.2 Hz, with a weaker line at
  41.4 Hz. Not a mains frequency and not a steady clock.
- The part that is heard as hiss (300 to 4000 Hz) is switched on and off by that swing: about 30 ms of noise,
  15 ms of nearly none, without a break.
- The left channel carries the same signal, 20 to 21 dB lower and in phase, from 10 Hz to 5 kHz: one source, in
  the right channel, reaching the left.
- Mains hum is small (50 Hz is the left channel's strongest line, and well under the swing in the right).
- Nothing at the rate of the bridge's one-second ping.
- For comparison, the TAPE/AUX input with the deck silent, the night before: left 0.00005, right 0.00002
  (`devices/kx393/docs/measurements.md`). So the line path after the phono stage was clean.

### The same turntable through the owner's Lehmann phono stage, on the TUNER input (11:06, 30 s)

The first 20 s were before the music began (stylus position not known), the rest music.

| | Left | Right |
|---|---|---|
| Before the music (rms) | 0.00383 | 0.00385 |
| Of which 50 Hz | 0.0038 | 0.0038 |
| 300 to 3000 Hz | 0.0003 | 0.0003 |
| Music (rms / peak) | 0.058 / 0.40 | 0.069 / 0.47 |

- No 21 Hz swing, and the two channels are equal: with this turntable and these cables, the swing is not there
  when the SP103's phono stage is left out.
- What is there instead is mains hum: 50 Hz with its harmonics up to about 1.7 kHz, the same level and phase in
  both channels, 24 dB under the music's average level. Hum that is equal in both channels points at grounding
  or at a field picked up by both, not at one channel's parts (inferred).

### PHONO selected with nothing plugged into it (11:28, 30 s)

| | Left | Right |
|---|---|---|
| Level (rms) | 0.00007 | 0.00526 |
| Under 100 Hz | | 0.0051 |
| 300 to 3000 Hz | | 0.0010 |

- The swing is still there in the right channel, at the same rate (21.0 Hz, wandering 20.3 to 21.6), with the
  same switching of the hiss. So it is made inside the amplifier: the turntable, its cartridge and its cables
  are cleared, whatever the stylus was doing at 11:02.
- The left channel is quiet with the input open (0.00007), and now 50 dB under the right at low frequencies.
  With the turntable plugged in it was only 20 dB under: the right channel's swing reached the left through the
  turntable's side (inferred: it is present at the input socket, not only at the stage's output).
- Small lines at 800.3 and 1600.6 Hz in both channels, the second with partners 21 Hz either side.

### Requests to the amplifier's bridge, same state (11:31, 52 s)

89 `GET /state` in three blocks of 8 s, 8 s of none between them. Right channel level 0.00489 inside the blocks
and 0.00484 outside; no clicks in either channel; nothing periodic near 1 s. The bridge's Wi-Fi traffic does not
change this noise.

### The second board inside the amplifier (`oceano-5631`), same state (11:35 to 11:50)

The owner cannot switch that board off without opening the amplifier, and allowed tests on its Wi-Fi. Each test
is one recording with a stretch before, the change, and a stretch after. Right channel, level under 100 Hz and
from 300 to 3000 Hz:

| Change on the board | Before | During | After |
|---|---|---|---|
| `sp103-vu-relay` stopped for 25 s (it sends 3 packets a second instead of 23) | 0.0049 / 0.0010 | 0.0046 / 0.0010 | 0.0049 / 0.0010 |
| All four cores busy for 20 s | 0.0048 / 0.0010 | 0.0049 / 0.0010 | 0.0052 / 0.0010 |
| 15 s of steady transmission (about 460 UDP packets a second to the router) | 0.0050 / 0.0009 | 0.0038 / 0.0010, the swing irregular | 0.0050 / 0.0010 |
| `groove-detector` stopped for 20 s | 0.0049 / 0.0010 | unchanged for 7 s, then 0.0014 / 0.0002 | 0.0050 / 0.0010 |
| Wi-Fi transmit power 4 dBm for 18 s (`iw dev wlan0 set txpower fixed 400`) | 0.0050 / 0.0009 | 0.0005 / 0.0001, at once | 0.0067 / 0.0015 |

The transmit power stepped down, 6 s each, in one recording:

| Power asked | Under 100 Hz | 300 to 3000 Hz |
|---|---|---|
| automatic (reads 31 dBm) | 0.0072 | 0.0014 |
| 20 dBm | 0.0069 | 0.0015 |
| 14 dBm | 0.0029 | 0.0006 |
| 10 dBm | 0.0012 | 0.0002 |
| 8 dBm | 0.0009 | 0.0002 |
| 6 dBm | 0.0007 | 0.0001 |
| 4 dBm | 0.0005 | 0.0001 |
| 2 dBm | 0.0003 | 0.00006 |
| 1 dBm | 0.0002 | 0.00004 |
| automatic again | 0.0072 | 0.0014 |

- The noise follows the transmit power of the second board's Wi-Fi, there and back, with no step: about
  1.6 dB less noise for each dB less power, down to the lowest setting. So it is that board's radio, picked up
  by the right channel of the phono stage. The left channel's floor with the input open is 0.00003.
- Not known: what the board transmits 21 times a second. It is not the VU frames (the noise was the same with
  the relay stopped and 3 packets a second) and not Bluetooth advertising (none is set up). The radio's power
  saving is on. The swing's rate did not move in any test.
- Not known: why the noise fell 7 s after the detector stopped.
- After the first return to "automatic" the noise settled 3 dB higher than it was found (0.0072 against
  0.0050), though the board reads 31 dBm both times: the power the board had been using since its start was
  not the most it can use.
- Left at 1 dBm for the owner to listen (11:52): right channel 0.00020 in all, left 0.00003; 40 pings of 40
  answered; the Pico still gets its VU frames from the board. The setting is lost when the board restarts.

- By ear, the turntable back on PHONO and the board at 1 dBm (the owner, about 12:00): PHONO sounds right; a
  hiss of the same kind is heard only with the volume at its maximum.
- The owner wants this board kept at low power for good. The requirement is written in groove-system
  (`docs/hardware.md`, "oceano-5631"; pull request 42 there).
- A small service on the board keeps it there since 12:14 (`oceano-wifi-txpower.service`, with the owner's
  yes): every minute it sets 1 dBm if the board reads anything else. Checked by setting 4 dBm by hand: 1 dBm
  was back within a minute. Not checked: a real restart of the board, which was not done while a record played.

### Not known yet

- Whether AirPlay through that board holds at 1 dBm.
- Whether PHONO was ever clean on this amplifier after the second board went in.
- Where the turntable's earth wire is connected with the Lehmann in the path.
