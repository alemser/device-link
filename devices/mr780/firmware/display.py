"""Listens to the MR 780's VFD bus (clocked_bus.py, never driving it) and keeps screen.Screen up to date.

Through the interposer the Pico sits on the flat's lines 1-3: GP2 = data, GP3 = clock, GP4 = chip select
(docs/interposer.md, "The order of lines 1-3"; the seven wires it replaced had chip select on GP2 and data on GP4).
The display's logic is 5 V.

SAFETY: GP2..GP4 are inputs, always, with no pull resistors. Nothing on the display is ever written.
"""

from clocked_bus import Framer, Sniffer
from screen import FRAME_BYTES, LINE_COMMANDS, Screen

SM_ID = 5                       # PIO1, state machine 1: the IR sender has PIO0, capture.py PIO1's 0
RING_BITS = 12                  # 2^12 bytes = 1024 words; a screen is 38 words every ~26 ms, so ~0.7 s of bus
POLL_MS = 50                    # chosen: ~73 words a poll, a tenth of the ring


class Display:
    """The sniffer, the framer and the screen. on_change() is called after a poll that changed the display's text."""

    def __init__(self, on_change):
        self.screen = Screen()
        self.framer = Framer(FRAME_BYTES)   # a line closes on its last byte, not 20 ms to 1 s later at the next one
        self.sniffer = Sniffer(SM_ID, RING_BITS, cs=2, data=0)
        self.on_change = on_change
        self.on_frame = None            # glass.py: every frame, to pass on what the display must still get
        self.on_line_again = None       # glass.py: a line frame the same as the last one of its line
        self.last = {}                  # the command byte -> that line's last frame

    def _feed(self, word, now_ms):
        frame = self.framer.feed(word)
        if frame is None:
            return False
        # The amp sends both lines every ~26 ms, nearly always unchanged. Reading the text out of each frame again
        # took about a third of the Pico (2026-12-22); a frame the same as its line's last is only counted.
        cmd = frame[0]
        if self.last.get(cmd) == frame:
            self.screen.frames += 1
            if self.on_line_again:
                self.on_line_again()
            return False
        if self.on_frame:
            self.on_frame(frame)
        changed = self.screen.apply(frame)
        if cmd in LINE_COMMANDS and len(frame) == FRAME_BYTES and frame[1] == 0:
            self.last[cmd] = bytes(frame)
        return changed

    async def task(self):
        await self.sniffer.follow(self._feed, self.on_change, POLL_MS)

    async def handle(self, req, writer):
        """GET /display: the reader's view (screen.Screen.debug), outside the contract."""
        from web import reply_json, not_found
        if req.method != "GET" or req.path != "/display":
            return await not_found(writer)
        await reply_json(writer, self.screen.debug())
