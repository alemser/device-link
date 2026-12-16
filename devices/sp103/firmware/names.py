"""Custom display texts: input names and boot screens.

In the Pico's names.json, edited on the SP103's own page (config_page.py, PATCH /settings), outside the contract:

    {"inputs": {"TUNER": "Rega Planar 2", ...},
     "boot":   ["Welcome", "Alessandro"],     # instead of "ACOUSTIC" / "SOLUTIONS"
     "about":  ["", ""],                      # instead of "Amplifier SP103" / "SW version 1.0"
     "vu":     {"on": False, "layout": "bars",              # VU meter (vu.py); layout: bars, deck, scale, kx393
                "relay": "192.168.1.50"},                    # the VU source's IP (no .local names); required with on
     "info":   {"on": False, "mode": "temp",                # info screens (screens.py, info.py)
                "show": ["stylus", "quality"],              # quality: Bluetooth on DAB
                "secs": 8, "source": "",                    # source "" = the VU's
                "turntable": ["PHONO", "TUNER"]},           # the stylus only on these inputs
     "links":  {"cd": "CDS300-D85E"},         # the DeviceLink bridge that plays into an input, by input id (its
                                              # discovery name)
     "on_play": {"power": False, "input": False}}   # a linked device starts playing with the amp in standby: turn
                                                    # the amp on, and put it on that device's input (wake.py)

Empty (or missing) text = the amp's original text. The boot screen lines are centered.
"""

import json

from amp_state import INPUTS, INPUT_IDS, STREAMING_INPUT

FILE = "names.json"
MAX_LEN = 16                    # one LCD line
SCREENS = ("boot", "about")
VU_DEFAULT = {"on": False, "layout": "bars", "relay": ""}
VU_LAYOUTS = ("bars", "deck", "scale", "kx393")   # the same as vu.LAYOUTS
INFO_DEFAULT = {"on": False, "mode": "temp", "show": ["stylus", "quality"], "secs": 8, "source": "",
                "turntable": ["PHONO", "TUNER"]}
INFO_KINDS = ("stylus", "quality")      # the same as screens.KINDS
INFO_GONE = ("track", "pos", "side")    # screens that were removed (2026-11-07): ignored in an old names.json
INFO_SECS = (3, 60)
# The standby clock was removed: an old names.json or client may still send these; ignored.
INFO_CLOCK_GONE = ("clock", "utc_offset", "eu_dst")
MAX_LINK = 32                   # a discovery name is "CDS300-D85E"; room to spare
ON_PLAY = ("power", "input")


def load():
    try:
        with open(FILE) as f:
            return validate(json.load(f))
    except (OSError, ValueError):
        return validate({})     # no file (or a broken file): original texts


def save(cfg):
    with open(FILE, "w") as f:
        json.dump(cfg, f)


def _text(value, what):
    """Checks a text for the LCD and returns it with the ends stripped."""
    if not isinstance(value, str):
        raise ValueError("%s must be text" % what)
    value = value.strip()
    if len(value) > MAX_LEN:
        raise ValueError("'%s' has %d characters; the display fits %d" % (value, len(value), MAX_LEN))
    for c in value:
        # The LCD has no accents, and in its character set "\" becomes "¥" and "~" becomes an arrow.
        if not (" " <= c <= "}") or c == "\\":
            raise ValueError("'%s': the display has no '%s' character (no accents)" % (value, c))
    return value


def validate(cfg):
    """Checks the configuration. Returns a complete, clean copy, or raises ValueError."""
    if not isinstance(cfg, dict):
        raise ValueError("the configuration must be a JSON object")
    if cfg and not any(k in cfg for k in ("inputs", "vu", "info", "links", "on_play") + SCREENS):
        cfg = {"inputs": cfg}   # old format: just the inputs table
    inputs = cfg.get("inputs") or {}
    if not isinstance(inputs, dict):
        raise ValueError("'inputs' must be a JSON object")
    clean = {"inputs": {}}
    for key, value in inputs.items():
        if key not in INPUTS:
            raise ValueError("unknown input: %s (use %s)" % (key, ", ".join(INPUTS)))
        value = _text(value, "the name for " + key)
        if value and value != key:
            clean["inputs"][key] = value
    for screen in SCREENS:
        lines = cfg.get(screen) or ["", ""]
        if not isinstance(lines, list) or len(lines) != 2:
            raise ValueError("'%s' must be a list with 2 lines" % screen)
        clean[screen] = [_text(v, screen + " line") for v in lines]
    clean["vu"] = _vu(cfg.get("vu") or {})
    clean["info"] = _info(cfg.get("info") or {})
    clean["links"] = _links(cfg.get("links") or {})
    clean["on_play"] = _on_play(cfg.get("on_play") or {})
    return clean


def _links(links):
    """{"cd": "CDS300-D85E"}: by input id, the discovery name of the bridge that plays into it. Empty = no link."""
    if not isinstance(links, dict):
        raise ValueError("'links' must be a JSON object")
    ids = [INPUT_IDS[i] for i in INPUTS]
    out = {}
    for iid, device in links.items():
        if iid not in ids:
            raise ValueError("unknown input: %s (use %s)" % (iid, ", ".join(ids)))
        if not isinstance(device, str):
            raise ValueError("a link must be text")
        device = device.strip()
        if len(device) > MAX_LINK:
            raise ValueError("a link is a device's name, at most %d characters" % MAX_LINK)
        for c in device:
            if not (c.isalpha() or c.isdigit() or c in "-_.") or ord(c) > 126:
                raise ValueError("a link is a device's name: letters, digits, - _ .")
        if device:
            out[iid] = device
    return out


def _on_play(on_play):
    if not isinstance(on_play, dict):
        raise ValueError("'on_play' must be a JSON object")
    out = {}
    for key in ON_PLAY:
        value = on_play.get(key, False)
        if not isinstance(value, bool):
            raise ValueError("on_play '%s' must be true or false" % key)
        out[key] = value
    return out


def _vu(vu):
    if not isinstance(vu, dict):
        raise ValueError("'vu' must be a JSON object")
    out = dict(VU_DEFAULT)
    out.update(vu)              # "auto", "floor" and "top" from an old names.json: ignored
    if not isinstance(out["on"], bool):
        raise ValueError("vu 'on' must be true or false")
    if out["layout"] not in VU_LAYOUTS:
        raise ValueError("the VU layout must be one of: " + ", ".join(VU_LAYOUTS))
    if not _is_ip(out["relay"]) and (out["on"] or out["relay"] != ""):
        raise ValueError("the VU source must be an IP address, like 192.168.1.50")
    # The scale is always the automatic one (vu.py); the manual one is kept only for the tests.
    return {"on": out["on"], "auto": True, "layout": out["layout"], "relay": out["relay"]}


def _is_ip(text):
    parts = text.split(".") if isinstance(text, str) else []
    return len(parts) == 4 and all(p.isdigit() and int(p) < 256 for p in parts)


def _info(info):
    if not isinstance(info, dict):
        raise ValueError("'info' must be a JSON object")
    out = dict(INFO_DEFAULT)
    out.update(info)            # "fixed", "alert", "scroll" and the clock's keys from an old names.json: ignored
    if not isinstance(out["on"], bool):
        raise ValueError("info 'on' must be true or false")
    if out["mode"] not in ("temp", "fixed"):
        raise ValueError("the info mode must be temp or fixed")
    show = out["show"]
    if not isinstance(show, list) or any(k not in INFO_KINDS + INFO_GONE for k in show):
        raise ValueError("info 'show' must be a list with some of: " + ", ".join(INFO_KINDS))
    secs = out["secs"]
    if isinstance(secs, bool) or not isinstance(secs, int) or not INFO_SECS[0] <= secs <= INFO_SECS[1]:
        raise ValueError("the seconds per screen must be a whole number from %d to %d" % INFO_SECS)
    turntable = out["turntable"]
    if not isinstance(turntable, list) or any(k not in INPUTS for k in turntable):
        raise ValueError("info 'turntable' must be a list with some of: " + ", ".join(INPUTS))
    source = out["source"].strip() if isinstance(out["source"], str) else None
    if source is None or (source and not _is_ip(source)):
        raise ValueError("the info source must be an IP address, or empty to use the VU source")
    return {"on": out["on"], "mode": out["mode"], "show": [k for k in INFO_KINDS if k in show], "secs": secs,
            "source": source, "turntable": [k for k in INPUTS if k in turntable]}


def _center(text):
    left = (MAX_LEN - len(text)) // 2
    return (" " * left + text + " " * MAX_LEN)[:MAX_LEN]


def rewrite(line1, line2, cfg, stream=None):
    """Swaps in the custom texts on a complete screen; other screens pass through unchanged. stream: the name of
    the streaming service playing, which takes the place of the streaming input's name."""
    name = line2.rstrip()
    if line1.startswith("Volume ") and name == STREAMING_INPUT and stream:
        return line1, (stream + " " * MAX_LEN)[:MAX_LEN]
    if line1.startswith("Volume ") and name in cfg["inputs"]:
        return line1, (cfg["inputs"][name] + " " * MAX_LEN)[:MAX_LEN]
    if line1.strip() == "ACOUSTIC" and line2.strip() == "SOLUTIONS":
        screen = "boot"
    elif line1.strip() == "Amplifier SP103" and line2.strip().startswith("SW version "):
        screen = "about"
    else:
        return line1, line2
    new1, new2 = cfg[screen]
    return (_center(new1) if new1 else line1), (_center(new2) if new2 else line2)
