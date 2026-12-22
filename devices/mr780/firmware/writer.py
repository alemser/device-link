"""The display writer: makes the frames the main board sends to the VFD, with the main board's own timing, on the
interposer's writer pins, reads them back from those same pins, and (show) gives them to the display for a while.

  GP7  data          -> U1's I1 for line 1
  GP8  clock         -> U1's I1 for line 2
  GP9  chip select   -> U1's I1 for line 3

U1 (74HCT157) passes its I1 inputs to the display only while its S input (GP10) is high. A dry run never touches
S. A show (docs/interposer.md, "Firmware requirements"):

  1. only with the amp on, past the warm-up, and the reader seeing screens (requirement 4);
  2. the writer's pins go to the bus's rest first (chip select and clock 1, data 0), the same levels the main board's
     lines have between screens, so the switch itself gives the display no edge;
  3. S goes high only in the ~19.8 ms gap after a screen: QUIET_US after the main board's chip select has risen
     (requirement 2), interrupts off for that wait only (FIND_GAP_US at most);
  4. the two frames are sent and read back; a mismatch ends the show at once;
  5. S goes back to 0 in the same kind of gap; the main board's next screen restores its own text within 26 ms;
  6. a one-shot timer puts S back to 0 GUARD_MS after the show should have ended, and the watchdog resets a hung
     Pico (requirement 3).

While S is high the main board's frames reach nothing: a DIM press or a volume change in that time is not shown
until S is back (requirement 9 is not written: shows are short).

SAFETY: the three pins are the Pin objects hold.py made (outputs since the first second, RP2350 erratum E9); they
are never released to inputs. Outside a dry run they rest at 0.

The timing, measured on the main board's frames (captures/on-idle-2026-11-23, 2 MHz; docs/protocol.md):
chip select falls 13 µs before the first clock fall; clock low 14 µs, high 6 µs; the data changes in the middle of
the low and is read on the rising edge, LSB first; 19 µs high between bytes (a byte every 173 µs); chip select
rises about 6.5 µs after the last rising edge; 12 to 14 µs high between the two lines of a screen.
"""

from screen import BRIGHTNESS_COMMAND, BRIGHTNESS_LEVELS, COLUMNS, FRAME_BYTES, LINE_COMMANDS

SM_ID = 1                       # PIO0, state machine 1 (the IR sender has PIO0's 0)
BACK_SM_ID = 8                  # PIO2, state machine 0: the reader of the writer's own pins
BACK_RING_BITS = 9              # 2^9 bytes = 128 words; a dry run is two frames, 38 words with their markers
BYTE_US = 173
SIO_GPIO_IN = 0xD0000004        # RP2350: every pin's input level, one bit each
CS_MAIN_BIT = 1 << 4            # GP4: the main board's chip select, as the display reader sees it (line 3)
QUIET_US = 300                  # chip select high this long after a rise: the gap after a screen (13 µs inside one)
FIND_GAP_US = 80_000            # three screens
SHOW_MS = (500, 10_000)
GUARD_MS = 3000
COMMAND_OF = {line: command for command, line in LINE_COMMANDS.items()}


def frame(line, text):
    """The 18 bytes that write `text` (16 characters at most, padded with spaces) on line 0 or 1."""
    if len(text) > COLUMNS:
        raise ValueError("more than %d characters" % COLUMNS)
    text = text + " " * (COLUMNS - len(text))
    codes = [ord(c) for c in text]
    if any(not 32 <= c < 127 for c in codes):
        raise ValueError("only ASCII 32 to 126")
    codes.reverse()                     # the rightmost column first
    return bytes([COMMAND_OF[line], 0] + codes)


def words(frames):
    """What the PIO takes for these frames: for each, its number of bytes less one, then its bytes."""
    out = []
    for f in frames:
        out.append(len(f) - 1)
        out.extend(f)
    return out


def find_gap(read_cs, ticks_us, ticks_diff):
    """Waits for the main board's chip select to RISE and stay high QUIET_US: then the gap after a screen has at least
    19 ms left. True, or False after FIND_GAP_US (the bus at rest, in standby or tuning: no screen to time against).
    A chip select already high when the wait starts doesn't count: the gap may be about to end."""
    start = ticks_us()
    seen_low, high_since = False, None
    while True:
        now = ticks_us()
        if ticks_diff(now, start) > FIND_GAP_US:
            return False
        if read_cs():
            if not seen_low:
                continue
            if high_since is None:
                high_since = now
            elif ticks_diff(now, high_since) >= QUIET_US:
                return True
        else:
            seen_low, high_since = True, None


# DIM's cycle on this amp, from each level to the next (docs/protocol.md: low, medium, high, low...). A level of the
# Pico's own between them goes to high.
NEXT_LEVEL = {"low": 0x70, "medium": 0xFF, "high": 0x20}


def next_level(name):
    """The level DIM would set after `name` (None: not known since the Pico started; the amp starts at high)."""
    return NEXT_LEVEL.get(name or "high", 0xFF)


def brightness_frame(level):
    """DIM's frame: BRIGHTNESS_COMMAND and the level (docs/protocol.md)."""
    if not 1 <= level <= 255:
        raise ValueError("level 1 to 255")
    return bytes([BRIGHTNESS_COMMAND, level])


def send_ms(frames):
    """How long the frames take on the wire, rounded up."""
    return sum(len(f) * BYTE_US + 40 for f in frames) // 1000 + 2


def _program():
    import rp2

    # 1 MHz: one cycle = 1 µs. set pins: bit 0 = clock (GP8), bit 1 = chip select (GP9). out pin: data (GP7).
    @rp2.asm_pio(out_init=rp2.PIO.OUT_LOW, set_init=(rp2.PIO.OUT_LOW, rp2.PIO.OUT_LOW),
                 out_shiftdir=rp2.PIO.SHIFT_RIGHT)
    # The last instruction is the one before wrap(), and no jump goes past it: a jump to a label placed after the
    # last instruction runs whatever sits next in the PIO's memory (here the IR sender's program: it released
    # GP8 and GP9 on the first dry run, 2026-12-22).
    def _frames():
        wrap_target()
        pull(block)                 # the frame's number of bytes, less one
        mov(y, osr)
        set(pins, 1)[9]             # chip select falls; the clock stays high
        jmp("byte")
        label("gap")
        nop()[9]                    # the pause between bytes
        label("byte")
        pull(block)                 # one byte
        set(x, 7)
        label("bit")
        set(pins, 0)[6]             # clock falls
        out(pins, 1)[6]             # the data bit, in the middle of the low
        set(pins, 1)[4]             # clock rises: the display reads the bit
        jmp(x_dec, "bit")
        jmp(y_dec, "gap")
        set(pins, 3)                # chip select rises
        mov(pins, null)[9]          # the data rests at 0
        wrap()

    return _frames


class Writer:
    def __init__(self, screen=None, power=None, on_change=None):
        import rp2
        from array import array
        import hold
        from clocked_bus import _program as bus_program
        from pio_ring import PioRing, PIO_BASE, TXF0, DREQ_PIO_TX0
        data, clock, select = hold.held[0], hold.held[1], hold.held[2]
        self.screen = screen            # screen.Screen: what the amp shows, the default text of a dry run
        self.power = power              # power.Power: a show only with the amp on
        self.on_change = on_change      # the state changed (the brightness the Pico set)
        self.s = hold.held[3]           # GP10, U1's S: 0 = the display gets the main board
        self._guard = None
        self.shows = 0
        self.last_show = None
        self.sm = rp2.StateMachine(SM_ID, _program(), freq=1_000_000, out_base=data, set_base=clock)
        self._rest(False)
        self.sm.active(1)
        pio, sm = divmod(SM_ID, 4)
        self._fifo = PIO_BASE[pio] + TXF0 + 4 * sm
        self.dma = rp2.DMA()
        self._ctrl = self.dma.pack_ctrl(size=2, inc_read=True, inc_write=False, treq_sel=DREQ_PIO_TX0[pio] + sm)
        self._array = array
        self._words = None              # the DMA reads from here: it must outlive the send
        # The same reader as the display's, on the writer's own three pins: data lowest, chip select highest.
        self.back = PioRing(BACK_SM_ID, bus_program(2, 0), BACK_RING_BITS, in_base=data, jmp_pin=select)
        self.busy = False
        self.runs = 0
        self.passed = 0
        self.last = None

    def _rest(self, high):
        """The three pins at the bus's rest (clock and chip select at 1) or all at 0, and outputs in any case."""
        self.sm.exec("set(pins, %d)" % (3 if high else 0))
        self.sm.exec("mov(pins, null)")
        self.sm.exec("set(pindirs, 3)")
        self.sm.exec("mov(pindirs, invert(null))")

    def _send(self, frames):
        self._words = self._array("I", words(frames))
        self.dma.config(read=self._words, write=self._fifo, count=len(self._words), ctrl=self._ctrl, trigger=True)

    def _read_back(self):
        from clocked_bus import Framer
        framer, got = Framer(), []         # a frame ends at the next chip select fall or at the end of the read
        for w in self.back.read():
            f = framer.feed(w)
            if f is not None:
                got.append(bytes(f))
        last = framer.close()
        if last:
            got.append(bytes(last))
        return got

    async def dry_run(self, lines):
        """Sends the two lines on the writer pins with S left at 0 and compares what the pins carried."""
        import asyncio
        frames = [frame(i, text) for i, text in enumerate(lines)]
        self.busy = True
        try:
            self._rest(True)
            await asyncio.sleep_ms(2)
            for _ in self.back.read():  # what the pins' own rise and fall left behind
                pass
            self._send(frames)
            await asyncio.sleep_ms(send_ms(frames) + 5)
            got = self._read_back()
        finally:
            self._rest(False)
            self.busy = False
        self.runs += 1
        ok = got == frames
        self.passed += ok
        self.last = {"ok": ok, "lines": list(lines), "sent": [f.hex() for f in frames],
                     "read_back": [f.hex() for f in got]}
        return self.last

    def _may_show(self):
        """None, or why a show can't start now."""
        if self.busy:
            return "busy"
        if not self.power or self.power.state != "on":
            return "the amp is not on"
        scr = self.screen
        if scr is None or not scr.seen or scr.frames < 10:
            return "the reader has not seen the main board's screens yet"
        if scr.warmup_s is not None:
            return "the valves are warming up"
        return None

    def _switch(self, to):
        """S to `to` inside the gap after a screen. False when no gap came (S left as it was)."""
        import machine
        import time
        from machine import mem32
        irq = machine.disable_irq()
        try:
            if not find_gap(lambda: mem32[SIO_GPIO_IN] & CS_MAIN_BIT, time.ticks_us, time.ticks_diff):
                return False
            self.s.value(to)
            return True
        finally:
            machine.enable_irq(irq)

    def _arm_guard(self, ms):
        from machine import Timer
        self._guard = Timer(mode=Timer.ONE_SHOT, period=ms, callback=lambda t: self.s.value(0))

    def _disarm_guard(self):
        if self._guard is not None:
            self._guard.deinit()
            self._guard = None

    async def show(self, lines, ms):
        """Gives the display these two lines for `ms`, then gives it back to the main board."""
        frames = [frame(i, text) for i, text in enumerate(lines)]
        ms = max(SHOW_MS[0], min(SHOW_MS[1], ms))
        return await self._take(frames, ms, {"lines": list(lines), "ms": ms})

    async def brightness(self, level):
        """The display's brightness, as DIM sets it (0x20 low, 0x70 medium, 0xFF high, or any level between): one
        brightness frame, then the display goes straight back to the main board. It stays until DIM is pressed or
        the amp sends its own (at power-on)."""
        r = await self._take([brightness_frame(level)], 0, {"level": level})
        if r.get("switched") and r.get("read_back_ok") and self.screen is not None:
            self.screen.brightness = BRIGHTNESS_LEVELS.get(level, "custom")
            if self.on_change:
                self.on_change()
        return r

    async def _take(self, frames, ms, r):
        """The display for these frames and `ms` more, then back to the main board."""
        import asyncio
        import time
        why = self._may_show()
        if why:
            raise ValueError(why)
        self.busy = True
        r.update({"switched": False, "read_back_ok": None, "back": None})
        try:
            self._rest(True)
            await asyncio.sleep_ms(2)
            for _ in self.back.read():
                pass
            if not self._switch(1):
                r["error"] = "no gap between screens found: nothing switched"
                return r
            t0 = time.ticks_ms()
            r["switched"] = True
            self._arm_guard(ms + GUARD_MS)
            self._send(frames)
            await asyncio.sleep_ms(send_ms(frames) + 5)
            got = self._read_back()
            r["read_back_ok"] = got == frames
            if r["read_back_ok"]:
                await asyncio.sleep_ms(max(0, ms - time.ticks_diff(time.ticks_ms(), t0)))
            r["held_ms"] = time.ticks_diff(time.ticks_ms(), t0)
        finally:
            if self.s.value():
                for _ in range(5):
                    if self._switch(0):
                        r["back"] = "in a gap"
                        break
                    await asyncio.sleep_ms(20)
                else:
                    self.s.value(0)     # the bus stopped while shown (standby, tuning): no screen to cut into
                    r["back"] = "forced, the bus had stopped"
            self._disarm_guard()
            self._rest(False)
            self.busy = False
        self.shows += 1
        self.last_show = r
        return r

    async def handle(self, req, writer):
        """GET /writer: the state. POST /writer?dry=1[&l1=..&l2=..]: one dry run, by default with the two lines
        the amp is showing. POST /writer?show=1&l1=..&l2=..[&ms=3000]: the two lines on the display for ms.
        POST /writer?bright=0x70: the display's brightness."""
        from web import discard, reply_json
        await discard(req)
        if req.method == "POST":
            q = req.query
            if "bright" in q:
                try:
                    level = int(q["bright"], 0)
                    return await reply_json(writer, await self.brightness(level))
                except ValueError as e:
                    return await reply_json(writer, {"error": str(e)}, "409 Conflict")
            if q.get("show") == "1":
                try:
                    result = await self.show([q.get("l1", ""), q.get("l2", "")], int(q.get("ms", 3000)))
                except ValueError as e:
                    return await reply_json(writer, {"error": str(e)}, "409 Conflict")
                return await reply_json(writer, result)
            if q.get("dry") != "1":
                return await reply_json(writer, {"error": "dry=1 or show=1"}, "400 Bad Request")
            if self.busy:
                return await reply_json(writer, {"error": "busy"}, "409 Conflict")
            shown = self.screen.lines if self.screen else ["", ""]
            try:
                result = await self.dry_run([q.get("l1", shown[0]), q.get("l2", shown[1])])
            except ValueError as e:
                return await reply_json(writer, {"error": str(e)}, "400 Bad Request")
            return await reply_json(writer, result)
        if req.method != "GET":
            return await reply_json(writer, {"error": "GET or POST"}, "405 Method Not Allowed")
        await reply_json(writer, {"s": self.s.value(), "may_show": self._may_show() or "yes", "runs": self.runs,
                                  "passed": self.passed, "last": self.last, "shows": self.shows,
                                  "last_show": self.last_show})
