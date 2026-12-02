# Handoff: MR 780 interposer, rev 2.1 (2026-12-02)

For a fresh session: an independent review of rev 2.1, then the fab files for JLCPCB (PCB + assembly).

## Read first

- `devices/mr780/docs/interposer.md`: the design (choices, pin map, netlist, BOM, layout, firmware requirements,
  both external reviews and the answers, bring-up, acceptance criterion).
- `devices/mr780/docs/measurements.md`: every measurement on the amp. `docs/protocol.md`: the VFD protocol.
- This folder: `gen_schematic.py` (the netlist is here; the `.kicad_sch` is generated), `check_schematic.py`,
  `gen_pcb.py` (placement), `route.py`, `freeroute.sh`, `sexp.py`; `interposer.kicad_pcb` is routed and current.

## Owner's rules (non-negotiable)

- Nothing on the amp is cut, desoldered or modified; no fine-pitch hand soldering. The board plugs in with the
  flats only and is fully fab-assembled.
- Do not ask the owner to probe the display connector's legs (a slip already toggled the amp). Measurements happen at
  bring-up, through the board's pads and test points.
- Hobby project: never argue it in terms of a product or market.
- Chat in Portuguese; everything in the repo in English. No commits unless asked.

## State

- Rev 2.1: ERC 0; `check_schematic.py` → "OK: 68 nets match, all rules hold"; DRC 0 unconnected, 0 schematic-parity,
  one intended item (Pico footprint differs from the library: courtyard moved off so parts sit under the socketed
  module). Board 42 × 76 mm, 2 layers, the owner wants it to stay that size.
- Two external reviews (ChatGPT) answered: tables in `interposer.md`, section "Reviews". Review 2 approved the
  architecture and asked for rev 2.1, which is done.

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

1. Independent review of rev 2.1 (schematic and board), not anchored on the earlier reviews.
2. Fab files, adapting the HAT's tools in `~/Projects/groove-system/hardware/tools/` (`make_fab.py`, `make_bom.py`,
   `lcsc.py`): Gerbers, drill, BOM with verified LCSC part numbers, CPL with JLCPCB rotations.
3. J1/J2 (JUSHUO AFA07-S21FCA-00, 21P 1.0 mm, bottom contacts): check the KiCad footprint against the maker's drawing
   (pitch, contact side, latch, body height, pads and tabs).
4. Pico sockets: pick the real part (2 × 20 female, 2.54 mm, 8.5 mm high; the SMD parts under the Pico are ≤ 1.75 mm).
5. J3 is pads only (DNP, excluded from BOM and CPL).
