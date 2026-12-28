"""What the turntable is doing, worked out from its own lines (lines.py). No hardware here.

    arm_in, arm_out     low while the arm's motor drives it towards the spindle, or away from it; both low: no power
                        (each is pulled up to the turntable's 5 V)
    rest                high with the arm on its rest
    playing             low with the stylus down on the record
    record              high with a record; without one, low for a part of each turn of the platter
    size                high with a small (17 cm) record; low, or with low pulses, with a 30 cm one
    repeat              low while repeat's lamp is lit
    pulses              one per turn of the arm's motor, counted by lines.py: up going in, down going out, 0 at rest

What the lines cannot tell:

    a record at rest    With the platter still, `record` may be high with nothing on it: it is known after a start.
    a 25 cm record      Its adaptor makes the turntable take it for a 30 cm one, and so does this.
    who sends the arm   With the stylus up over the record, a long drive is a search, though it may be the turntable
                        taking the arm home; from the groove, a drive outward is a return, though it may be stop held.
                        A search the bridge holds is known (`searching`, set by control.py).

The arm's motor is driven in bursts, many of them as short as 20 ms, on the way to the record as while the servo follows
the groove. Only a drive that lasts (a return, a search) says by itself where the arm is going.

Times are ms since boot. Measured: on this turntable on 2026-12-27 (docs/measurements.md; captures/).
"""

STOPPED, STARTING, PLAYING = "stopped", "starting", "playing"
PAUSED, SEARCHING, RETURNING = "paused", "searching", "returning"

SETTLE_MS = 100                 # chosen: a level counts once it has lasted this long; a groove's bursts are shorter
DRIVE_MS = 1000                 # chosen: over the longest gap between two bursts on the way in (700, measured)
STILL_MS = 2000                 # stylus up for this long: paused. Measured: a stop's return begins 1.6 s after the stylus is up,
                                # and cueing is ignored 1.0 s after it and taken 2.0 s after it
AFTER_SEARCH_MS = 700           # chosen: no drive for this long, and a search is over
LOWER_MS = 6000                 # chosen: the arm over the lead-in and the stylus still up for longer isn't a start
START_MAX_MS = 12000            # a start's arm moves after 6 s, or 8 s from the middle of a side (measured); more: there is none
TURN_MS = 2500                  # over one turn at 33 (1800 ms): a line with no low for this long has no low pulses
BLINK_MS = 2000                 # repeat's lamp blinks 0.5 s (measured) as a side starts again: then a change must last this
REST_MM = 151.5                 # chosen: the stylus from the spindle with the arm on its rest, just off a 30 cm record's edge
MM_PER_PULSE = 0.2              # inferred: 446 pulses from an LP's lead-in to its side's end, some 90 mm (docs/measurements.md)
ARM_EVERY_MS = 500              # chosen: a moving arm is told twice a second; its pulses are 23 ms apart going home
ARM_SETTLE_MS = 4000            # the stylus down for this long before the count is told as its place: after a search the count
                                # goes up by as much as 5 as it lands (measured 2026-12-28, 4 s after `playing`)
FAST_V = 0.35                   # the speed line's middle, between 0.02 V (33) and 0.67 V (45), measured


def radius_at(pulses):
    """The stylus's distance from the spindle, in mm, with the arm's motor `pulses` from its rest."""
    return round(REST_MM - pulses * MM_PER_PULSE, 1)


def pulses_at(radius_mm):
    """The other way round: the pulses from the rest to a radius."""
    return round((REST_MM - radius_mm) / MM_PER_PULSE)


class Table:
    def __init__(self, since):
        self.since = since      # since(later, earlier): ms between two times (time.ticks_diff)
        self.searching = False  # the bridge holds start or stop down (control.py)
        self._raw = {}          # line: (level, since when)
        self.power = None       # "on", "standby" (its power switch is off) or None (not known yet)
        self._forget()

    def _forget(self):
        """What is known of the turntable while it has no power: nothing, and nothing from before."""
        self.on_ms = 0          # how long the power has been on
        self.transport = None
        self.record_on = None
        self.size_cm = None
        self.repeat = None
        self.speed_rpm = None
        self.elapsed_ms = 0
        self._low = {}          # line: when it was last low
        self._watched = None    # since when the lines have been watched for low pulses
        self._still = None      # when the arm was last at rest, the stylus down, or a drive lasting
        self._due = None        # since when a start is expected to move the arm
        self.down = False       # the stylus is in a groove
        self.at_rest = False    # the arm is on its rest, and nothing moves it
        self.radius_mm = None   # known once the arm has been at rest: the pulses are counted from there
        self._told = None       # when radius_mm was last worked out
        self.pulses = None      # the arm's, at every look; None while radius_mm is not known
        self.place = None       # the pulses as told, with radius_mm: None unless the stylus reads music there
        self._landed = None     # since when it does
        self._now = None

    def _settled(self, line, level, now, before, need=SETTLE_MS):
        """`level` once it has lasted for `need`; until then `before`."""
        was = self._raw.get(line)
        if was is None or was[0] != level:
            was = self._raw[line] = (level, now)
        return level if self.since(now, was[1]) >= need else before

    def update(self, now, lines, speed_v, pulses):
        """One look at the lines ({name: 0 or 1}), the speed line's volts and the arm's pulses. True if anything published changed."""
        was = self.published()
        self.power = self._settled("power", "on" if lines["arm_in"] or lines["arm_out"] else "standby", now, self.power)
        if self.power != "on":
            self._forget()
            return self.published() != was
        step = 0 if self._now is None else self.since(now, self._now)
        self._now = now
        self.on_ms += step
        if self._watched is None:
            self._watched = now
        for line in ("arm_in", "arm_out", "record", "size"):
            if not lines[line]:
                self._low[line] = now
        self._follow_arm(now, lines, step)
        self._place_arm(now, pulses)
        self._read_sensors(now, lines, speed_v)
        return self.published() != was

    def start_due(self, due):
        """A start was asked for, or called off: for some seconds only the platter turns, and no line tells."""
        self._due = self._now if due else None

    def lifting(self):
        """The stylus has just gone up: what for isn't known yet, and the turntable takes no cueing."""
        return self.transport == PLAYING and not self.down

    def _follow_arm(self, now, lines, step):
        was = self.transport
        rest = self._settled("rest", bool(lines["rest"]), now, None)
        self.down = self._settled("playing", not lines["playing"], now, self.down)
        inward = self._settled("arm_in", not lines["arm_in"], now, False)
        outward = self._settled("arm_out", not lines["arm_out"], now, False)
        if rest or self.down or inward or outward or self._still is None:
            self._still = now
        still = self.since(now, self._still)
        going_in, going_out = self._lately("arm_in", now), self._lately("arm_out", now)
        self.at_rest = bool(rest) and not self.down and not going_in and not going_out
        if self._due is not None and self.since(now, self._due) > START_MAX_MS:
            self._due = None
        if was == RETURNING and not lines["repeat"]:
            self._due = now                             # repeat, or a start in the middle of a side: it comes back
        if rest is None:
            return
        if self.down and not rest:
            self.transport, self._due = PLAYING, None
            self.elapsed_ms += step
        elif self.searching:
            self.transport = SEARCHING
        elif rest:
            if going_out and was not in (STOPPED, STARTING):
                self.transport = RETURNING
            else:
                self.transport = STARTING if self.down or going_in or self._due is not None else STOPPED
        elif inward or outward:
            self.transport = RETURNING if outward and was not in (PAUSED, SEARCHING) else SEARCHING
        elif still >= {STARTING: LOWER_MS, SEARCHING: AFTER_SEARCH_MS}.get(was, STILL_MS):
            self.transport = PAUSED
        if rest:
            self.elapsed_ms = 0

    def _place_arm(self, now, pulses):
        if self.at_rest:
            self.radius_mm, self._told = REST_MM, now
        elif self.radius_mm is not None and self.since(now, self._told) >= ARM_EVERY_MS:
            self.radius_mm, self._told = radius_at(pulses), now
        self.pulses = None if self.radius_mm is None else pulses
        if self.transport != PLAYING or not self.down:
            self._landed = self.place = None
        elif self._landed is None:
            self._landed = now
        elif self._told == now and self.since(now, self._landed) >= ARM_SETTLE_MS:
            self.place = self.pulses

    def _lately(self, line, now):
        return line in self._low and self.since(now, self._low[line]) < DRIVE_MS

    def _read_sensors(self, now, lines, speed_v):
        if not lines["record"]:
            self.record_on, self._due = False, None     # the platter turned, and there is nothing on it
        elif self.transport not in (None, STOPPED, STARTING) and self._no_low("record", now):
            self.record_on = True
        if not self.record_on:
            self.size_cm = None
        elif self._no_low("size", now):
            self.size_cm = 17
        elif "size" in self._low:
            self.size_cm = 30
        need = BLINK_MS if self.transport in (STARTING, RETURNING) else SETTLE_MS
        self.repeat = self._settled("repeat", not lines["repeat"], now, self.repeat, need)
        self.speed_rpm = self._settled("speed", 45 if speed_v > FAST_V else 33, now, self.speed_rpm)

    def _no_low(self, line, now):
        return self.since(now, self._low.get(line, self._watched)) >= TURN_MS

    def published(self):
        """The state's fields that come from the lines (docs/plan.md, "What the bridge publishes")."""
        over = self.transport in (PLAYING, PAUSED, SEARCHING)
        return {"power": self.power, "transport": self.transport,
                "record": {"on": self.record_on, "size_cm": self.size_cm},
                "speed_rpm": self.speed_rpm, "repeat": self.repeat, "arm": {"radius_mm": self.radius_mm, "pulses": self.place},
                "media": {"elapsed_s": self.elapsed_ms // 1000 if over else None}}
