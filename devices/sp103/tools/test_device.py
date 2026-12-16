#!/usr/bin/env python3
"""Tests the bridge's description (firmware/device.py) and its settings (firmware/settings.py) on the computer.

    python3 tools/test_device.py
"""

import asyncio
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import device     # noqa: E402
import ir_codes   # noqa: E402
import names      # noqa: E402
import settings   # noqa: E402
from amp_state import INPUTS   # noqa: E402

d = json.loads(json.dumps(device.describe("abcd1234", "SP103-D4FE")))
assert d["api"] == 2 and d["kind"] == "amplifier" and d["name"] == "SP103-D4FE"
assert d["model"] == "Acoustic Solutions SP103" and d["firmware"] == "alemser/device-link/sp103"
assert d["bridge_version"] == "abcd1234"
assert set(d["features"]) == {"control", "update", "wifi_setup"}, "the contract: device, state and remote only"
assert d["auto_standby"] is False, "groove-rig offers its auto standby rule only to an amp that says it has none"
assert "settings" not in d, "the display settings are the SP103's own page, not the contract"
assert [g["group"] for g in d["controls"]] == ["power", "volume", "input", "tone", "modes"]
options = d["controls"][2]["select"]["options"]
assert [o["name"] for o in options] == list(INPUTS)
assert [o["id"] for o in options] == ["phono", "tuner", "tape_aux", "cd", "dvd", "dab"]
assert set(device.keys()) <= set(ir_codes.COMMANDS), "every key is one the IR sender knows"
named = device.describe("abcd1234", "SP103-D4FE", {"TUNER": "Rega Planar 2"})["controls"][2]["select"]["options"]
assert [o["name"] for o in named[:3]] == ["PHONO", "Rega Planar 2", "TAPE/AUX"], "the chips carry the chosen names"
assert named[1]["key"] == "select_tuner" and named[1]["id"] == "tuner"
assert device.CONTROLS[2]["select"]["options"] == [], "describe() does not change the template"
assert d["state"][0]["id"] == "power"
size = len(json.dumps(device.describe("abcd1234", "SP103-D4FE")))
assert size < 2500, "the description stays small: %d bytes" % size
assert "diagnostics" not in d
assert {f["id"]: f for f in d["state"]}["lcd"]["columns"] == 16

# --- settings (the SP103's own page) -------------------------------------------------------------------
fields = settings.fields()
by_id = {f["id"]: f for f in fields}
assert by_id["vu.layout"]["when"] == {"vu.on": True} and by_id["vu.layout"]["labels"][1] == "Cassette deck"
assert by_id["info.secs"]["when"] == {"info.on": True, "info.mode": "temp"}
assert by_id["boot.0"]["placeholder"] == "ACOUSTIC" and by_id["inputs.CD"]["placeholder"] == "CD"
for f in fields:
    assert set(f.get("when", {})) <= set(by_id), "a condition names a real setting: %s" % f["id"]
    assert f["group"], "the page draws every field under a heading: %s" % f["id"]
custom = settings.fields({"TUNER": "Rega Planar 2"})
assert {f["id"]: f for f in custom}["info.turntable.TUNER"]["label"] == "Rega Planar 2"
ids = [f["id"] for f in fields]
assert len(ids) == len(set(ids)), "unique ids"
cfg = names.validate({"inputs": {"TUNER": "Rega Planar 2"}, "info": {"turntable": ["PHONO"]}})
flat = settings.to_flat(cfg)
assert sorted(flat) == sorted(ids), "every field has a value and every value a field"
assert flat["links.cd"] == "" and flat["on_play.power"] is False and flat["on_play.input"] is False
assert by_id["links.tape_aux"]["label"] == "TAPE/AUX" and by_id["links.cd"]["group"] == settings.LINKED
assert {f["id"]: f for f in custom}["links.tuner"]["label"] == "Rega Planar 2"
assert flat["inputs.TUNER"] == "Rega Planar 2" and flat["inputs.CD"] == ""
assert flat["boot.0"] == "" and flat["vu.on"] is False and flat["info.secs"] == 8
assert flat["info.turntable.PHONO"] is True and flat["info.turntable.TUNER"] is False
assert flat["info.show.stylus"] is True

new = settings.patch(cfg, {"inputs.CD": "Yamaha", "info.show.stylus": False, "info.turntable.TUNER": True,
                           "info.secs": 12, "boot.1": "Alessandro"})
f2 = settings.to_flat(new)
assert f2["inputs.CD"] == "Yamaha" and f2["inputs.TUNER"] == "Rega Planar 2", "only what changes changes"
assert f2["info.show.stylus"] is False and f2["info.show.quality"] is True
assert f2["info.turntable.TUNER"] is True and f2["info.turntable.PHONO"] is True and f2["info.secs"] == 12
assert f2["boot.1"] == "Alessandro" and f2["boot.0"] == ""
assert settings.to_flat(cfg)["inputs.CD"] == "", "the old configuration is left untouched"
assert settings.to_flat(settings.patch(cfg, {"inputs.TUNER": ""}))["inputs.TUNER"] == "", "empty = the amp's name"


def refused(changes, fid):
    try:
        settings.patch(cfg, changes)
    except settings.SettingError as e:
        assert e.id == fid, (changes, e.id)
        return str(e)
    raise AssertionError("accepted %r" % (changes,))


# --- linked devices: the flat ids to change them, and the objects a source's app reads (AmpGate.kt) -----
linked = settings.patch(cfg, {"links.cd": "CDS300-D85E", "on_play.power": True})
assert linked["links"] == {"cd": "CDS300-D85E"} and linked["on_play"] == {"power": True, "input": False}
assert settings.patch(linked, {"links.cd": ""})["links"] == {}, "empty = no link"
assert names.validate(json.loads(json.dumps(linked))) == linked, "what is saved reads back the same"
assert names.validate({})["links"] == {} and names.validate({})["on_play"] == {"power": False, "input": False}
served = settings.served(linked)
assert served["links"] == {"cd": "CDS300-D85E"} and served["on_play"]["power"] is True
assert served["inputs"] == {"tuner": "Rega Planar 2"}, "the owner's names by input id, as the MR 780 serves them"
assert served["links.cd"] == "CDS300-D85E" and served["inputs.TUNER"] == "Rega Planar 2", "the flat ids stay"
for key in settings.NESTED:
    assert key not in ids, "PATCH takes the flat ids only"

refused({"nothing.here": 1}, "nothing.here")
refused({"links": {"cd": "CDS300-D85E"}}, "links")
refused({"links.cd": "CD S300"}, "links.cd")
refused({"links.cd": "x" * 33}, "links.cd")
refused({"links.cd": 3}, "links.cd")
refused({"links.usb": "CDS300-D85E"}, "links.usb")
refused({"on_play.power": "yes"}, "on_play.power")
refused({"vu.on": "yes"}, "vu.on")
refused({"info.secs": 2}, "info.secs")
refused({"info.secs": True}, "info.secs")
refused({"vu.layout": "round"}, "vu.layout")
refused({"inputs.CD": "Café"}, "inputs.CD")
refused({"inputs.CD": "x" * 17}, "inputs.CD")
refused({"vu.on": True}, "vu.on")                       # the VU needs its source first
assert settings.patch(cfg, {"vu.on": True, "vu.relay": "192.168.178.99"})["vu"]["on"] is True

# --- the routes ----------------------------------------------------------------------------------------
web = types.ModuleType("web")
sys.modules["web"] = web
answers = []


async def reply(writer, status, ctype, body):
    answers.append((status, body))


async def reply_json(writer, obj, status="200 OK"):
    answers.append((status, obj))


async def not_found(writer, text="not found"):
    answers.append(("404 Not Found", {"error": text}))


web.reply, web.reply_json, web.not_found = reply, reply_json, not_found


class Reader:
    def __init__(self, body):
        self.body = body

    async def readexactly(self, n):
        return self.body[:n]


def request(method, path, body=b""):
    return types.SimpleNamespace(method=method, path=path, length=len(body), reader=Reader(body))


saved = []
current = {"cfg": cfg}


def apply(c):
    saved.append(c)
    current["cfg"] = c


routes = settings.Routes(lambda: current["cfg"], apply)
run = asyncio.run
run(routes.handle(request("GET", "/settings"), None))
assert answers[-1] == ("200 OK", settings.served(cfg))
run(routes.handle(request("PATCH", "/settings", b'{"inputs.DVD": "Apple TV"}'), None))
assert answers[-1][0] == "200 OK" and answers[-1][1]["inputs.DVD"] == "Apple TV" and len(saved) == 1
run(routes.handle(request("PATCH", "/settings", b'{"info.secs": 99}'), None))
assert answers[-1][0] == "400 Bad Request" and answers[-1][1]["id"] == "info.secs" and len(saved) == 1
run(routes.handle(request("PATCH", "/settings", b'not json'), None))
assert answers[-1][0] == "400 Bad Request"
run(routes.handle(request("GET", "/names"), None))
assert answers[-1][0] == "404 Not Found", "the contract v1 route is gone"
run(routes.handle(request("GET", "/settings/fields"), None))
page_fields = {f["id"]: f for f in answers[-1][1]}
assert answers[-1][0] == "200 OK" and sorted(page_fields) == sorted(ids)
assert page_fields["info.turntable.DVD"]["label"] == "Apple TV", "the page's fields carry the saved names"

# --- the page ------------------------------------------------------------------------------------------
import config_page   # noqa: E402


class Net:
    name = "SP103-D4FE"
    setup = False

    def setup_open(self):
        return self.setup

    async def page(self, req, writer):
        answers.append(("200 OK", b"wifi setup"))


config_page.net = Net()
run(config_page.handle(request("GET", "/"), None))
status, body = answers[-1]
assert status == "200 OK" and b"<title>SP103-D4FE display</title>" in body and b"/settings/fields" in body
run(config_page.handle(request("GET", "/config"), None))
assert answers[-1] == (status, body), "/config is the same page"
config_page.net.setup = True
run(config_page.handle(request("GET", "/"), None))
assert answers[-1][1] == b"wifi setup", "with the setup network open, / is the Wi-Fi setup page"
run(config_page.handle(request("GET", "/config"), None))
assert answers[-1] == (status, body), "/config stays the display page"
run(config_page.handle(request("GET", "/x"), None))
assert answers[-1][0] == "404 Not Found"
assert len(body) < 6000, "the page stays small: %d bytes" % len(body)
print("all good")
