#!/usr/bin/env python3
"""Tests glass.py on the computer.

    python3 tools/test_glass.py

1. The keeper's PIO program, run cycle by cycle (100 µs each) against the main board's chip select as captured
   (3127 µs low, 13 high, 3127 low, 19800 high, again), from many phases: S may only change in the gap after a
   screen, at least 300 µs after chip select rose and at least 19 ms before it falls again; a lease holds it, a
   renewal keeps it, a lease of 0 or its end gives it back; a stopped bus keeps S until chip select rises.
2. The mirror, with the keeper, the writer and the clock stood in for: what it takes, sends and gives back.
"""

import asyncio
import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FW)

# ---------------------------------------------------------------------------------------------------- 1. the keeper


def fake_rp2():
    rp2 = types.ModuleType("rp2")
    rp2.PIO = types.SimpleNamespace(OUT_LOW=0)

    def asm_pio(**kw):
        assert kw == {"out_init": 0}, kw                    # S starts low

        def dec(f):
            prog, labels = [], {}

            class Delay:
                def __getitem__(self, n):
                    assert 0 <= n <= 31
                    prog[-1][2] = n

            def op(name):
                def emit(*args):
                    prog.append([name, args, 0])
                    return Delay()
                return emit
            words = {n: n for n in ("pins", "null", "osr", "isr", "x", "y", "x_dec", "not_x", "not_y", "pin", "gpio",
                                    "block", "noblock")}
            words["invert"] = lambda src: ("invert", src)
            for n in ("pull", "mov", "wait", "jmp"):
                words[n] = op(n)
            words["label"] = lambda name: labels.__setitem__(name, len(prog))
            words["wrap_target"] = lambda: labels.__setitem__("wrap_target", len(prog))
            words["wrap"] = lambda: labels.__setitem__("wrap", len(prog))
            old = f.__globals__.copy()
            f.__globals__.clear()
            f.__globals__.update(words)
            try:
                for _ in range(2):
                    prog.clear()
                    labels.clear()
                    f()
            finally:
                f.__globals__.clear()
                f.__globals__.update(old)
            return prog, labels
        return dec

    rp2.asm_pio = asm_pio
    return rp2


sys.modules["rp2"] = fake_rp2()
import glass    # noqa: E402

PROG, LABELS = glass._keeper()
assert len(PROG) <= 17, len(PROG)                    # PIO2 also holds the read-back (14) and heard.py's sampler (1)
assert LABELS["wrap_target"] == 0 and LABELS["wrap"] == len(PROG)
assert all(v < len(PROG) for k, v in LABELS.items() if k != "wrap"), LABELS
assert PROG[-1][0] == "jmp" and len(PROG[-1][1]) == 1, "the last instruction is an unconditional jump"
assert {a for name, a, _ in PROG if name == "wait"} == {(0, "gpio", 4), (1, "gpio", 4)}, "waits on GP4 only"
assert [a for name, a, _ in PROG if name == "mov" and a[0] == "pins"] == [("pins", "isr")]

FRAME, GAP_IN, GAP = 3127, 13, 19800
PERIOD = 2 * FRAME + GAP_IN + GAP


def bus(t):
    """The main board's chip select at t µs: a screen every PERIOD."""
    t %= PERIOD
    return not (t < FRAME or FRAME + GAP_IN <= t < 2 * FRAME + GAP_IN)


class Keeper:
    """The program on a state machine at 10 kHz, against cs(t)."""

    def __init__(self, cs, start_us=0):
        self.cs, self.t = cs, start_us
        self.pc, self.x, self.y, self.osr, self.isr, self.s, self.wait = 0, 0, 0, 0, 0, 0, 0
        self.fifo, self.edges = [], []

    def run_to(self, t_end):
        while self.t < t_end:
            self.cycle()
            self.t += 100

    def cycle(self):
        if self.wait:
            self.wait -= 1
            return
        name, args, delay = PROG[self.pc]
        nxt = self.pc + 1
        cs = self.cs(self.t)
        if name == "pull":
            if self.fifo:
                self.osr = self.fifo.pop(0)
            elif args[0] == "block":
                return                                      # stalls
            else:
                self.osr = self.x
        elif name == "mov":
            dst, src = args
            val = {"osr": self.osr, "isr": self.isr, ("invert", "null"): 0xFFFFFFFF, "null": 0}[src]
            if dst == "pins":
                if (val & 1) != self.s:
                    self.edges.append((self.t, val & 1))
                self.s = val & 1
            else:
                setattr(self, dst, val)
        elif name == "wait":
            if cs != args[0]:
                return                                      # stalls; the delay starts once it passes
        elif name == "jmp":
            if args[0] == "not_x":
                if self.x == 0:
                    nxt = LABELS[args[1]]
            elif len(args) == 1:
                nxt = LABELS[args[0]]
            elif args[0] == "pin":
                if cs:
                    nxt = LABELS[args[1]]
            elif args[0] == "not_y":
                if self.y == 0:
                    nxt = LABELS[args[1]]
            elif args[0] == "x_dec":
                if self.x:
                    nxt = LABELS[args[1]]
                self.x = (self.x - 1) & 0xFFFFFFFF
            else:
                raise AssertionError(args)
        assert nxt < len(PROG), "ran past the program"
        self.pc, self.wait = nxt, delay


def in_gap(cs, t):
    """S may change at t: chip select high from 300 µs before to 19 ms after (checked every 10 µs)."""
    return all(cs(t + d) for d in range(-300, 19_000, 10))


for phase in range(0, PERIOD, 397):
    k = Keeper(bus, phase)
    k.fifo.append(0)                                        # a give-back with nothing taken: ignored
    k.run_to(phase + 5_000)
    assert k.s == 0 and not k.edges, "nothing before a lease"
    k.fifo.append(400)                                      # take, lease 400 ms
    k.run_to(phase + 60_000)
    assert k.s == 1 and len(k.edges) == 1
    took = k.edges[0][0]
    assert in_gap(bus, took) and took - (phase + 5_000) <= 2 * PERIOD + 600, (phase, took)
    for i in range(20):                                     # renewed every 50 ms for a second
        last = k.t
        k.fifo.append(400)
        k.run_to(k.t + 50_000)
    assert k.s == 1 and len(k.edges) == 1, "renewals keep it"
    k.run_to(last + 1_000_000)                              # no more renewals: back after the lease, in a gap
    assert k.s == 0 and len(k.edges) == 2, k.edges
    back = k.edges[1][0]
    assert in_gap(bus, back) and 400_000 <= back - last <= 400_000 + 2 * PERIOD + 1_000, (phase, back - last)
    k.fifo.append(400)                                      # again; then given back at once with a 0
    k.run_to(k.t + 60_000)
    k.fifo.append(0)
    t0 = k.t
    k.run_to(t0 + 100_000)
    assert k.s == 0 and len(k.edges) == 4 and in_gap(bus, k.edges[3][0]) and k.edges[3][0] - t0 <= 2 * PERIOD + 1_500
    assert all(in_gap(bus, t) for t, _ in k.edges)

# Standby: the bus stops with chip select low while the display is taken. S stays until chip select rises at the
# next power-on (0.8 s before the first frame): then it goes back within 400 µs, long before any frame.
STOP, ON = 10 * PERIOD + 2 * FRAME + GAP_IN + 1000, 30_000_000


def standby(t):
    if t < STOP:
        return bus(t)
    if t < ON:
        return False
    return True if t < ON + 800_000 else bus(t - ON - 800_000)


k = Keeper(standby)
k.fifo.append(400)
k.run_to(STOP)
assert k.s == 1
k.run_to(ON - 1000)                                         # the lease ran out long ago; no gap to give it back in
assert k.s == 1 and len(k.edges) == 1
k.run_to(ON + 5_000)
assert k.s == 0 and ON + 300 <= k.edges[-1][0] <= ON + 500, k.edges

# A pause with chip select high (the tuner settling, no screens): nothing changes until screens come back.
k = Keeper(lambda t: True if 1_000_000 <= t < 3_000_000 else bus(t))
k.run_to(1_000_000)
k.fifo.append(400)
k.run_to(2_900_000)
assert k.s == 0 and not k.edges
k.run_to(3_100_000)
assert k.s == 1 and k.edges[0][0] > 3_000_000

# ---------------------------------------------------------------------------------------------------- 2. the mirror

import time     # noqa: E402
NOW = [0]
time.ticks_ms = lambda: NOW[0]
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b
time.ticks_us = lambda: NOW[0] * 1000


def _sleep_block(ms):
    NOW[0] += ms
    keeper.tick()


time.sleep_ms = _sleep_block
time.sleep_us = lambda us: _sleep_block(-(-int(us) // 1000))


_yield = asyncio.sleep


async def sleep_ms(ms):
    NOW[0] += ms
    keeper.tick()
    await _yield(0)                 # lets a request (show()) run between the loop's steps
asyncio.sleep_ms = sleep_ms


def bounded(n=400):
    """A loop's guard: a test never runs for ever."""
    for i in range(n):
        yield i
    raise AssertionError("did not end")


class Gate:
    def __init__(self):
        self.v = 0

    def value(self, *a):
        assert not a, "S is never set by the program"
        return self.v


class FakeKeeper:
    """What the state machine does, seen from the program: a lease takes S at the next gap (10 ms here), 0 or the end
    of the lease gives it back."""

    def __init__(self, *a, **kw):
        assert kw.get("freq") == 10_000 and kw["out_base"] is S
        self.queue, self.until, self.puts = [], None, []

    def active(self, on):
        pass

    def tx_fifo(self):
        return 0

    def put(self, ms):
        self.puts.append(ms)
        self.queue.append((NOW[0] + 10, ms))

    def tick(self):
        while self.queue and self.queue[0][0] <= NOW[0]:
            _, ms = self.queue.pop(0)
            if ms == 0:
                S.v, self.until = 0, None
            else:
                S.v, self.until = 1, NOW[0] + ms
        if self.until is not None and NOW[0] >= self.until:
            S.v, self.until = 0, None


S = Gate()
hold = types.ModuleType("hold")
hold.held = [Gate() for _ in range(3)] + [S] + [Gate() for _ in range(6)]
sys.modules["hold"] = hold
sys.modules["rp2"].StateMachine = lambda *a, **kw: keeper
IRQ = []
TIMERS = []


FIRED = [0]


class FakeTimer:
    """machine.Timer: one-shot, fired by fire_timers() once the test's clock passes it."""
    ONE_SHOT = 0

    def __init__(self):
        self.due = None
        TIMERS.append(self)

    def init(self, mode, period, callback):
        assert mode == self.ONE_SHOT and period >= 1
        self.due, self.callback = NOW[0] + period, callback

    def deinit(self):
        self.due = None


def fire_timers():
    """Fires the timers that are due, as the Pico does: in the middle of whatever the program is doing, a file
    operation included. So nothing a callback runs may touch the file system, and an import statement does (it looks
    for the module's file on the flash every time it runs): the settings were once saved as "time.mpy" that way
    (flash.py). Every callback fired by these tests is watched for it."""
    import builtins
    for tm in TIMERS:
        if tm.due is not None and NOW[0] >= tm.due:
            tm.due = None
            touched, real_import, real_open = [], builtins.__import__, builtins.open
            builtins.__import__ = lambda name, *a, **kw: touched.append("import " + name) or real_import(name, *a, **kw)
            builtins.open = lambda *a, **kw: touched.append("open%r" % (a,)) or real_open(*a, **kw)
            try:
                tm.callback(tm)
            finally:
                builtins.__import__, builtins.open = real_import, real_open
            assert not touched, "the meters' timer touched the file system: %s" % touched
            FIRED[0] += 1


sys.modules["machine"] = types.SimpleNamespace(Pin=lambda n: ("pin", n), disable_irq=lambda: IRQ.append("off") or 7,
                                               enable_irq=lambda v: IRQ.append(("on", v)), Timer=FakeTimer)
glass.machine = sys.modules["machine"]      # bound as glass.py loads, on the Pico: its timer imports nothing
keeper = FakeKeeper(out_base=S, freq=10_000)

import screen   # noqa: E402
import writer   # noqa: E402


class FakeWriter:
    def __init__(self):
        self.sent, self.corrupt, self.dry = [], False, 0

    def _rest(self, high):
        assert high

    def drain(self):
        pass

    def sending(self):
        return False

    def prepare(self, frames):
        return ("words", [bytes(f) for f in frames])

    def _send(self, frames, prepared=None):
        assert S.v == 1, "sent only while the display is taken"
        assert prepared is None or prepared == ("words", [bytes(f) for f in frames]), "the words of these frames"
        self.sent.append([bytes(f) for f in frames])

    def _read_back(self):
        got = list(self.sent[-1])
        if self.corrupt:
            got[0] = b"\x90\x01" + got[0][2:]
        return got

    async def dry_run(self, lines):
        self.dry += 1
        return {"ok": True}


scr = screen.Screen()
power = types.SimpleNamespace(state="on")
w = FakeWriter()
CHANGES = [0]
g = glass.Glass(w, scr, power, on_change=lambda: CHANGES.__setitem__(0, CHANGES[0] + 1))
g.names = {"cd": "Yamaha CD-S300", "aux1": "Rega Planar 2", "fm": "Radio"}
events = []
g.on_event = events.append
GAP = [True]
g.find_gap = lambda *limit: (IRQ.append("gap"), GAP[0])[1]
g.in_gap = lambda: True


def main(l1, l2="                "):
    for i, t in enumerate((l1, l2)):
        f = bytearray(writer.frame(i, t))
        g.on_frame(f)
        scr.apply(f)


for _ in range(10):
    main("    BLUETOOTH   ", "AlePhone        ")


async def steps(n=1):
    for _ in range(n):
        await g.step()
        await asyncio.sleep_ms(glass.LOOP_MS)


def lines_sent(k=-1):
    return [screen.line_of(bytearray(f)) for f in w.sent[k]]


async def run():
    # Nothing renamed on screen: the display stays the amp's
    await steps(5)
    assert not g.taken and keeper.puts == [] and S.v == 0
    # CD, renamed: taken, both lines sent, line 1 the owner's name
    main("       CD       ", "   Volume  -30dB")
    await steps(2)
    assert g.taken and S.v == 1
    assert lines_sent(0) == [(0, " Yamaha CD-S300 "), (1, "   Volume  -30dB")], lines_sent(0)
    assert g.shown() == [" Yamaha CD-S300 ", "   Volume  -30dB"] and CHANGES[0] >= 1
    n = len(w.sent)
    await steps(3)
    assert len(w.sent) == n, "nothing new, nothing sent"
    assert IRQ[-3:] == ["gap", "off", ("on", 7)] or IRQ[-4:-1] == ["gap", "off", ("on", 7)]
    # no gap (the bus paused): nothing sent, the same frames tried at the next step
    GAP[0] = False
    main("       CD       ", "   Volume  -29dB")
    g.on_frame(bytearray(b"\x50\x20"))
    await steps(2)
    assert len(w.sent) == n and g.counts["no_gap"] >= 2 and g.taken
    GAP[0] = True
    await steps()
    assert w.sent[-1] == [b"\x50\x20", writer.frame(1, "   Volume  -29dB")], w.sent[-1]
    assert all(p == glass.LEASE_MS for p in keeper.puts) and len(keeper.puts) >= 4, "renewed each step"
    # line 2 changes: only line 2 goes
    main("       CD       ", "   Volume  -31dB")
    await steps()
    assert lines_sent() == [(1, "   Volume  -31dB")]
    # DIM pressed on the panel while taken: its frame is passed on
    g.on_frame(bytearray(b"\x50\x70"))
    await steps()
    assert w.sent[-1] == [b"\x50\x70"]
    # the selector open on another renamed input, and on one that isn't
    main("<    AUX 1     >")
    await steps()
    assert lines_sent()[0] == (0, "<Rega Planar 2 >")
    main("<    PHONO     >")
    await steps()
    assert lines_sent()[0] == (0, "<    PHONO     >"), "passed on as it is"
    # still taken for RELEASE_AFTER_MS, then given back
    t0 = NOW[0]
    for _ in bounded():
        if not g.taken:
            break
        await steps()
    assert S.v == 0 and keeper.puts[-1] == 0 and NOW[0] - t0 >= glass.RELEASE_AFTER_MS - 2 * glass.LOOP_MS
    assert g.shown() is None, "the amp's own text: the app draws lcd"
    assert events[-1]["gave_back"] == "nothing to show"
    # FM is never renamed
    main("FM    100.75MHz ")
    await steps(3)
    assert not g.taken
    # A frame it doesn't know while taken: given back at once
    main("       CD       ")
    await steps(2)
    assert g.taken
    g.on_frame(bytearray(b"\x6c"))
    await steps()
    assert not g.taken and S.v == 0 and "doesn't pass on" in events[-1]["gave_back"]
    await steps(2)
    assert g.taken, "taken again at the next step"
    # standby: given back. Back on: the stale line 1 names CD, but nothing is taken through the start-up frames,
    # only after LINES_ON lines of screens
    power.state = "standby"
    await steps()
    assert not g.taken and S.v == 0
    power.state = "on"
    for f in (b"\x6c", b"\x70", bytes(18)):
        g.on_frame(bytearray(f))
        await steps()
        assert not g.taken and keeper.puts[-1] == 0, "not during the start-up frames"
    for _ in range(4):
        main("       CD       ")
        await steps()
    assert not g.taken
    main("       CD       ")
    await steps(2)
    assert g.taken
    # the lease lapses (the program stalled): seen and counted, taken again after
    S.v, keeper.until = 0, None
    await steps()
    assert not g.taken and g.counts["lapsed"] == 1
    await steps()
    assert g.taken
    # a dry run is refused while taken
    await g.handle(types.SimpleNamespace(method="POST", query={"dry": "1"}), None)
    assert w.dry == 0 and REPLIES[-1][1] == "409 Conflict", REPLIES[-1]
    # a read-back mismatch: given back, and the mirror stops for good
    w.corrupt = True
    main("       CD       ", "   Volume  -32dB")
    await steps()
    assert not g.taken and g.stopped == "read back wrong" and S.v == 0
    w.corrupt = False
    await steps(5)
    assert not g.taken, "stays stopped"
    # the welcome during the warm-up
    g.stopped = None
    g.welcome = "Hello Alessandro"
    main(" MAGNAT  MR780  ", "  WARM UP  12   ")
    await steps(2)
    assert lines_sent()[0] == (0, "Hello Alessandro")
    g.welcome = ""
    main("    BLUETOOTH   ", "AlePhone        ")
    for _ in bounded():
        if not g.taken:
            break
        await steps()
    # a test text, then the brightness on its own
    task = asyncio.ensure_future(g.show(["   DeviceLink", "   escrita 1"], 600))
    for _ in bounded():
        if task.done():
            break
        await steps()
    assert task.result()["shown"] is True
    assert lines_sent()[0] == (0, "   DeviceLink   ")
    for _ in bounded():
        if not g.taken:
            break
        await steps()
    r = await g.brightness(0x20)
    assert r == {"level": 0x20, "read_back_ok": True} and w.sent[-1] == [b"\x50\x20"] and not g.taken and S.v == 0
    assert scr.brightness == "low"
    # a test of the tube's commands: line and custom-character writes only, sent once, then the amp's text back
    for bad in ("50ff", "f0", "6c", "70", "90", "90" + "00" * 18, "zz"):
        try:
            g.show_raw(bad, 1000)
            raise AssertionError(bad)
        except AssertionError:
            raise
        except Exception:
            pass
    try:
        g.show_raw(",".join(["9000"] * 9), 1000)
        raise AssertionError("nine frames")
    except ValueError:
        pass
    main("    BLUETOOTH   ", "AlePhone        ")
    n = len(w.sent)
    r = g.show_raw("2000" + "7f" * 5 + ", a0007f, 90000f0e0d0c0b0a09080706050403020100", 1000)
    assert r["ms"] == 1000 and len(r["frames"]) == 3
    await steps(5)
    assert g.taken and len(w.sent) == n + 3, "one frame per gap"
    assert w.sent[-3] == [bytes([0x20, 0] + [0x7F] * 5)] and w.sent[-2] == [bytes([0xA0, 0, 0x7F])]
    assert w.sent[-1][0][2:] == bytes(range(15, -1, -1))
    for _ in bounded():
        if not g.taken:
            break
        await steps()
    assert len(w.sent) == n + 3 and g.raw is None, "sent once; then the display back to the amp"
    # the meters on simulated music: one packet per gap, then the display back to the amp
    for bad in ("zz", "a1,zz", ""):
        try:
            g.demo_start(bad, 1000)
            raise AssertionError(bad)
        except ValueError:
            pass
    n = len(w.sent)
    assert g.demo_start("a1,b1", 600) == {"models": ["a1", "b1"], "ms": 600}
    for _ in bounded(2000):
        if g.demo is None and not g.taken:
            break
        await g.step()
        await asyncio.sleep_ms(1)
        fire_timers()
    sends = w.sent[n:]
    assert len(sends) > 20 and all({f[0] for f in packet} in ({0xA0}, {0x20}, {0x90, 0x10}) for packet in sends)
    assert any(f[0] == 0x90 and f[-1] == ord("L") for packet in sends for f in packet), "a1: L in the first cell"
    assert g.demo is None and S.v == 0
    for bad in ("x" * 17, "café"):
        try:
            await g.show([bad, ""], 1000)
            raise AssertionError(bad)
        except ValueError:
            pass
    # The meters on the music that plays (settings "vu", levels.py): on with music, off for 3 s when the amp
    # changes its screen (a scrolling title is no change), off when the music stops or the owner turns them off.
    import meter

    class FakeLevels:
        def __init__(self):
            self.live, self.music = meter.Live(), False

        def playing(self, now):
            return self.music

        def status(self, now):
            return {}

    lv = FakeLevels()
    g.levels = lv

    async def ticks(n):
        for _ in range(n):
            await g.step()
            await asyncio.sleep_ms(5)
            fire_timers()

    main("    BLUETOOTH   ", "AlePhone        ")
    await ticks(40)
    assert g.demo is None, "the VU off in the settings: no meters, music or not"
    g.vu = {"on": True, "model": "b1"}
    await ticks(40)
    assert g.demo is None, "no music: no meters"
    lv.music = True
    lv.live.frame(-60, -80, [500] * 16)
    n = len(w.sent)
    await ticks(60)
    assert g.demo is not None and g.demo["live"] and g.taken and g.meters_shown() == "b1"
    kinds = [{f[0] for f in pk} for pk in w.sent[n:]]
    assert kinds[:3] == [{0xA0}, {0x20}, {0x90, 0x10}], kinds     # the characters, then the text
    assert len(kinds) == 3, "the same levels: the same text, not sent again"
    lv.live.frame(-20, -30, [900] * 16)
    await ticks(30)
    assert len(w.sent) - n > 3, "new levels: new text"
    main("    BLUETOOTH   ", "lePhone        A")      # the title scrolls: still the meters
    await ticks(5)
    assert g.demo is not None
    main("    BLUETOOTH   ", "   Volume  -36dB")      # the volume: the amp's screen
    await ticks(2)
    amp_until = g.amp_until
    assert g.demo is None and g.meters_shown() is None
    await ticks(20)
    assert g.demo is None and not g.taken and S.v == 0, "the display back to the amp: it writes its lines itself"
    for _ in bounded(2000):
        if g.demo is not None:
            break
        await ticks(1)
    assert amp_until is not None and NOW[0] >= amp_until, "back after 3 s"
    assert g.amp_until is None, "a time passed is forgotten: left standing, it was \"not yet\" again 6.2 days on"
    g.vu = {"on": True, "model": "a1"}               # another model: the meters start again with it
    await ticks(30)
    assert g.demo is not None and g.demo["models"] == ["a1"]
    g.quiet(500)                                       # an update coming in: the meters leave, then come back
    quiet_until = g.quiet_until
    await ticks(2)
    assert g.demo is None
    for _ in bounded(2000):
        if g.demo is not None:
            break
        await ticks(1)
    assert NOW[0] >= quiet_until and g.quiet_until is None, "back once the update's minute is over"
    lv.music = False
    await ticks(2)
    assert g.demo is None, "the music stopped"
    for _ in bounded(2000):
        if not g.taken:
            break
        await ticks(1)
    assert not g.taken and S.v == 0, "the display back to the amp"
    g.vu = {"on": False, "model": "a1"}
    # The stylus's wear (stylus.py): on PHONO and the inputs the owner chose, on line 2 while the amp leaves it
    # blank; the amp's own line 2 (the volume) wins; nothing without a reading.
    wear = {"phono": "Stylus     2h 1%", "dvd": "Stylus  136h 14%"}
    g.stylus = types.SimpleNamespace(text=lambda now, iid: wear.get(iid), status=lambda now: {})
    main("     PHONO      ")
    await steps(2)
    assert g.taken and lines_sent() == [(0, "     PHONO      "), (1, "Stylus     2h 1%")], lines_sent()
    main("     PHONO      ", "   Volume  -30dB")
    await steps()
    assert lines_sent() == [(1, "   Volume  -30dB")], "the amp's line 2 wins"
    main("     PHONO      ")
    await steps()
    assert lines_sent() == [(1, "Stylus     2h 1%")], "back once the amp blanks it"
    main("      DVD       ")
    for _ in bounded():
        if not g.taken:
            break
        await steps()
    assert not g.taken, "DVD isn't one of the owner's turntables: the amp's display"
    g.turntables = ("dvd",)
    await steps(2)
    assert g.taken and g.shown() == ["      DVD       ", "Stylus  136h 14%"]
    main("     PHONO      ")
    await steps()
    assert g.shown() == ["     PHONO      ", "Stylus     2h 1%"], "the other turntable's stylus with the input"
    main("      DVD       ")
    await steps()
    lines_sent()
    wear.clear()                                       # no board, no stylus known there, or the reading too old
    await steps()
    assert lines_sent() == [(1, " " * 16)]
    for _ in bounded():
        if not g.taken:
            break
        await steps()
    assert not g.taken and S.v == 0
    g.stylus, g.turntables = None, ()


REPLIES = []


async def discard(req):
    pass


async def reply_json(writer, body, status="200 OK"):
    REPLIES.append((body, status))


sys.modules["web"] = types.SimpleNamespace(discard=discard, reply_json=reply_json)
asyncio.run(run())

# rewrite() and centred(), as the app draws them (Own.kt centred(): the spare column to the right)
assert glass.centred("CD") == "       CD       " and glass.centred("Yamaha CD-S300") == " Yamaha CD-S300 "
assert glass.centred("Rega Planar 2") == " Rega Planar 2  " and glass.centred("x" * 20) == "x" * 16
names = {"tape": "Yamaha KX-393", "dab": "Radio"}
assert glass.rewrite("      TAPE      ", names, "") == " Yamaha KX-393  "
assert glass.rewrite("    DAB/DAB+    ", names, "") == "    DAB/DAB+    "
assert glass.rewrite("Onic 80s        ", names, "") == "Onic 80s        "
assert glass.rewrite(" MAGNAT  MR780  ", names, "") == " MAGNAT  MR780  "
assert glass.rewrite("    STANDBY     ", names, "Hi") == "    STANDBY     "

# stylus_input(): PHONO always, the chosen inputs, the selector open, never over the amp's own line 2
for line1, line2, turntables, iid in (
        ("     PHONO      ", "", (), "phono"), ("<    PHONO     >", "", (), "phono"),
        ("     AUX 1      ", "", ("aux1",), "aux1"), ("     AUX 1      ", "", (), None),
        ("     PHONO      ", "    Mute On     ", (), None), (" MAGNAT  MR780  ", "", ("aux1",), None),
        ("FM    100.75MHz ", "", ("aux1",), None)):
    assert glass.stylus_input([line1, line2 or " " * 16], turntables) == iid, (line1, line2, turntables)

# SAFETY: the program never sets S, has no other way to the pins, and no interrupt is turned off
src = open(os.path.join(FW, "glass.py")).read()
code = re.sub(r'"""[\s\S]*?"""', "", "\n".join(l.split("  #")[0] for l in src.splitlines()))
assert not re.search(r"\.value\(\s*[^)\s]", code), "a pin's value written"
assert re.findall(r"mem32\[([^\]]+)\]", code) == ["SIO_GPIO_IN"] and "Pin.OUT" not in code
send = code.split("def _gap_send")[1].split("\n    async def ")[0].split("\n    def ")[0]
# the wait for the gap with interrupts ON (off for it, the Wi-Fi starved and the Pico was lost, 2026-12-22); off only
# to start the frames, after checking the gap is still there
assert send.index("self.find_gap(") < send.index("disable_irq") < send.index("self.in_gap()") < \
    send.index("self.w._send(") < send.index("finally") < send.index("enable_irq(irq)")
assert code.count("disable_irq") == 1 and code.count("self.w._send(") == 1
assert re.findall(r"Pin\(([^)]*)\)", code) == ["CS_MAIN_PIN"] and glass.CS_MAIN_PIN == 4 and glass.S_PIN == 10
assert glass.KEEPER_SM_ID == 10 and glass.LEASE_MS <= 500
# The gap gone by the time the interrupts are off (one took a moment): nothing sent, counted as late
n, late = len(w.sent), g.counts["late"]
g.in_gap = lambda: False
assert g._gap_send([b"\x90\x00"]) is False and len(w.sent) == n and g.counts["late"] == late + 1
g.in_gap = lambda: True
p = open(os.path.join(FW, "ponte.py")).read()
assert "g.quiet(glass_mod.BOOT_QUIET_MS)" in p, "no meters while the Wi-Fi joins after a start"
assert 'd["glass"] = glass.shown()' in p
assert "state.display.on_frame = g.on_frame" in p and 'routes["/writer"] = glass.handle' in p
assert FIRED[0] > 20, FIRED     # the meters' timer really ran under the watch above
print("all good")
