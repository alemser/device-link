"""GET /device: who this bridge is and what it can do, in the DeviceLink contract api 2 (docs/contract-v2.md).

The app builds the MR 780's screen from this. Nothing changes while the bridge runs, so it is built once and served
as stored bytes. The remote holds the keys whose codes are known (ir_codes.py), with the input as a select that
steps the cycle (inputs.py). State: power from the LIGA wire (power.py), the rest from the display (screen.py).
"""


import ir_codes
import screen

API = 2                         # changes only when something stops being compatible
NAME = "mr780"                  # the name in discovery and on the network (mr780.local, DeviceLink-MR780-XXXX); send.py reads it
KIND = "amplifier"
MODEL = "Magnat MR 780"         # the full name: in /device and, as "label", in discovery
FIRMWARE = "alemser/device-link/mr780"   # its releases: alemser/device-link, tagged mr780-<version> (send.py --publish)
FEATURES = ("control", "update", "wifi_setup")

STATE = (
    {"id": "power", "type": "enum", "values": ["on", "standby"]},     # the LIGA wire (power.py)
    {"id": "warmup_s", "type": "duration", "label": "Warming up"},    # the display's countdown; null outside it
    {"id": "lcd", "type": "lines", "label": "Display", "columns": screen.COLUMNS,
     "glass": "#0B0C0E", "ink": "#E9F1FF", "glow": True},     # the VFD: black glass, white glowing text
    {"id": "muted", "type": "bool", "label": "Mute"},
    {"id": "direct", "type": "bool", "label": "Direct"},              # the tone controls bypassed (panel button)
)   # volume_db is the volume step's value, so it isn't repeated here (contract, State fields)

# The steps: the IR key each direction presses (control.py), and the state field that holds the value.
STEPS = {"volume": {"up": "volume_up", "down": "volume_down", "state": "volume_db", "label": "Volume"}}

CONTROLS = (
    ("power", ("power_toggle",)),
    ("volume", "steps"),
    ("mute", ("mute",)),                        # a group holds one kind of control: the mute key has its own
    ("input", "select"),                        # the select below (inputs.py steps the cycle to the chosen input)
    ("transport", ("previous", "next")),        # the remote's ◄◄ ►►: Bluetooth and USB
    ("tuner", ("tune_down", "tune_up")),
)
SELECT_KEYS = ("prev_input", "next_input")      # IR keys the select drives, not shown as buttons
STEP_KEYS = tuple(s[d] for s in STEPS.values() for d in ("up", "down"))     # IR keys the steps press

# The inputs in the order of the SOURCE knob and the remote, with groove-rig's ids: the "input" select's options,
# each pressed as the key select_<id>. An input the owner has named (settings.py) shows that name instead.
INPUTS = (("usb_audio", "USB"), ("bluetooth", "BT"), ("phono", "PHONO"), ("cd", "CD"), ("dvd", "DVD"),
          ("aux1", "AUX 1"), ("aux2", "AUX 2"), ("tape", "TAPE"), ("line_in", "LINE IN"), ("fm", "FM"),
          ("dab", "DAB"), ("opt1", "OPT 1"), ("opt2", "OPT 2"), ("coax1", "COAX 1"), ("coax2", "COAX 2"))

TEMPERATURE = {"id": "temperature_c", "type": "number", "unit": "°C", "label": "Temperature"}
temperature = False             # ponte.py sets it: the interposer board's sensor is there (board.py)
net = None                      # ponte.py sets it: the discovery name comes from the chip ("MR780-D85E")
names = {}                      # ponte.py sets it: the owner's input names (settings.py), by id
panel_keys = ()                 # ponte.py sets it: the panel keys the interposer presses and that were seen working


def _select():
    return {"state": "input_id",
            "options": [{"id": i, "name": names.get(i) or n, "key": "select_" + i} for i, n in INPUTS]}


def _steps():
    return [{"target": t, "state": s["state"], "label": s["label"]} for t, s in STEPS.items()]


def _group(group, content):
    if content == "select":
        return {"group": group, "select": _select()}
    if content == "steps":
        return {"group": group, "steps": _steps()}
    return {"group": group, "keys": list(content)}


def describe(version, name):
    controls = [_group(g, c) for g, c in CONTROLS]
    if panel_keys:
        controls.append({"group": "panel", "keys": list(panel_keys)})
    return {"api": API, "kind": KIND, "model": MODEL, "name": name, "bridge_version": version,
            "firmware": FIRMWARE, "features": list(FEATURES),
            "state": list(STATE) + ([TEMPERATURE] if temperature else []), "controls": controls}


def check():
    """Every key in the remote is one the IR sender knows, and every known one is in the remote, the select or a
    step."""
    listed = [k for _, c in CONTROLS if isinstance(c, tuple) for k in c] + list(STEP_KEYS)
    known = set(ir_codes.KEYS) - set(SELECT_KEYS)
    return sorted(set(listed) - known), sorted(known - set(listed))


async def handle(req, writer):
    from web import serve_description
    await serve_description(req, writer, lambda version: describe(version, net.name if net else NAME))
