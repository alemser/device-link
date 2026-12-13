"""A play that waits for the amplifier: the owner's idea (2026-12-13), on the settings in settings.py.

With "amp_power" on, a play while the MR 780 is in standby turns the amp on first and holds the music until the
valves have warmed up (~30 s); with "amp_input" on, the amp is also put on the input linked to this player. The same
for both ways of asking:

- **From the app** (POST /control, play): the bridge asks the amp before sending the key. In standby it holds the
  key, turns the amp on, waits, and plays. Nothing goes to the player until then.
- **On the player's own panel**: the key cannot be held, the player starts by itself. The bridge sees the display
  turn to playing, and when the amp turns out to be in standby it pauses the player at once (with the amp off,
  nobody hears the moment it played), turns the amp on, waits, and starts that track again from 0:00 with the
  remote's number keys (as the app picks a track).

When the amp is on but on another input, the bridge never switches it by itself: someone may be listening to it. A
play from the app is then refused with what the amp is on (the ask), and the app decides: it switches when the
Oceano hears nothing playing, or asks the person (android/cds300). A play on the panel plays, and the amp is left as
it is.

When the amp's bridge does not answer, the player plays as if there were no amp (the owner's choice).

While it waits, /state carries "hold": {"step": "power" | "warmup" | "input", "warmup_s": 22}. A stop, pause or eject
(from the app, or a stop or the tray on the panel) gives up the wait.

decide() and Autoplay run in the computer's Python, with a fake amp, keys and clock (tools/test_autoplay.py).
"""

try:
    import asyncio
except ImportError:             # pragma: no cover
    import uasyncio as asyncio

POWER_MS = 10000                # the amp's LIGA line reads on within ~0.3 s of the key (devices/mr780/firmware/power.py)
SHOWN_MS = 8000                 # the warm-up countdown is on the display a few s after power-on (MAGNAT MR780 first)
WARMUP_MS = 60000               # the countdown starts at ~30: a cap, in case the display stops being read
WARMUP_GUESS_MS = 32000         # when the display never shows the countdown: the warm-up's length, from power-on
POLL_MS = 1000                  # the amp is asked once a second while the bridge waits
OWN_MS = 5000                   # the display turning to playing this soon after the bridge's own play is not the person's

PLAY, WARM, SELECT, ASK = "play", "warm", "select", "ask"


def decide(amp, cfg, cd_input, switch=False):
    """What a play does, given the amp's /state (None: no answer), the settings, the amp's input linked to this player
    (None: no link) and whether the person already said to switch:

    play    play now
    warm    turn the amp on (if in standby), wait for the warm-up, put it on cd_input (with amp_input), then play
    select  put the amp on cd_input, then play
    ask     the amp is on another input: the person decides (a play from the app only)
    """
    if amp is None:
        return PLAY
    power = amp.get("power")
    if power == "standby":
        return WARM if cfg.get("amp_power") else PLAY
    if power != "on":
        return PLAY
    if amp.get("warmup_s") and cfg.get("amp_power"):
        return WARM
    if not cfg.get("amp_input") or cd_input is None or amp.get("input_id") == cd_input:
        return PLAY
    return SELECT if switch else ASK


def digits(track):
    """The remote's number keys that start [track] from 0:00."""
    return ["digit_" + c for c in str(track)]


def _now():
    import time
    return time.ticks_ms() if hasattr(time, "ticks_ms") else int(time.monotonic() * 1000)


def _diff(a, b):
    import time
    return time.ticks_diff(a, b) if hasattr(time, "ticks_diff") else a - b


async def _sleep(ms):
    await asyncio.sleep(ms / 1000)


class Autoplay:
    """settings: settings.Settings (its cfg). amp: amp.Amp. press(keys): async, sends the player's keys one after the
    other. on_change(): /state changed (the hold)."""

    def __init__(self, settings, amp, press, on_change=lambda: None, now=_now, sleep=_sleep):
        self.settings = settings
        self.amp = amp
        self.press = press
        self.on_change = on_change
        self.now = now
        self.sleep = sleep
        self.hold = None                # /state's "hold" while waiting
        self.task = None                # the wait (or the ask after a play on the panel)
        self.gen = 0                    # which task is the current one: a cancelled one must not clear its successor
        self.transport = None           # the player's, as last seen on the display
        self.own_ms = None              # when the bridge itself last started the player

    def on(self):
        cfg = self.settings.cfg
        return bool(cfg.get("amp_power") or cfg.get("amp_input"))

    def _hold(self, step, warmup_s=None):
        h = {"step": step, "warmup_s": warmup_s} if step else None
        if h != self.hold:
            self.hold = h
            self.on_change()

    def _run(self, coro):
        self.gen += 1
        self.task = asyncio.create_task(self._guard(coro, self.gen))

    async def _guard(self, coro, gen):
        try:
            await coro
        finally:
            if gen == self.gen:
                self.task = None
                self._hold(None)

    def cancel(self):
        """Gives up the wait: a stop, pause or eject."""
        self.gen += 1
        if self.task is not None:
            self.task.cancel()
            self.task = None
        self._hold(None)

    async def _play(self, keys):
        self._hold(None)
        self.own_ms = self.now()
        await self.press(keys)

    async def _situation(self):
        """(amp's state, the input linked to this player, its name); (None, None, None) when the amp doesn't answer."""
        state = await self.amp.state()
        if state is None:
            return None, None, None
        iid, name = (await self.amp.cd_input()) if self.settings.cfg.get("amp_input") else (None, None)
        return state, iid, name

    # ---- a play from the app ----

    async def play(self, switch=False):
        """A play from the app. Returns None (played, or the wait has started) or the ask: {"input_id", "input",
        "cd_input", "cd_input_name", "amp_ip"} when the amp is on another input and the person has to say whether to
        switch. amp_ip lets the app find the Oceano that listens to this amp."""
        if self.task is not None:
            return None                 # already waiting: the play is on its way
        if not self.on():
            await self._play(["play"])
            return None
        state, iid, name = await self._situation()
        what = decide(state, self.settings.cfg, iid, switch)
        if what == ASK:
            current = state.get("input_id")
            return {"input_id": current, "input": await self.amp.input_name(current), "cd_input": iid,
                    "cd_input_name": name, "amp_ip": getattr(self.amp, "ip", None)}
        if what == PLAY:
            await self._play(["play"])
        elif what == SELECT:
            self._hold("input")
            self._run(self._select_then(iid, ["play"]))
        else:
            self._hold("power" if state.get("power") == "standby" else "warmup", state.get("warmup_s"))
            self._run(self._warm_then(state, iid, ["play"]))
        return None

    # ---- a play on the player's own panel ----

    def seen(self, transport, track):
        """The display's transport (ponte.py, on every change). A turn to playing that the bridge did not cause is the
        person's play on the panel."""
        before, self.transport = self.transport, transport
        if self.task is not None and transport in ("stopped", "open"):
            self.cancel()
            return
        if transport != "playing" or before in ("playing", None) or self.task is not None or not self.on():
            return
        if self.own_ms is not None and _diff(self.now(), self.own_ms) < OWN_MS:
            return
        self._run(self._caught(track))

    async def _caught(self, track):
        state, iid, _ = await self._situation()
        if decide(state, self.settings.cfg, iid) != WARM:
            return                      # the amp is ready, on another input (left alone), or not answering
        await self.press(["pause"])
        self._hold("power" if state.get("power") == "standby" else "warmup", state.get("warmup_s"))
        await self._warm_then(state, iid, digits(track) if track else ["play"])

    # ---- the wait ----

    async def _select_then(self, iid, keys):
        await self.amp.press("select_" + iid)
        await self._play(keys)

    async def _warm_then(self, state, iid, keys):
        await self._warm(state, iid)
        await self._play(keys)

    async def _until(self, ready, ms):
        """Asks the amp every POLL_MS until ready(state) holds: the state, or None when ms ran out or the amp stopped
        answering."""
        start = self.now()
        while True:
            state = await self.amp.state()
            if state is None:
                return None
            if self.hold is not None and self.hold["step"] == "warmup":
                self._hold("warmup", state.get("warmup_s"))
            if ready(state):
                return state
            if _diff(self.now(), start) >= ms:
                return None
            await self.sleep(POLL_MS)

    async def _warm(self, state, iid):
        """Turns the amp on and waits for it; returns early (and the player plays) whenever the amp stops answering."""
        if state.get("power") == "standby":
            if not await self.amp.press("power_toggle"):
                return
            if await self._until(lambda s: s.get("power") == "on", POWER_MS) is None:
                return
        on_ms = self.now()
        self._hold("warmup", state.get("warmup_s"))
        if await self._until(lambda s: s.get("warmup_s"), SHOWN_MS) is not None:
            if await self._until(lambda s: not s.get("warmup_s"), WARMUP_MS) is None:
                return
        else:
            left = WARMUP_GUESS_MS - _diff(self.now(), on_ms)
            while left > 0:             # the countdown was never read: the warm-up's usual length, counted here
                self._hold("warmup", (left + 999) // 1000)
                await self.sleep(min(POLL_MS, left))
                left = WARMUP_GUESS_MS - _diff(self.now(), on_ms)
        if iid is not None and self.settings.cfg.get("amp_input"):
            now = await self.amp.state()
            if now is not None and now.get("input_id") != iid:
                self._hold("input")
                await self.amp.press("select_" + iid)
