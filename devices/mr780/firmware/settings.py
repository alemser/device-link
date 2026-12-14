"""The MR 780's own settings: what the owner names things, kept on the bridge so every phone sees the same and the
display can show them with no phone around (the MR 780 app; outside the DeviceLink contract, as its "A device's own
page" allows). In the Pico's settings.json:

    {"inputs":  {"cd": "Yamaha CD-S300"},       # the input's name: in /device's select, and on line 1 with the board
     "links":   {"cd": "CDS300-1A2B"},          # the DeviceLink bridge that plays into the input (its discovery name)
     "welcome": "Hello Alessandro",             # line 1 during the warm-up, instead of "MAGNAT  MR780" (with the board)
     "temperature": {"warn_c": 55, "hot_c": 65},   # the board's sensor: when the app warns, and when it alarms
     "on_play": {"power": true, "input": true}}    # a linked device starts playing with the amp in standby: turn the
                                                   # amp on, and put it on that device's input (wake.py). Both off
                                                   # until the owner turns them on

    GET   /settings     the whole object, every key present
    PATCH /settings     only what changes, same shape; "" clears a name, a link or the welcome. Answers the whole
                        object, or 400 {"error"}. Nothing is saved unless all of it is valid.

Texts are what the VFD can draw: ASCII 32 to 126, at most 16 characters (docs/protocol.md). The names show in /device
from the next request on (web.forget_description); on the display only once the board's writer is in
(docs/interposer.md).

load(), patch() and to_dict() run the same in MicroPython and in the computer's Python (tools/test_settings.py).
"""

import json

import device

FILE = "settings.json"
COLUMNS = 16
MAX_LINK = 32                   # a discovery name ("CDS300-1A2B"); generous
# Chosen, not measured: the board's spot (between the heatsink and the toroid) has never been logged over a long
# evening. The simulator settles at 46 °C on. Move them once the log says where the amp really sits.
WARN_C, HOT_C = 55.0, 65.0
TEMP_RANGE = (30.0, 90.0)

_IDS = tuple(i for i, _ in device.INPUTS)


class Invalid(ValueError):
    pass


def default():
    return {"inputs": {}, "links": {}, "welcome": "", "temperature": {"warn_c": WARN_C, "hot_c": HOT_C},
            "on_play": {"power": False, "input": False}}


def _text(value, what):
    """A text the display can show: ASCII 32-126, at most 16 characters, ends stripped."""
    if not isinstance(value, str):
        raise Invalid("%s must be text" % what)
    value = value.strip()
    if len(value) > COLUMNS:
        raise Invalid("%s is longer than %d characters" % (what, COLUMNS))
    for c in value:
        if not 32 <= ord(c) <= 126:
            raise Invalid("%s has a character the display can't show" % what)
    return value


def _link(value):
    if not isinstance(value, str):
        raise Invalid("a link must be text")
    value = value.strip()
    if len(value) > MAX_LINK:
        raise Invalid("a link is a device's name, at most %d characters" % MAX_LINK)
    for c in value:
        if not (c.isalpha() or c.isdigit() or c in "-_.") or ord(c) > 126:
            raise Invalid("a link is a device's name: letters, digits, - _ .")
    return value


def _per_input(cfg, changes, what, check):
    if not isinstance(changes, dict):
        raise Invalid("%s must be an object" % what)
    for iid, value in changes.items():
        if iid not in _IDS:
            raise Invalid("no input %s" % iid)
        value = check(value)
        if value:
            cfg[what][iid] = value
        else:
            cfg[what].pop(iid, None)


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Invalid("%s must be a number" % what)
    if not TEMP_RANGE[0] <= value <= TEMP_RANGE[1]:
        raise Invalid("%s must be between %d and %d" % (what, TEMP_RANGE[0], TEMP_RANGE[1]))
    return float(value)


def patch(cfg, changes):
    """cfg with changes applied, as a new object; cfg is left alone. Raises Invalid with a message for the app."""
    if not isinstance(changes, dict):
        raise Invalid("the settings must be an object")
    new = json.loads(json.dumps(cfg))
    for key, value in changes.items():
        if key == "inputs":
            _per_input(new, value, "inputs", lambda v: _text(v, "a name"))
        elif key == "links":
            _per_input(new, value, "links", _link)
        elif key == "welcome":
            new["welcome"] = _text(value, "the welcome")
        elif key == "temperature":
            if not isinstance(value, dict):
                raise Invalid("temperature must be an object")
            for k, v in value.items():
                if k not in ("warn_c", "hot_c"):
                    raise Invalid("no temperature setting %s" % k)
                new["temperature"][k] = _number(v, k)
        elif key == "on_play":
            if not isinstance(value, dict):
                raise Invalid("on_play must be an object")
            for k, v in value.items():
                if k not in ("power", "input"):
                    raise Invalid("no on_play setting %s" % k)
                if v is not True and v is not False:
                    raise Invalid("on_play.%s is true or false" % k)
                new["on_play"][k] = v
        else:
            raise Invalid("no setting %s" % key)
    t = new["temperature"]
    if t["warn_c"] >= t["hot_c"]:
        raise Invalid("the warning must be below the alarm")
    return new


def load():
    """The saved settings; a missing or broken file, or a value no longer valid, gives the defaults for it."""
    cfg = default()
    try:
        with open(FILE) as f:
            saved = json.load(f)
    except (OSError, ValueError):
        return cfg
    if not isinstance(saved, dict):
        return cfg
    for key in ("inputs", "links", "welcome", "temperature", "on_play"):
        if key in saved:
            try:
                cfg = patch(cfg, {key: saved[key]})
            except Invalid:
                pass
    return cfg


def save(cfg):
    """Written to a temporary file and renamed over the real one: a mains cut mid-save keeps the last good settings."""
    import os
    with open(FILE + ".tmp", "w") as f:
        json.dump(cfg, f)
    os.rename(FILE + ".tmp", FILE)


def name(cfg, iid, original):
    """The input's name: the owner's, or the amp's own."""
    return cfg["inputs"].get(iid) or original


class Settings:
    """Route /settings. on_change(cfg) runs after a change is saved (the description is rebuilt, the writer told)."""

    def __init__(self, on_change=None):
        self.cfg = load()
        self.on_change = on_change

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
            save(new)
            self.cfg = new
            if self.on_change:
                self.on_change(new)
        await reply_json(writer, self.cfg)
