# The meters on the display

While music plays, the Pico can draw meters on the VFD in place of the amp's text: three models, chosen in the app
on the Display page (settings `vu.on`, `vu.model`). Off until chosen. What has been tried is in `measurements.md`;
the defects known are in `plan.md`.

| Model | Line 1 | Line 2 |
|---|---|---|
| `a1` | L bar, on a needle meter's scale, peak held 1 s | R bar, the same |
| `a3` | L and R together | the decibel scale |
| `b1` | 16 bands, top halves | 16 bands, bottom halves; each peak falls on its own |

The amp's own screen wins: when it changes (volume, input, DIRECT; a scrolling title is no change) the meters leave
the tube for 3 s (`glass.py`, `AMP_HOLD_MS`). They also leave when the music stops, when no levels arrive for 1 s,
and in standby.

The Pico draws the meters from a soft timer, each update in the gap after one of the amp's screens. The wait for that
gap runs with interrupts on; they go off only to start the frames (2026-12-22: with them off for the wait, the Wi-Fi
starved: `interposer.md`, requirement 11). No meters for 90 s after the Pico starts or for a
minute after a request to `/update`. **Never send an update with the meters on the glass**: `/update` takes them off
by itself, but only from the firmware that has this.

The app draws the same meters, live, on its Panel and Display pages while the Pico has them on the glass: it asks the
same relay for the levels (`levels_from` in `/state`) and moves and draws them with the Pico's own rules
(`ui/Meters.kt`; its test replays the Pico's steps from `tools/meter_look.py`).

## Where the levels come from

The Oceano board hears the music and already publishes its levels (groove-detector). `relay/` (`mr780-vu-relay`)
reads them and sends them to the Pico; the detector does not know the amp exists.

```
groove-detector ── /tmp/groove-vu.sock (L, R, ~21.5/s) ──┐
                ── /tmp/groove-gate.json (music or not) ──┼─► mr780-vu-relay ── UDP 7092 ──► Pico (levels.py)
                ── /tmp/groove-pcm-live.sock (while asked)┘        16 bands by FFT
```

The bands need a groove-detector that has the live PCM socket (its DET-PUB-030). Without it the relay still sends L
and R, and `b1` stays blank.

The same relay answers the Pico's requests for the stylus's wear, on the same port (`stylus.md`).

## Protocol, UDP port 7092

| Direction | Bytes | |
|---|---|---|
| Pico → relay | `MRV1` | valid 6 s; the Pico repeats it every 2 s, to the whole network until a board answers, then to that board |
| relay → Pico | 28 | `MV`, version 1, flags, float32 L, float32 R, 16 × uint8 bands; little-endian |

Flags: bit 0 music playing, bit 1 the gate file was read, bit 2 the bands are there (fresh PCM in the last 300 ms).
L and R are the detector's RMS, 0 to 1. Without a request the relay sends nothing and does not read the PCM.

## The scales

- **L and R** (the Pico, `levels.py`): dBFS, placed under a top 3 dB above the loudest frame; the top rises at once
  and falls 1 dB a second, so a quiet record still fills the meters.
- **Bands** (the relay, `bands.go`): a 2048-point Hann FFT of each PCM chunk, 16 bands spaced evenly in octaves from
  40 Hz to 16 kHz, each the strongest bin in it, tilted 3 dB an octave about 1 kHz. 255 is the scale's top (3 dB
  above the loudest band, falling 3 dB a second), 0 is 48 dB under it.

## Trying it without the board

`tools/fake_relay.py` answers `MRV1` from the computer with made-up music. `tools/vu_check.py <ip>` asks a relay for
5 s of frames and prints them.

## The custom characters

The meters use the display's 8 custom characters per line (`protocol.md`), loaded once when they start. The amp loads
its own only at power-on, so after the meters have run its custom characters stay replaced until the amp is
switched off and on. None of the screens seen so far use them; if one turns up, a full capture of the power-on
frames would let the Pico put them back.
