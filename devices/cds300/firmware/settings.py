"""The CD-S300's own settings: what the player does with the amplifier when it is asked to play (autoplay.py). Kept
on the bridge, so a play pressed on the player's own panel follows them with no phone around (the CD-S300 app;
outside the DeviceLink contract, as its "A device's own page" allows). In the Pico's settings.json:

    {"amp_power": true,     # a play with the MR 780 in standby turns it on and waits for its warm-up
     "amp_input": true}     # ... and puts it on the input linked to this player (the MR 780's own settings, "links")

    GET   /settings     the whole object, every key present
    PATCH /settings     only what changes, same shape. Answers the whole object, or 400 {"error"}. Nothing is saved
                        unless all of it is valid.

Both are off until the owner turns them on: a new player plays as it always did.

load() and patch() run the same in MicroPython and in the computer's Python (tools/test_settings.py).
"""

import json

FILE = "settings.json"
KEYS = ("amp_power", "amp_input")


class Invalid(ValueError):
    pass


def default():
    return {"amp_power": False, "amp_input": False}


def patch(cfg, changes):
    """cfg with changes applied, or Invalid. cfg itself is left as it was."""
    if not isinstance(changes, dict):
        raise Invalid("settings are an object")
    new = dict(cfg)
    for key, value in changes.items():
        if key not in KEYS:
            raise Invalid("no setting %s" % key)
        if value is not True and value is not False:
            raise Invalid("%s is true or false" % key)
        new[key] = value
    return new


def load(path=FILE):
    """The saved settings; a missing or broken file, or a value no longer valid, gives the defaults for it."""
    cfg = default()
    try:
        with open(path) as f:
            saved = json.load(f)
    except (OSError, ValueError):
        return cfg
    if not isinstance(saved, dict):
        return cfg
    for key in KEYS:
        if key in saved:
            try:
                cfg = patch(cfg, {key: saved[key]})
            except Invalid:
                pass
    return cfg


def save(cfg, path=FILE):
    """Written to a temporary file and renamed over the real one: the player's power key cuts the mains, and a cut
    mid-save keeps the last good settings."""
    import os
    with open(path + ".tmp", "w") as f:
        json.dump(cfg, f)
    os.rename(path + ".tmp", path)


class Settings:
    """Route /settings."""

    def __init__(self, path=FILE):
        self.path = path
        self.cfg = load(path)

    async def handle(self, req, writer):
        from web import MAX_BODY, discard, not_found, reply_json
        if req.path != "/settings":
            await discard(req)
            return await not_found(writer)
        if req.method == "GET":
            await discard(req)
            return await reply_json(writer, self.cfg)
        if req.method != "PATCH":
            await discard(req)
            return await reply_json(writer, {"error": "GET or PATCH"}, "405 Method Not Allowed")
        if req.length > MAX_BODY:
            await discard(req)
            return await reply_json(writer, {"error": "too long"}, "413 Payload Too Large")
        body = b""
        while len(body) < req.length:
            chunk = await req.reader.read(req.length - len(body))
            if not chunk:
                break
            body += chunk
        try:
            new = patch(self.cfg, json.loads(body))
        except ValueError as e:     # Invalid, and JSON that doesn't parse
            return await reply_json(writer, {"error": str(e) if isinstance(e, Invalid) else "not JSON"},
                                    "400 Bad Request")
        if new != self.cfg:
            save(new, self.path)
            self.cfg = new
        await reply_json(writer, self.cfg)
