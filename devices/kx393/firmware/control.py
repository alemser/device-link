"""Commands to the KX-393 over the network (the contract's "control" group).

    POST /control?target=key&name=play     one remote key (ir_codes.KEYS) or power_toggle; answers with the state
    POST /ir/send?cmd=play                 one remote key; answers with the IR line's status
    POST /ir/send?code=00&address=7A       any command byte (hex), at the given address or the default one: for
                                           settling the address (ir_codes.py) and trying other codes
    POST /ir/hold?ms=5000                  holds the IR line at 0 (at most 10 s), to measure it with a multimeter
    GET  /ir                               the IR line's status and the list of keys

The remote keys go out as IR (ir.py). power_toggle has no IR code: it presses STANDBY/ON on the KEY1 line (panel.py).
    POST /control?target=hold&on=1         the contract's hold (hold.py): the deck waits, stopped; &on=0 plays on

The "key" and "hold" targets exist: the contract's other targets (volume, tone) belong to amplifiers.

One request at a time: while a key is going out, the next one gets "busy". An IR key takes about 650 ms (six frames, each
with its silence); power_toggle about 200 ms.

check() runs the same in MicroPython (Pico) and in the computer's Python (tools/test_control.py).
"""

import ir_codes
from waits import until
from web import hex_byte

# /control answers once the key is out: a key takes about 650 ms (six frames). A cap, in case the line never goes quiet.
DONE_MAX_MS = 3000

POWER = "power_toggle"


def check(key, sending):
    """The error text to show the person (in English, as in the contract), or None if the key can go out."""
    if key not in ir_codes.COMMANDS and key != POWER:
        return "unknown key"
    if sending:
        return "busy"
    return None


class Control:
    def __init__(self, state, remote, panel=None):
        self.state = state
        self.remote = remote
        self.panel = panel
        self.hold = None                # hold.Hold, set by ponte.py

    async def keys(self, keys):
        """The deck's keys one after the other, each once the line is free: the bridge's own presses (the hold's
        stop and play)."""
        for key in keys:
            await until(lambda: not self._busy(), DONE_MAX_MS)
            if await self._press(key) is None:
                await self._done()

    def _busy(self):
        return self.remote.sending() or (self.panel is not None and self.panel.pressing)

    async def _press(self, key):
        error = check(key, self._busy())
        if error is None and key == POWER:
            if self.panel is None:
                return "unknown key"
            await self.panel.press_power()
        elif error is None:
            self.remote.send(key)
        if error is None and hasattr(self.state, "pressed"):
            self.state.pressed(key)
        return error

    def _press_code(self, query):
        command = hex_byte(query.get("code"))
        address = hex_byte(query["address"]) if "address" in query else ir_codes.ADDRESS
        if command is None or address is None:
            return "bad code"
        if self._busy():
            return "busy"
        self.remote.send_command(command, address)
        return None

    async def _done(self):
        """Waits for the IR line to go quiet: /control answers when the device has done it (docs/contract-v2.md,
        Controls), so the app's next tap doesn't get "busy". /ir/send too, so its status shows the key sent."""
        await until(lambda: not self.remote.sending(), DONE_MAX_MS)

    async def handle(self, req, writer):
        """Routes /control and /ir (see web.Publisher)."""
        from web import reply_json, not_found
        if req.path == "/ir" and req.method == "GET":
            return await reply_json(writer, self.remote.status())
        if req.path == "/ir/hold" and req.method == "POST":
            if self._busy():
                return await reply_json(writer, {"error": "busy"}, "400 Bad Request")
            try:
                self.remote.hold(int(req.query.get("ms", "5000")))
            except ValueError:
                return await reply_json(writer, {"error": "bad ms"}, "400 Bad Request")
            return await reply_json(writer, self.remote.status())
        if req.method != "POST" or req.path not in ("/control", "/ir/send"):
            return await not_found(writer)
        if req.path == "/control":
            if req.query.get("target") == "hold" and self.hold is not None:
                return await self.hold.handle(req, writer, self.state)
            if req.query.get("target") != "key":
                return await reply_json(writer, {"error": "unknown target"}, "400 Bad Request")
            error = await self._press(req.query.get("name"))
        elif "code" in req.query:
            error = self._press_code(req.query)
        else:
            key = req.query.get("cmd")
            error = "unknown key" if key == POWER else await self._press(key)
        if error:
            return await reply_json(writer, {"error": error}, "400 Bad Request")
        await self._done()
        await reply_json(writer, self.state.to_dict() if req.path == "/control" else self.remote.status())
