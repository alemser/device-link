"""Commands to the SL-3 over the network (the contract's "control" group), and the stylus's hours.

    POST /control?target=key&name=play      one of NAMES; answers with the state once the turntable has been told
    POST /stylus?hours=N                    the hours on the stylus fitted now (stylus.py)

What the names do beyond the turntable's own keys (docs/plan.md, "What the owner's manual adds"):

    play            Start. With the stylus up over a record: cueing, because a short start there is only a step inward.
    stop            Stop. With the stylus up: cueing, a wait for it to land, then stop, as the manual says to do it.
    step_in, _out   With the stylus up, a short start or stop: the arm moves about 1 mm.
    search_in, _out Start or stop held down until search_end, or for HOLD_MAX_MS if that never comes.
    speed_*         The speed selector, while the turntable's own stands at auto. Let go when the power goes.
"""

import asyncio

from table import PAUSED, PLAYING, SEARCHING, STOPPED
from waits import until

PRESS_MS = 200                  # chosen: well under the second that makes a press a search; taken every time (2026-12-27)
GAP_MS = 150                    # chosen: between two presses, for the turntable's scan to see the first one end
POWER_UP_MS = 2000              # the owner's manual: no key for about two seconds after power-on
LIFT_MAX_MS = 3000              # chosen: over table.STILL_MS, when what the stylus went up for is known
LAND_MAX_MS = 6000              # the stylus comes down 2.0 to 2.9 s after cueing (measured, docs/measurements.md)
LANDED_MS = 500                 # chosen: down for this long before stop
SEARCH_END_MAX_MS = 4000        # chosen: the arm standing still after a search
HOLD_MAX_MS = 10000             # chosen: a phone lost in the middle of a search doesn't leave the key down

PLAIN = {"cue": "cueing", "repeat": "repeat"}
STEPS = {"step_in": "start", "step_out": "stop"}
SEARCHES = {"search_in": "start", "search_out": "stop"}
SPEEDS = {"speed_auto": None, "speed_33": 33, "speed_45": 45}
NAMES = ("play", "stop", "search_end") + tuple(PLAIN) + tuple(STEPS) + tuple(SEARCHES) + tuple(SPEEDS)


async def sleep_ms(ms):
    await until(lambda: False, ms)


class Control:
    def __init__(self, state, keys, on_change):
        self.state = state              # its table (table.py) and stylus (stylus.py)
        self.keys = keys
        self.on_change = on_change
        self.busy = False
        self._search = 0                # which search is going on: an old one's time limit ends no other

    def powered_off(self):
        """The turntable lost its power: what was held is let go, and the speed is the selector's again."""
        self._end_search()
        if self.keys.speed is not None:
            self.keys.hold_speed(None)

    def _refusal(self, name):
        """The error text to show the person (in English, as in the contract), or None if the key can go out."""
        table = self.state.table
        if name not in NAMES:
            return "unknown key"
        if name == "search_end":
            return None
        if table.power != "on":
            return "the turntable is switched off"
        if table.on_ms < POWER_UP_MS:
            return "the turntable has just been switched on"
        if self.busy or (table.searching and name != "stop"):
            return "busy"
        if name in STEPS and table.transport != PAUSED:
            return "the stylus has to be up, over the record"
        if name == "search_out" and table.transport == STOPPED:
            return "the arm is on its rest"
        return None

    async def press(self, name):
        """Does what the name says. The error text, or None once it is done."""
        error = self._refusal(name)
        if error:
            return error
        if name == "search_end":
            self._end_search()
            return None
        self.busy = True
        try:
            if name in SEARCHES:
                self._start_search(SEARCHES[name])
                return None
            elif name in SPEEDS:
                return self._set_speed(SPEEDS[name])
            await until(lambda: not self.state.table.lifting(), LIFT_MAX_MS)
            if name == "stop":
                return await self._stop()
            elif name == "play":
                await self._play()
            else:
                await self._tap(PLAIN.get(name) or STEPS[name])
            return None
        finally:
            self.busy = False

    async def _tap(self, key):
        self.keys.press(key)
        try:
            await sleep_ms(PRESS_MS)
        finally:
            self.keys.release()
        await sleep_ms(GAP_MS)

    async def _play(self):
        if self.state.table.transport == PAUSED:
            return await self._tap("cueing")
        self.state.table.start_due(True)
        await self._tap("start")

    async def _stop(self):
        table = self.state.table
        table.start_due(False)
        self._end_search()
        if table.transport == SEARCHING:
            await until(lambda: table.transport != SEARCHING, SEARCH_END_MAX_MS)
        if table.transport in (PAUSED, SEARCHING):
            await self._tap("cueing")
            if not await until(lambda: table.transport == PLAYING, LAND_MAX_MS):
                return "the stylus did not come down"
            await sleep_ms(LANDED_MS)
        await self._tap("stop")
        return None

    def _set_speed(self, speed):
        if self.keys.speed is not None:
            self.keys.hold_speed(None)
        error = None
        if speed is not None:
            stands = self.keys.selector()
            if stands is None:
                error = "the turntable's own speed selector can't be read"
            elif stands != "auto":
                error = "set the turntable's own speed selector to auto"
            else:
                self.keys.hold_speed(speed)
        self.on_change()
        return error

    def _start_search(self, key):
        self._search += 1
        self.state.table.searching = True
        self.keys.press(key)
        asyncio.create_task(self._limit(self._search))

    async def _limit(self, search):
        await sleep_ms(HOLD_MAX_MS)
        if search == self._search:
            self._end_search()

    def _end_search(self):
        if self.state.table.searching:
            self._search += 1
            self.keys.release()
            self.state.table.searching = False

    async def handle(self, req, writer):
        from web import reply_json, not_found
        if req.method != "POST":
            return await not_found(writer)
        if req.path == "/stylus":
            try:
                self.state.stylus.set(req.query.get("hours", ""))
            except ValueError as e:
                return await reply_json(writer, {"error": str(e)}, "400 Bad Request")
            self.on_change()
            return await reply_json(writer, self.state.stylus.to_dict())
        if req.query.get("target") != "key":
            return await reply_json(writer, {"error": "unknown target"}, "400 Bad Request")
        error = await self.press(req.query.get("name"))
        if error:
            return await reply_json(writer, {"error": error}, "400 Bad Request")
        await reply_json(writer, self.state.to_dict())
