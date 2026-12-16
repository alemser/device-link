"""A linked device starts playing while the amp is in standby: the amp turns itself on and goes to that device's
input. For every device linked to an input (names.json: "links", and the "on_play" switches).

    a linked device announces "playing", the amp in standby, on_play.power on
      -> the device is asked to hold (POST /control?target=hold&on=1)
      -> the amp is turned on (power_toggle, only from standby) and shows its screen
      -> with on_play.input, the amp is put on that device's input (checked on the display, sent again if not there)
      -> the device is let go (target=hold&on=0)

The same as the MR 780's (devices/mr780/firmware/wake.py) without the valves' warm-up: this amp plays as soon as it
is on, so the hold lasts a few seconds. An amp that is on is left alone, whatever its input: someone may be listening
to it. One whose power is not known (the Pico restarted with the amp in standby, docs/api-state.md) is left alone
too: the power key is a toggle. Every step that fails lets the music through rather than keep it.
"""

try:
    import asyncio
except ImportError:             # pragma: no cover
    import uasyncio as asyncio

POWER_MS = 5000                 # standby -> "on" is read off the display within ~0.1 s of the amp drawing it
STEP_MS = 100                   # how often the amp's own state is looked at while waiting
SETTLE_MS = 1500                # after the amp shows its screen, before the first key. Chosen, not measured: the
                                # select is checked and sent again, so a key the amp missed costs one more try
SELECT_TRIES = 3
SELECT_SHOWN_MS = 2500          # the input shows on the display within ~1 s of its key (control.py's SCREEN_MS)
ASK_MS = 6000                   # a source answers once its keys are out: a track's digits and play took ~3 s
KEY_TRIES = 5                   # "still working on the last change": tried again, 300 ms apart
KEY_RETRY_MS = 300


def linked(links, name):
    """The input a device plays into, by the device's discovery name; None when it is linked to none."""
    for iid, device in links.items():
        if device == name:
            return iid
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
    """cfg(): the current names.json. amp: proxy.py's _Amp (power(), input_id(), async key(name)). request: the
    base's client.request. name(): this bridge's discovery name."""

    def __init__(self, cfg, amp, request, name, now=_now, sleep=_sleep):
        self.cfg = cfg
        self.amp = amp
        self.request = request
        self.name = name
        self.now = now
        self.sleep = sleep
        self.task = None
        self.held = {}                  # name -> (ip, input id): the sources waiting for the amp
        self.last = None                # the latest of them: its input is the one selected

    def heard(self, msg, ip):
        """An announcement from another bridge (wifi.py's on_announce)."""
        cfg = self.cfg()
        if msg.get("event") != "playing" or not cfg["on_play"]["power"]:
            return
        name = msg["name"]
        iid = linked(cfg["links"], name)
        if iid is None:
            return
        if self.task is None:
            if self.amp.power() != "standby":
                return                  # on (left alone), or not known
            self.last = name
            self.held[name] = (ip, iid)
            self.task = asyncio.create_task(self._run(ip))
        elif name not in self.held:     # a second source while the amp comes on: it waits too
            self.last = name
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
        """Looks at the amp every STEP_MS until ready() holds: True, or False when ms ran out."""
        start = self.now()
        while not ready():
            if _diff(self.now(), start) >= ms:
                return False
            await self.sleep(STEP_MS)
        return True

    async def _key(self, name):
        for _ in range(KEY_TRIES):
            if await self.amp.key(name):
                return True
            await self.sleep(KEY_RETRY_MS)
        return False

    async def _run(self, ip):
        try:
            await self._hold(ip, True)
            if self.amp.power() != "standby":
                return                  # someone turned it on meanwhile: the power key would turn it off
            if not await self._key("power_toggle"):
                return
            if not await self._until(lambda: self.amp.power() == "on", POWER_MS):
                return
            iid = self.held.get(self.last, (None, None))[1]
            if self.cfg()["on_play"]["input"] and iid is not None and self.amp.input_id() != iid:
                await self.sleep(SETTLE_MS)
                for _ in range(SELECT_TRIES):
                    if self.amp.power() != "on":
                        return          # switched off again while it was coming on
                    await self._key("select_" + iid)
                    if await self._until(lambda: self.amp.input_id() == iid, SELECT_SHOWN_MS):
                        break
        except Exception as e:          # a fault here must not leave a source waiting, nor the next play unheard
            print("wake:", repr(e))
        finally:
            held, self.held = self.held, {}
            try:
                for source_ip, _ in held.values():
                    await self._hold(source_ip, False)
            finally:
                self.task = None
