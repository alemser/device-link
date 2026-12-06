"""The amp's journal: how long it has been on, how long the valves in it have glowed, how many times they started
cold, and how long each input has been listened to. What a valve amp's owner wants to know and the amp never tells:
valves wear by the hour and by each cold start (the MR 780 app's Valves screen). Kept on the bridge, from what it
already reads (power.py's LIGA, the display's warm-up and input), so it counts with no phone around.

    GET  /journal                  {"on_s", "valves_s", "cold_starts", "valve_cold_starts", "inputs": {id: s}}
    POST /journal?reset=valves     new valves went in: their hours and cold starts start again from 0
    POST /journal?valves_h=800&on_h=1200   the owner's estimate of the use before the journal began (either or both)

Saved to journal.json every SAVE_S and when the amp goes to standby: a mains cut loses at most SAVE_S of counting.
Each save writes journal.tmp and renames it over journal.json (atomic on the Pico's littlefs), so a mains cut in the
middle of a save leaves the last good journal, never a broken one. OTA updates touch only .py files: the journal
stays across them.
Journal.tick() runs the same in MicroPython and in the computer's Python (tools/test_journal.py).
"""

import json

FILE = "journal.json"
TICK_S = 10
# Chosen: 30 small writes an hour of listening are nothing to the Pico's wear-levelled flash (littlefs), and a mains
# cut or a restart (an update) costs at most two minutes. Measured 2026-12-06: at 600 s an update lost a cold start.
SAVE_S = 120
MAX_H = 200000                  # about 23 years without a break: anything above is a typo
KEYS = ("on_s", "valves_s", "cold_starts", "valve_cold_starts")


def empty():
    return {"on_s": 0, "valves_s": 0, "cold_starts": 0, "valve_cold_starts": 0, "inputs": {}}


class Journal:
    def __init__(self, path=FILE):
        self.path = path
        self.data = self._load()
        self.was_on = None              # unknown at start: a bridge restart with the amp on is not a cold start
        self.unsaved_s = 0

    def _load(self):
        data = empty()
        try:
            with open(self.path) as f:
                saved = json.load(f)
            for k in KEYS:
                if isinstance(saved.get(k), int) and saved[k] >= 0:
                    data[k] = saved[k]
            for iid, s in saved.get("inputs", {}).items():
                if isinstance(s, int) and s >= 0:
                    data["inputs"][iid] = s
        except (OSError, ValueError, AttributeError):
            pass
        return data

    def save(self):
        import os
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w") as f:
                json.dump(self.data, f)
            os.rename(tmp, self.path)
            self.unsaved_s = 0
        except OSError as e:
            print("journal:", repr(e))

    def tick(self, dt_s, power, warming, input_id):
        """dt_s seconds have gone by with the amp in power ("on", "standby" or None), warming up or not, on input_id.
        Returns True when it is time to save."""
        on = power == "on"
        d = self.data
        cold = on and self.was_on is False
        if cold:
            d["cold_starts"] += 1
            d["valve_cold_starts"] += 1
        if on:
            d["on_s"] += dt_s
            d["valves_s"] += dt_s
            if input_id and not warming:
                d["inputs"][input_id] = d["inputs"].get(input_id, 0) + dt_s
            self.unsaved_s += dt_s
        gone_off = self.was_on and power == "standby"
        if power is not None:
            self.was_on = on
        return cold or gone_off or self.unsaved_s >= SAVE_S

    def estimate(self, valves_h=None, on_h=None):
        """The owner's estimate of the hours before the journal: replaces the count so far (what was counted since is
        part of the estimate the owner just gave)."""
        if valves_h is not None:
            self.data["valves_s"] = int(valves_h * 3600)
        if on_h is not None:
            self.data["on_s"] = int(on_h * 3600)
        self.data["on_s"] = max(self.data["on_s"], self.data["valves_s"])   # the amp has run at least its valves' time
        self.save()

    def reset_valves(self):
        self.data["valves_s"] = 0
        self.data["valve_cold_starts"] = 0
        self.save()

    async def task(self, state):
        import asyncio
        while True:
            await asyncio.sleep(TICK_S)
            scr = state.display.screen if state.display else None
            if self.tick(TICK_S, state.power.state if state.power else None,
                         scr is not None and scr.warmup_s is not None,
                         state.selector.current if state.selector else None):
                self.save()

    async def handle(self, req, writer):
        from web import discard, not_found, reply_json
        await discard(req)
        if req.path != "/journal":
            return await not_found(writer)
        if req.method == "POST":
            q = req.query
            if q.get("reset") == "valves":
                self.reset_valves()
            elif "valves_h" in q or "on_h" in q:
                try:
                    hours = {k: float(q[k]) for k in ("valves_h", "on_h") if k in q}
                except ValueError:
                    hours = {"valves_h": -1}
                if any(not 0 <= h <= MAX_H for h in hours.values()):
                    return await reply_json(writer, {"error": "hours must be 0 to %d" % MAX_H}, "400 Bad Request")
                self.estimate(**hours)
            else:
                return await reply_json(writer, {"error": "reset=valves, or valves_h / on_h"}, "400 Bad Request")
        elif req.method != "GET":
            return await reply_json(writer, {"error": "GET or POST"}, "405 Method Not Allowed")
        await reply_json(writer, self.data)
