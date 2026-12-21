# Handoff: MR 780 interposer, rev 2.2 (2026-12-02)

**Out of date since 2026-12-14: rev 2.2 was made, installed and must not go back in, nor be ordered again.** See the top of
`docs/interposer.md` and `docs/circuit.md`, "Traps".

The independent review is done (review 3 in `docs/interposer.md`) and its changes are in the generators. What is
left is in "Still to do".

## Read first

- `devices/mr780/docs/interposer.md`: the design (choices, pin map, netlist, BOM, layout, firmware requirements,
  the three reviews and the answers, fab files, bring-up, acceptance criterion).
- `devices/mr780/docs/measurements.md`: every measurement on the amp. `docs/protocol.md`: the VFD protocol.
- This folder: `gen_schematic.py` (the netlist is here; the `.kicad_sch` is generated), `check_schematic.py`,
  `gen_pcb.py` (placement), `route.py`, `freeroute.sh`, `sexp.py`, `make_fab.py`, `lcsc_stock.py`; the board file: see "State".

## Owner's rules (non-negotiable)

- Nothing on the amp is cut, desoldered or modified; no fine-pitch hand soldering. The board plugs in with the
  flats only and is fully fab-assembled.
- Do not ask the owner to probe the display connector's legs (a slip already toggled the amp). Measurements happen at
  bring-up, through the board's pads and test points.
- Hobby project: never argue it in terms of a product or market.
- Chat in Portuguese; everything in the repo in English. No commits unless asked.

## State

- Rev 2.2 (review 3): R47-R49 4.7k in series with U1's I0 inputs (measured: the main board drives lines 1-3 with
  line 4 off, ~0.8 s at power-on and ~2.9 s at power-off; captures and log in `docs/measurements.md`), R13 4.7k,
  J1/J2 fitted with HDGC 1.0K-FX-21PWB (C2914080; JLCPCB has no 21-way JUSHUO) on the JUSHUO footprint with wider
  mounting pads, silkscreen r2.2, firmware requirements 7 and 8 (RP2350 erratum E9).
- Schematic: ERC 0; `check_schematic.py` -> "OK: 71 nets match, all rules hold".
- Board: routed again for rev 2.2 and current. DRC: 0 unconnected, 0 parity, three "footprint differs from the
  library" warnings, all intended (A1: courtyard moved off; J1, J2: wider mounting pads). 42 x 76 mm, 2 layers, the
  owner wants that size.
- Fab files in `fab/`, from this board: `interposer-gerbers.zip`, `bom-jlc.csv` (20 lines), `cpl.csv` (67
  placements), `ORDER.md` (options and what to check in the placement preview). `lcsc_stock.py 5`: every line in
  JLCPCB's library and in stock on 2026-12-02 (U1, C6771, only 87).
- The part rotations in `cpl.csv` follow the HAT's table (`JLC_ROTATION` in `make_fab.py`); they are confirmed
  only in JLCPCB's placement preview, which the owner has not seen yet.

## Commands

```sh
KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3   # pcbnew
CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli                                       # KiCad 10
python3 -I gen_schematic.py && python3 -I check_schematic.py
$KP route.py --export        # only if placement changed
./freeroute.sh               # the OWNER runs it (`! <path>/freeroute.sh`): auto mode blocks running the jar
$KP route.py --import        # rebuilds the board from gen_pcb.py + interposer.ses; also fine for value-only changes
$CLI pcb drc --refill-zones --severity-all --schematic-parity -o drc.rpt interposer.kicad_pcb
```

Freerouting 1.9.0 in `tools/freerouting/` (Java: `/opt/homebrew/opt/openjdk@21/bin/java`); an NPE in its log from
mouse-wheel scrolling over its window is harmless. Removing items through KiCad 10's Python crashes the save: move
them to another layer instead, and always rebuild from a fresh board.

## Still to do

1. The owner uploads `fab/` to JLCPCB and goes through `fab/ORDER.md`; a wrong rotation in the preview is fixed in
   `make_fab.py` and the files written again.
2. The flats: 21-way 1.0 mm, ~350 mm and ~100 mm, both types of each (`docs/interposer.md`, "BOM").
3. Before the board goes into the amp: insulating sheet on its back, a hold that leaves the amp untouched.
4. Firmware for the board (requirements in `docs/interposer.md`), after bring-up steps 1-4.
