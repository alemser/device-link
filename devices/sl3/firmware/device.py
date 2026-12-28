"""GET /device: who this bridge is and what it can do, in the DeviceLink contract api 2 (docs/contract-v2.md).

The app builds the SL-3's screen from this. Built once and served as stored bytes. The state is table.py's and
stylus.py's; the keys are control.py's.
"""

API = 2
NAME = "sl3"                    # the discovery and network name (sl3.local, DeviceLink-SL3-XXXX); send.py reads it
KIND = "turntable"
MODEL = "Technics SL-3"
FIRMWARE = "alemser/device-link/sl3"     # its releases: alemser/device-link, tagged sl3-<version> (send.py --publish)
FEATURES = ("control", "update", "wifi_setup")

STATE = (
    {"id": "transport", "type": "enum",
     "values": ["stopped", "starting", "playing", "paused", "searching", "returning"]},
    {"id": "record.on", "type": "bool", "label": "Record"},
    {"id": "record.size_cm", "type": "int", "label": "Size", "unit": "cm"},
    {"id": "speed_rpm", "type": "int", "label": "Speed", "unit": "rpm"},
    {"id": "repeat", "type": "bool", "label": "Repeat"},
    {"id": "media.elapsed_s", "type": "duration", "label": "This side"},
    {"id": "stylus.down_s", "type": "duration", "label": "Stylus"},
)

POSITION = {"state": "arm.pulses", "unit": "pulse"}      # the contract's: where in the music, for a listener to remember

CONTROLS = (
    ("transport", ("play", "stop", {"key": "cue", "label": "Cueing"})),
    ("arm", ("step_in", "step_out", "search_in", "search_out", "search_end")),
    ("modes", ("repeat",)),
    ("speed", ("speed_auto", "speed_33", "speed_45")),
)

net = None                      # ponte.py sets it: the discovery name comes from the chip ("SL3-D85E")


def describe(version, name):
    controls = [{"group": g, "keys": list(keys)} for g, keys in CONTROLS]
    return {"api": API, "kind": KIND, "model": MODEL, "name": name, "bridge_version": version,
            "firmware": FIRMWARE, "features": list(FEATURES), "state": list(STATE), "position": POSITION, "controls": controls}


async def handle(req, writer):
    from web import serve_description
    await serve_description(req, writer, lambda version: describe(version, net.name if net else NAME))
