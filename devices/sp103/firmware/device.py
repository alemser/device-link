"""GET /device: who this bridge is and what it can do, in the DeviceLink contract api 2 (docs/contract-v2.md).

The app builds the SP103's screen from this. The display texts and the VU are the SP103's own
extras (config_page.py, settings.py), outside the contract. Built once and served as stored bytes; only a change to
the input names rebuilds it.

/state keeps the flat amplifier fields (volume_db, input_id, bass_db...), which groove-rig also reads.
"""


from amp_state import INPUTS, INPUT_IDS

API = 2                         # only changes when something stops being compatible
NAME = "sp103"                  # the discovery and network name (sp103.local, DeviceLink-SP103-XXXX); send.py reads it
KIND = "amplifier"
MODEL = "Acoustic Solutions SP103"
FIRMWARE = "alemser/device-link/sp103"   # its releases: alemser/device-link, tagged sp103-<version> (send.py --publish)
AUTO_STANDBY = False            # the amp never switches itself off: groove-rig then offers to do it
FEATURES = ("control", "update", "wifi_setup")

STATE = (
    {"id": "power", "type": "enum", "values": ["on", "standby"]},
    {"id": "lcd", "type": "lines", "label": "Display", "columns": 16,
     "glass": "#A9C94A", "ink": "#1B2410"},                   # the backlit green LCD, black text
    {"id": "volume_db", "type": "number", "label": "Volume", "unit": "dB"},
    {"id": "input_name", "type": "text", "label": "Input"},
    {"id": "bass_db", "type": "number", "label": "Bass", "unit": "dB"},
    {"id": "treble_db", "type": "number", "label": "Treble", "unit": "dB"},
    {"id": "balance.db", "type": "number", "label": "Balance", "unit": "dB"},
    {"id": "loudness", "type": "bool", "label": "Loudness"},
    {"id": "speakers", "type": "bool", "label": "Speakers"},
    {"id": "temperature_c", "type": "number", "label": "Bridge chip", "unit": "°C"},     # the Pico's own (chip.py)
)

CONTROLS = (
    {"group": "power", "keys": ["power_toggle"]},
    {"group": "volume", "steps": [{"target": "volume", "state": "volume_db", "label": "Volume"}]},
    {"group": "input", "select": {"state": "input_id", "options": []}},     # filled by describe(), with the names
    {"group": "tone", "steps": [{"target": "bass", "state": "bass_db", "label": "Bass"},
                                {"target": "treble", "state": "treble_db", "label": "Treble"},
                                {"target": "balance", "state": "balance.db", "label": "Balance"}]},
    {"group": "modes", "switches": [{"target": "loudness", "state": "loudness", "label": "Loudness"},
                                    {"target": "speakers", "state": "speakers", "label": "Speakers"}]},
)

net = None                      # proxy.py sets it: the discovery name comes from the chip ("SP103-D4FE")
input_names = None              # proxy.py sets it: () -> names.json "inputs" ({"TUNER": "Rega Planar 2"})


def forget():
    """The input names changed (proxy.set_texts): the next GET /device rebuilds the description."""
    import web
    web.forget_description()


def describe(version, name, custom=None):
    custom = custom or {}
    options = [{"id": INPUT_IDS[i], "name": custom.get(i) or i, "key": "select_" + INPUT_IDS[i]} for i in INPUTS]
    controls = []
    for g in CONTROLS:
        if "select" in g:               # a copy: the template stays empty (no dict(g, **kw) on MicroPython)
            g = {"group": g["group"], "select": {"state": g["select"]["state"], "options": options}}
        controls.append(g)
    return {"api": API, "kind": KIND, "model": MODEL, "name": name, "bridge_version": version,
            "firmware": FIRMWARE, "features": list(FEATURES), "auto_standby": AUTO_STANDBY,
            "state": list(STATE), "controls": controls}


def keys():
    """Every key the description sends (tools/test_device.py checks the IR sender knows them)."""
    out = []
    for group in describe("", "")["controls"]:
        out += group.get("keys", [])
        out += [o["key"] for o in group.get("select", {}).get("options", [])]
    return out


async def handle(req, writer):
    from web import serve_description
    await serve_description(req, writer, lambda version: describe(
        version, net.name if net else NAME, input_names() if input_names else None))
