"""Commands to the CD-S300 over the network (the contract's "control" group).

    POST /control?target=key&name=play     one remote key (ir_codes.KEYS); answers with the state
    POST /ir/send?cmd=play                 the same key; answers with the IR line's status
    GET  /ir                               the IR line's status and the list of keys

    POST /control?target=hold&on=1         the contract's hold (hold.py): the player waits, paused; &on=0 lets it
                                           go on, the track again from 0:00

The "key" and "hold" targets exist: the contract's other targets (volume, tone) belong to amplifiers.

One request at a time: while a key is going out, the next one gets "busy". A key takes about 110 ms, with the
silence at the end.

check() runs the same in MicroPython (Pico) and in the computer's Python (tools/test_control.py).
"""

import ir_codes
from waits import until

# /control answers once the key is out: a key takes about 110 ms. A cap, in case the line never goes quiet.
DONE_MAX_MS = 2000


def check(key, sending):
    """The error text to show the person (in English, as in the contract), or None if the key can go out."""
    if key not in ir_codes.COMMANDS:
        return "unknown key"
    if sending:
        return "busy"
    return None


class Control:
    def __init__(self, state, remote):
        self.state = state
        self.remote = remote
        self.hold = None                # hold.Hold, set by ponte.py

    async def keys(self, keys):
        """The player's keys one after the other, each once the line is free: the bridge's own presses (the hold's
        pause, and the number keys that start a track again)."""
        for key in keys:
            await until(lambda: not self.remote.sending(), DONE_MAX_MS)
            if self._press(key) is None:
                await self._done()

    def _press(self, key):
        error = check(key, self.remote.sending())
        if error is None:
            self.remote.send(key)
        return error

    async def _done(self):
        """Waits for the IR line to go quiet: /control answers when the device has done it (docs/contract-v2.md,
        Controls), so the app's next tap doesn't get "busy". /ir/send too, so its status shows the key sent."""
        await until(lambda: not self.remote.sending(), DONE_MAX_MS)

    async def handle(self, req, writer):
        """Routes /control and /ir (see web.Publisher)."""
        from web import reply_json, not_found
        if req.path == "/ir" and req.method == "GET":
            return await reply_json(writer, self.remote.status())
        if req.method != "POST" or req.path not in ("/control", "/ir/send"):
            return await not_found(writer)
        if req.path == "/control":
            if req.query.get("target") == "hold" and self.hold is not None:
                return await self.hold.handle(req, writer, self.state)
            if req.query.get("target") != "key":
                return await reply_json(writer, {"error": "unknown target"}, "400 Bad Request")
            key = req.query.get("name")
        else:
            key = req.query.get("cmd")
        error = self._press(key)
        if error:
            return await reply_json(writer, {"error": error}, "400 Bad Request")
        await self._done()
        await reply_json(writer, self.state.to_dict() if req.path == "/control" else self.remote.status())
