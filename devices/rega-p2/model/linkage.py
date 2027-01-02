"""The motion of the fork that carries the arm, from linkage.json, and a check of the whole cycle.

The fork is an arc that turns round the arm's pillar, with a pin standing on each side of the counterweight. One geared
stepper turns it through a pinion under its rim: one way pin A pushes the arm in, to the lead-in or on to any track;
the other way pin B pushes it out, to an earlier track or home. Parked in the middle, both pins are clear of the arm's
whole travel. The pinion is held on the motor's shaft by friction, and slips if something holds the arm. Calculated.

A second stepper works the arm's own cue lever, which goes back to lift and catches at the top. A small clip on
the lever carries a peg, and a wire ends in a long slot round the peg: pulled, it takes the lever up to its catch;
parked, the lever is free by hand; pushed a little further forward, the slot's other end knocks the lever off its catch
and the cue's damping lowers the arm.

    python3 devices/rega-p2/model/linkage.py
"""
import json
import math
from pathlib import Path

LEAD_IN, CARRY, FREE = 28.0, 48.0, 54.0  # degrees from the rest, docs/plan.md, "Sizes": the first groove, the last song's start, past the end groove
ARM_MM = 236.5  # the maker's: the arm's effective length, docs/plan.md, "Sizes"
STYLUS_MM_DEG = ARM_MM * math.pi / 180  # derived
ON_BAR_MNM = 2 * 9.81e-3 * ARM_MM  # derived: 2 g of tracking force, as the cue's bar carries it, about the pivot
SLIP_N = 0.15  # chosen: a pin that meets more than this at its own radius makes the pinion slip
LINK = json.loads((Path(__file__).parent / "linkage.json").read_text())
FORK = LINK["fork"]


def contact(pin):
    """How far the sleeve's round end stands under the counterweight's middle where they touch, and how far beside it."""
    w, ball = LINK["weight"], FORK["sleeve_d"] / 2
    under = max(0, w["axis_z"] - w["lifted_drop"] - (pin["top"] - ball))
    return under, math.sqrt((w["half_width"] + ball) ** 2 - under**2)


def lift(pin):
    """What the pin lifts for each newton it pushes sideways: it touches the round counterweight below its middle."""
    under, reach = contact(pin)
    return under / reach


def carry_mnm(pin, friction):
    """What the fork needs to move the arm, resting on the cue's bar with this friction. What the pin lifts presses the bar harder."""
    return friction * ON_BAR_MNM / (1 - friction * lift(pin))


def play(pin):
    """How far the fork turns from its parked place before the pin touches the arm at its end of the travel."""
    _, reach = contact(pin)
    return abs(pin["parked_deg"] - (0 if pin["side"] < 0 else FREE)) - math.degrees(math.asin(reach / FORK["pin_r"]))


def turn_for(pin, arm):
    """How far the fork turns, clockwise from above, for the pin to bring the arm to `arm`."""
    return arm + play(pin) if pin["side"] < 0 else arm - FREE - play(pin)


def turns():
    a, b = FORK["a"], FORK["b"]
    return {"in_play": play(a), "out_play": FREE + play(b), "gear": FORK["teeth"] / FORK["pinion_teeth"]}


def pull(end_y):
    """The wire: the crank's pin, its bends low beside the arm's base and round the sensor there, and the slot's front end, which stands at end_y."""
    p = LINK["pull"]
    side = end_y + p["reach_y"] - LINK["crank"]["y"]
    drop = math.sqrt(p["crank_r"] ** 2 - side**2)  # fails if the crank does not reach
    pin = p["crank_x"], LINK["crank"]["y"] + side, LINK["crank"]["z"] - drop
    low = [(x, end_y + back, p["low_z"]) for x, back in p["low"]]
    return pin, *low, (p["end_x"], end_y, p["end_z"])


def peg(down):
    """The clip's peg, y and z, from the lever on its catch (0) to all the way down (1); and the wire's leverage, mm."""
    lever = LINK["lever"]
    angle = lever["travel_deg"] * down - math.degrees(math.atan2(*lever["up"][1:])) - lever["peg_lag_deg"]
    a = math.radians(angle)
    return lever["foot"][1] - lever["peg_r"] * math.sin(a), lever["foot"][2] + lever["peg_r"] * math.cos(a), lever["peg_r"] * math.cos(a)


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
    a, b, w = FORK["a"], FORK["b"], LINK["weight"]
    out = turns()
    # A parked pin and the weight's side, at its widest, with the arm at its nearest.
    out["free_mm"] = min(FORK["pin_r"] * math.sin(math.radians(abs(p["parked_deg"] - near))) for p, near in ((a, 0), (b, FREE)))
    out["free_mm"] -= w["half_width"] + FORK["sleeve_d"] / 2
    assert out["free_mm"] > 2, "a parked pin is too near the arm"
    along = [FORK["pin_r"] * math.cos(math.radians(abs(p["parked_deg"] - near) - play(p))) for p, near in ((a, 0), (b, FREE))]
    assert w["from"] < min(along) and max(along) < w["to"], "a pin leaves the weight"
    out["touch_mm"] = min(along), max(along)
    out["stylus_mm_per_step"] = LINK["step_deg"] / out["gear"] * STYLUS_MM_DEG
    out["steps_to_lead_in"] = turn_for(a, LEAD_IN) * out["gear"] / LINK["step_deg"]
    out["carry_mNm"] = {f"pin {k.upper()}, friction {m}": round(carry_mnm(FORK[k], m), 1) for k in "ab" for m in (0.5, 0.8)}
    out["slip_mNm"] = SLIP_N * FORK["pin_r"]
    return out


if __name__ == "__main__":
    for name, value in {**check(), **check_pull()}.items():
        print(name, value)
