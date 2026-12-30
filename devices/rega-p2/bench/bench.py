"""The first tests of a stepper, alone on the table, from the computer over USB. Not part of the bridge.

From the repository's root, the wiring in docs/plan.md, "The motor's first test", checked first:

    mpremote mount devices/rega-p2/bench exec "import bench; bench.slow()"

Nothing is installed on the Pico. Every test ends by itself. To stop one, unplug the USB: it feeds the motor too.
"""

from stepper import STEPS_PER_TURN, Stepper

STEP, DIR, RST, EN = 2, 3, 4, 5         # chosen: GP numbers side by side, holes 4 to 7, with a ground at hole 8
SLOW, CARRY = 100, 530                  # chosen, full steps a second; the second takes the arm to the lead-in in some 4 s
RAMP_S = 0.5                            # chosen: how long it takes to reach its speed


def move(turns, steps_s=CARRY, ramp_s=RAMP_S):
    """Turns the output shaft, backwards if negative."""
    print(turns, "turns,", steps_s, "steps a second, ramp of", ramp_s, "s")
    Stepper(STEP, DIR, RST, EN).turn(round(turns * STEPS_PER_TURN), steps_s, ramp_s)


def slow():
    """One turn, 20 s: does it turn, and evenly?"""
    move(1, SLOW)


def speeds():
    """Half a turn at each speed: which are smooth, which are loud, and from which does it stall?"""
    for steps_s in (50, 100, 200, 300, 400, 530, 700, 900):
        move(0.5, steps_s)


def ramps():
    """The same turn with an almost sudden start and with softer ones."""
    for ramp_s in (0.05, 0.3, 1):
        move(0.5, CARRY, ramp_s)


def back_and_forth():
    """Five times there and back: a mark on the shaft ends where it began, unless steps were lost."""
    for _ in range(5):
        move(0.25)
        move(-0.25)
