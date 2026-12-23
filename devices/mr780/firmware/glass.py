"""The display, taken from the main board while the Pico has something of its own to show on it: the owner's name for
the input on line 1, the welcome during the warm-up, a test text, a brightness (docs/interposer.md).

THE KEEPER. U1's S (GP10) belongs to a PIO state machine, not to the program:

  - it switches S only in the gap after a screen: the main board's chip select (GP4) seen low, then high, and still
    high 300 to 400 µs later (a screen's two lines are 13 µs apart, the gap after them 19.8 ms);
  - it holds S high for a lease, in ms, that the program renews; a lease of 0 gives the display back now;
  - when the lease runs out it gives the display back by itself, in a gap too.

So a program that hangs, crashes or sits in a slow network write loses the display within LEASE_MS, in a gap, and
the amp's own text comes back. Only the watchdog's reset (S released, 47 kΩ to ground) can leave it outside a gap.
With the bus stopped low (standby) S stays as it is until chip select rises again: at the next power-on, 0.8 s
before the first frame (captures, 2026-12-02), so the tube's start-up frames always reach it from the main board.

THE MIRROR. While the display is taken, the main board's frames reach nothing, so the Pico passes on what they say:
line 1 as the owner named it (rewrite()), line 2 as it is, each only when it changes (the tube keeps what it was
sent), and DIM's brightness frames. Line 2 left blank by the amp on an input with a turntable (PHONO, and those the
owner chose) shows the stylus's wear instead, while the Oceano board has one (stylus.py, stylus_line()); whatever
the amp puts there (the volume, Mute On) still wins. Any other frame (seen only at power-on so far) gives the display back at once:
the Pico doesn't pass on what it doesn't know. Each send is read back from the writer's own pins; a mismatch gives
the display back and stops the mirror until the Pico restarts.

Every send starts in the gap after one of the main board's screens (writer.find_gap, interrupts off for that wait
and the start only), as the first shows did. Sent at any time, the names came with a screen of wrong characters
(2026-12-22) though every read-back matched: the main board's clock or data still reaches the tube while it
sends (inferred, not measured), and its pulses spoil a frame of the Pico's sent at the same time.

THE START. The display is taken only after LINES_ON line frames since the amp was last seen on: never while the
tube gets its start-up frames (6c, 70 and two of 18 bytes, before the first screen; docs/protocol.md), which the
Pico doesn't know how to pass on.

The display is taken only when it needs to be (a renamed input, the welcome, the stylus, a test, a brightness) and given back
RELEASE_AFTER_MS after it stops needing it, so turning SOURCE past a renamed input doesn't make it flap.

    GET  /writer                        the state
    /state "glass"                      the two lines on the tube while the Pico holds it, else null (the app draws
                                        them in place of "lcd", which stays the main board's text)
    POST /writer?show=1&l1=..&l2=..&ms= two lines of the Pico's own for ms (500 to 10000)
    POST /writer?bright=0x70            the brightness
    POST /writer?dry=1[&l1=..&l2=..]    a dry run (writer.py), only while the display is the main board's
    POST /writer?mirror=0 | mirror=1    stop or start the names and the welcome (until the Pico restarts)
    POST /writer?raw=9000..,2000..&ms=  a test of the tube's commands: up to 8 frames in hex, sent once as they
                                        are, one per gap (writer.raw_frame: line and custom-character writes only), the
                                        display held ms (500 to 10000), then the amp's text back. Custom
                                        characters stay in the tube until the amp's next power-on
    POST /writer?demo=a1,a3,b1&ms=   the meters (meter.py) on simulated music, each model for ms (500 to
                                        10000), one after the other; then the amp's text back. They use the
                                        custom characters too
"""

import time

import meter
from writer import BYTE_US, CS_MAIN_BIT, FIND_GAP_US, SIO_GPIO_IN, find_gap

try:                                    # what the meters' timer runs imports nothing (see _fire)
    import machine
except ImportError:                     # on the computer: the tests give a stand-in (glass.machine)
    machine = None

from screen import BRIGHTNESS_COMMAND, BRIGHTNESS_LEVELS, COLUMNS, input_shown, line_of, scrolled

KEEPER_SM_ID = 10               # PIO2, state machine 2 (the read-back has 0, heard.py 1)
KEEPER_FREQ = 10_000            # 100 µs a cycle
CS_MAIN_PIN = 4
S_PIN = 10
LEASE_MS = 400
LOOP_MS = 50
TAKE_WAIT_MS = 150              # a gap comes every 26 ms
RELEASE_AFTER_MS = 1500
SHOW_MS = (500, 10_000)
BRIEF_MS = 80                   # a brightness on its own: the display taken for this long
TUNERS = ("fm", "dab")          # their line 1 is the station: left alone
WELCOME_SHOWN = "MAGNAT  MR780"
AMP_HOLD_MS = 3000              # the amp's own screen stays this long after it changed, before the meters again
METERS_LOOP_MS = 10             # glass.task's turn while the meters run (the timer does their work)
SEARCH_AT_MS = 47               # the meters' timer looks for the gap after next from here: any time before the
                                # screen ahead of it ends (~52 ms) catches it; late, the wait (CPU held) is short
METERS_FIND_US = 30_000         # the meters give up on a gap after this (a screen and a bit): the next try is later
BOOT_QUIET_MS = 90_000          # no meters this long after the Pico starts: the Wi-Fi joins and an update confirms
LINES_ON = 10                   # screens' lines seen since the amp came on: its start-up frames are behind


def centred(text, width=COLUMNS):
    """As the app centres a name (android/mr780, Own.kt centred()): the spare column goes to the right."""
    text = text[:width]
    left = (width - len(text)) // 2
    return (" " * left + text + " " * width)[:width]


def rewrite(text, names, welcome):
    """Line 1 as the owner wants it: the input's name, inside < > while the selector is open, or the welcome in place
    of MAGNAT MR780. Anything else comes back as it is."""
    t = text.strip()
    if welcome and t == WELCOME_SHOWN:
        return centred(welcome)
    iid = input_shown(text)
    if iid is None or iid in TUNERS or not names.get(iid):
        return text
    name = names[iid]
    if t.startswith("<") and t.endswith(">"):
        return "<" + centred(name, COLUMNS - 2) + ">"
    return centred(name)


def stylus_line(main, turntables, text):
    """Line 2 with the stylus's wear (text, from stylus.py) when line 1 names an input with a turntable and the amp
    left line 2 blank; otherwise line 2 as the amp has it."""
    if text is None or main[1].strip():
        return main[1]
    iid = input_shown(main[0])
    if iid != "phono" and iid not in turntables:
        return main[1]
    return (text + " " * COLUMNS)[:COLUMNS]


def _keeper():
    import rp2

    # Labels: "idle" is the first instruction; nothing runs past the last one (a jmp).
    @rp2.asm_pio(out_init=rp2.PIO.OUT_LOW)
    def _keep():
        wrap_target()
        label("idle")
        pull(block)                 # a lease: take the display
        mov(x, osr)
        jmp(not_x, "idle")          # a 0 while the display is the main board's: nothing to give back
        mov(isr, invert(null))      # what S becomes at the next gap: 1
        label("gap")
        wait(0, gpio, 4)            # chip select low: a line is being sent (or the bus is stopped)
        wait(1, gpio, 4)[3]         # it rose; 300 to 400 µs later...
        jmp(pin, "switch")          # ...still high: the gap after a screen
        jmp("gap")                  # low again: it was the 13 µs between the two lines
        label("switch")
        mov(pins, isr)
        mov(y, isr)
        jmp(not_y, "idle")          # given back: wait for the next lease
        label("hold")
        pull(noblock)               # a renewal, or the count so far
        mov(x, osr)
        jmp(x_dec, "hold")[7]       # 10 cycles: 1 ms
        mov(isr, null)              # the lease is over: S becomes 0 at the next gap
        jmp("gap")
        wrap()

    return _keep


class Glass:
    def __init__(self, writer, screen, power, on_change=None):
        import asyncio
        import rp2
        from machine import Pin
        import hold
        self.w, self.screen, self.power = writer, screen, power
        self.on_change = on_change      # the state changed (a brightness set here)
        self.on_event = None            # the diagnosis recorder's log
        self.names, self.welcome = {}, ""
        self.stylus = None              # stylus.Stylus: the wear, from the Oceano board
        self.turntables = ()            # the inputs besides PHONO with a turntable (settings.py "turntables")
        self.s = hold.held[S_PIN - 7]
        self.sm = rp2.StateMachine(KEEPER_SM_ID, _keeper(), freq=KEEPER_FREQ, out_base=self.s,
                                   jmp_pin=Pin(CS_MAIN_PIN))
        self.sm.active(1)
        self.lock = asyncio.Lock()
        self.pending = False            # a lease is in the keeper: it takes the display at the next gap
        self.taken = False
        self.sent = [None, None]        # what the display was last sent while taken
        self.other = []                 # DIM's frames from the main board, to pass on
        self.unknown = False            # a frame the Pico doesn't pass on came while taken
        self.override = None            # [lines, until ms]: a test text
        self.raw = None                 # [frames, until ms, how many sent]: a test of the tube's commands
        self.demo = None                # the meters on simulated music (meter.py): see demo()
        self.gap_ms = None              # ticks_ms when the last send found its gap
        self.need_ms = None
        self.lines_on = 0               # line frames since the amp was last seen on (THE START)
        self.mirror = True
        self.stopped = None             # why the mirror stopped for good (a read-back mismatch)
        self._cs_read = None
        self._timer = None              # the meters' timer (_arm, _fire)
        self.vu = {"on": False, "model": "a1"}     # the owner's settings (settings.py "vu")
        self.levels = None              # levels.Levels: the music's levels, from the board
        self.amp_until = None           # the amp changed its screen: its own text until then
        self.quiet_until = None         # an update is coming in: no meters until then, the Pico's time is for it
        self.prev_main = None
        self.find_gap = self._find_gap
        self.in_gap = lambda: self._cs() != 0   # the chip select high: between screens
        self.counts = {"takes": 0, "gave_back": 0, "lapsed": 0, "no_gap": 0, "late": 0, "sends": 0, "unknown": 0}

    # -- the keeper ------------------------------------------------------------------------------------------------

    def _put(self, ms):
        if self.sm.tx_fifo() < 4:
            self.sm.put(ms)

    async def _take(self, lease):
        import asyncio
        self.w._rest(True)
        self._put(lease)
        self.pending = True
        waited = 0
        while not self.s.value() and waited < TAKE_WAIT_MS:
            await asyncio.sleep_ms(5)
            waited += 5
        if not self.s.value():
            self.counts["no_gap"] += 1
            return False                # still pending: the keeper takes it at a later gap and gives it back
        self.pending, self.taken, self.sent, self.other, self.unknown = False, True, [None, None], [], False
        self.counts["takes"] += 1
        return True

    async def _give_back(self, why):
        import asyncio
        if self.taken or self.pending:
            self._put(0)
        waited = 0
        while self.s.value() and waited < TAKE_WAIT_MS:
            await asyncio.sleep_ms(5)
            waited += 5
        self.taken = self.pending = False
        self.counts["gave_back"] += 1
        self._changed()
        self._event({"e": "glass", "gave_back": why, "s": self.s.value()})

    def shown(self):
        """The two lines on the tube while the Pico holds it, or None."""
        if self.taken and None not in self.sent:
            return list(self.sent)
        return None

    def _changed(self):
        if self.on_change:
            try:
                self.on_change()
            except Exception:
                pass

    def _event(self, e):
        if self.on_event:
            try:
                self.on_event(e)
            except Exception:
                pass

    @property
    def _cs(self):
        """A function that reads the main board's chip select (GP4), read only. Made once: with the imports inside
        each read, a read took ~6 ms and the search for a gap missed whole screens (2026-12-22)."""
        if self._cs_read is None:
            self._cs_read = lambda: machine.mem32[SIO_GPIO_IN] & CS_MAIN_BIT
        return self._cs_read

    def _find_gap(self, limit_us=None):
        return find_gap(self._cs, time.ticks_us, time.ticks_diff, limit_us or FIND_GAP_US)

    def _gap_send(self, frames, prepared=None, limit_us=None):
        """Starts sending in the gap after a screen. The wait runs with interrupts ON: with them off for it (up to
        80 ms when no screen came) the Wi-Fi starved, updates failed and on 2026-12-22 the Pico was lost. They go off
        only to start the frames, and only if the chip select is still high: still in that gap (an interrupt between
        the two may have taken a moment; the gap is 19.8 ms). False when no gap came, or it was missed."""
        self.w.drain()
        gap = self.find_gap(limit_us) if limit_us else self.find_gap()
        if not gap:
            self.counts["no_gap"] += 1
            return False
        if not frames:
            self.gap_ms = time.ticks_ms()
            return True
        irq = machine.disable_irq()
        try:
            gap = self.in_gap()
            if gap:
                self.gap_ms = time.ticks_ms()
                self.w._send(frames, prepared)
        finally:
            machine.enable_irq(irq)
        if not gap:
            self.counts["late"] += 1
        return gap

    def _checked(self, frames):
        got = self.w._read_back()
        self.counts["sends"] += 1
        return got == list(frames)

    async def _send_checked(self, frames):
        """Sends in the gap after a screen and reads back. False on a mismatch, None when no gap came."""
        import asyncio
        from writer import send_ms
        if not self._gap_send(frames):
            return None
        await asyncio.sleep_ms(send_ms(frames) + 3)
        return self._checked(frames)

    # -- what the display should show ------------------------------------------------------------------------------

    def on_line_again(self):
        """A line frame the same as that line's last (display.py doesn't hand those to on_frame)."""
        if self.power is not None and self.power.state == "on":
            self.lines_on += 1

    def on_frame(self, frame):
        """Every frame the reader takes from the main board (display.py), but a line's repeats."""
        if line_of(frame) is not None:
            if self.power is not None and self.power.state == "on":
                self.lines_on += 1
            return
        if not self.taken:
            return
        if len(frame) == 2 and frame[0] == BRIGHTNESS_COMMAND:
            if len(self.other) < 4:
                self.other.append(bytes(frame))
        else:
            self.unknown = True
            self.counts["unknown"] += 1

    def _on(self):
        if self.power is None or self.power.state != "on":
            self.lines_on = 0
            return False
        return self.screen is not None and self.lines_on >= LINES_ON

    def wanted(self, now):
        """The two lines the display should show now, and whether that needs the display."""
        main = self.screen.lines
        self._watch_amp(main, now)
        d = self.demo
        if d is not None:
            if d["live"]:
                if self._live_ok(now) and d["models"][0] == self.vu["model"]:
                    return list(main), True
                self._stop_meters()
            elif not self._over(d):
                return list(main), True
            else:
                self.last_demo = {k: d.get(k) for k in ("models", "ms", "updates", "packets", "draw_us", "wait_us",
                                                        "iv")}
                self._event({"e": "glass", "demo": d["updates"]})
                self._stop_meters()
        elif self.raw is None and self.override is None and self._live_ok(now):
            self._meters([self.vu["model"]], None, self.levels.live)
            self._event({"e": "glass", "vu": self.vu["model"]})
            return list(main), True
        if self.raw is not None:
            if time.ticks_diff(now, self.raw[1]) < 0:
                return list(main), True
            self.raw, self.need_ms, self.sent = None, None, [None, None]     # then the amp's text, or its own
        if self.override is not None:
            if time.ticks_diff(now, self.override[1]) < 0:
                return list(self.override[0]), True
            self.override = None
        if not self.mirror or self.stopped:
            return list(main), False
        first = rewrite(main[0], self.names, self.welcome)
        second = stylus_line(main, self.turntables, self.stylus.text(now) if self.stylus is not None else None)
        return [first, second], first != main[0] or second != main[1]

    def _expire(self, now):
        """Forgets the two "not before" times once they are passed. Left standing, each came out as still to come
        6.2 days later (ticks_diff wraps), for 6.2 days: no meters. step() runs all the time, so they never stand."""
        if self.amp_until is not None and time.ticks_diff(now, self.amp_until) >= 0:
            self.amp_until = None
        if self.quiet_until is not None and time.ticks_diff(now, self.quiet_until) >= 0:
            self.quiet_until = None

    async def step(self):
        from writer import frame
        now = time.ticks_ms()
        self._expire(now)
        lines, needed = self.wanted(now)
        on = self._on()
        if needed and on:
            self.need_ms = now
        if not self.taken:
            if self.pending and self.s.value():
                self.pending, self.taken, self.sent = False, True, [None, None]     # a late take
            elif needed and on and not self.pending:
                if await self._take(LEASE_MS):
                    self._event({"e": "glass", "took": lines[0]})
            if not self.taken:
                return
        if not self.s.value():          # the lease ran out before a renewal: the keeper gave it back
            self.taken = False
            self.counts["lapsed"] += 1
            self._changed()
            self._event({"e": "glass", "lapsed": True})
            return
        if self.unknown:
            return await self._give_back("a frame it doesn't pass on")
        if not on:
            return await self._give_back("the amp is not on")
        if not needed and (self.need_ms is None or time.ticks_diff(now, self.need_ms) > RELEASE_AFTER_MS):
            return await self._give_back("nothing to show")
        self._put(LEASE_MS)
        if self.w.sending():
            return
        if self.demo is not None:
            return await self._demo_step(now)
        if self.raw is not None:
            # One frame per gap: sent one after the other, 12 µs apart, the tube lost bits of the frame after a
            # custom-character write (2026-12-22: line 2's codes came four bits off).
            if self.raw[2] < len(self.raw[0]):
                ok = await self._send_checked([self.raw[0][self.raw[2]]])
                if ok is not None:
                    self.raw[2] += 1
                    self.sent = [None, None]
                    if self.raw[2] == len(self.raw[0]) or not ok:
                        self._event({"e": "glass", "raw": self.raw[2], "ok": ok})
                    if not ok:
                        self.raw[2] = len(self.raw[0])
            return
        frames = self.other + [frame(i, lines[i]) for i in (0, 1) if lines[i] != self.sent[i]]
        self.other = []
        if not frames:
            return
        ok = await self._send_checked(frames)
        if ok is None:
            self.other = frames[:len(frames) - sum(1 for i in (0, 1) if lines[i] != self.sent[i])] + self.other
            return
        if ok:
            if lines != self.sent:
                self.sent = lines
                self._changed()
        else:
            self.stopped = "read back wrong"
            self._event({"e": "glass", "stopped": self.stopped})
            await self._give_back(self.stopped)

    async def task(self):
        import asyncio
        while True:
            await asyncio.sleep_ms(METERS_LOOP_MS if self.demo is not None else LOOP_MS)
            async with self.lock:
                try:
                    await self.step()
                except Exception as e:
                    print("glass:", repr(e))
                    try:
                        await self._give_back("error: " + repr(e))
                    except Exception:
                        pass

    # -- requests --------------------------------------------------------------------------------------------------

    async def show(self, lines, ms):
        """A test text: lines of the Pico's own for ms."""
        import asyncio
        from writer import frame
        for i, text in enumerate(lines):
            frame(i, text)              # refuses what the display can't take, before anything changes
        if not self._on():
            raise ValueError("the amp is not on, or the reader has not seen its screens yet")
        ms = max(SHOW_MS[0], min(SHOW_MS[1], ms))
        lines = [t + " " * (COLUMNS - len(t)) for t in lines]
        self.override = [lines, time.ticks_add(time.ticks_ms(), ms)]
        for _ in range(10):             # answers once the display has it
            await asyncio.sleep_ms(LOOP_MS)
            if self.taken and self.sent == lines:
                return {"lines": lines, "ms": ms, "shown": True}
        return {"lines": lines, "ms": ms, "shown": False, "counts": self.counts}

    def _watch_amp(self, main, now):
        """The amp changed its screen (an input, the volume, a menu): its own text for AMP_HOLD_MS. A title scrolling
        on line 2 is not a change."""
        prev = self.prev_main
        if prev is not None and (main[0] != prev[0] or (main[1] != prev[1] and not scrolled(prev[1], main[1]))):
            self.amp_until = time.ticks_add(now, AMP_HOLD_MS)
        if prev is None or main[0] != prev[0] or main[1] != prev[1]:
            self.prev_main = [main[0], main[1]]

    def _live_ok(self, now):
        """The meters on the music that plays: on in the settings, music with levels coming, the amp on and not just
        changed its screen."""
        return (self.vu["on"] and self.levels is not None and self.levels.playing(now) and self.stopped is None
                and (self.amp_until is None or time.ticks_diff(now, self.amp_until) >= 0)
                and (self.quiet_until is None or time.ticks_diff(now, self.quiet_until) >= 0) and self._on())

    def quiet(self, ms=60000):
        """No live meters for [ms]: an update is coming in. The meters' timer takes most of the Pico; with them on,
        an update over Wi-Fi lost its answers and failed (2026-12-22)."""
        self.quiet_until = time.ticks_add(time.ticks_ms(), ms)

    def meters_shown(self):
        """The model on the display now, or None (the app's display page)."""
        d = self.demo
        return d["model"] if d is not None and self.taken else None

    def _over(self, d):
        return d["ms"] is not None and time.ticks_diff(time.ticks_ms(), d["start"]) >= d["ms"] * len(d["models"])

    def _meters(self, models, ms, source):
        """The meters: models in turn, ms each (None: one, until stopped), drawn from source (meter.Sim, meter.Live)."""
        self.demo = {"models": models, "ms": ms, "live": ms is None, "start": time.ticks_ms(), "queue": [],
                     "sim": source, "model": None, "last": None, "st": None, "updates": 0, "packets": 0,
                     "draw_us": 0, "wait_us": 0}

    def _stop_meters(self):
        self._disarm()
        self.demo, self.need_ms, self.sent = None, None, [None, None]

    def demo_start(self, models, ms):
        """The meters on simulated music (POST /writer?demo=): each model for ms, in turn."""
        models = [m.strip() for m in models.split(",") if m.strip()]
        if not 1 <= len(models) <= len(meter.MODELS) or any(m not in meter.MODELS for m in models):
            raise ValueError("models: one or more of " + ", ".join(meter.MODELS))
        if not self._on():
            raise ValueError("the amp is not on, or the reader has not seen its screens yet")
        ms = max(SHOW_MS[0], min(SHOW_MS[1], ms))
        if self.demo is not None:
            self._stop_meters()
        self._meters(models, ms, meter.Sim())
        self.last_demo = None
        return {"models": models, "ms": ms}

    async def _demo_step(self, now):
        """The meters, one update every other gap (~52 ms, ~19 a second; the levels come ~21 times a second).

        The work is the timer's (_fire): it breaks into whichever task is running at its next instruction, so the
        other tasks' turns can't make it late. This task starts it, and gives the display back if a read-back was
        wrong."""
        d = self.demo
        st = d["st"]
        if st == "bad":
            self.demo = None
            self._event({"e": "glass", "demo": "read back wrong"})
            return await self._give_back("read back wrong")
        if st == "armed" or self._over(d):
            return
        self._arm(1)                    # the first time, or again after a search that found no gap

    def _arm(self, ms):
        self.demo["st"] = "armed"
        if self._timer is None:
            self._timer = machine.Timer()
        self._timer.init(mode=machine.Timer.ONE_SHOT, period=ms, callback=self._fire)

    def _disarm(self):
        if self._timer is not None:
            self._timer.deinit()

    def _fire(self, _timer=None):
        """The meters' timer (a soft one: between two instructions of whatever runs). The next packet in the next gap,
        read back once out, then the update after it drawn and the timer set for the gap after next.

        NOTHING here, or in anything it calls, may touch the file system: no import statement, no open(), no os
        call. MicroPython runs this in the middle of the program's file operations too (after every block of flash
        read or written), and an `import time` alone (it looks for time.py and time.mpy on the flash, every time)
        leaves "time.mpy" where the interrupted operation keeps its path. Until 2026-12-22 writer._send() had that
        statement: the settings were saved as a file named time.mpy and the Pico was lost (flash.py tells it all).
        tools/test_timers.py checks every function this one reaches."""
        d = self.demo
        if d is None or d["st"] != "armed":
            return
        if self._over(d):
            d["st"] = None
            return
        if not d["queue"]:
            d["queue"] = self._demo_draw(d)
        if not d["queue"]:              # nothing changed on the display: look again a screen later
            self._timer.init(mode=self._timer.ONE_SHOT, period=26, callback=self._fire)
            return
        frames, prepared = d["queue"][0]
        t0 = time.ticks_us()
        before = self.gap_ms
        if not self._gap_send(frames, prepared, METERS_FIND_US):
            d["st"] = "no gap"          # the task sets the timer again
            return
        d["wait_us"] += time.ticks_diff(time.ticks_us(), t0)
        if before is not None:
            iv = d.setdefault("iv", {})
            k = str((time.ticks_diff(self.gap_ms, before) + 13) // 26 * 26)
            iv[k] = iv.get(k, 0) + 1
        time.sleep_us(sum(len(f) * BYTE_US + 40 for f in frames) + 150)       # the frames out
        ok = self._checked(frames)
        d["packets"] += 1
        d["queue"].pop(0)
        if not ok:
            d["st"] = "bad"
            return
        self.sent = [None, None]
        if not d["queue"]:
            d["queue"] = self._demo_draw(d)
        since = time.ticks_diff(time.ticks_ms(), self.gap_ms)
        self._timer.init(mode=self._timer.ONE_SHOT, period=max(1, SEARCH_AT_MS - since), callback=self._fire)

    def _demo_draw(self, d):
        """The packets of the meters' next update: the model's characters when it starts, else the text if it
        changed (none if not)."""
        t1 = time.ticks_us()
        elapsed = time.ticks_diff(time.ticks_ms(), d["start"])
        model = d["models"][0] if d["ms"] is None else d["models"][min(len(d["models"]) - 1, elapsed // d["ms"])]
        if model != d["model"]:
            d["model"], d["last"] = model, None
            out = meter.glyph_packets(model)
        else:
            d["sim"].step(elapsed)
            codes = meter.RENDER[model](d["sim"])
            d["updates"] += 1
            out = []
            if codes != d["last"]:
                out, d["last"] = [meter.text_packet(codes)], codes
        out = [(p, self.w.prepare(p)) for p in out]
        d["draw_us"] += time.ticks_diff(time.ticks_us(), t1)
        return out

    def show_raw(self, text, ms):
        """A test of the tube's commands (POST /writer?raw=): frames in hex, comma-separated."""
        import binascii
        from writer import GAP_MS, RAW_MAX, raw_frame, send_ms
        frames = [raw_frame(binascii.unhexlify(part.strip())) for part in text.split(",") if part.strip()]
        if not 1 <= len(frames) <= RAW_MAX:
            raise ValueError("1 to %d frames" % RAW_MAX)
        if any(send_ms([f]) > GAP_MS for f in frames):
            raise ValueError("a frame longer than fits between two screens (%d ms)" % GAP_MS)
        if not self._on():
            raise ValueError("the amp is not on, or the reader has not seen its screens yet")
        ms = max(SHOW_MS[0], min(SHOW_MS[1], ms))
        self.raw = [frames, time.ticks_add(time.ticks_ms(), ms), 0]
        return {"frames": [binascii.hexlify(f).decode() for f in frames], "ms": ms}

    async def brightness(self, level):
        """DIM's frame with this level (writer.brightness_frame)."""
        from writer import brightness_frame
        f = brightness_frame(level)
        if not self._on():
            raise ValueError("the amp is not on, or the reader has not seen its screens yet")
        async with self.lock:
            if self.taken:
                ok = await self._send_checked([f])
            elif self.pending:
                raise ValueError("busy")
            else:
                if not await self._take(BRIEF_MS):
                    return {"level": level, "read_back_ok": None, "error": "no gap between screens"}
                ok = await self._send_checked([f])
                await self._give_back("brightness set")
        if ok and self.screen is not None:
            self.screen.brightness = BRIGHTNESS_LEVELS.get(level, "custom")
            if self.on_change:
                self.on_change()
        return {"level": level, "read_back_ok": ok}

    def state(self):
        return {"s": self.s.value(), "taken": self.taken, "pending": self.pending, "mirror": self.mirror,
                "stopped": self.stopped, "sent": self.sent, "vu": self.vu,
                "levels": self.levels.status(time.ticks_ms()) if self.levels is not None else None, "last_demo": getattr(self, "last_demo", None), "names": self.names, "welcome": self.welcome,
                "stylus": self.stylus.status(time.ticks_ms()) if self.stylus is not None else None,
                "turntables": self.turntables,
                "counts": self.counts}

    async def handle(self, req, writer):
        from web import discard, reply_json
        await discard(req)
        q = req.query
        if req.method == "GET":
            return await reply_json(writer, self.state())
        if req.method != "POST":
            return await reply_json(writer, {"error": "GET or POST"}, "405 Method Not Allowed")
        try:
            if "bright" in q:
                return await reply_json(writer, await self.brightness(int(q["bright"], 0)))
            if "demo" in q:
                return await reply_json(writer, self.demo_start(q["demo"], int(q.get("ms", 8000))))
            if "raw" in q:
                return await reply_json(writer, self.show_raw(q["raw"], int(q.get("ms", 5000))))
            if q.get("show") == "1":
                return await reply_json(writer, await self.show([q.get("l1", ""), q.get("l2", "")],
                                                                int(q.get("ms", 3000))))
            if q.get("mirror") in ("0", "1"):
                self.mirror = q["mirror"] == "1"
                return await reply_json(writer, self.state())
            if q.get("dry") == "1":
                async with self.lock:
                    if self.taken or self.pending or self.s.value():
                        raise ValueError("the display is the Pico's now: a dry run only while it is the amp's")
                    shown = self.screen.lines if self.screen else ["", ""]
                    return await reply_json(writer, await self.w.dry_run([q.get("l1", shown[0]),
                                                                          q.get("l2", shown[1])]))
        except ValueError as e:
            return await reply_json(writer, {"error": str(e)}, "409 Conflict")
        await reply_json(writer, {"error": "show=1, bright=, mirror= or dry=1"}, "400 Bad Request")
