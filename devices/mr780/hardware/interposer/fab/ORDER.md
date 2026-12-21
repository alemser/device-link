# MR 780 interposer, rev 2.2: JLCPCB order

> **Do not order these files again.** Rev 2.2 has three design errors (U1 powered from line 4; lines 5 and 17 tied to
> ground) and damaged the amp on 2026-12-14. Kept as the record of the order of 2026-12-02. The board's state:
> `docs/interposer.md`.

What to upload and which options to pick. The files are written by `../make_fab.py` from the routed board; do not
edit them by hand. `python3 -I ../lcsc_stock.py 5` checks every BOM line against JLCPCB's parts library on the day.

## Files

| Upload step | File |
|---|---|
| PCB (Gerbers and drill) | `interposer-gerbers.zip` |
| Assembly BOM | `bom-jlc.csv` |
| Assembly placement (CPL) | `cpl.csv` |

## PCB options

| Option | Value |
|---|---|
| Layers | 2 |
| Dimensions | 42 × 76 mm (read from the Gerbers) |
| Material, thickness | FR-4, 1.6 mm |
| Min track / spacing | 0.2 mm / 0.2 mm (standard) |
| Min hole | 0.3 mm vias (0.6 mm pad); 1.0 mm holes for the sockets and J3 |
| Surface finish | Lead-free HASL (RoHS); the finest pitch is the FFC connectors' 1.0 mm |
| Solder mask / silkscreen | Any colour / white |
| Mark on PCB | Remove Mark |
| Quantity | 5 (the minimum) |

## Assembly options

| Option | Value |
|---|---|
| PCBA type | Standard (the two sockets are through-hole) |
| Assembly side | Top only |
| Quantity assembled | 2 is enough (one to fit, one spare); 5 costs little more, almost all of the price is fixed |
| Through-hole | SK1 and SK2, the two 1 × 20 sockets (LCSC C2905423), fitted on top and soldered from the back. If the quote refuses them, leave them off: they are then the only hand soldering, at 2.54 mm |
| Edge rails / fiducials | Added by JLCPCB |
| Depanel boards & edge rail before delivery | Yes |
| Confirm parts placement | Yes: the order waits for your approval of the placement |

Not fitted, on purpose: J3 (six bare pads, top-right) and the eleven test points. The quote must not add parts there.

## Before paying

- Every BOM line matched to its LCSC part and in stock. Extended parts (a setup fee each): J1/J2 (C2914080), U1
  (C6771), U2 (C34565), Q1–Q6 (C52895), the sockets (C2905423). Everything else is basic. U1's stock was low on
  2026-12-02 (87): if it is gone, Nexperia's 74HCT157D (C5969) is the same part.
- No "align automatically?" prompt after the CPL upload: the CPL is in the Gerbers' coordinates.
- The placement preview, top side, the board upright (J1 on the top edge, the Pico's outline on the right):
  - **J1 and J2**: each connector's solder legs sit on the row of 21 pads, its two side tabs on the two large pads,
    and its mouth faces **outwards** (J1 up, over the top edge; J2 to the left, over the left edge). The part is
    HDGC's on a footprint drawn for JUSHUO's twin: a small offset of the tabs on their pads is expected, the legs
    must be centred on theirs.
  - **U1** (under the Pico's outline): the pin-1 dot at the top-left corner of the chip. **U2** (top-right): the
    pin-1 dot at the bottom-left, on the silkscreen triangle.
  - **D1** (bottom-left): the cathode bar on the left, towards C2, as on the silkscreen.
  - **Q1–Q6** (left column): the single leg on the right, the two legs on the left.
  - **SK1, SK2**: one strip over each row of 20 holes of the Pico's outline.
  A wrong rotation is fixed in `JLC_ROTATION` in `../make_fab.py`, not by hand in the preview.
- The flats are not part of this order: 21-way, 1.0 mm pitch, ~350 mm and ~100 mm, each in both types (same-side
  and opposite-side contacts). `docs/interposer.md`, "BOM".

## When the boards arrive

Superseded: `docs/interposer.md`, "What is left". The Pico 2 WH plugs into the sockets with its USB end at the board's bottom edge and its antenna towards J1.
