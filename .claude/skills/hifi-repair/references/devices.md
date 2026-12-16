# Device notes for fault-finding

Pointers and traps, as of 2026-12-16. The current state is always in `devices/<name>/docs/`; trust it over this
file, and correct this file when they differ.

## Magnat MR 780 (`devices/mr780`), hybrid amplifier

- No service manual or schematic found. `docs/manual/` holds the owner's manual only.
- Read the **end** of `docs/measurements.md` and `docs/report-2026-12-16-rev4-pt.html`. Earlier diagnoses are
  superseded.
- Display dark since 2026-12-14. Measured: 0.4 V AC and DC at the display supply's input (joint 19) with the amp
  on; wiring whole from there to CN5 pin 10 (flat line 17, `ACC16.5V`). The feed is missing upstream: cable,
  amplifier board or transformer. Guide: `docs/display-fix-guide/`.
- Headphone output silent while REC OUT is normal. No measurement ties this to the display fault. Speakers are
  untested, and DC at their terminals is not measured.
- Line 4 is a logic line (10 kΩ pull-up), not a supply. Line 17 is a feed, not ground, although it beeped with the
  chassis in November.
- Interposer rev 2.2 gets both lines wrong. It must not go back in.
- The main board covers CN12, BL3 and the transformer plugs on the amplifier board.
- High voltage: the valve board and the SMPS board.

## Yamaha KX-393 (`devices/kx393`), cassette deck

- Service manual in `docs/manual/`, with a schematic and expected voltages. The mode table's line-mute row is
  wrong.
- The transformer is always on; STANDBY/ON is only a logic key.
- The display runs at up to −21 V, on the flat **next to** the lines the Pico uses. P10 reads −20 V in standby: no
  wire there.
- IC12's legs are 1.78 mm apart: solder bridges between neighbours made the mechanism run by itself.
- Recording erases tape: test with the record tabs broken off, or with no cassette.
- The Pico's current comes from IC14 (5 V regulator): its heat after an hour is still to be checked.

## Technics SL-3 (`devices/sl3`), linear-tracking turntable

- Service manual in `docs/manual/`. `docs/plan.md` ("Safety", "The wiring") was checked against the schematic.
  Check whether the unit has arrived: the notes were written before it did.
- The transformer is always connected; the power switch is on the low-voltage side.
- 12 V and 21 V sit next to the 5 V logic. Never solder on IC301's legs: the chip cannot be bought.
- The manual's board drawing is the solder side, so it is mirrored from above.
- Leave the tonearm, its board and its rope alone. Test keys without a record.

## SP103 (`devices/sp103`) and Yamaha CD-S300 (`devices/cds300`)

- Both bridges work; no open hardware fault is recorded in the notes used for this file.
- The CD-S300 has its service manual in `docs/manual/`. For the SP103 start with `docs/installation.md` and
  `docs/bench-wiring.md`.

## A device that is not here

Start with model, voltage label, serial and symptoms; find the service manual; take photos of each board from both
sides; list the supplies and where the dangerous voltages are. Then create `docs/measurements.md`.
