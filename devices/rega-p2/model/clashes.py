"""Looks for solids that run into each other through the whole cycle. Run export.py first: it reads its STL files.

    python3 devices/rega-p2/model/clashes.py OUT_FOLDER
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import linkage

MOVING_ARM = ["arm", "weight", "stub"]
FORK = ["fork", "sleeves"]
SHELL = ["shell", "floor", "guides"]
INSIDE = [["carry_stepper", "pinion"], ["lift_stepper"], ["lift_crank"], ["home_switches"], ["sensor"]]
FIXED = SHELL + ["base", "cue_top", "plinth", "hinge", "sensor", "carry_stepper", "home_switches", "lift_stepper"]
LIFTED_MOST = 6  # measured: the counterweight's underside goes from 23 down to 17 mm, the arm lifted by hand (docs/plan.md, "Sizes")
JOBS = 4  # chosen: leaves the computer usable


def turned(folder, names, deg=0.0, down=0.0):
    body = "".join(f'import("{folder / n}.stl");' for n in names)
    return f"translate([0,0,{-down}]) rotate({-deg}) union() {{ {body} }}"


def rod(p, q, r=0.5):
    return f"hull() {{ translate({list(p)}) sphere({r}); translate({list(q)}) sphere({r}); }}"


def wire(y):
    """The pull with its slot's front end at y."""
    p = linkage.LINK["pull"]
    pin, knee, turn, (x, front, z) = linkage.pull(y)
    h, back = p["slot_half"] + .5, front + p["slot"] + .5
    c = [(x, front - .5, z - h), (x, front - .5, z + h), (x, back, z + h), (x, back, z - h)]
    path = [pin, knee, turn, (x, back, z)]
    return "".join(rod(c[i], c[(i + 1) % 4]) for i in range(4)) + "".join(rod(*path[i:i + 2]) for i in range(3))


def lever(folder, names, down):
    """The cue lever, from its catch (0) to all the way down (1)."""
    y0, z0 = linkage.LINK["lever"]["axis"]
    body = "".join(f'import("{folder / n}.stl");' for n in names)
    return f'translate([0,{y0},{z0}]) rotate([{linkage.LINK["lever"]["travel_deg"] * down},0,0]) translate([0,{-y0},{-z0}]) {{ {body} }}'


def clash(folder, job):
    i, title, one, two = job
    src, out = folder / f"clash{i}.scad", folder / f"clash{i}.stl"
    src.write_text(f"intersection() {{ union() {{ {one} }} union() {{ {two} }} }}")
    done = subprocess.run(["openscad", "--backend=manifold", "--export-format", "binstl", "-o", str(out), str(src)],
                          capture_output=True, text=True, timeout=60)
    empty = "Current top level object is empty" in done.stderr
    if done.returncode and not empty:
        raise SystemExit(f"{title}: {done.stderr}")
    src.unlink()
    out.unlink(missing_ok=True)
    return None if empty else title


def main(folder):
    p, on_cue = linkage.LINK["pull"], linkage.LINK["weight"]["lifted_drop"]
    fixed, parked = turned(folder, FIXED), turned(folder, FORK)
    jobs = []
    for arm in range(0, int(linkage.FREE) + 1, 6):
        for way in "ab" if arm <= linkage.CARRY else "b":  # the arm pushed by a pin, lifted; the lever stands on its catch
            turn = linkage.turn_for(linkage.FORK[way], arm)
            fork, title = turned(folder, FORK, turn), f"pin {way.upper()}, arm at {arm}: the fork and"
            jobs += [(f"{title} the arm", fork, turned(folder, MOVING_ARM, arm, on_cue)), (f"{title} what is fixed", fork, fixed),
                     (f"{title} the lever", fork, lever(folder, ["lever", "clip"], 0)), (f"{title} the pull", fork, wire(p["pulled_y"]))]
        jobs += [(f"parked, arm at {arm}: the fork and the arm", parked, turned(folder, MOVING_ARM, arm)),
                 (f"parked, weight at its lowest, {arm}", turned(folder, ["weight", "stub"], arm, LIFTED_MOST), turned(folder, SHELL + FORK))]
    for y in ("pulled_y", "parked_y", "nudge_y"):
        jobs += [(f"the pull at {y} and what is fixed", wire(p[y]), fixed), (f"the pull at {y} and the parked fork", wire(p[y]), parked)]
        # On its way the lever meets the wire at its peg only: the peg itself is left out here.
        for tenth in range(0, 11, 2) if y == "parked_y" else [0] if y == "pulled_y" else [2]:
            jobs.append((f"the pull at {y} and the lever, {tenth * 10} % down", wire(p[y]), lever(folder, ["lever"], tenth / 10)))
    for tenth in range(0, 11, 2):
        jobs.append((f"the lever, {tenth * 10} % down, the shell and the parked fork", lever(folder, ["lever", "clip"], tenth / 10), turned(folder, SHELL + FORK)))
    jobs.append(("the shell and the arm's base", turned(folder, SHELL), turned(folder, ["base", "cue_top", "hinge"])))
    for i, group in enumerate(INSIDE):
        jobs.append((f"the shell and {group[0]}", turned(folder, SHELL), turned(folder, group)))
        jobs += [(f"{group[0]} and {other[0]}", turned(folder, group), turned(folder, other)) for other in INSIDE[i + 1:]]
    with ThreadPoolExecutor(JOBS) as pool:
        found = [x for x in pool.map(lambda j: clash(folder, j), [(i, *j) for i, j in enumerate(jobs)]) if x]
    print(len(jobs), "pairs looked at,", len(found), "clash")
    print("\n".join(found))
    return bool(found)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
