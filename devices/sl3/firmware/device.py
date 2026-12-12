"""GET /device: who this bridge is and what it can do, in the DeviceLink contract api 2 (device-link docs/contract-v2.md).

The app builds the SL-3's screen from this. Nothing is wired yet (docs/plan.md), so the description is only the
turntable's identity: no state fields and no remote. They come here as each wire goes in: the state from the
microcontroller's lines, the four keys from the key matrix (docs/research.md).

Nothing changes while the bridge runs, so the JSON is built once, on the first request, and served as stored bytes
afterwards (a Pico should not rebuild it per request).

describe() runs the same in MicroPython (Pico) and CPython (tools/test_device.py).
"""

API = 2
NAME = "sl3"                    # the discovery and network name (sl3.local, DeviceLink-SL3-XXXX); send.py reads it
KIND = "turntable"
MODEL = "Technics SL-3"
FIRMWARE = "alemser/device-link/sl3"     # its releases: alemser/device-link, tagged sl3-<version> (send.py --publish)
FEATURES = ("update", "wifi_setup")      # "control" joins them with the keys

STATE = ()                      # none read yet
CONTROLS = ()                   # none pressed yet

net = None                      # ponte.py sets it: the discovery name comes from the chip ("SL3-D85E")


def describe(version, name):
    controls = [{"group": g, "keys": list(keys)} for g, keys in CONTROLS]
    return {"api": API, "kind": KIND, "model": MODEL, "name": name, "bridge_version": version,
            "firmware": FIRMWARE, "features": list(FEATURES), "state": list(STATE), "controls": controls}


async def handle(req, writer):
    """Route /device (see web.Publisher): built once by the base and served as stored bytes."""
    from web import serve_description
    await serve_description(req, writer, lambda version: describe(version, net.name if net else NAME))
