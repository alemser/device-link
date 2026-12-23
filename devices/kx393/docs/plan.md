# Plan: safety, wiring, what is open

How the deck was planned and modified, step by step: `history/plan-2026-11.md`. The service manual's facts are in
`research.md`, every reading in `measurements.md`.

## Safety

- The KX-393 plugs straight into the mains (230 V) and **the transformer is always on**: STANDBY/ON is a logic key,
  not a switch. Unplug the deck before opening it and before touching anything inside.
- **The display runs at up to −21 V**, and its filament at about −16 V with 4.8 V AC on top. Both sit on the 27-way
  flat, **next to** the lines the Pico uses (`KEY1`, `KEY2`, `REM`, `+5V`). A slipped probe or a solder bridge there
  puts −21 V on a Pico pin. Solder those joints with the plug out, and check each one for shorts with the beeper.
- **The logic is 5 V.** The RP2350's pins tolerate 5 V only while the Pico itself is powered. The Pico takes its
  power from the deck's own +5 V, so both come and go together. The four state wires are plain, with no resistors (the
  owner's choice): their pins are inputs only, never driven, with the input buffer on only while read.
- **Recording erases tape.** Every IR test uses a cassette with both record tabs broken off, or no cassette.
- **Never plug the Pico into a computer's USB while it is in the deck**: USB would feed the deck's logic. Updates go
  over Wi-Fi.
- Pico wires only on existing through-hole joints (the flat's joints on the front board, the microcontroller's legs),
  never on SMD pads. Each wire held with hot glue or kapton tape. Nothing removed: to undo, unsolder the wires.

## The wiring

Eight wires on existing joints. On the front board, at the 27-way flat's joints (`CB8`, seen from behind, line 1 at the
left end):

| Wire | `CB8` line | Joint | Pico pin | What for |
|---|---|---|---|---|
| Black | 1, `G` | top 1 | 3 (GND) | Ground |
| Yellow | 2, `KEY1` | bottom 1 | 10 (GP7) | STANDBY/ON: pulled low only |
| Teal | 4, `REM` | bottom 2 | 9 (GP6) | The remote's codes: pulled low only |
| Olive | 6, `+5V` | bottom 3 | 39 (VSYS), to confirm against 40 | Power, also in standby |

On the main board, under the microcontroller (`IC12`), four plain wires:

| Wire | Leg | Signal | Pico pin |
|---|---|---|---|
| Purple | 7 | Reel pulse | 17 (GP13) |
| Yellow (a second one) | 21 | Bias, low when on | 14 (GP10) |
| Brown | 23 | Capstan motor | 11 (GP8) |
| Grey | 32 | Rec/PB select, high in play | 16 (GP12) |

The display is driven straight by the microcontroller, with no bus to listen to, so the state comes from these lines
(`firmware/deck.py` says how, and what they can't tell). Reading the display itself would take 19 wires at up to
−21 V, each with a level shifter.

The remote: the deck answers both addresses, 7F and 7A, but **ignores a single frame**. Each key goes out as 6 in a row.

## Open

**Closed by the owner on 2026-12-23**: the device is complete as it is. What follows is known and left undone; none of it
is planned.

- The quiet radio (4 dBm) runs in the deck but is in no firmware release: the newest is `56e00a08`, of 2026-12-16. The
  app doesn't offer it, since the deck runs a version no release has.
- `IC14` (the 5 V regulator, 300 mA): feel its heat after an hour with the Pico on. If it runs hot, feed the Pico from
  `VB` (26.6 V) through a small buck converter.
- Record, rec mute and the rec pause and recording states: with a recordable tape.
- STANDBY/ON pressed on the panel: whether the state follows.
- Which pin the olive wire is on, 39 or 40.

## Next time the deck is open

Only if it is opened for another reason. Wanted by the owner, left out of the first four wires. All on `IC12`,
soldered underneath as the others (`docs/measurements.md`):

| What | Wire | Needs |
|---|---|---|
| Read Dolby (off, B, C) | Legs 29 (Dolby 1) and 30 (Dolby 2), 0 to 5 V | Two plain wires, two free Pico pins; the pad's input buffer off between readings, as in `lines.py` |
| Read the MPX filter | Leg 31 | One plain wire |
| Press DOLBY NR, AUTO TAPE TUNING, MEMORY, MUTE/SEARCH | `KEY2` (leg 2, or `CB8` top 2): each key grounds it through its own resistor (2.5 kΩ for DOLBY NR, `docs/research.md`) | One wire and one resistor per key, each on its own Pico pin; the owner has none of these values |
| On or standby, for sure | `P10` (leg 33): −20 V in standby | A divider (6 × 47 kΩ in series, 1 × 47 kΩ to 3V3), or another leg found to differ |

## Ideas

| Idea | What it is | Needs |
|---|---|---|
| Record the CD | The CD-S300 bridge starts the disc, the KX-393 bridge goes from rec pause to record: CD synchronised recording over Wi-Fi | The transport known on both |
| VU source | The peak meters, from the display lines, as the VU source for the SP103 and MR 780 | The 19 display lines (above) |
| Counter to time | The counter counts reel turns; with the tape length it becomes minutes left | The reel pulse |
| Tape library | Name a cassette once (`groove-catalog`), with the counter readings of its songs | The counter |
| Rewind at the end | When the tape ends (the deck stops by itself), rewind | The transport |
