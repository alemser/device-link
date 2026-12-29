"""Looks for solids that run into each other through the whole cycle. Run export.py first: it reads its STL files.

    python3 devices/rega-p2/model/clashes.py OUT_FOLDER
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import linkage

MOVING_ARM = ["arm", "weight", "stub"]
FIXED = ["shell", "floor", "base", "cue_top", "plinth", "sensor", "carry_stepper", "home_switches", "lift_stepper"]
INSIDE = ["sensor", "carry_stepper", "drum", "home_switches", "pulley_a", "pulley_b", "lift_stepper", "lift_crank"]
SPRING_D = 2.4  # chosen: the extension spring in each thread
JOBS = 4  # chosen: leaves the computer usable


def turned(folder, names, pivot=(0, 0), deg=0.0):
    body = "".join(f'import("{folder / n}.stl");' for n in names)
    x, y = pivot
    return f"translate([{x},{y},0]) rotate({-deg}) translate([{-x},{-y},0]) union() {{ {body} }}"


def rod(p, q, r=0.5):
    return f"hull() {{ translate({list(p)}) sphere({r}); translate({list(q)}) sphere({r}); }}"


def slot(p, knee, end):
    x, h = p["end_x"], p["slot_half"] + .5
    front, back = end[1] - .5, end[1] + p["slot"] + .5
    c = [(x, front, end[2] - h), (x, front, end[2] + h), (x, back, end[2] + h), (x, back, end[2] - h)]
    return "".join(rod(c[i], c[(i + 1) % 4]) for i in range(4)) + rod(knee, (x, back, end[2]))


def poses():
    """[arm, finger A, finger B] in degrees: going in, coming home, and the arm moved by hand."""
    a, b = linkage.LINK["a"], linkage.LINK["b"]
    out = []
    for title, f in (("in", a), ("home", b)):
        for arm in range(0, 51, 5):
            turn = linkage.turn_for(f, arm)
            out.append((f"{title}, arm at {arm}", arm, linkage.angle(a, turn), linkage.angle(b, turn)))
    out += [(f"parked, arm at {d}", d, a["parked_deg"], b["parked_deg"]) for d in range(0, 51, 5)]
    return out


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
    pa, pb = linkage.LINK["a"], linkage.LINK["b"]
    jobs = []
    for title, arm, a, b in poses():
        fa = turned(folder, ["finger_a", "sleeve_a", "pulley_a"], pa["pivot"], a - pa["parked_deg"])
        fb = turned(folder, ["finger_b", "sleeve_b", "pulley_b"], pb["pivot"], b - pb["parked_deg"])
        moving = turned(folder, MOVING_ARM, deg=arm)
        fixed = turned(folder, FIXED)
        jobs += [(f"{title}: the arm and what is fixed", moving, turned(folder, FIXED[:2] + ["sensor"])),
                 (f"{title}: finger A and the arm", fa, moving), (f"{title}: finger B and the arm", fb, moving),
                 (f"{title}: finger A and what is fixed", fa, fixed), (f"{title}: finger B and what is fixed", fb, fixed),
                 (f"{title}: the two fingers", fa, fb)]
    jobs += [("the shell and the arm's base", turned(folder, ["shell", "floor"]), turned(folder, ["base", "cue_top"])),
             ("the shell and what is in it", turned(folder, ["shell"]), turned(folder, INSIDE))]
    for name, f in (("A", pa), ("B", pb)):  # each thread, with its spring in the middle
        p, q = linkage.thread(f)
        at = [[u + (v - u) * k for u, v in zip(p, q)] for k in (0.35, 0.65)]
        line = rod(p, q, 0.2) + rod(*at, SPRING_D / 2)
        jobs += [(f"thread {name} and what is fixed", line, turned(folder, FIXED + ["lift_crank"])),
                 (f"thread {name} and the other pulley", line, turned(folder, ["pulley_b" if name == "A" else "pulley_a"]))]
    p = linkage.LINK["pull"]
    y0, z0 = linkage.LINK["lever"]["axis"]
    for y in ("pulled_y", "parked_y", "nudge_y"):
        pin, knee, end = linkage.pull(p[y])
        wire = rod(pin, knee) + slot(p, knee, end)
        jobs.append((f"the pull at {y} and what is fixed", wire, turned(folder, FIXED)))
        jobs += [(f"the pull at {y} and finger B, {t}", wire, turned(folder, ["finger_b", "sleeve_b"], pb["pivot"], b - pb["parked_deg"]))
                 for t, _, _, b in poses()]
        # On its way the lever meets the wire at its peg only: the peg itself is left out here.
        for down in range(0, 11) if y == "parked_y" else [0] if y == "pulled_y" else [2]:
            turn = linkage.LINK["lever"]["travel_deg"] * down / 10
            lever = f'translate([0,{y0},{z0}]) rotate([{turn},0,0]) translate([0,{-y0},{-z0}]) {{ import("{folder}/lever.stl"); }}'
            jobs.append((f"the pull at {y} and the lever, {down * 10} % down", wire, lever))
            jobs.append((f"the lever, {down * 10} % down, and what is fixed", lever, turned(folder, FIXED[:2])))
    with ThreadPoolExecutor(JOBS) as pool:
        found = [x for x in pool.map(lambda j: clash(folder, j), [(i, *j) for i, j in enumerate(jobs)]) if x]
    print(len(jobs), "pairs looked at,", len(found), "clash")
    print("\n".join(found))
    return bool(found)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
