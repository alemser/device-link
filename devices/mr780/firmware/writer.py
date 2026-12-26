"""The display writer: makes the frames the main board sends to the VFD, with the main board's own timing, on the
interposer's writer pins, and reads them back from those same pins. glass.py decides when the display gets them.

  GP7  data          -> U1's I1 for line 1
  GP8  clock         -> U1's I1 for line 2
  GP9  chip select   -> U1's I1 for line 3

U1 (74HCT157) passes its I1 inputs to the display only while its S input (GP10) is high; glass.py's keeper owns S.
Between frames the three pins rest as the main board's lines rest between screens (chip select and clock 1, data 0),
so S can switch with no edge reaching the display.

SAFETY: the three pins are the Pin objects hold.py made (outputs since the first second, RP2350 erratum E9); they
are never released to inputs.

The timing, measured on the main board's frames (captures/on-idle-2026-11-23, 2 MHz; docs/protocol.md):
chip select falls 13 µs before the first clock fall; clock low 14 µs, high 6 µs; the data changes in the middle of
the low and is read on the rising edge, LSB first; 19 µs high between bytes (a byte every 173 µs); chip select
rises about 6.5 µs after the last rising edge; 12 to 14 µs high between the two lines of a screen.
"""

import time

from clocked_bus import Framer
from screen import BRIGHTNESS_COMMAND, BRIGHTNESS_LEVELS, COLUMNS, FRAME_BYTES, LINE_COMMANDS

SM_ID = 1                       # PIO0, state machine 1 (the IR sender has PIO0's 0)
BACK_SM_ID = 8                  # PIO2, state machine 0: the reader of the writer's own pins
BACK_RING_BITS = 9              # 2^9 bytes = 128 words; a dry run is two frames, 38 words with their markers
BYTE_US = 173
BUSY_MAX_MS = 2000              # no send lasts this long (sending())
SIO_GPIO_IN = 0xD0000004        # RP2350: every pin's input level, one bit each
CS_MAIN_BIT = 1 << 4            # GP4: the main board's chip select, as the display reader sees it (line 3)
QUIET_US = 300                  # chip select high this long after a rise: the gap after a screen (13 µs inside one)
FIND_GAP_US = 80_000            # three screens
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


# What a test may send as it is (glass.py, POST /writer?raw=): a line's characters (any code, 0 to 255) and the
# custom characters, 0x20 and 0xA0 with their address in the low bits (the OKI ML9203/ML9204 command table,
# docs/history/fault-finding-2026-12.md; inferred). Never the brightness, standby, digit count or any other command.
RAW_COMMANDS = (0x10, 0x90, 0x20, 0xA0)
RAW_MAX = 8
GAP_MS = 17                     # what fits in one gap after a screen (19.8 ms, less the wait and a margin)


def raw_frame(data):
    """`data` as a frame for the tube, if its command is one a test may send; else ValueError."""
    data = bytes(data)
    if not 2 <= len(data) <= FRAME_BYTES:
        raise ValueError("a frame is 2 to %d bytes" % FRAME_BYTES)
    if data[0] & 0xF0 not in RAW_COMMANDS:
        raise ValueError("only a line's characters (0x10, 0x90) or custom characters (0x20, 0xA0)")
    return data


def words(frames):
    """What the PIO takes for these frames: for each, its number of bytes less one, then its bytes."""
    out = []
    for f in frames:
        out.append(len(f) - 1)
        out.extend(f)
    return out


def find_gap(read_cs, ticks_us, ticks_diff, limit_us=FIND_GAP_US):
    """Waits for the main board's chip select to RISE and stay high QUIET_US: then the gap after a screen has started
    (a screen every ~26 ms). read_cs must be quick: at ~6 ms a read (imports inside it) whole screens went unseen. True, or False after limit_us (the bus at rest, in standby or tuning: no screen to time against).
    Called with interrupts ON: the wait may be a whole screen, and with them off for it the Wi-Fi starved.
    A chip select already high when the wait starts doesn't count: the gap may be about to end."""
    start = ticks_us()
    seen_low, high_since = False, None
    while True:
        now = ticks_us()
        if ticks_diff(now, start) > limit_us:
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
    def __init__(self, screen=None):
        import rp2
        from array import array
        import hold
        from clocked_bus import _program as bus_program
        from pio_ring import PioRing, PIO_BASE, TXF0, DREQ_PIO_TX0
        data, clock, select = hold.held[0], hold.held[1], hold.held[2]
        self.screen = screen            # screen.Screen: what the amp shows, the default text of a dry run
        self._busy_until = None         # ticks_ms when the frames being sent are out
        self.sm = rp2.StateMachine(SM_ID, _program(), freq=1_000_000, out_base=data, set_base=clock)
        self._rest(True)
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

    def sending(self):
        # Not just "> 0": a time left standing for 6.2 days comes out as still to come (ticks_diff wraps), and the
        # display, once taken, was sent nothing. No send lasts BUSY_MAX_MS.
        if self._busy_until is not None and 0 < time.ticks_diff(self._busy_until, time.ticks_ms()) <= BUSY_MAX_MS:
            return True
        self._busy_until = None
        return False

    def drain(self):
        """Forgets what the read-back holds, before a send that will be checked."""
        for _ in self.back.read():
            pass

    def prepare(self, frames):
        """The frames' words for the PIO, made ahead of the gap (_send takes them)."""
        return self._array("I", words(frames))

    def _send(self, frames, prepared=None):
        # Runs in the meters' timer (glass._fire): no import here, nor in anything it calls. An import statement
        # looks on the flash every time it runs, and from a timer that renames whatever file the program was
        # writing (flash.py; the settings saved as "time.mpy", 2026-12-22). tools/test_timers.py checks it.
        self._busy_until = time.ticks_add(time.ticks_ms(), send_ms(frames))
        self._words = prepared if prepared is not None else self._array("I", words(frames))
        self.dma.config(read=self._words, write=self._fifo, count=len(self._words), ctrl=self._ctrl, trigger=True)

    def _read_back(self):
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
        """Sends the two lines on the writer pins and compares what the pins carried. Only while S is at 0 (glass.py
        checks): then nothing reaches the display."""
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
            self._rest(True)
            self.busy = False
        self.runs += 1
        ok = got == frames
        self.passed += ok
        self.last = {"ok": ok, "lines": list(lines), "sent": [f.hex() for f in frames],
                     "read_back": [f.hex() for f in got]}
        return self.last
