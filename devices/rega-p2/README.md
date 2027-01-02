# Rega Planar 2 (devices/rega-p2)

The **Rega Planar 2**, a manual belt-drive turntable, walnut finish, RB220 arm.

**Being planned.** No bridge and no app. The first trials of a motor and of the sensors on the turntable are in
`docs/plan.md`, "Steps".

What the owner wants:

- **Nothing invasive.** The turntable is not opened, drilled or soldered, and its audio cables are not touched.
  Everything added is held with removable tape and comes off without a mark.
- **Delicate and discreet**: what is added should hardly be seen.
- **On or off, playing or not**, from a Pico 2 W with its own supply, whatever the amplifier is doing.
- **Roughly where in the record it is**, from the arm's angle.
- **The turntable worked from the app**: the motor started and stopped, the arm lifted, taken to the lead-in and
  lowered, and at the end brought back to its rest.
- **Going to a chosen song**, if it can be done, as on the SL-3.
- **As simple as it can be**, and all of it comes off again.

How, what limits it, the parts and what is open: [`docs/plan.md`](docs/plan.md).

## Readings

`captures/` has the sensors' raw readings on the turntable. The counterweight's are one number a line, four a second
(`bench/proximity.py`); the platter's are `ms proximity white-light` (`bench/platter_record.py`). The number in a
counterweight file's name is how far the board stood from the back edge, mm. What they show: `docs/plan.md`, "Steps".

## The model

`model/` holds the drawing of what would be added, with the turntable as a stand-in. Most sizes were measured on
2026-12-30. Only the parts of `trial.scad` are printed, to try the cue lever's pull; **nothing else is ready to print in plastic**.

| File | What it is |
|---|---|
| `linkage.json` | The sizes of the mechanism that carries the arm |
| `linkage.py` | Its motion, and a check that it arrives and stays clear |
| `rega.scad` | The solids (OpenSCAD), with the Pico, the drivers and the wires in the block |
| `export.py` | Makes `model.json`, which the page draws |
| `page.html` | The owner's 3D page, in Portuguese; published with `model.json` beside it |
| `clashes.py` | Looks for solids that run into each other through the cycle or the closed lid, gaps that are too small, how far the fork sinks, and whether it tips when a pin pushes; run after `export.py` |
| `trial.scad`, `trial.py` | The printed parts that try the cue lever's pull, and what writes their STL files and checks them; run after `export.py` |
| `template.pdf` | The outlines at full size on an A4, in Portuguese, to cut out of paper and lay on the turntable, centred on the arm's base |
| `template.py` | Makes `template.pdf` from `rega.scad`; run it again when the drawing changes |

```sh
python3 devices/rega-p2/model/linkage.py
python3 devices/rega-p2/model/export.py OUT_FOLDER
python3 devices/rega-p2/model/clashes.py OUT_FOLDER
python3 devices/rega-p2/model/trial.py OUT_FOLDER
python3 devices/rega-p2/model/template.py OUT_FOLDER   # template.pdf
```
