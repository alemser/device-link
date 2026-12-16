"""What a person may change on the display (names.json, see names.py), over HTTP: the SP103's own extras, outside
the DeviceLink contract. Edited on the SP103's own page (config_page.py).

    GET   /settings          {"<id>": value, ...}
    PATCH /settings          only the ids that change; answers the whole object, or 400 {"error", "id"}
    GET   /settings/fields   what the page draws: fields(), below

The ids flatten names.json: "inputs.TUNER", "boot.0", "vu.on", "links.cd", "on_play.power". fields() gives each one's type, label, group, hint, "when" (shown only while other
settings have those values) and placeholder (the amp's own text).

GET /settings also carries three objects beside the flat ids, in the shape the MR 780's bridge serves them, which is
what a source's app reads to find the amp it plays into (android core, AmpGate.kt): "inputs" (the owner's names, by
input id), "links" (by input id) and "on_play". They are read-only: PATCH takes the flat ids.
"""

import json

import names
from amp_state import INPUTS, INPUT_IDS

DEFAULTS = {"boot": ["ACOUSTIC", "SOLUTIONS"], "about": ["Amplifier SP103", "SW version 1.0"]}   # the amp's own


def _field(fid, ftype, label, group, **extra):
    d = {"id": fid, "type": ftype, "label": label, "group": group}
    d.update(extra)
    return d


def _lcd(fid, label, group, **extra):
    return _field(fid, "text", label, group, max=names.MAX_LEN, charset="lcd", **extra)


VU_LAYOUT_NAMES = {"bars": "Thin bars", "deck": "Cassette deck", "scale": "Printed scale", "kx393": "Yamaha KX-393",
                   "history": "Level history"}


def fields(custom=None):
    """The page's field list. custom = names.json "inputs": the links carry the chosen names."""
    custom = custom or {}
    out = [_lcd("inputs." + i, i, "Input names", placeholder=i) for i in INPUTS]
    out[0]["hint"] = "Empty = the amp's own name. Up to 16 characters, no accents"
    for screen, group in (("boot", "Boot screen"), ("about", "About screen")):
        out += [_lcd("%s.%d" % (screen, n), "Line %d" % (n + 1), group, placeholder=DEFAULTS[screen][n]) for n in (0, 1)]
    out += [
        _field("vu.on", "bool", "VU meter while music plays", "VU meter"),
        _field("vu.layout", "enum", "Layout", "VU meter", values=list(names.VU_LAYOUTS),
               labels=[VU_LAYOUT_NAMES[k] for k in names.VU_LAYOUTS], when={"vu.on": True}),
    ]
    links = [_field("links." + INPUT_IDS[i], "text", custom.get(i) or i, LINKED, max=names.MAX_LINK)
             for i in INPUTS]
    links[0]["hint"] = ("The DeviceLink device that plays into each input, by its network name, like CDS300-D85E. "
                        "The SP103 app picks it from the devices it finds")
    on_play = [
        _field("on_play.power", "bool", "Turn the amp on when a linked device plays", LINKED, hint="From standby"),
        _field("on_play.input", "bool", "Switch to its input", LINKED,
               hint="When the amp turns on for it. An amp already on is never switched by itself"),
    ]
    return out + links + on_play


LINKED = "Linked devices"       # the SP103 app draws this group on its Source page, not with the rest
NESTED = ("inputs", "links", "on_play")     # beside the flat ids in GET /settings (see the top of this file)


FIELDS = fields()
TYPES = {f["id"]: f for f in FIELDS}


class SettingError(ValueError):
    def __init__(self, fid, message):
        super().__init__(message)
        self.id = fid


def to_flat(cfg):
    """names.json (validated) -> {"<id>": value} for every field."""
    vu = cfg["vu"]
    out = {}
    for i in INPUTS:
        out["inputs." + i] = cfg["inputs"].get(i, "")
    for screen in ("boot", "about"):
        for n in (0, 1):
            out["%s.%d" % (screen, n)] = cfg[screen][n]
    out["vu.on"], out["vu.layout"] = vu["on"], vu["layout"]
    for i in INPUTS:
        out["links." + INPUT_IDS[i]] = cfg["links"].get(INPUT_IDS[i], "")
    for key in names.ON_PLAY:
        out["on_play." + key] = cfg["on_play"][key]
    return out


def served(cfg):
    """GET /settings: the flat ids, and the three objects a source's app reads (see the top of this file)."""
    out = to_flat(cfg)
    out["inputs"] = {INPUT_IDS[i]: name for i, name in cfg["inputs"].items()}
    out["links"] = dict(cfg["links"])
    out["on_play"] = dict(cfg["on_play"])
    return out


def _check(fid, value):
    f = TYPES.get(fid)
    if f is None:
        raise SettingError(fid, "unknown setting: %s" % fid)
    t = f["type"]
    ok = (isinstance(value, bool) if t == "bool"
          else isinstance(value, int) and not isinstance(value, bool) if t == "int"
          else value in f["values"] if t == "enum"
          else isinstance(value, str))
    if not ok:
        raise SettingError(fid, "%s: %s" % (f["label"], "must be one of " + ", ".join(f["values"]) if t == "enum"
                                            else "must be " + {"bool": "true or false", "int": "a whole number"}
                                            .get(t, "text")))


def patch(cfg, changes):
    """A new, validated names.json: cfg with only `changes` ({"<id>": value}) applied. Raises SettingError or
    ValueError, and leaves cfg untouched."""
    if not isinstance(changes, dict):
        raise ValueError("the settings must be a JSON object")
    new = json.loads(json.dumps(cfg))
    for fid, value in changes.items():
        _check(fid, value)
        head, _, rest = fid.partition(".")
        if head == "inputs":
            new["inputs"][rest] = value
        elif head in ("boot", "about"):
            new[head][int(rest)] = value
        else:
            new[head][rest] = value
    try:
        return names.validate(new)
    except ValueError as e:
        if len(changes) == 1:
            raise SettingError(next(iter(changes)), str(e))
        raise


class Routes:
    """/settings and /settings/fields. get_cfg(): the current names.json; apply(cfg) saves and applies a valid one."""

    def __init__(self, get_cfg, apply):
        self.get_cfg = get_cfg
        self.apply = apply

    async def handle(self, req, writer):
        from web import reply_json, not_found
        body = await req.reader.readexactly(req.length) if req.length else b""
        if req.path == "/settings/fields":
            return await reply_json(writer, fields(self.get_cfg()["inputs"]))
        if req.path != "/settings":
            return await not_found(writer)
        error = None
        try:
            if req.method == "PATCH":
                self.apply(patch(self.get_cfg(), json.loads(body)))
        except SettingError as e:
            error = {"error": str(e), "id": e.id}
        except ValueError as e:         # invalid JSON, or text refused by names.validate
            error = {"error": str(e)}
        if error:
            return await reply_json(writer, error, "400 Bad Request")
        await reply_json(writer, served(self.get_cfg()))
