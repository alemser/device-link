"""Choosing the MR 780's input from the app, and knowing which one the amp is on.

The remote has no code per input: it only steps the input cycle (next_input, prev_input), which wraps. So the bridge
steps the shorter way round from the current input, which the display names (display.py calls seen()). Until the
display has named one, the presses sent are tracked (input.json); with nothing tracked, the first choice in the app,
or GET /input?set=<id>, only tells the bridge where the amp is.

The selector's timing on this amp:
- With the selector closed, a press only opens it (shows the input, doesn't move): the "arming" press.
- After the arming press, a press within ~1 s is ignored: wait ARM_SETTLE_MS.
- Steps 600 ms apart all land.
- The selector is still open 2 s after a press and closed by 5 s: in between, a press may arm or step.
- The amp misses presses while another remote is in use (6 of 24 on 2026-12-24): select() reads on the display
  where the amp stopped, and steps again from there.
"""

import json

import device
from flash import at

ARM_SETTLE_MS = 1500
STEP_MS = 600
OPEN_MS = 2000
CLOSED_MS = 5000
ARM_IGNORE_MS = 1200
LANDED_MS = 1000                # measured 2026-12-24: the display names the input within 0.25 s of the press
LANDED_POLL_MS = 50
SELECT_TRIES = 4                # chosen: both presses of a one-step select were missed once, the next arming one too
RETRY_WITHIN_MS = 9000          # derived: no try starts later, so the last ends inside the 15 s the app waits
LONG_AGO_S = 3600               # a press older than this is forgotten (see Selector._since)
FILE = "input.json"
IDS = tuple(i for i, _ in device.INPUTS)
NAMES = dict(device.INPUTS)


def plan(current, target):
    """(key, steps) the shorter way round the cycle; (None, 0) when already there."""
    n = len(IDS)
    c, t = IDS.index(current), IDS.index(target)
    fwd, back = (t - c) % n, (c - t) % n
    if fwd == 0:
        return None, 0
    return ("next_input", fwd) if fwd <= back else ("prev_input", back)


def after_raw(current, key, since_ms, last_was_arm):
    """The tracked input after one next/prev press sent on its own, given the time since the previous press (None:
    none known). None when it can't be told."""
    if current is None:
        return None
    if since_ms is None or since_ms >= CLOSED_MS:
        return current                  # the arming press: shows the input, doesn't move it
    if since_ms >= OPEN_MS:
        return None                     # the selector may or may not have closed
    if last_was_arm and since_ms < ARM_IGNORE_MS:
        return current                  # ignored, right after the arming press
    i = IDS.index(current)
    return IDS[(i + (1 if key == "next_input" else -1)) % len(IDS)]


def _now():
    import time
    return time.ticks_ms() if hasattr(time, "ticks_ms") else int(time.monotonic() * 1000)


def _diff(a, b):
    import time
    return time.ticks_diff(a, b) if hasattr(time, "ticks_diff") else a - b


def _secs():
    import time
    return time.time()


async def _sleep(ms):
    import asyncio
    await asyncio.sleep(ms / 1000)


class Selector:
    def __init__(self, remote, on_change, path=FILE, now=_now, sleep=_sleep):
        self.remote = remote
        self.on_change = on_change
        self.path = path
        self.now = now
        self.sleep = sleep
        self.current = self._load()
        self.last_ms = None             # when the last next/prev press went out
        self.last_s = None              # the same by the seconds clock, which does not wrap (_since)
        self.last_was_arm = False
        self.busy = False
        self.read = False               # the display has named an input: from then on it is the only source

    def _load(self):
        try:
            with open(at(self.path)) as f:
                saved = json.load(f)
            value = saved.get("input") if isinstance(saved, dict) else None
            return value if isinstance(value, str) and value in IDS else None
        except (OSError, ValueError):   # missing, not JSON; any other shape (the flash can hold anything): None
            return None

    def _set(self, value):
        if value == self.current:
            return
        self.current = value
        try:
            with open(at(self.path), "w") as f:
                json.dump({"input": value}, f)
        except OSError:
            pass
        self.on_change()

    def name(self):
        return NAMES.get(self.current)

    def _since(self):
        """Milliseconds since the last next/prev press; None when there was none, or it was long ago. ticks_diff
        is only right for 6.2 days: after that it comes out negative, and select() waited days with busy held.
        So a press older than LONG_AGO_S by the seconds clock, or one that comes out negative, is forgotten."""
        if self.last_ms is None:
            return None
        d = _diff(self.now(), self.last_ms)
        if d < 0 or (self.last_s is not None and _secs() - self.last_s > LONG_AGO_S):
            self.last_ms = None
            return None
        return d

    def seen(self, value):
        """The input the display names (display.py): it replaces whatever the presses made of it."""
        if value in IDS:
            self.read = True
            self._set(value)

    def raw(self, key):
        """A next/prev key sent on its own (POST /control): tracked, until the display reads the input."""
        since = self._since()
        if not self.read:
            self._set(after_raw(self.current, key, since, self.last_was_arm))
        self.last_was_arm = since is None or since >= CLOSED_MS
        self.last_ms, self.last_s = self.now(), _secs()

    async def _press(self, key):
        while self.remote.sending():
            await self.sleep(10)
        self.remote.send(key)
        self.last_ms, self.last_s = self.now(), _secs()

    async def select(self, target):
        """Steps the amp to `target`. Returns an error text or None."""
        if target not in IDS:
            return "unknown input"
        if self.busy or self.remote.sending():
            return "busy"
        if self.current is None:
            self._set(target)           # the first time: the person tells where the amp is
            return None
        if self.current == target:
            return None
        self.busy = True
        try:
            start = self.now()
            for _ in range(SELECT_TRIES):
                await self._step_to(target)
                if not self.read:
                    self._set(target)   # a guess: with the display read, the display says where the amp landed
                    return None
                if await self._landed(target):
                    return None
                if _diff(self.now(), start) >= RETRY_WITHIN_MS:
                    break
                self.last_was_arm = True        # with a press missed, the last one may have been the arming one
        finally:
            self.busy = False
        return "the amp stayed on " + self.name()

    async def _landed(self, target):
        """True once the display names `target`; False when it still names another after LANDED_MS."""
        for _ in range(LANDED_MS // LANDED_POLL_MS):
            if self.current == target:
                return True
            await self.sleep(LANDED_POLL_MS)
        return self.current == target

    async def _step_to(self, target):
        """The presses from the current input to `target`, the arming one included when the selector is closed."""
        key, steps = plan(self.current, target)
        since = self._since()
        arm = since is None or since >= OPEN_MS
        if since is not None and OPEN_MS <= since < CLOSED_MS:
            await self.sleep(CLOSED_MS - since)     # let the selector close, so the next press surely arms
        elif not arm:
            wait = min((ARM_SETTLE_MS if self.last_was_arm else STEP_MS) - since, ARM_SETTLE_MS)
            if wait > 0:
                await self.sleep(wait)
        if arm:
            await self._press(key)
            await self.sleep(ARM_SETTLE_MS)
        for i in range(steps):
            await self._press(key)
            if i < steps - 1:
                await self.sleep(STEP_MS)
        self.last_was_arm = False

    async def handle(self, req, writer):
        """Route /input (outside the contract): GET /input, or /input?set=<id> to say where the amp is."""
        from web import reply_json
        if "set" in req.query:
            value = req.query["set"]
            if value not in IDS:
                return await reply_json(writer, {"error": "unknown input", "inputs": list(IDS)}, "400 Bad Request")
            self._set(value)
        await reply_json(writer, {"input_id": self.current, "input": self.name(), "read": self.read,
                                  "inputs": list(IDS)})
