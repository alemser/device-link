"""A source that can be held: it tells the Wi-Fi when it starts playing, and waits when asked to.

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

For the bridges of things that play music (a CD player, a deck, a turntable). Such a bridge knows nothing of the
amplifier it plays into; it only does two things, both in the contract (docs/contract-v2.md, Announcements and Hold):

- When the device starts playing, it announces it (wifi.py, announce("playing")). Whoever cares hears it: an
  amplifier's bridge that is in standby turns its amp on.
- POST /control?target=hold&on=1 makes the device wait, silent, in a way it can go on from; &on=0 lets it go on. How
  is the device's own: the bridge gives pause() and resume() (a CD player pauses, and starts the track again from
  0:00). While held, /state carries "hold": {"by": "<who asked>"}.

A hold never outlasts HOLD_MAX_S: if whoever asked never lets go (its bridge stopped answering), the device goes on
by itself. The person stopping the device (transport "stopped" or "open") ends the hold too, and nothing is resumed.

    hold = Hold(pause, resume, announce=net.announce, on_change=state_changed)
    hold.seen(transport)                    # on every change of the device's transport
    await hold.handle(req, writer, state)   # from /control, for target=hold

Hold runs in the computer's Python with a fake clock (the devices' tools/test_hold.py).
"""

try:
    import asyncio
except ImportError:             # pragma: no cover
    import uasyncio as asyncio

HOLD_MAX_S = 90                 # an amplifier's warm-up is ~30 s: three times that, and the device goes on by itself
OWN_MS = 5000                   # the device turning to playing this soon after resume() is the bridge's doing
STOPPED = ("stopped", "open")


def _now():
    import time
    return time.ticks_ms() if hasattr(time, "ticks_ms") else int(time.monotonic() * 1000)


def _diff(a, b):
    import time
    return time.ticks_diff(a, b) if hasattr(time, "ticks_diff") else a - b


async def _sleep(ms):
    await asyncio.sleep(ms / 1000)


class Hold:
    """pause(), resume(): async, the device's own way to wait and to go on. announce(event): async (wifi.py).
    on_change(): /state changed."""

    def __init__(self, pause, resume, announce=None, on_change=lambda: None, now=_now, sleep=_sleep):
        self.pause = pause
        self.resume = resume
        self.announce = announce
        self.on_change = on_change
        self.now = now
        self.sleep = sleep
        self.by = None                  # who holds the device, while held
        self.gen = 0                    # which hold the expiry belongs to
        self.transport = None
        self.own_ms = None              # when the bridge itself last made the device go on

    def state(self):
        """/state's "hold", or None."""
        return {"by": self.by} if self.by is not None else None

    def seen(self, transport):
        """The device's transport, on every change. A turn to playing that is not the bridge's own doing is
        announced; a stop while held ends the hold."""
        before, self.transport = self.transport, transport
        if self.by is not None:
            if transport in STOPPED:
                self._end()
            return
        if transport != "playing" or before in ("playing", None) or self.announce is None:
            return
        if self.own_ms is not None and _diff(self.now(), self.own_ms) < OWN_MS:
            return
        asyncio.create_task(self.announce("playing"))

    def _end(self):
        self.gen += 1
        self.by = None
        self.on_change()

    async def start(self, by):
        """Holds the device for `by`. False when there is nothing to hold (it is not playing)."""
        if self.by is not None:
            self.by = by
            return True
        if self.transport != "playing":
            return False
        self.gen += 1
        self.by = by
        self.on_change()
        await self.pause()
        asyncio.create_task(self._expire(self.gen))
        return True

    async def release(self):
        """Lets the device go on. False when it was not held (the person stopped it meanwhile)."""
        if self.by is None:
            return False
        self._end()
        self.own_ms = self.now()
        await self.resume()
        return True

    async def _expire(self, gen):
        start = self.now()
        while _diff(self.now(), start) < HOLD_MAX_S * 1000:
            await self.sleep(1000)
            if gen != self.gen:
                return
        if gen == self.gen:
            await self.release()

    async def handle(self, req, writer, state):
        """POST /control?target=hold&on=1&by=<name> (control.py hands it over); answers the state."""
        from web import reply_json
        on = req.query.get("on")
        if on not in ("0", "1"):
            return await reply_json(writer, {"error": "on must be 1 or 0"}, "400 Bad Request")
        if on == "1":
            await self.start(req.query.get("by") or "")
        else:
            await self.release()
        await reply_json(writer, state.to_dict())
