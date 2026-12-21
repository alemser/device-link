# Interposer mount

A printed part that holds the interposer on the steel U bracket above the main board. **Draft, 2026-12-19: do not print
the full part yet**, several dimensions are estimates. Nothing has been printed or tried.

| File | What it is |
|---|---|
| `interposer-mount.scad` | The model (OpenSCAD); every dimension is a variable at the top |
| `channel-fit-test.stl` | Short piece to try the tongue in the channel and on the end screw; can be printed now |
| `interposer-mount-draft.stl` | The full part with the estimates below |
| `bracket-channel-width.jpg`, `bracket-hole.jpg` | The owner's caliper photos |

## Design

- A tongue (11.9 mm) sits in the channel, whose open side faces up, and the bracket's own left end screw holds it.
- A flat 42 x 76 mm platform, the interposer's outline, takes the board with double-sided tape (the board has no
  mounting holes). Blind pockets clear the header tails, and the plastic insulates the board's back from the steel.
- The board lies across the bracket, J1 at the rear towards CN8, starting 29 mm from the bracket's left end: the owner
  wants it clear of the heatsink, which reaches about 10 mm under the bracket's end (scaled from a photo).
- 3 mm of air between the bracket's walls and the platform, for the cable ties.
- PETG or ASA, not PLA (heat). Printed as exported, platform on the bed, no supports.

## Dimensions

Measured by the owner, 2026-12-19: channel 12.3 mm inside; end hole 2.9 mm; the CN8 flat is 100 mm in total, a few
millimetres of which go into each connector.

Still to measure, with the bracket in the amp:

| What | Value in the model |
|---|---|
| Depth of the U, inside | 8 mm (estimate) |
| Left end of the bracket to the centres of its first two holes | 8.5 and 64.5 mm (scaled from a photo) |
| End screw: head diameter and thread length (1.6 mm of plastic goes under the head) | 7.5 mm pocket (estimate) |
| Free height from the top of the U's walls to the amp's cover | needs about 27 mm plus clearance |
| U's rear wall to CN8, horizontally | not in the model: decides how far back the platform sits |
| Height of CN8's top against the top of the U's walls | not in the model: room for the flat's bend |
| Left end of the bracket to the middle of CN8 | about 50 mm (scaled from a photo): J1 is centred there |

The flat enters CN8 from above and J1 from the rear, so it needs room for a gentle bend.

The mount does not change when the interposer may go back in: only after the board has passed every step in
`../../docs/interposer.md`, "What is left".
