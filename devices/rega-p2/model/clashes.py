"""Looks for solids that run into each other through the whole cycle, for gaps that are too small, for the closed lid, and
for how far the fork sinks as it settles. Run export.py first: it reads its STL files.

    python3 devices/rega-p2/model/clashes.py OUT_FOLDER
"""
import itertools
import math
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import linkage

MOVING_ARM = ["arm", "weight", "stub"]
FORK = ["fork", "sleeves"]
SHELL = ["shell", "floor", "guides"]
INSIDE = [["carry_stepper", "pinion"], ["lift_stepper"], ["lift_crank"], ["home_switches"], ["sensor"]]
FIXED = SHELL + ["base", "cue_top", "cue_bar", "plinth", "hinge", "sensor", "carry_stepper", "home_switches", "lift_stepper"]
LIFTED_MOST = 6  # measured: the counterweight's underside goes from 23 down to 17 mm, the arm lifted by hand (docs/plan.md, "Sizes")
JOBS = 4  # chosen: leaves the computer usable
SINK = 0.5  # chosen, mm: the fork may stand this much lower than drawn and touch nothing but what it lies on
LEVER_ROOM = 2  # chosen, mm: the cue lever may stand this far from its measured place, any way
LID_ROOM = 2  # chosen, mm: between the shell and the closed lid, against errors of about 1.5 in the arm's place


def turned(folder, names, deg=0.0, down=0.0):
    body = "".join(f'import("{folder / n}.stl");' for n in names)
    return f"translate([0,0,{-down}]) rotate({-deg}) union() {{ {body} }}"


def moved(solids, x=0.0, y=0.0, z=0.0):
    return f"translate([{x},{y},{z}]) {{ {solids} }}"


def middle(path):
    """The volume and the centre of mass of a closed solid, x and y, from its STL file."""
    data, volume, sx, sy = path.read_bytes(), 0.0, 0.0, 0.0
    for i in range(struct.unpack_from("<I", data, 80)[0]):
        a, b, c = (struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * k) for k in range(3))
        v = (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        volume, sx, sy = volume + v, sx + v * (a[0] + b[0] + c[0]) / 4, sy + v * (a[1] + b[1] + c[1]) / 4
    return volume, sx / volume, sy / volume


def sinks(folder):
    """How far, mm, the fork's underside can come down anywhere, as its weight settles it on what holds it, wherever it turns."""
    f = linkage.FORK
    _, x, y = middle(folder / "fork.stl")
    radius, angle = math.hypot(x, y), math.atan2(x, y)
    at = lambda r, a: (r * math.sin(a), r * math.cos(a))
    rests = [(linkage.LINK["guide_r"], s * f["post_deg"], f["to_deg"]) for s in (-1, 1)] + [(f["pad_r"], a, f["tip_deg"]) for a in f["pads_deg"]]
    tabs = [(s * x, math.sqrt(f["tab_r"] ** 2 - x**2)) for s in (-1, 1) for x in f["tab_x"]]
    rim = [(r, math.radians(a)) for r in (33, 50) for a in (f["from_deg"], 0, f["to_deg"])] + [(49.6, math.radians(f["tip_deg"]))]  # rega.scad, fork()
    most = 0.0
    for degrees in range(-math.ceil(linkage.turns()["out_play"]), math.ceil(linkage.turn_for(f["a"], linkage.CARRY)) + 1):
        turn = math.radians(degrees)
        # Each hold: its place, how high the underside stands when it touches there, and whether it holds from below (1) or above (-1).
        holds = [(*at(r, math.radians(a)), -f["rest_gap"], 1) for r, a, end in rests if f["from_deg"] < a - degrees < end]
        holds += [(*p, f["tab_gap"], -1) for p in tabs]
        wx, wy = at(radius, angle + turn)
        best = None
        for three in itertools.combinations(holds, 3):  # it settles on three of them: the lowest place for its weight that all allow
            (ax, ay, az, _), (bx, by, bz, _), (cx, cy, cz, _) = three
            flat = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
            if abs(flat) < 1e-6:
                continue
            p = ((bz - az) * (cy - ay) - (cz - az) * (by - ay)) / flat
            q = ((bx - ax) * (cz - az) - (cx - ax) * (bz - az)) / flat
            height = lambda u, v: az + p * (u - ax) + q * (v - ay)
            if all(side * (height(u, v) - z) > -1e-6 for u, v, z, side in holds) and (best is None or height(wx, wy) < best[0]):
                best = height(wx, wy), min(height(*at(r, a + turn)) for r, a in rim)
        most = max(most, -best[1])
    return most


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
            near = lever(folder, ["lever", "clip"], 0)
            jobs.append((f"{title} the lever, {LEVER_ROOM} mm off its place", fork, "".join(moved(near, *way) for way in ((LEVER_ROOM, 0), (-LEVER_ROOM, 0), (0, LEVER_ROOM), (0, -LEVER_ROOM)))))
            low = moved(fork, z=-SINK)
            jobs.append((f"{title} what it passes over, {SINK} mm lower", low, turned(folder, ["base", "cue_top"]) + near + wire(p["pulled_y"])))
        jobs += [(f"parked, arm at {arm}: the fork and the arm", parked, turned(folder, MOVING_ARM, arm)),
                 (f"parked, weight at its lowest, {arm}", turned(folder, ["weight", "stub"], arm, LIFTED_MOST), turned(folder, SHELL + FORK))]
    for y in ("pulled_y", "parked_y", "nudge_y"):
        jobs += [(f"the pull at {y} and what is fixed", wire(p[y]), fixed), (f"the pull at {y} and the parked fork", wire(p[y]), parked)]
        # On its way the lever meets the wire at its peg only: the peg itself is left out here.
        for tenth in range(0, 11, 2) if y == "parked_y" else [0] if y == "pulled_y" else [2]:
            jobs.append((f"the pull at {y} and the lever, {tenth * 10} % down", wire(p[y]), lever(folder, ["lever"], tenth / 10)))
    for tenth in range(0, 11, 2):
        jobs.append((f"the lever, {tenth * 10} % down, the shell and the parked fork", lever(folder, ["lever", "clip"], tenth / 10), turned(folder, SHELL + FORK)))
    ours = turned(folder, SHELL + FORK + ["guides", "lift_stepper", "carry_stepper"])
    jobs += [(f"the closed lid and the add-ons, {LID_ROOM} mm {to}", turned(folder, ["lid"]), moved(ours, *way)) for to, way in (("to the right", (LID_ROOM, 0)), ("back", (0, LID_ROOM)))]
    jobs.append(("the shell and the arm's base", turned(folder, SHELL), turned(folder, ["base", "cue_top", "hinge"])))
    for i, group in enumerate(INSIDE):
        jobs.append((f"the shell and {group[0]}", turned(folder, SHELL), turned(folder, group)))
        jobs += [(f"{group[0]} and {other[0]}", turned(folder, group), turned(folder, other)) for other in INSIDE[i + 1:]]
    with ThreadPoolExecutor(JOBS) as pool:
        found = [x for x in pool.map(lambda j: clash(folder, j), [(i, *j) for i, j in enumerate(jobs)]) if x]
    print(len(jobs), "pairs looked at,", len(found), "clash")
    down = sinks(folder)
    if down > SINK:
        found.append("the fork sinks more than it may")
    print("the fork's edge comes down", round(down, 2), "mm at most as it settles")
    print("\n".join(found))
    return bool(found)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
