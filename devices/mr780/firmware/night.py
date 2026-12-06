"""The sleep timer: the amp goes to standby by itself after a while, the music fading over the last minute rather
than stopping dead. On the bridge, so it keeps time with the phone asleep (the MR 780 app's panel).

    GET  /sleep                 {"left_s": seconds or null, "fade": bool}
    POST /sleep?min=45&fade=1   set (1 to 240 minutes; fade=0 for none); min=0 cancels

The fade is volume_down presses, FADE_DB of them spread over FADE_S: the amp keeps that lower volume for next time,
which is the gentle way to start the next session too. The timer lets go if the amp goes to standby some other way.
Night.due() runs the same in MicroPython and in the computer's Python (tools/test_night.py).
"""

FADE_S = 60
FADE_DB = 8                     # chosen: clearly softer, never silent before the end
MAX_MIN = 240


class Night:
    def __init__(self, press, now_s):
        self.press = press          # press(key) -> error text or None (control.Control._press)
        self.now_s = now_s
        self.end_s = None
        self.fade = True
        self.faded = 0

    def set(self, minutes, fade=True):
        self.end_s = self.now_s() + minutes * 60 if minutes else None
        self.fade = fade
        self.faded = 0

    def left_s(self):
        return None if self.end_s is None else max(0, int(self.end_s - self.now_s()))

    def due(self, power):
        """The key to press now, if any, with the amp in power."""
        left = self.left_s()
        if left is None:
            return None
        if power != "on":
            self.end_s = None           # it went to standby some other way (or never was on)
            return None
        if left == 0:
            return "power_toggle"
        if self.fade and left < FADE_S:
            # Spread the steps evenly over the last minute, the last one a step's time before the end: how many
            # should be done by now.
            span = FADE_S - FADE_S // FADE_DB
            if self.faded < min(FADE_DB, (FADE_S - left) * FADE_DB // span):
                return "volume_down"
        return None

    def tick(self, power):
        key = self.due(power)
        if key and self.press(key) is None:     # "busy": try again on the next tick
            if key == "power_toggle":
                self.end_s = None
            else:
                self.faded += 1

    async def task(self, state):
        import asyncio
        while True:
            await asyncio.sleep(1)
            self.tick(state.power.state if state.power else None)

    async def handle(self, req, writer):
        from web import discard, not_found, reply_json
        await discard(req)
        if req.path != "/sleep":
            return await not_found(writer)
        if req.method == "POST":
            try:
                minutes = int(req.query.get("min", ""))
            except ValueError:
                minutes = -1
            if not 0 <= minutes <= MAX_MIN:
                return await reply_json(writer, {"error": "min must be 0 to %d" % MAX_MIN}, "400 Bad Request")
            self.set(minutes, req.query.get("fade", "1") != "0")
        elif req.method != "GET":
            return await reply_json(writer, {"error": "GET or POST"}, "405 Method Not Allowed")
        await reply_json(writer, {"left_s": self.left_s(), "fade": self.fade})
