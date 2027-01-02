"""Draws trial.scad's parts to STL and looks for what runs into what, the lever lying, on its catch and between. Needs OpenSCAD.

    python3 devices/rega-p2/model/trial.py OUT_FOLDER      # the folder export.py filled
"""
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import linkage
from export import JOBS

SCAD = Path(__file__).parent / "trial.scad"
PARTS = ("stand", "crank", "rod", "clip", "ring")
TOUCH_MM3 = 0.05        # chosen: below this two faces only touch
PEG_MM3 = 7             # chosen: the peg bears on the window's end, as it must; 6.2 the most calculated, 2027-01-02
ARM_DEG = (0, -20, -35, -50)    # chosen: from the arm's rest to past the end of a side


def places():
    """Name, the rod's front end, the lever: pulled while it rises, then parked, then knocking it off its catch."""
    pull = linkage.LINK["pull"]
    for down in (0, 0.25, 0.5, 0.7):
        yield f"pulling {down}", max(pull["parked_y"], linkage.peg(down)[0]), down
    for down in (0, 0.8, 1):
        yield f"parked {down}", pull["parked_y"], down
    yield "nudge", pull["nudge_y"], 0.15


def volume(path):
    """Of a binary STL, mm3. OpenSCAD writes no file for an empty one."""
    if not path.exists():
        return 0
    data, total = path.read_bytes(), 0
    for i in range(struct.unpack_from("<I", data, 80)[0]):
        a, b, c = (struct.unpack_from("<3f", data, 84 + 50 * i + 12 * k) for k in (1, 2, 3))
        total += sum(a[k] * (b[k - 2] * c[k - 1] - b[k - 1] * c[k - 2]) for k in range(3))
    return total / 6


def draw(part, out, folder, values):
    lever, pull = linkage.LINK["lever"], linkage.LINK["pull"]
    sizes = {"part": f'"{part}"', "folder": f'"{folder}"', "foot": lever["foot"], "up": lever["up"], "travel_deg": lever["travel_deg"],
             "crank_y": linkage.LINK["crank"]["y"], "crank_r": pull["crank_r"], "reach": pull["reach_y"], "slot": pull["slot"],
             "catch_peg": list(linkage.peg(0)[:2]), "end_y": pull["pulled_y"], "peg_now": list(linkage.peg(0)[:2])} | values
    args = [x for k, v in sizes.items() for x in ("-D", f"{k}={v}")]
    out.unlink(missing_ok=True)
    done = subprocess.run(["openscad", "--backend=manifold", "--export-format", "binstl", *args, "-o", str(out), str(SCAD)],
                          capture_output=True, text=True, timeout=100)
    if "WARNING" in done.stderr or "ERROR" in done.stderr:
        raise SystemExit(f"{part}: {done.stderr}")
    return volume(out)


def main(folder):
    jobs = [(part, part, {}) for part in PARTS]
    for name, end_y, down in places():
        at = {"end_y": end_y, "down": down, "peg_now": list(linkage.peg(down)[:2])}
        jobs += [(part, f"{part}, {name}", at) for part in ("rod_still", "rod_clip", "crank_still", "clip_still")]
        jobs += [("arm_all", f"arm_all, {name}, arm {deg}", at | {"arm_deg": deg}) for deg in ARM_DEG]

    def run(job):
        part, name, values = job
        return draw(part, folder / f"trial_{''.join(c if c.isalnum() else '_' for c in name)}.stl", folder, values)

    with ThreadPoolExecutor(JOBS) as pool:
        found = list(pool.map(run, jobs))
    bad = 0
    for (part, name, _), size in zip(jobs, found):
        if part in PARTS:
            print(f"{name}: {size:.0f} mm3")
        elif size > (PEG_MM3 if part == "rod_clip" else TOUCH_MM3):
            bad += 1
            print(f"CLASH {name}: {size:.2f} mm3")
    print(len(jobs) - len(PARTS), "pairs,", bad, "clashes")
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if main(Path(sys.argv[1]).resolve()) else 0)
