"""A linked device starts playing while the amp is in standby: the amp turns itself on, and the music waits for the
valves. The owner's idea (2026-12-13), on the "on_play" settings (settings.py), for every device linked to an input
("links"): the CD player today, the deck and the turntable when their bridges announce and hold too.

The amp is the one that knows which device plays into which input and how long its valves take, so the whole of it
lives here. A source knows nothing of the amp: it announces "playing" on the Wi-Fi (the base's wifi.py) and can be
held (the base's hold.py), both in the contract (docs/contract-v2.md, Announcements and Hold).

    a linked device announces "playing", the amp in standby (or still warming up), on_play.power on
      -> the device is asked to hold (POST /control?target=hold&on=1): it waits, silent, its own way
      -> the amp is turned on (power_toggle, only from standby) and the warm-up runs (~30 s, read off the display)
      -> with on_play.input, the amp is put on that device's input (checked on the display, sent again if short)
      -> the device is let go (target=hold&on=0): the music starts, from the beginning where the device can

An amp that is on and warm is left alone, whatever its input: someone may be listening to it. Switching it then is
the person's choice, made in the device's app (android/core, AmpGate).

Every step that fails lets the music through rather than keep it: a device that can't be held (an older bridge) plays
into the warming amp; an amp that doesn't come on, or goes back to standby, ends the wait and the device is let go.
The device's own hold also ends by itself after 90 s (hold.py).

While it runs, /state carries "wake": {"for": "CDS300-D85E", "step": "power" | "warmup" | "input"}.

Each step is also written to wake.txt, removed when the wake ends. A file found at start means the bridge restarted
in the middle of one (the watchdog, after a hang: the bridge hung once on 2026-12-14, cause not found): /state then
carries "wake_cut": "<the step>" until the next wake, to tell where.

linked() and Wake run in the computer's Python, with a fake amp, clock and requests (tools/test_wake.py).
"""

try:
    import asyncio
except ImportError:             # pragma: no cover
    import uasyncio as asyncio

POWER_MS = 10000                # the LIGA line reads on within ~0.3 s of the key (power.py)
SHOWN_MS = 8000                 # the countdown is on the display a few s after power-on (MAGNAT MR780 first)
WARMUP_MS = 60000               # the countdown starts at ~30: a cap, in case the display stops being read
WARMUP_GUESS_MS = 32000         # when the display never shows the countdown: the warm-up's length, from power-on
STEP_MS = 100                   # how often the amp's own state is looked at while waiting
SETTLE_MS = 1500                # after the countdown leaves the display, before the first key: the amp ignores the
                                # remote while it warms up (a select sent on "0" stopped one input short, rig 2026-12-13)
SELECT_TRIES = 3                # the select is checked on the display and sent again when it stopped short
SELECT_SHOWN_MS = 2500          # the display shows the input it landed on within ~1 s of the last step
MARK = "wake.txt"
ASK_MS = 6000                   # a source answers once its keys are out: a track's digits and play took ~3 s
POWER_TRIES = 5                 # "busy" (a key going out): tried again, 300 ms apart


def linked(links, name):
    """The input a device plays into, by the device's discovery name; None when it is linked to none."""
    for iid, device in links.items():
        if device == name:
            return iid
    return None


def _mark(step):
    """The step being run, on the flash; None removes it. Never raises."""
    try:
        if step is None:
            import os
            os.remove(MARK)
        else:
            with open(MARK, "w") as f:
                f.write(step)
    except OSError:
        pass


def _cut():
    """The step a wake was in when the bridge last restarted, or None."""
    try:
        with open(MARK) as f:
            return f.read().strip() or None
    except OSError:
        return None


def _now():
    import time
    return time.ticks_ms() if hasattr(time, "ticks_ms") else int(time.monotonic() * 1000)


def _diff(a, b):
    import time
    return time.ticks_diff(a, b) if hasattr(time, "ticks_diff") else a - b


async def _sleep(ms):
    await asyncio.sleep(ms / 1000)


class Wake:
    """settings: settings.Settings (its cfg). amp: the amp as this bridge has it (ponte.py's Amp): power(),
    warmup_s(), input_id(), and the async power_on() and select(iid). request: the base's client.request.
    name(): this bridge's discovery name. on_change(): /state changed."""

    def __init__(self, settings, amp, request, name, on_change=lambda: None, now=_now, sleep=_sleep):
        self.settings = settings
        self.amp = amp
        self.request = request
        self.name = name
        self.on_change = on_change
        self.now = now
        self.sleep = sleep
        self.task = None
        self.held = {}                  # name -> (ip, input id): the sources waiting for the amp
        self.last = None                # the latest of them: its input is the one selected
        self.step = None
        self.gone = False               # the amp went back to standby mid-wait
        self.cut = _cut()               # the step a wake was in when the bridge last restarted

    def state(self):
        """/state's "wake", or None."""
        return {"for": self.last, "step": self.step} if self.task is not None else None

    def _step(self, step):
        if step != self.step:
            self.step = step
            _mark(step)
            self.on_change()

    def heard(self, msg, ip):
        """An announcement from another bridge (wifi.py's on_announce)."""
        if msg.get("event") != "playing" or not self.settings.cfg["on_play"]["power"]:
            return
        name = msg["name"]
        iid = linked(self.settings.cfg["links"], name)
        if iid is None:
            return
        power = self.amp.power()
        if not (power == "standby" or (power == "on" and self.amp.warmup_s() is not None)):
            return                      # on and warm (left alone), or not known
        self.last = name
        if self.task is None:
            self.held[name] = (ip, iid)
            self.task = asyncio.create_task(self._run(ip))
            self.on_change()
        elif name not in self.held:     # a second source while the amp warms up: it waits too
            self.held[name] = (ip, iid)
            asyncio.create_task(self._hold(ip, True))

    async def _hold(self, ip, on):
        """Asks a source to wait, or lets it go. A source that doesn't answer, or can't be held, is left to play."""
        path = "/control?target=hold&on=%d&by=%s" % (1 if on else 0, self.name())
        try:
            status, _ = await self.request(ip, "POST", path, ASK_MS)
            return status == 200
        except Exception as e:          # whatever went wrong with a source, the amp's own part goes on
            if not isinstance(e, OSError):
                print("wake: ask", repr(e))
            return False

    async def _until(self, ready, ms):
        """Looks at the amp every STEP_MS until ready() holds: True, or False when ms ran out or the amp went back to
        standby."""
        start = self.now()
        while not ready():
            if _diff(self.now(), start) >= ms or self.gone:
                return False
            await self.sleep(STEP_MS)
        return True

    async def _power_on(self):
        for _ in range(POWER_TRIES):
            if await self.amp.power_on():
                return True
            await self.sleep(300)
        return False

    async def _run(self, ip):
        self.gone = False
        self.cut = None
        _mark("hold")
        try:
            await self._hold(ip, True)
            if self.amp.power() == "standby":
                self._step("power")
                if not await self._power_on():
                    return
                if not await self._until(lambda: self.amp.power() == "on", POWER_MS):
                    return
            on_ms = self.now()
            self._step("warmup")
            if await self._until(lambda: self.amp.warmup_s() is not None or self._off(), SHOWN_MS):
                if not await self._until(lambda: self.amp.warmup_s() is None or self._off(), WARMUP_MS):
                    return
            else:
                # the countdown was never read: the warm-up's usual length, counted here
                await self._until(lambda: _diff(self.now(), on_ms) >= WARMUP_GUESS_MS or self._off(), WARMUP_GUESS_MS)
            if self.gone:
                return
            iid = self.held.get(self.last, (None, None))[1]
            if self.settings.cfg["on_play"]["input"] and iid is not None and self.amp.input_id() != iid:
                self._step("input")
                await self.sleep(SETTLE_MS)
                for _ in range(SELECT_TRIES):
                    await self.amp.select(iid)
                    if await self._until(lambda: self.amp.input_id() == iid or self._off(), SELECT_SHOWN_MS):
                        break
        except Exception as e:          # a fault here must not leave a source waiting, nor the next play unheard
            print("wake:", repr(e))
        finally:
            held, self.held = self.held, {}
            try:
                _mark("release")
                for source_ip, _ in held.values():
                    await self._hold(source_ip, False)
                _mark(None)
            finally:
                self.task = None
                self.step = None
                self.on_change()

    def _off(self):
        """The amp went back to standby while it warmed up (the person switched it off): the wait is over."""
        if self.amp.power() == "standby":
            self.gone = True
        return self.gone
