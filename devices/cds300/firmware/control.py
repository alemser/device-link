"""Commands to the CD-S300 over the network (the contract's "control" group).

    POST /control?target=key&name=play     one remote key (ir_codes.KEYS); answers with the state
    POST /ir/send?cmd=play                 the same key; answers with the IR line's status
    GET  /ir                               the IR line's status and the list of keys
    POST /control?target=hold&on=1         the contract's hold (hold.py); &on=0 lets the player go on

One request at a time: while a key is going out (about 110 ms), the next one gets "busy".
"""

import ir_codes
from waits import until

# /control answers once the key is out; a cap, in case the line never goes quiet.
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
        self.on_key = lambda key, asked: None   # a key has gone out, asked for over the network or the bridge's own;
                                                # set by ponte.py

    async def keys(self, keys):
        """The player's keys one after the other, each once the line is free (the bridge's own presses)."""
        for key in keys:
            await until(lambda: not self.remote.sending(), DONE_MAX_MS)
            if self._press(key, False) is None:
                await self._done()

    def _press(self, key, asked):
        error = check(key, self.remote.sending())
        if error is None:
            self.remote.send(key)
            self.on_key(key, asked)
        return error

    async def _done(self):
        """Waits for the IR line to go quiet, so the answer means the key went out and the next tap is not "busy"."""
        await until(lambda: not self.remote.sending(), DONE_MAX_MS)

    async def handle(self, req, writer):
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
        error = self._press(key, True)
        if error:
            return await reply_json(writer, {"error": error}, "400 Bad Request")
        await self._done()
        await reply_json(writer, self.state.to_dict() if req.path == "/control" else self.remote.status())
