# The stylus's wear on the display

On PHONO, and on any input the owner says has a turntable behind it, line 2 of the VFD shows the stylus's wear as
the Oceano board counts it:

```
  Rega Planar 3          line 1: the input, as the owner named it
Stylus  136h 14%         line 2: hours played and wear
```

From 90 % wear the line reads `Stylus worn  95%`.

- **Always on.** There is nothing to turn on: if the Pico finds an Oceano board with a stylus mounted, the line shows.
  No board, no stylus mounted in its catalog, or no answer for 10 minutes: nothing shows, and the amp's line 2
  is left alone.
- **The amp wins.** Line 2 is the amp's for whatever it puts there (the volume while it changes, `Mute On`); the wear
  shows only while the amp leaves line 2 blank, so it comes back a few seconds after the volume is turned.
- **The meters win.** With the meters on (`vu.on`) and music playing, they take both lines as before; the wear
  comes back when they leave.
- **Which inputs.** PHONO always. Besides it, any of the analogue line inputs (CD, DVD, AUX 1, AUX 2, TAPE,
  LINE IN), for a turntable with its own phono stage: in the app, hold the input on the Source page and switch
  "A turntable plays into it" on. Linking a turntable from the network to the input switches it on by itself. USB,
  Bluetooth, FM, DAB and the digital inputs are never offered. Kept on the bridge (settings `turntables`).

## Where it comes from

```
groove-catalog  GET /catalog/stylus  ──►  mr780-vu-relay  ── UDP 7092 ──►  Pico (stylus.py)  ──►  line 2 (glass.py)
  (stylus_hours_total, wear_percent)       read at most once a minute,
                                           only while a Pico asks
```

The same relay that sends the meters' levels (`vu.md`) answers on the same port. Nobody types the board's address:
the Pico asks the whole network until a board answers, then that board alone, and the whole network again after
200 s without an answer.

| Direction | Bytes | |
|---|---|---|
| Pico → relay | `MRS1` | every 60 s once a reading came, every 10 s until then |
| relay → Pico | 7 | `MS`, version 1, flags, uint16 hours, uint8 wear; little-endian |

Flags: bit 0 the catalog was read, bit 1 a stylus is mounted (only then hours and wear count). Hours are rounded
(at most 65535), wear is the percentage rounded (at most 255). An answer with bit 0 clear (the catalog down, or not
read yet) leaves the Pico's last reading as it was. The relay reads the catalog in the background when its reading is
a minute old, so the first answer after a quiet spell carries the older reading and the next one the new.

`GET /writer` shows what the Pico has: `stylus` (the board, hours, wear, the line, the ages) and `turntables`.

## Checking it

```sh
make -C relay deploy HOST=oceano@<ip>       # the relay that knows MRS1
python3 tools/send.py                       # the bridge with stylus.py
curl -s http://mr780.local/writer | python3 -m json.tool | grep -A8 '"stylus"'
```

With the amp on PHONO and line 2 blank, the tube shows the line; the app's display shows it too (`glass` in
`/state`).
