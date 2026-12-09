"""What the deck is doing, worked out from its four mode lines (lines.py) and the keys the bridge sent.

The lines, read on the deck on 2026-12-09 (docs/measurements.md):

    reel pulse      about 3 a second playing, 35 fast forward, none stopped
    capstan motor   high while a mode runs, low stopped and in standby (it drops for 0.1 s as a mode starts)
    rec/PB select   low in rec pause and in rec (the service manual's schematic; not tried on the deck yet)
    bias            low in rec only (same source)

What the lines cannot tell, and how it is filled in:

    on or standby   No line differs. Anything moving, the motor on or a rec mode means on; after that the bridge's
                    own STANDBY/ON presses are followed. A press on the deck's panel while it sits stopped goes
                    unseen, so "on" can be stale until the next movement or press. Unknown until the first sign.
    winding's way   The reel pulse has no direction. A wind the bridge started has the key's direction; one started
                    on the panel or the handset is "winding".
    the counter     Counted from the reel pulse once the bridge has reset it (counter_reset), and lost again at a
                    wind of unknown direction. A reset on the deck's panel goes unseen.

update() is called every TICK_MS by lines.py. Runs the same in MicroPython (Pico) and CPython (tools/test_deck.py).
"""

TICK_MS = 500
WIND_HZ = 9                     # reel pulses a second: playing stays under it (3 at the tape's start), winding over
QUIET_TICKS = 5                 # no pulse for this long (2.5 s): the reels have stopped
HOLD_TICKS = 2                  # a new transport must last this long (1 s) to be published
HOLD_WIND_TO_PLAY = 6           # winding slows down through playing's rate as it stops: 3 s before believing it
HINT_TICKS = 8                  # a wind key explains the reels starting for 4 s (they take a second to speed up)
PULSES_PER_COUNT = 2            # reel pulses for one step of the deck's counter: 176 pulses read 0086 (2026-12-09)

WIND_KEYS = {"rewind": "rewinding", "previous": "rewinding", "fast_forward": "fast_forward", "next": "fast_forward"}
WINDS = ("rewinding", "fast_forward", "winding")
POWER = "power_toggle"


class Deck:
    def __init__(self):
        self.power = None           # "on", "standby" or None (not known)
        self.transport = None       # None unless on
        self.pulses = None          # signed reel pulses since the bridge reset the counter; None: not known
        self.hz = 0.0
        self._edges = None          # the reel pulse count at the last tick
        self._before = 0            # pulses in the tick before the last
        self._quiet = QUIET_TICKS   # ticks since the last pulse
        self._candidate = None
        self._held = 0
        self._hint = None           # the direction of the last wind key
        self._hint_age = HINT_TICKS
        self._way = None            # the direction of the wind going on

    @property
    def counter(self):
        if self.pulses is None or PULSES_PER_COUNT is None:
            return None
        return (self.pulses // PULSES_PER_COUNT) % 10000

    def pressed(self, key):
        """A key the bridge sent to the deck."""
        if key == POWER:
            if self.power == "on":
                self.power, self.transport, self._candidate = "standby", None, None
            elif self.power == "standby":
                self.power, self.transport, self._candidate = "on", "stopped", "stopped"
        elif key in WIND_KEYS:
            self._hint, self._hint_age = WIND_KEYS[key], 0
            if self.transport in WINDS:
                self._way = self._hint
        elif key == "counter_reset":
            self.pulses = 0
        else:
            self._hint_age = HINT_TICKS

    def _want(self, motor, bias, rec_pb, turning):
        if not rec_pb:
            return "recording" if (not bias or turning) else "rec_pause"
        if not motor or not turning:
            return "stopped"            # the motor line drops at once; the reels coast for a second more
        if self.hz >= WIND_HZ or self._hint_age < HINT_TICKS:
            if self._way is None:
                self._way = self._hint if self._hint_age < HINT_TICKS else "winding"
            return self._way
        return "playing"            # also a wind slowing down: HOLD_WIND_TO_PLAY keeps that from showing

    def update(self, motor, bias, rec_pb, edges):
        """One tick: the three levels (0 or 1) and the reel pulse count. True if power or transport changed."""
        was = (self.power, self.transport, self.counter)
        new = 0 if self._edges is None else edges - self._edges
        self._edges = edges
        self.hz = (new + self._before) * 1000 / (2 * TICK_MS)
        self._before = new
        self._quiet = 0 if new else min(self._quiet + 1, QUIET_TICKS)
        self._hint_age = min(self._hint_age + 1, HINT_TICKS)
        turning = self._quiet < QUIET_TICKS

        if motor or turning or not rec_pb or not bias:
            self.power = "on"
        if self.power != "on":
            self.transport = self._candidate = None
            return (self.power, self.transport, self.counter) != was

        want = self._want(motor, bias, rec_pb, turning)
        if new and self.pulses is not None:
            moving = self.transport if want == "stopped" else want      # coasting: the way it was going
            if moving == "winding":
                self.pulses = None
            else:
                self.pulses += -new if moving == "rewinding" else new
        if want != self._candidate:
            self._candidate, self._held = want, 0
        self._held += 1
        need = HOLD_WIND_TO_PLAY if (self.transport in WINDS and want == "playing") else HOLD_TICKS
        if self.transport is None or (want in WINDS and self.transport in WINDS) or self._held >= need:
            self.transport = want
        if self.transport not in WINDS and want not in WINDS:
            self._way = None
        return (self.power, self.transport, self.counter) != was
