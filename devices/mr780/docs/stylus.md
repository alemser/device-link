# The stylus's wear on the display

On PHONO, and on any input the owner says has a turntable behind it, line 2 of the VFD shows the wear of that
turntable's stylus as the Oceano board counts it:

```
  Rega Planar 3          line 1: the input, as the owner named it
Stylus  136h 14%         line 2: hours played and wear
```

From 90 % wear the line reads `Stylus worn  95%`.

- **Always on.** There is nothing to turn on: if the Pico finds an Oceano board with a stylus on the
  input's turntable, the line shows. No board, no stylus known on that input, or no answer for 10 minutes: nothing shows, and the amp's line 2
  is left alone. Another turntable's stylus is never shown in its place.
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
GET /catalog/styli    which stylus is on which turntable ─┐
GET /rig/equipment    which turntable is on which input  ─┴►  mr780-vu-relay  ── UDP 7092 ──►  Pico (stylus.py)  ──►  line 2 (glass.py)
  (both from groove-catalog's port)                           reads them at most once a minute,
                                                              only while a Pico asks
```

**What the owner sets, in the Oceano:** the turntable each stylus is on, and the input of this amp each turntable is
wired to. A turntable with either missing shows nothing, and so does an input with two pieces of equipment wired to
it. With one stylus on and no turntable named, that stylus shows on every input with a turntable.

The same relay that sends the meters' levels (`vu.md`) answers on the same port. Nobody types the board's address:
the Pico asks the whole network until a board answers, then that board alone, and the whole network again after
200 s without an answer.

| Direction | Bytes | |
|---|---|---|
| Pico → relay | `MRS2` and the bridge's name (`MR780-D85E`) | every 60 s once a reading came, every 10 s until then |
| relay → Pico | `MS`, version 2, flags; then for each input with a stylus: uint8 length, the input's id, uint16 hours, uint8 wear | little-endian |

The name is there because the rig keeps the wiring of each amplifier apart. Flags: bit 0 the catalog was read. An id
of length 0 stands for every input. Hours are rounded (at most 65535), wear is the percentage rounded (at most 255).
An answer with bit 0 clear (the catalog down, or not read yet) leaves the Pico's last reading as it was. The relay
reads the catalog in the background when its reading is a minute old, so the first answer after a quiet spell carries
the older reading and the next one the new. The Pico keeps every input's wear, so the line changes with the input.

The relay also answers `MRS1`, for a bridge whose firmware knows of one stylus only (a bridge can go back to one):
7 bytes, with the stylus the catalog gives a client that names no turntable (`relay/stylus.go`). A relay that knows
only `MRS1` doesn't answer `MRS2`, and nothing shows: **the relay is installed before the firmware**.

`GET /writer` shows what the Pico has: `stylus` (the board, each input's hours, wear and line, the ages) and
`turntables`.

## Checking it

```sh
make -C relay deploy HOST=oceano@<ip>       # first: the relay that knows MRS2
python3 tools/send.py                       # the bridge with stylus.py
curl -s http://mr780.local/writer | python3 -m json.tool | grep -A20 '"stylus"'
```

With the amp on PHONO and line 2 blank, the tube shows the line; the app's display shows it too (`glass` in
`/state`).
