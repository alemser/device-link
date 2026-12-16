"""VU meter on the amp's display: the L and R channels, with the peak mark, in five layouts.

Frames come over UDP from the board running sp103-vu-relay, found by itself (source.py). The Pico subscribes every 2 s ("SUB1"); each frame is 12 bytes:

    "VU" 0x01 flags  float32 L  float32 R      (RMS 0..1; flags: bit 0 = music playing)

Layouts (names.py "layout"), each with its own 8 custom characters (Vu.glyphs):

- "bars": line 1 = L, line 2 = R; 5 pixel columns per cell (75 steps), ticks at -30, -20, -10, -6 and -3 dB.
- "deck": like "bars", with two segments per cell (30 steps); the last 3 cells are taller, for the red zone.
- "scale": L and R share line 1 (top and bottom half of each cell; 32 steps); line 2 is the ruler in dB.
- "kx393": L and R share line 1, one segment per cell on the deck's scale (-30 to +8 dB, 0 at KX_ZERO below the
  top); line 2 is the ruler.
- "history": 16 upright columns of up to 6 segments, both lines tall: the level of the last 3 s, the newest on the
  right (one column per HISTORY_MS, the louder channel's loudest frame in it). Not a spectrum: the board sends
  levels, not frequencies.

The top of the scale sits AUTO_HEADROOM dB above the loudest frame (it rises at once and falls at AUTO_FALL_DB_S);
the floor AUTO_SPAN dB below it. The manual scale ("auto": False) is kept for the tests. A full bar empties in
FALL_S; the peak holds 1 s; above -1 dBFS the clip lights for 1 s.
"""

import math
import socket
import struct
import time

import udp
from source import Source

PORT = 7091
SUBSCRIBE = b"SUB1"
SUBSCRIBE_MS = 2000             # the relay forgets the subscription after 6 s
STALE_MS = 1000                 # no frame for 1 s: back to the amp screen
FALL_S = 0.5                    # a full bar empties in 0.5 s (proportional to the scale)
PEAK_HOLD_MS = 1000
PEAK_FALL_S = 1.0
# Music varies little from one frame to the next: with 20 dB and 5 dB of headroom the bar stays between half and
# 3/4 and moves; with 30 dB and 3 dB it sat still near the end.
AUTO_SPAN = 20                  # automatic scale: floor to top
AUTO_HEADROOM = 5               # the top sits 5 dB above the loudest frame
AUTO_FALL_DB_S = 1              # and falls 1 dB/s with music (from -3 to -27 in 24 s)
AUTO_TOP = (-40, 0)             # limits of the automatic top
CLIP_DB = -1
CLIP_MS = 1000
STEPS = 75                      # 15 cells x 5 pixel columns
TICKS_DB = (-30, -20, -10, -6, -3)   # below the top
SILENT_DB = -100.0
FLAG_PROGRAMME = 1
LAYOUTS = ("bars", "deck", "scale", "kx393", "history")


def _rows(bits, rows):
    return bytes([bits if r in rows else 0 for r in range(8)])


_BAR = (1, 2, 3, 4, 5, 6)       # the bar leaves the top and bottom pixel rows free
GLYPHS = b"".join((
    _rows(0x10, _BAR),          # 0: 1 column
    _rows(0x18, _BAR),          # 1: 2 columns
    _rows(0x1C, _BAR),          # 2: 3 columns
    _rows(0x1E, _BAR),          # 3: 4 columns
    _rows(0x1F, _BAR),          # 4: full cell
    _rows(0x04, range(8)),      # 5: peak mark, taller than the bar
    _rows(0x04, (7,)),          # 6: scale tick, at the bottom of the empty bar
    _rows(0x1F, range(8)),      # 7: clip, in the last cell
))
FULL, PEAK, TICK, CLIP = 4, 5, 6, 7

DECK_GLYPHS = b"".join((
    _rows(0x18, _BAR),          # 0: left segment
    _rows(0x1B, _BAR),          # 1: both segments
    _rows(0x03, _BAR),          # 2: the right one (lone peak)
    _rows(0x18, range(8)),      # 3..5: the same in the hot zone, taller
    _rows(0x1B, range(8)),
    _rows(0x03, range(8)),
    _rows(0x04, (7,)),          # 6: scale tick
    bytes(8),                   # 7: unused
))
DECK_HOT, DECK_TICK = 12, 6     # from cell 12 on: hot zone

# Printed scale: each channel in a cell is 0 off, 1 the left segment, 2 both; the pair (l, r) is code 3 * l + r - 1.
_HALF = (0, 0x18, 0x1B)
SCALE_GLYPHS = b"".join(
    bytes([_HALF[l] if y < 3 else _HALF[r] if 4 <= y < 7 else 0 for y in range(8)])
    for l in range(3) for r in range(3) if l or r)
# In priority order: a mark that does not fit without touching another is left out.
SCALE_MARKS = ((0, "0"), (-20, "20"), (-10, "10"), (-30, "30"), (-6, "6"), (-3, "3"))
BLOCK = chr(255)                # full block from the HD44780 ROM

# KX-393: the steps of the deck's scale, in dB from its 0 (one per cell).
KX_DB = (-30, -25, -20, -17, -14, -12, -10, -8, -6, -4, -2, 0, 2, 4, 6, 8)
KX_ZERO = -10                   # the deck's 0, below the top: the loudest passages reach +4
KX_RULER = "30 17 10 4 0 4 8"   # each number starts under its segment


def _kx(left, right, hot):
    """One KX-393 segment: L on the top rows, R on the bottom ones; the hot one is taller."""
    rows_l, rows_r = ((0, 1, 2), (5, 6, 7)) if hot else ((1, 2), (5, 6))
    return bytes([0x1E if (left and y in rows_l) or (right and y in rows_r) else 0 for y in range(8)])


# Code = 3 if hot + 0 L only, 1 R only, 2 both; 6 and 7 unused.
KX_GLYPHS = b"".join(_kx(l, r, hot) for hot in (0, 1) for l, r in ((1, 0), (0, 1), (1, 1))) + bytes(16)


# Level history: a column is two cells, three segments each (two pixel rows lit, one dark); codes 0..2 = 1..3 segments.
HISTORY_GLYPHS = b"".join(_rows(0x1F, rows) for rows in ((6, 7), (3, 4, 6, 7), (0, 1, 3, 4, 6, 7))) + bytes(40)
HISTORY_STEPS = 6               # segments in a full column
HISTORY_MS = 200                # one column; the liquid crystal takes 100 to 200 ms to change


def db(rms):
    return 20 * math.log10(rms) if rms > 1e-5 else SILENT_DB


class Meter:
    """One channel: level with slow fall, peak hold and clip."""

    def __init__(self):
        self.level = SILENT_DB
        self.peak = SILENT_DB
        self.hold_until = 0
        self.clip_until = 0
        self.clip = False

    def feed(self, value_db, dt_ms, now, span):
        if value_db >= self.level:
            self.level = value_db
        else:
            self.level = max(value_db, self.level - span / FALL_S * dt_ms / 1000)
        if self.level >= self.peak:
            self.peak = self.level
            self.hold_until = time.ticks_add(now, PEAK_HOLD_MS)
        elif time.ticks_diff(now, self.hold_until) > 0:
            self.peak = max(self.level, self.peak - span / PEAK_FALL_S * dt_ms / 1000)
        if value_db > CLIP_DB:
            self.clip_until = time.ticks_add(now, CLIP_MS)
        self.clip = time.ticks_diff(self.clip_until, now) > 0


class Vu:
    def __init__(self, source=None):
        self.source = source or Source()     # where the frames come from, found by itself (source.py)
        self.on = False
        self.auto = True
        self.floor = -40
        self.top = 0
        self.sock = None
        self._poll = None
        self.last_sub = None
        self.last_frame = None
        self.programme = False
        self.frames = 0
        self.error = None               # proxy.py turns the VU off if it raises an error
        self.L = Meter()
        self.R = Meter()
        self.layout = "bars"
        self.glyphs = GLYPHS
        self._ticks = ()
        self._ruler = " " * 16
        self._history = bytearray(16)   # segments lit in each column, the newest last
        self._column_at = None          # when the newest column began

    def configure(self, cfg):
        """cfg = names.json "vu": {"on", "auto", "layout"} (+ "floor" and "top" without "auto")."""
        self.on = cfg["on"]
        self.layout = cfg["layout"]
        self.glyphs = {"bars": GLYPHS, "deck": DECK_GLYPHS, "scale": SCALE_GLYPHS,
                       "kx393": KX_GLYPHS, "history": HISTORY_GLYPHS}[self.layout]
        self._history = bytearray(16)
        self._column_at = None
        self.error = None
        self.auto = cfg["auto"]
        if self.auto:
            # The top starts low: the first frame with music moves it into place.
            self.top = AUTO_TOP[0]
            self.floor = self.top - AUTO_SPAN
        else:
            self.floor = cfg["floor"]
            self.top = cfg["top"]
        # The ticks and the ruler sit at fixed distances from the top, so their cells never change.
        per_cell = 2 if self.layout == "deck" else 5
        steps = 15 * per_cell
        self._ticks = tuple(c for c in ((self._px(self.top + d, steps) - 1) // per_cell
                                        for d in TICKS_DB if self.top + d > self.floor) if c >= 0)
        span = self.top - self.floor
        ruler = [" "] * 18              # with one empty slot on each side
        for d, text in SCALE_MARKS:
            if d < -span:
                continue
            col = 1 + min(16 - len(text), int((d + span) * 15 / span + 0.5))
            if all(c == " " for c in ruler[col - 1:col + len(text) + 1]):
                ruler[col:col + len(text)] = list(text)   # MicroPython only accepts a list here
        self._ruler = "".join(ruler[1:17])
        if not self.on:
            self.close()
        self.last_sub = None            # subscribe right away

    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None
            self._poll = None
        self.last_frame = None

    def _px(self, value_db, steps=STEPS):
        x = round((value_db - self.floor) * steps / (self.top - self.floor))
        return 0 if x < 0 else steps if x > steps else x

    def poll(self, now):
        """Request and read frames (without waiting). True if a new frame arrived."""
        if not self.on:
            return False
        if self.sock is None:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setblocking(False)
            self._poll = udp.poller(self.sock)
            try:                        # the request goes to the whole network until a source answers
                self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            except Exception:
                pass                    # a port without the option sends broadcasts anyway
        if self.last_sub is None or time.ticks_diff(now, self.last_sub) >= SUBSCRIBE_MS:
            self.last_sub = now
            try:
                self.sock.sendto(SUBSCRIBE, self.source.target(now))
            except OSError:
                pass                    # no Wi-Fi yet: try again in 2 s
        new = False
        while udp.ready(self._poll):
            try:
                data, sender = self.sock.recvfrom(32)
            except OSError:
                break                   # nothing in the queue
            if len(data) != 12 or data[:3] != b"VU\x01" or not self.source.heard(sender[0], now):
                continue                # not a frame, or another board's
            _, _, flags, left, right = struct.unpack("<2sBBff", data)
            dt = 46 if self.last_frame is None else \
                min(200, max(10, time.ticks_diff(now, self.last_frame)))
            self.programme = bool(flags & FLAG_PROGRAMME)
            l_db, r_db = db(left), db(right)
            if self.auto and self.programme:
                self._follow(max(l_db, r_db), dt)
            span = self.top - self.floor
            self.L.feed(l_db, dt, now, span)
            self.R.feed(r_db, dt, now, span)
            if self.layout == "history":
                self._record(max(l_db, r_db), now)
            self.last_frame = now
            self.frames += 1
            new = True
        return new

    def _record(self, value_db, now):
        """Level history: the newest column holds the loudest frame of its HISTORY_MS; then the columns move left."""
        lit = HISTORY_STEPS if value_db > CLIP_DB else self._px(value_db, HISTORY_STEPS)
        h = self._history
        if self._column_at is None or time.ticks_diff(now, self._column_at) >= HISTORY_MS:
            self._column_at = now
            for c in range(15):
                h[c] = h[c + 1]
            h[15] = lit                 # the new column starts at this frame, not empty: no blink on the right
        elif lit > h[15]:
            h[15] = lit

    def _follow(self, value_db, dt_ms):
        """Automatic scale: the top rises at once to frame + headroom and falls slowly."""
        want = value_db + AUTO_HEADROOM
        top = want if want > self.top else max(want, self.top - AUTO_FALL_DB_S * dt_ms / 1000)
        self.top = min(AUTO_TOP[1], max(AUTO_TOP[0], top))
        self.floor = self.top - AUTO_SPAN

    def active(self, now):
        return self.on and self.programme and self.last_frame is not None \
            and time.ticks_diff(now, self.last_frame) < STALE_MS

    def _bars(self, label, m):
        lv, pk = self._px(m.level), self._px(m.peak)
        peak_cell = (pk - 1) // 5 if pk > lv else -1
        out = [label]
        for c in range(15):
            filled = lv - 5 * c
            if c == 14 and m.clip:
                out.append(chr(CLIP))
            elif filled >= 5:
                out.append(chr(FULL))
            elif filled > 0:
                out.append(chr(filled - 1))
            elif c == peak_cell:
                out.append(chr(PEAK))
            elif c in self._ticks:
                out.append(chr(TICK))
            else:
                out.append(" ")
        return "".join(out)

    def _deck(self, label, m):
        lv, pk = self._px(m.level, 30), self._px(m.peak, 30)
        if pk <= lv:
            pk = 0
        out = [label]
        for c in range(15):
            a = lv >= 2 * c + 1 or pk == 2 * c + 1 or (c == 14 and m.clip)
            b = lv >= 2 * c + 2 or pk == 2 * c + 2 or (c == 14 and m.clip)
            hot = 3 if c >= DECK_HOT else 0
            if a or b:
                out.append(chr(hot + (1 if a and b else 0 if a else 2)))
            else:
                out.append(chr(DECK_TICK) if c in self._ticks else " ")
        return "".join(out)

    @staticmethod
    def _half(lv, pk, c):
        """State of one channel in cell c of the printed scale (0, 1 or 2)."""
        s = lv - 2 * c
        s = 0 if s < 0 else 2 if s > 2 else s
        if s or pk <= lv or (pk - 1) // 2 != c:
            return s
        return 1 if pk % 2 else 2       # lone peak: only the right one has no character

    def _scale(self):
        l, r = self._px(self.L.level, 32), self._px(self.R.level, 32)
        pl, pr = self._px(self.L.peak, 32), self._px(self.R.peak, 32)
        out = []
        for c in range(16):
            a, b = self._half(l, pl, c), self._half(r, pr, c)
            out.append(chr(3 * a + b - 1) if a or b else " ")
        ruler = self._ruler
        if self.L.clip or self.R.clip:
            ruler = ruler[:15] + BLOCK
        return "".join(out), ruler

    def _kx_lit(self, m):
        """The lit segments of one channel on the KX-393: the bar, the lone peak and the clip."""
        zero = self.top + KX_ZERO
        lv = sum(1 for d in KX_DB if m.level >= zero + d)
        pk = sum(1 for d in KX_DB if m.peak >= zero + d)
        last = len(KX_DB) - 1
        return [i < lv or (pk > lv and i == pk - 1) or (i == last and m.clip) for i in range(last + 1)]

    def _kx393(self):
        l, r = self._kx_lit(self.L), self._kx_lit(self.R)
        out = []
        for i, d in enumerate(KX_DB):
            if l[i] or r[i]:
                out.append(chr((3 if d > 0 else 0) + (2 if l[i] and r[i] else 1 if r[i] else 0)))
            else:
                out.append(" ")
        return "".join(out), KX_RULER

    def _history_lines(self):
        """Line 1 holds each column's segments 4 to 6, line 2 its segments 1 to 3."""
        top, bottom = [], []
        for n in self._history:
            top.append(chr(n - 4) if n > 3 else " ")
            bottom.append(chr(min(n, 3) - 1) if n else " ")
        return "".join(top), "".join(bottom)

    def lines(self):
        if self.layout == "history":
            return self._history_lines()
        if self.layout == "scale":
            return self._scale()
        if self.layout == "kx393":
            return self._kx393()
        row = self._deck if self.layout == "deck" else self._bars
        return row("L", self.L), row("R", self.R)

    def status(self, now):
        age = None if self.last_frame is None else time.ticks_diff(now, self.last_frame)
        return {"on": self.on, "auto": self.auto, "layout": self.layout, "floor": round(self.floor), "top": round(self.top),
                "frames": self.frames, "last_frame_ms": age,
                "music": self.programme, "showing": self.active(now), "error": self.error}
