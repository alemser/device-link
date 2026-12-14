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
A device with no pause (a cassette deck) waits stopped (waits_stopped=True): there a stop can't be told from the
hold's own, so only drop() ends it early (the device switched off).

    hold = Hold(pause, resume, announce=net.announce, on_change=state_changed)
    hold.seen(transport)                    # on every change of the device's transport
    hold.drop()                             # the device can't go on any more (switched off)
    await hold.handle(req, writer, state)   # from /control, for target=hold

Hold runs in the computer's Python with a fake clock (the devices' tools/test_hold.py).
"""

try:
    import asyncio
except ImportError:             # pragma: no cover
    import uasyncio as asyncio

HOLD_MAX_S = 90                 # an amplifier's warm-up is ~30 s: three times that, and the device goes on by itself
OWN_MS = 5000                   # the device turning to playing this soon after resume() is the bridge's doing
RESUME_TRIES = 2
SETTLE_MS = 3000                # the transport may still move this long after the hold's own key
BOOT_MS = 10000                 # a device found playing this soon after the bridge started was playing already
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

    def __init__(self, pause, resume, announce=None, on_change=lambda: None, waits_stopped=False, now=_now,
                 sleep=_sleep):
        self.waits_stopped = waits_stopped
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
        self.born_ms = now()
        self.held_ms = 0

    def state(self):
        """/state's "hold", or None."""
        return {"by": self.by} if self.by is not None else None

    def seen(self, transport):
        """The device's transport, on every change. A turn to playing that is not the bridge's own doing is
        announced; a stop while held ends the hold."""
        before, self.transport = self.transport, transport
        if self.by is not None:
            if transport in STOPPED and not (self.waits_stopped and transport == "stopped"):
                self._end()
            elif transport == "playing" and before != "playing" and _diff(self.now(), self.held_ms) >= SETTLE_MS:
                self._end()             # the person pressed play while it waited: theirs, nothing to resume
            return
        if transport != "playing" or before == "playing" or self.announce is None:
            return
        if before is None and _diff(self.now(), self.born_ms) < BOOT_MS:
            return                      # the bridge's first look at a device that was playing already
        if self.own_ms is not None and _diff(self.now(), self.own_ms) < OWN_MS:
            return
        asyncio.create_task(self.announce("playing"))

    def _end(self):
        self.gen += 1
        self.by = None
        self.on_change()

    def drop(self):
        """The device can't go on (it was switched off): the hold ends, and nothing is resumed."""
        if self.by is not None:
            self._end()

    async def start(self, by):
        """Holds the device for `by`. False when there is nothing to hold (it is not playing)."""
        if self.by is not None:
            self.by = by
            return True
        if self.transport != "playing":
            return False
        self.gen += 1
        self.by = by
        self.held_ms = self.now()
        asyncio.create_task(self._expire(self.gen))     # first: whatever the pause does, the hold has an end
        self.on_change()
        try:
            await self.pause()
        except Exception as e:          # the key did not go out: nothing waits, so nothing is held
            print("hold: pause", repr(e))
            self._end()
            return False
        return True

    async def release(self):
        """Lets the device go on. False when it was not held (the person stopped it meanwhile)."""
        if self.by is None:
            return False
        self._end()
        self.own_ms = self.now()
        for _ in range(RESUME_TRIES):
            try:
                await self.resume()
                return True
            except Exception as e:      # the device's line was busy: once more, it must not stay silent
                print("hold: resume", repr(e))
                await self.sleep(500)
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
