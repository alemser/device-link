# The display's protocol

What the main board sends to the VFD (2 lines × 16 characters) on the three data lines of the flat, read by the Pico
on GP2–GP4 (`history/bench-log-2026-11.md`). Decoded on 2026-11-23 from the captures in `captures/`, with the
amp on, after the warm-up.

## The lines

| Role | Rest | Flat line | Pico, on the interposer (since 2026-12-14) | Pico, on the seven wires (until then) |
|---|---|---|---|---|
| Chip select, active at 0 | 1 | 3 | GP4 | GP2 (wire A) |
| Clock: the data bit is read on the **rising** edge | 1 | 2 | GP3 | GP3 (wire B) |
| Data, **LSB first** | 0 | 1 | GP2 | GP4 (wire C) |

The captures name the pins, not the roles: A = GP2, B = GP3, C = GP4. So in a capture taken before 2026-12-14 A is
the chip select and C the data, and in one taken through the interposer A is the data and C the chip select.

Measured timing (2 MHz capture): clock high 6–6.5 µs, low 13–14 µs (about 51 kHz); one byte every ~173 µs.

In detail (`captures/on-idle-2026-11-23`, measured again on 2026-12-22 for `firmware/writer.py`): chip select falls
13 µs before the first clock fall, with the clock high and the data at 0; the data changes 6 to 8 µs after each clock
fall, in the middle of the low; between two bytes the clock stays high for 19 µs (33 µs from rising edge to rising
edge, against 20 µs inside a byte); chip select rises 6.5 µs after the last rising edge; a line's transfer lasts
3127 µs; the two lines are 12 to 14 µs apart.

## A screen

The main board sends the whole screen about every **26 ms**, whether or not it changed, as two transfers:

1. A low for ~3.12 ms: **18 bytes**, line 1.
2. A high for 12–14 µs.
3. A low for ~3.12 ms: 18 bytes, line 2.
4. A high for ~19.8 ms, until the next screen.

The rhythm stops for more than 131 ms (no transfer at all) a few seconds after switching to FM or DAB, while the
tuner settles (`fm-no-transfers-*`). During the warm-up countdown screens come far less often: most 60 ms windows
held none. A reader keeps the last screen through such a pause.

Each transfer is:

| Byte | Value | Meaning |
|---|---|---|
| 0 | `0x90` on line 1, `0x10` on line 2 | Command: which line |
| 1 | `0x00` | Always 0 so far |
| 2–17 | ASCII | The 16 characters, **the rightmost column first** |

So a reader waits for A to fall, takes 18 bytes, reverses bytes 2–17, and picks the line from byte 0. A capture
that starts while A is low begins mid-transfer: skip to the next falling edge of A.

One other command has been seen: **brightness**, a 2-byte frame `0x50` then the level, sent only when DIM changes it
(2026-11-23, one press at a time from the lowest: `50 70` medium, `50 ff` highest, `50 20` lowest). The reader keeps
it for `GET /display` only. `GET /display` lists any other frame that isn't a line write.

**At power-on** (2026-12-22, the first time the Pico was running when the amp left standby), four frames that are not
line writes, once each: `6c`, `70`, and two of 18 bytes, `a0 00 20 00 20 00 20 10 08 10 10 08 08 14 2a 14 22 22` and
`20 00 00 00 00 00 00 00 10 08 10 10 08 08 14 2a 14 22 7f`. The two long ones
load custom characters (below); what `6c` and `70` do is not known. A writer must not take the display before they
have gone by.

## Custom characters

Measured on the tube on 2026-12-22, with the owner's photos: **each line has 8 of its own**, codes 0 to 7.

- A frame of `0xA0` (line 1) or `0x20` (line 2), the first character's number, then 5 bytes per character, one per
  column from the left, bit 0 the top row. Three characters fit in one frame.
- Codes 8 and up are the tube's own symbols.
- A frame sent right after one of these lost bits: one packet per gap between the amp's screens.
- They stay in the tube until the amp's next power-on.

## Screens seen

| When | Line 1 | Line 2 | Capture |
|---|---|---|---|
| On, USB input, at rest | `    USB AUDIO   ` | (blank) | `on-idle-*`, `on-idle-131ms-*` |
| Volume key, for a few seconds | `    USB AUDIO   ` | `   Volume  -36dB` | `volume-up-36db-*`, `volume-down-37db-*` |
| Mute on, stays while muted | `    USB AUDIO   ` | `    Mute On     ` | `mute-on-*` |
| Mute off, for a few seconds | `    USB AUDIO   ` | `    Mute Off    ` | `mute-off-*` |
| DIRECT (panel), for a few seconds | the input | `   Direct off   ` / `   Direct on    ` | — |
| Headphones plugged in, for ~3 s | the input | `    PHONES      ` | — |
| Input selector open (after a next/prev press) | `<   USB AUDIO  >` | (blank) | `selector-open-usb-*` |
| A digital input with nothing connected, after ~5 s | `  DIGITAL OPT1  ` | `    No Signal   ` | `opt1-no-signal-*` |
| USB, after ~5 s | `    USB AUDIO   ` | scrolls `Sample Rate Not Supported`, then blank | `usb-sample-rate-scroll-*` |
| USB, about 1 s after selecting it (2026-12-14, read by the bridge) | `    USB AUDIO   ` | `  PCM 44.1kHz   ` for about half a second, then the scroll above | — |
| Power key to standby, for ~2 s | `    STANDBY     ` | (blank) | `standby-entering-*` |
| Standby, after ~15 s | no transfers: A, B and C stay at 0 (the display's 5 V is off) | | `standby-15s-*` |
| Power-on, the valves' warm-up | ` MAGNAT  MR780  ` | `  WARM UP  19   ` (counting down from ~30) | `warm-up-19-*` |
| DAB, after ~10 s | `Onic 80s        ` (the station) | `   No Service   ` | — |
| FM, after ~7 s | `FM    100.75MHz ` | (blank) | — |

Line 1 names the input; line 2 shows what last changed, and goes blank within about 5 s (Mute On and No Signal stay).

**Mute On can come back by itself, for a moment** (measured 2026-12-25, on FM): `Mute Off`, 2.9 s later `Mute On` for
57 ms, then the station's name, with the amp playing. So the reader takes the sound as on once another text stands in
`Mute On`'s place; the volume, DIRECT and PHONES only pass over it and say nothing. Not known: whether a station's name
replaces `Mute On` while the amp really is muted. On TAPE, on 2026-12-24, `Mute On` went blank after 2.9 s, and the next mute
key showed `Mute On` again, which fits the sound being on in between (inferred).

The volume is in dB, right-aligned, one step per key press (−37 to −36 dB). While the input selector is open, line 1
shows the input between `<` and `>`; the first next/prev press only opens it (`firmware/inputs.py`).

On FM and DAB, line 1 stops naming the input once the tuner has settled: it shows the frequency or the station. A
reader tells those inputs apart by `FM` at the start of the line, and keeps DAB from the last name it saw.

### The inputs, as line 1 names them

In the amp's cycle order, with `firmware/device.py`'s ids (all seen on 2026-11-23, stepping with the remote keys):

| id | Line 1 | id | Line 1 | id | Line 1 |
|---|---|---|---|---|---|
| `usb_audio` | `USB AUDIO` | `aux1` | `AUX 1` | `dab` | `DAB Input` (selector), `DAB/DAB+` |
| `bluetooth` | `BLUETOOTH` | `aux2` | `AUX 2` | `opt1` | `DIGITAL OPT1` |
| `phono` | `PHONO` | `tape` | `TAPE` | `opt2` | `DIGITAL OPT2` |
| `cd` | `CD` | `line_in` | `LINE IN` | `coax1` | `DIGITAL COAX1` |
| `dvd` | `DVD` | `fm` | `FM Input` (selector), `FM    <freq>MHz` | `coax2` | `DIGITAL COAX2` |

## Still to capture

- USB with nothing connected: another message follows `Sample Rate Not Supported` (owner, 2026-11-23).
- Bluetooth with a phone connected, DAB and FM with a station playing.

Nothing on the display (2026-11-23, on AUX 1 and USB): the BASS, MID, TREBLE and BALANCE knobs (analogue, as
the photos suggested), MONO, the remote's ◄◄ and ►►, and unplugging the headphones. So the headphones are not in
`/state`: the display tells when they go in, never when they come out (owner, 2026-11-23).

The VOLUME knob shows on line 2 like the volume keys, one step per click: `Volume  -37dB` up to `Volume  +02dB` (it goes further: `+06dB` on 2026-12-15, the top not found), through
`Volume   00dB` (2026-11-23, on PHONO and AUX 1).
