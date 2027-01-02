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
SHELL = ["shell", "floor", "guides", "keeper"]
# The pinion is not checked against the fork: they mesh, and the teeth are drawn for show.
INSIDE = [["carry_stepper", "pinion"], ["lift_stepper"], ["lift_crank"], ["home_switches"], ["sensor"], ["pico"], ["pico_bar"], ["drivers"], ["wiring"], ["cable"], ["platter_wires"]]
FIXED = SHELL + ["base", "cue_top", "cue_bar", "plinth", "hinge", "sensor", "carry_stepper", "home_switches", "lift_stepper"]
LIFTED_MOST = 6  # measured: the counterweight's underside goes from 23 down to 17 mm, the arm lifted by hand (docs/plan.md, "Sizes")
JOBS = 4  # chosen: leaves the computer usable
PLASTIC_G_MM3 = 1.24e-3  # assumed: PLA, printed solid
SINK = 0.5  # chosen, mm: the fork may stand this much lower than drawn and touch nothing but what it lies on
LEVER_ROOM = 2  # chosen, mm: the cue lever may stand this far from its measured place, any way
LID_ROOM = 2  # chosen, mm: between the shell and the closed lid, against errors of about 1.5 in the arm's place


def solids(folder, names):
    """The parts, to be put in a drawing. A missing one stops the check: OpenSCAD would take it as empty, so as clear of everything."""
    for name in names:
        if not (folder / f"{name}.stl").is_file():
            raise SystemExit(f"{name}.stl is not in {folder}: run export.py first")
    return "".join(f'import("{folder / n}.stl");' for n in names)


def turned(folder, names, deg=0.0, down=0.0):
    return f"translate([0,0,{-down}]) rotate({-deg}) union() {{ {solids(folder, names)} }}"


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


def pushed(way, push, degrees, arm_deg, weight_n, x, y):
    """Where the fork's load acts, x and y, when it drives a pin with this push, N at the pin's radius, and the arm pushes back."""
    pin, w = linkage.FORK[way], linkage.LINK["weight"]
    under, reach = linkage.contact(pin)
    r, a = linkage.FORK["pin_r"], math.radians(pin["parked_deg"] + degrees)
    side = push * r / math.sqrt(r**2 - reach**2)
    down, height = side * linkage.lift(pin), w["axis_z"] - under - linkage.FORK["z"]
    turn, load = math.radians(arm_deg), weight_n + down
    lean = pin["side"] * side * height  # away from the counterweight, N mm
    return (weight_n * x + down * r * math.sin(a) + lean * math.cos(turn)) / load, (weight_n * y + down * r * math.cos(a) - lean * math.sin(turn)) / load


def sinks(folder, push):
    """How far, mm, the fork's underside can come down anywhere, wherever it turns, under its weight and this push on a pin; infinite if it tips over.

    The pinion's own push on the fork is left out.
    """
    f = linkage.FORK
    volume, x, y = middle(folder / "fork.stl")
    weight_n = volume * PLASTIC_G_MM3 * 9.81e-3
    radius, angle = math.hypot(x, y), math.atan2(x, y)
    at = lambda r, a: (r * math.sin(a), r * math.cos(a))
    rests = [(linkage.LINK["guide_r"], s * f["post_deg"], f["to_deg"]) for s in (-1, 1)] + [(f["pad_r"], a, f["tip_deg"]) for a in f["pads_deg"]]
    tabs = [(s * x, math.sqrt(f["tab_r"] ** 2 - x**2)) for s in (-1, 1) for x in f["tab_x"]]
    tabs += [at(f["lip_r"], math.radians(s * a)) for s in (-1, 1) for a in f["lip_deg"]]
    rim = [(r, math.radians(a)) for r in (f["inner_r"], f["outer_r"]) for a in (f["from_deg"], 0, f["to_deg"])]
    rim += [(f[k]["foot_r"] + f["ear_r"], math.radians(f[k]["foot_deg"])) for k in "ab"]
    most = 0.0
    for degrees in range(-math.ceil(linkage.turns()["out_play"]), math.ceil(linkage.turn_for(f["a"], linkage.CARRY)) + 1):
        turn = math.radians(degrees)
        # Each hold: its place, how high the underside stands when it touches there, and whether it holds from below (1) or above (-1).
        holds = [(*at(r, math.radians(a)), -f["rest_gap"], 1) for r, a, end in rests if f["from_deg"] < a - degrees < end]
        holds += [(*p, f["tab_gap"], -1) for p in tabs if f["from_deg"] < math.degrees(math.atan2(*p)) - degrees < f["to_deg"]]
        own = at(radius, angle + turn)
        loads = [own]
        for way in "ab" if push else "":
            arm = degrees - linkage.turn_for(f[way], 0)
            if 0 <= arm <= (linkage.CARRY if way == "a" else linkage.FREE):
                loads.append(pushed(way, push, degrees, arm, weight_n, *own))
        for load in loads:
            down = settled(holds, load)
            most = max(most, math.inf if down is None else -min(down(*at(r, a + turn)) for r, a in rim))
    return most


def settled(holds, load):
    """The fork's underside as a function of x and y, resting on the three holds that carry the load; None if it tips over."""
    for three in itertools.combinations(holds, 3):
        (ax, ay, az, _), (bx, by, bz, _), (cx, cy, cz, _) = three
        flat = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(flat) < 1e-6:
            continue
        b = ((load[0] - ax) * (cy - ay) - (cx - ax) * (load[1] - ay)) / flat
        c = ((bx - ax) * (load[1] - ay) - (load[0] - ax) * (by - ay)) / flat
        if any(share * hold[3] < -1e-9 for share, hold in zip((1 - b - c, b, c), three)):
            continue  # a pad cannot pull, and a tab cannot push up
        p = ((bz - az) * (cy - ay) - (cz - az) * (by - ay)) / flat
        q = ((bx - ax) * (cz - az) - (cx - ax) * (bz - az)) / flat
        height = lambda u, v: az + p * (u - ax) + q * (v - ay)
        if all(side * (height(u, v) - z) > -1e-6 for u, v, z, side in holds):
            return height
    return None


def rod(p, q, r=0.5):
    return f"hull() {{ translate({list(p)}) sphere({r}); translate({list(q)}) sphere({r}); }}"


def wire(y):
    """The pull with its slot's front end at y."""
    p = linkage.LINK["pull"]
    *bends, (x, front, z) = linkage.pull(y)
    h, back = p["slot_half"] + .5, front + p["slot"] + .5
    c = [(x, front - .5, z - h), (x, front - .5, z + h), (x, back, z + h), (x, back, z - h)]
    path = [*bends, (x, back, z)]
    return "".join(rod(c[i], c[(i + 1) % 4]) for i in range(4)) + "".join(rod(*path[i:i + 2]) for i in range(len(path) - 1))


def lever(folder, names, down):
    """The cue lever, from its catch (0) to all the way down (1)."""
    _, y0, z0 = linkage.LINK["lever"]["foot"]
    return f'translate([0,{y0},{z0}]) rotate([{linkage.LINK["lever"]["travel_deg"] * down},0,0]) translate([0,{-y0},{-z0}]) {{ {solids(folder, names)} }}'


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
    jobs.append(("the shell and the keeper", turned(folder, ["shell"]), turned(folder, ["keeper"])))
    jobs.append(("the shell and the arm's base", turned(folder, SHELL), turned(folder, ["base", "cue_top", "hinge"])))
    jobs.append(("the cables and the turntable", turned(folder, ["cable", "platter_wires"]), turned(folder, ["plinth", "hinge", "feet", "glass", "spindle"])))
    for i, group in enumerate(INSIDE):
        jobs.append((f"the shell and {group[0]}", turned(folder, SHELL), turned(folder, group)))
        jobs += [(f"{group[0]} and {other[0]}", turned(folder, group), turned(folder, other)) for other in INSIDE[i + 1:]]
    with ThreadPoolExecutor(JOBS) as pool:
        found = [x for x in pool.map(lambda j: clash(folder, j), [(i, *j) for i, j in enumerate(jobs)]) if x]
    print(len(jobs), "pairs looked at,", len(found), "clash")
    print("the fork's edge comes down", round(sinks(folder, 0), 2), "mm at most as it settles")
    steps = range(round(linkage.SLIP_N * 100) + 1)
    held = next((n - 1 for n in steps if sinks(folder, n / 100) > SINK), steps[-1])
    if held < steps[-1]:
        found.append(f"the fork tips or sinks too far when a pin pushes with more than {max(held, 0) / 100} N; the pinion slips at {linkage.SLIP_N}")
    print("\n".join(found))
    return bool(found)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
