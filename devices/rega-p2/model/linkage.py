"""The motion of the two fingers that carry the arm, from linkage.json, and a check of the whole cycle.

One geared stepper turns a drum. A thread goes from it to a small pulley on each finger's shaft, wound opposite ways:
turned forward it winds finger A's thread and finger B's goes slack, turned back the other way round. A light spring
returns the slack finger to its stop, clear of the arm's whole travel. Finger A pushes the arm in, to the lead-in or on
to any track; finger B pushes it out, to an earlier track or home. In each thread a small extension spring, wound with
a preload, stays closed as the finger carries the arm and opens when something holds it. Calculated, on sizes read off
photos.

A second one works the arm's own cue lever, which goes back to lift and catches at the top. A small clip on
the lever carries a peg, and a wire ends in a long slot round the peg: pulled, it takes the lever up to its catch; parked, the lever is free by hand; pushed a little further
forward, the slot's other end knocks the lever off its catch and the cue's damping lowers the arm.

    python3 devices/rega-p2/model/linkage.py
"""
import json
import math
from pathlib import Path

LEAD_IN, END = 28.0, 50.0  # degrees from the rest: docs/plan.md, "What the arm's angle can give"
STYLUS_MM_DEG = 236.5 * math.pi / 180  # derived: the arm's effective length, docs/plan.md, "Sizes"
LINK = json.loads((Path(__file__).parent / "linkage.json").read_text())
TOUCH = LINK["weight"]["half_width"] + LINK["post_radius"] + LINK["touch_play"]


def angle(f, turn):
    """The finger's angle with the drum turned by `turn` degrees; forward is finger A's way."""
    return f["parked_deg"] - f["side"] * max(0.0, -f["side"] * turn) * LINK["drum"]["r"] / f["pulley_r"]


def thread(f):
    """The thread's ends, on the pulley and on the drum."""
    d = LINK["drum"]
    return ((f["pivot"][0] + f["side"] * f["pulley_r"], f["pivot"][1], f["level"]),
            (f["groove_x"], d["y"], d["z"] + f["side"] * d["r"]))


def post(f, angle):
    a = math.radians(angle)
    return f["pivot"][0] + f["reach"] * math.sin(a), f["pivot"][1] + f["reach"] * math.cos(a)


def clearance(f, angle, arm):
    """From the post to the counterweight's side, mm; below 0 the post is pushing."""
    x, y = post(f, angle)
    a = math.radians(arm)
    return f["side"] * (x * math.cos(a) - y * math.sin(a)) - TOUCH


def turn_for(f, arm):
    """How far the drum turns for the finger to bring the arm to `arm`."""
    turn = 0.0
    while clearance(f, angle(f, turn), arm) > 0:
        turn -= f["side"] * 0.02
        if abs(turn) > 200:
            raise ValueError(f"the finger does not reach {arm}")
    return turn


def turns():
    a, b = LINK["a"], LINK["b"]
    return {"lead_in": turn_for(a, LEAD_IN), "end": turn_for(a, END), "home": turn_for(b, 0.0)}


def pull(end_y):
    """The wire from the crank's pin, by its bend, to the slot's front end, which stands at end_y."""
    p = LINK["pull"]
    side = end_y + p["reach_y"] - LINK["crank"]["y"]
    drop = math.sqrt(p["crank_r"] ** 2 - side**2)  # fails if the crank does not reach
    pin = p["crank_x"], LINK["crank"]["y"] + side, LINK["crank"]["z"] - drop
    return pin, (p["end_x"], end_y + p["knee_back"], p["knee_z"]), (p["end_x"], end_y, p["end_z"])


def peg(down):
    """The clip's peg, y and z, from the lever on its catch (0) to all the way down (1); and the wire's leverage, mm."""
    lever = LINK["lever"]
    angle = lever["travel_deg"] * down - math.degrees(math.atan2(*lever["up"])) - lever["peg_lag_deg"]
    a = math.radians(angle)
    return lever["axis"][0] - lever["peg_r"] * math.sin(a), lever["axis"][1] + lever["peg_r"] * math.cos(a), lever["peg_r"] * math.cos(a)


def check_pull():
    p = LINK["pull"]
    for y in ("pulled_y", "parked_y", "nudge_y"):
        pull(p[y])
    way = [peg(i / 50) for i in range(51)]
    top, bottom = way[0][0], way[-1][0]
    leverage = min(w[2] for w in way)
    assert abs(p["pulled_y"] - top) < 0.2, "the pull does not reach the catch"
    assert p["parked_y"] < bottom and p["parked_y"] + p["slot"] > top, "parked, the slot holds the lever"
    assert all(abs(w[1] - p["end_z"]) < p["slot_half"] - 0.75 for w in way), "the peg leaves the slot"
    assert leverage > LINK["lever"]["peg_r"] / 2, "the wire pulls along the lever"
    knock = top - (p["nudge_y"] + p["slot"])
    assert knock > 1, "the push does not reach the lever"
    return {"peg_mm": (top, bottom), "leverage_mm": leverage, "knock_mm": knock}


def check():
    a, b = LINK["a"], LINK["b"]
    to = turns()
    out = {"turns_deg": to}
    travel = [i / 2 for i in range(int(END * 2) + 1)]
    out["free_mm"] = min(min(clearance(f, f["parked_deg"], t) for t in travel) for f in (a, b))
    assert out["free_mm"] > 2, "a parked finger is too near the arm"
    for name, f, other in (("a", a, b), ("b", b, a)):
        along, steps, last = [], [], None
        for arm in travel:
            turn = turn_for(f, arm)
            x, y = post(f, angle(f, turn))
            along.append(x * math.sin(math.radians(arm)) + y * math.cos(math.radians(arm)))
            assert clearance(other, angle(other, turn), arm) > 0, f"the other finger is in the way at {arm}"
            if last is not None and arm > LEAD_IN:
                steps.append(0.5 * LINK["step_deg"] / abs(turn - last) * STYLUS_MM_DEG)
            last = turn
        assert LINK["weight"]["from"] < min(along) and max(along) < LINK["weight"]["to"], "a post leaves the weight"
        most = max(abs(turn_for(f, 0.0)), abs(turn_for(f, END)))
        yields = f["spring_preload_n"] * f["pulley_r"] / f["reach"]
        stretch = math.radians(most) * LINK["drum"]["r"]
        out[f"finger_{name}"] = {"touch_mm": (min(along), max(along)), "stylus_mm_per_step": (min(steps), max(steps)),
                                 "gives_way_n": yields, "at_most_n": yields + stretch * f["spring_n_mm"] * f["pulley_r"] / f["reach"]}
    return out


if __name__ == "__main__":
    for name, value in {**check(), **check_pull()}.items():
        print(name, value)
