#!/usr/bin/env python3
"""Tests the play that waits for the amplifier (firmware/autoplay.py) and the amp's bridge client (firmware/amp.py) on
the computer, with a fake MR 780 and a clock that jumps instead of waiting.

    python3 tools/test_autoplay.py
"""

import asyncio
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import amp          # noqa: E402
import autoplay     # noqa: E402
from autoplay import ASK, PLAY, SELECT, WARM, Autoplay, decide, digits   # noqa: E402

ON = {"amp_power": True, "amp_input": True}
OFF = {"amp_power": False, "amp_input": False}
POWER_ONLY = {"amp_power": True, "amp_input": False}


class Clock:
    def __init__(self):
        self.ms = 0

    def now(self):
        return self.ms

    async def sleep(self, ms):
        self.ms += ms
        await asyncio.sleep(0)


class FakeAmp:
    """The MR 780 as its bridge shows it: power_toggle turns it on, and the warm-up counts down on the clock."""

    def __init__(self, clock, power="standby", input_id="aux1", warmup_s=None, answers=True, countdown=True):
        self.clock = clock
        self.power = power
        self.input_id = input_id
        self.warmup_s = warmup_s
        self.answers = answers
        self.countdown = countdown      # False: the display never shows the countdown
        self.on_ms = None
        self.pressed = []
        self.ip = "192.168.178.117"

    async def state(self):
        await asyncio.sleep(0)
        if not self.answers:
            return None
        if self.on_ms is not None:
            gone = self.clock.ms - self.on_ms
            # MAGNAT MR780 for 2 s, then WARM UP from 30 down to 1, then the input
            self.warmup_s = (30 - (gone - 2000) // 1000) if self.countdown and 2000 <= gone < 32000 else None
        return {"power": self.power, "warmup_s": self.warmup_s, "input_id": self.input_id}

    async def cd_input(self):
        return ("cd", "Yamaha CD-S300") if self.answers else (None, None)

    async def input_name(self, iid):
        return {"aux1": "Rega Planar 2"}.get(iid, iid.upper())

    async def press(self, key):
        await asyncio.sleep(0)
        if not self.answers:
            return False
        self.pressed.append(key)
        if key == "power_toggle":
            self.power = "on" if self.power == "standby" else "standby"
            self.on_ms = self.clock.ms
        elif key.startswith("select_"):
            self.input_id = key[len("select_"):]
        return True


class FakeSettings:
    def __init__(self, cfg):
        self.cfg = dict(cfg)


class Player:
    def __init__(self):
        self.keys = []

    async def press(self, keys):
        await asyncio.sleep(0)
        self.keys += keys


def make(cfg, **amp_args):
    clock = Clock()
    fake = FakeAmp(clock, **amp_args)
    player = Player()
    holds = []
    ap = Autoplay(FakeSettings(cfg), fake, player.press, now=clock.now, sleep=clock.sleep)
    ap.on_change = lambda: holds.append(ap.hold)
    return ap, fake, player, clock, holds


async def settle(ap, limit=500):
    """Lets the wait run to its end (the clock jumps on each of its sleeps)."""
    for _ in range(limit):
        if ap.task is None:
            return
        await asyncio.sleep(0)
    raise AssertionError("the wait never ended")


def test_decide():
    standby = {"power": "standby", "input_id": "aux1"}
    on_cd = {"power": "on", "input_id": "cd"}
    on_aux = {"power": "on", "input_id": "aux1"}
    warming = {"power": "on", "warmup_s": 20, "input_id": "aux1"}
    assert decide(None, ON, "cd") == PLAY                   # the amp's bridge does not answer: play
    assert decide(standby, ON, "cd") == WARM
    assert decide(standby, {"amp_power": False, "amp_input": True}, "cd") == PLAY
    assert decide(on_cd, ON, "cd") == PLAY
    assert decide(on_aux, ON, "cd") == ASK                  # someone may be listening: never switched by itself
    assert decide(on_aux, ON, "cd", switch=True) == SELECT
    assert decide(on_aux, POWER_ONLY, "cd") == PLAY
    assert decide(on_aux, ON, None) == PLAY                 # no input linked to the player: nothing to switch to
    assert decide(warming, ON, "cd") == WARM
    assert decide({"power": None}, ON, "cd") == PLAY
    assert digits(7) == ["digit_7"] and digits(12) == ["digit_1", "digit_2"]


async def test_off_plays_at_once():
    ap, fake, player, _, _ = make(OFF)
    assert await ap.play() is None
    assert player.keys == ["play"] and fake.pressed == []


async def test_app_play_waits_for_the_warm_up():
    ap, fake, player, clock, holds = make(ON)
    assert await ap.play() is None
    assert player.keys == [] and ap.hold["step"] == "power"
    await settle(ap)
    assert fake.pressed == ["power_toggle", "select_cd"], fake.pressed
    assert player.keys == ["play"]
    assert clock.ms >= 32000, clock.ms                      # not before the valves are warm
    assert ap.hold is None
    assert any(h and h["step"] == "warmup" and h["warmup_s"] for h in holds)
    assert any(h and h["step"] == "input" for h in holds)


async def test_app_play_power_only_leaves_the_input():
    ap, fake, player, _, _ = make(POWER_ONLY)
    await ap.play()
    await settle(ap)
    assert fake.pressed == ["power_toggle"] and player.keys == ["play"]


async def test_app_play_amp_on_another_input_asks():
    ap, fake, player, _, _ = make(ON, power="on")
    ask = await ap.play()
    assert ask == {"input_id": "aux1", "input": "Rega Planar 2", "cd_input": "cd", "cd_input_name": "Yamaha CD-S300",
                   "amp_ip": "192.168.178.117"}
    assert player.keys == [] and fake.pressed == []
    assert await ap.play(switch=True) is None
    await settle(ap)
    assert fake.pressed == ["select_cd"] and player.keys == ["play"]


async def test_app_play_amp_ready_on_cd():
    ap, fake, player, _, _ = make(ON, power="on", input_id="cd")
    assert await ap.play() is None
    assert player.keys == ["play"] and fake.pressed == []


async def test_app_play_amp_not_answering():
    ap, fake, player, _, _ = make(ON, answers=False)
    assert await ap.play() is None
    assert player.keys == ["play"]


async def test_amp_stops_answering_mid_wait_plays():
    ap, fake, player, clock, _ = make(ON)
    await ap.play()
    for _ in range(20):
        await asyncio.sleep(0)
    fake.answers = False
    await settle(ap)
    assert player.keys == ["play"]


async def test_countdown_never_read_waits_the_usual_length():
    ap, fake, player, clock, _ = make(POWER_ONLY, countdown=False)
    await ap.play()
    await settle(ap)
    assert player.keys == ["play"] and clock.ms >= autoplay.WARMUP_GUESS_MS


async def test_stop_gives_up_the_wait():
    ap, fake, player, _, _ = make(ON)
    await ap.play()
    await asyncio.sleep(0)
    ap.cancel()
    for _ in range(50):
        await asyncio.sleep(0)
    assert player.keys == [] and ap.hold is None and ap.task is None


async def test_panel_play_is_paused_and_started_again():
    ap, fake, player, clock, _ = make(ON)
    ap.seen("stopped", None)
    ap.seen("playing", 1)
    await settle(ap)
    assert player.keys == ["pause", "digit_1"], player.keys  # paused at once, track 1 again from 0:00 once warm
    assert fake.pressed == ["power_toggle", "select_cd"]
    assert clock.ms >= 32000


async def test_panel_play_track_12():
    ap, fake, player, _, _ = make(POWER_ONLY)
    ap.seen("paused", 12)
    ap.seen("playing", 12)
    await settle(ap)
    assert player.keys == ["pause", "digit_1", "digit_2"]


async def test_panel_play_amp_on_another_input_left_alone():
    ap, fake, player, _, _ = make(ON, power="on")
    ap.seen("stopped", None)
    ap.seen("playing", 1)
    await settle(ap)
    assert player.keys == [] and fake.pressed == []


async def test_panel_play_ignored_when_off_or_own():
    ap, fake, player, _, _ = make(OFF)
    ap.seen("stopped", None)
    ap.seen("playing", 1)
    assert ap.task is None
    ap, fake, player, clock, _ = make(ON, power="on", input_id="cd")
    await ap.play()                                         # the bridge's own play...
    ap.seen("stopped", None)
    ap.seen("playing", 1)                                   # ...turns the display to playing: not the person's
    assert ap.task is None
    ap.seen(None, None)
    ap.seen("playing", 1)                                   # the bridge's first look at the display: not a play either
    assert ap.task is None


async def test_panel_stop_gives_up_the_wait():
    ap, fake, player, _, _ = make(ON)
    ap.seen("stopped", None)
    ap.seen("playing", 3)
    for _ in range(20):
        await asyncio.sleep(0)
    assert ap.hold is not None
    ap.seen("paused", 3)                                    # the bridge's own pause
    assert ap.hold is not None
    ap.seen("stopped", None)                                # the person's stop
    for _ in range(50):
        await asyncio.sleep(0)
    assert player.keys == ["pause"] and ap.hold is None


# ---- amp.py ----

def test_answer_ip():
    mr780 = json.dumps({"name": "MR780-D8A4", "ip": "192.168.178.117", "model": "mr780", "api": 2})
    assert amp.answer_ip(mr780.encode()) == "192.168.178.117"
    assert amp.answer_ip(json.dumps({"model": "cds300", "ip": "1.2.3.4"}).encode()) is None
    assert amp.answer_ip(b"DEVICELINK?") is None


async def test_amp_client():
    calls = []
    finds = []
    answers = {"/state": (200, {"power": "on", "input_id": "cd"}),
               "/settings": (200, {"links": {"cd": "CDS300-D85E", "tape": "KX393-D7A2"},
                                   "inputs": {"cd": "Yamaha CD-S300"}})}
    dead = {"10.0.0.9"}

    async def find():
        finds.append(1)
        return "192.168.178.117"

    async def request(ip, method, path, timeout_ms):
        calls.append((ip, method, path, timeout_ms))
        if ip in dead:
            raise OSError("timeout")
        return answers.get(path.split("?")[0], (200, {}))

    a = amp.Amp(lambda: "CDS300-D85E", find=find, request=request, path=None)
    a.ip = "10.0.0.9"                                       # a kept address that stopped answering: found again
    assert (await a.state())["power"] == "on"
    assert a.ip == "192.168.178.117" and len(finds) == 1
    assert await a.cd_input() == ("cd", "Yamaha CD-S300")
    assert await a.input_name("aux1") == "AUX1"
    assert await a.press("select_cd") is True
    assert calls[-1] == ("192.168.178.117", "POST", "/control?target=key&name=select_cd", amp.SELECT_MS)

    async def nobody():
        return None
    b = amp.Amp(lambda: "CDS300-D85E", find=nobody, request=request, path=None)
    assert await b.state() is None and await b.cd_input() == (None, None)
    c = amp.Amp(lambda: "CDS300-0000", find=find, request=request, path=None)
    assert await c.cd_input() == (None, None)               # not linked to any input


async def test_request_parses_an_answer():
    async def handler(reader, writer):
        await reader.readline()
        while (await reader.readline()) not in (b"\r\n", b""):
            pass
        body = json.dumps({"power": "standby"}).encode()
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body)
        await writer.drain()
        writer.close()
    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    real = asyncio.open_connection

    async def to_port(host, _):
        return await real(host, port)
    asyncio.open_connection = to_port
    try:
        assert await amp.request("127.0.0.1", "GET", "/state", 2000) == (200, {"power": "standby"})
    finally:
        asyncio.open_connection = real
        server.close()


def main():
    test_decide()
    test_answer_ip()
    for t in (test_off_plays_at_once, test_app_play_waits_for_the_warm_up, test_app_play_power_only_leaves_the_input,
              test_app_play_amp_on_another_input_asks, test_app_play_amp_ready_on_cd, test_app_play_amp_not_answering,
              test_amp_stops_answering_mid_wait_plays, test_countdown_never_read_waits_the_usual_length,
              test_stop_gives_up_the_wait, test_panel_play_is_paused_and_started_again, test_panel_play_track_12,
              test_panel_play_amp_on_another_input_left_alone, test_panel_play_ignored_when_off_or_own,
              test_panel_stop_gives_up_the_wait, test_amp_client, test_request_parses_an_answer):
        asyncio.run(t())
    print("autoplay: all tests passed")


if __name__ == "__main__":
    main()
