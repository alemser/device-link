# Rega Planar 2 (devices/rega-p2)

The **Rega Planar 2**, a manual belt-drive turntable, walnut finish, RB220 arm.

**Being planned.** Nothing mounted, no firmware and no app.

What the owner wants:

- **Nothing invasive.** The turntable is not opened, drilled or soldered, and its audio cables are not touched.
  Everything added is held with removable tape and comes off without a mark.
- **Delicate and discreet**: what is added should hardly be seen.
- **On or off, playing or not**, from a Pico 2 W with its own supply, whatever the amplifier is doing.
- **Roughly where in the record it is**, from the arm's angle.
- **The turntable worked from the app**: the motor started and stopped, the arm lifted, taken to the lead-in and
  lowered, and at the end brought back to its rest.
- **Changing tracks**, in time.

How, what limits it, the parts and what is open: [`docs/plan.md`](docs/plan.md).

## The model

`model/` holds the drawing of what would be added, with the turntable as a stand-in. Its sizes come from photos, so
**nothing in it is ready to print**.

| File | What it is |
|---|---|
| `linkage.json` | The sizes of the mechanism that carries the arm |
| `linkage.py` | Its motion, and a check that it arrives and stays clear |
| `rega.scad` | The solids (OpenSCAD) |
| `export.py` | Makes `model.json`, which the page draws |
| `page.html` | The owner's 3D page, in Portuguese; published with `model.json` beside it |
| `clashes.py` | Looks for solids that run into each other through the cycle; run after `export.py` |

```sh
python3 devices/rega-p2/model/linkage.py
python3 devices/rega-p2/model/export.py OUT_FOLDER
python3 devices/rega-p2/model/clashes.py OUT_FOLDER
```
