"""Meters drawn on the display with its custom characters: the levels of L and R, and the music in frequency bands.

THE TUBE (docs/protocol.md, "Custom characters"; measured 2026-12-22 with the owner's photos): each line has 8 custom
characters of its own, codes 0 to 7. A frame 0xA0 (line 1) or 0x20 (line 2), then the first character's number,
then 5 bytes per character, one per column from the left, bit 0 the top row, writes them; 3 characters fit in one
frame. Codes 8 and up are the tube's own symbols. A frame sent right after a custom-character write lost bits, so
glass.py sends each packet in its own gap between the amp's screens.

EACH MODEL HAS 8 FIXED CHARACTERS A LINE, written once when it starts; after that an update is only the two lines'
text, one packet in one gap: up to 38 a second. (Choosing the characters frame by frame cost a gap for each change:
3 updates a second on the Pico, 2026-12-22.) What fixed characters cost each model:

  a1  L on line 1, R on line 2: a bar 3 dots high, one dot a step (75); the peak a column, one cell a step; marks
      under the scale at -20, -10, -6, -3 and 0 dB
  a3  L and R share line 1 (top and bottom rows), half a cell a step (32); line 2 the scale in small digits
  b1  16 bands as columns over both lines, 14 dots high; the peak a dot in the cell above, when the bar is lower

The music is simulated (Sim) until levels come from the board that hears it.
"""

import math

CELLS, CELL_W = 16, 5
CG_COMMANDS = (0xA0, 0x20)      # custom characters: line 1, line 2
LINE_COMMANDS = (0x90, 0x10)    # a line's characters
PER_FRAME = 3                   # characters in one custom-character frame: 2 + 3 x 5 = 17 bytes
SPACE = 32
MODELS = ("a1", "a3", "b1")     # the owner's choice, 2026-12-22 (a fourth, b3, was dropped)

DB = (-40, -20, -10, -6, -3, 0, 3)
XS = (0, 20, 40, 55, 65, 75, 80)
MARKS_DB = (-20, -10, -6, -3, 0)

MINI = {"0": (7, 5, 5, 5, 7), "1": (2, 6, 2, 2, 7), "2": (7, 1, 7, 4, 7), "3": (7, 1, 3, 1, 7),
        "4": (5, 5, 7, 1, 1), "6": (7, 4, 7, 5, 7)}


def x_of(db):
    """Where `db` sits on an 80-column scale, opener near 0 dB, as on a needle meter."""
    if db <= DB[0]:
        return 0.0
    for i in range(1, len(DB)):
        if db <= DB[i]:
            return XS[i - 1] + (db - DB[i - 1]) / (DB[i] - DB[i - 1]) * (XS[i] - XS[i - 1])
    return 80.0


def _rows(*rows):
    m = 0
    for r in rows:
        m |= 1 << r
    return m


def _cell(cols):
    return bytes(cols)


# -- the characters --------------------------------------------------------------------------------------------------

_BAR = _rows(2, 3, 4)
A1_GLYPHS = [_cell([_BAR] * 5)] + [_cell([_BAR] * k + [0] * (5 - k)) for k in (1, 2, 3, 4)] + [
    _cell([0, 0, _rows(1, 2, 3, 4, 5), 0, 0]),             # 5: the peak
    _cell([0, 0, _rows(6), 0, 0]),                          # 6: a mark under the scale
    _cell([_BAR, _BAR, _BAR | _rows(6), _BAR, _BAR]),      # 7: full, over a mark
]
A1_FULL, A1_PEAK, A1_MARK, A1_FULL_MARK = 0, 5, 6, 7

# a3, line 1: each cell is L (top three rows) and R (bottom three) at none, half or full: 8 pairs, (0, 0) a space
A3_PAIRS = ((1, 0), (2, 0), (0, 1), (0, 2), (1, 1), (2, 1), (1, 2), (2, 2))


def _a3_glyph(l, r):
    cols = []
    for c in range(CELL_W):
        b = 0
        if l == 2 or (l == 1 and c < 3):
            b |= _rows(0, 1, 2)
        if r == 2 or (r == 1 and c < 3):
            b |= _rows(4, 5, 6)
        cols.append(b)
    return _cell(cols)


A3_GLYPHS = [_a3_glyph(l, r) for l, r in A3_PAIRS]


def _ruler():
    """Line 2 of a3: small digits under 40, 20, 10, 6, 3 and 0 dB and a dot over each, each digit whole inside its
    cells. Its characters and its 16 codes."""
    cols = bytearray(CELLS * CELL_W)

    def put(r, c):
        cols[c] |= 1 << r
    for x0, s in ((0, "40"), (20, "20"), (40, "10"), (56, "6"), (66, "3"), (76, "0")):
        for k, ch in enumerate(s):
            for r, bits in enumerate(MINI[ch]):
                for c in range(3):
                    if bits >> (2 - c) & 1:
                        put(2 + r, x0 + k * 4 + c)
    for d in (-40, -20, -10, -6, -3, 0):
        put(0, min(79, int(x_of(d) + 0.5)))
    glyphs, codes = [], []
    for cell in range(CELLS):
        p = bytes(cols[cell * CELL_W:(cell + 1) * CELL_W])
        if not any(p):
            codes.append(SPACE)
            continue
        if p not in glyphs:
            glyphs.append(p)
        codes.append(glyphs.index(p))
    assert len(glyphs) <= 8
    return glyphs + [bytes(5)] * (8 - len(glyphs)), codes


RULER_GLYPHS, RULER_CODES = _ruler()


def _column(k):
    """A band's column, 3 dots wide in the middle of the cell, k dots high from the bottom."""
    m = 0
    for r in range(7 - k, 7):
        m |= 1 << r
    return _cell([0, m, m, m, 0])


BAND_GLYPHS = [_cell([0, _rows(6), _rows(6), _rows(6), 0])] + [_column(k) for k in range(1, 8)]   # 0: a peak dot
BAND_PEAK = 0

GLYPHS = {"a1": (A1_GLYPHS, A1_GLYPHS), "a3": (A3_GLYPHS, RULER_GLYPHS), "b1": (BAND_GLYPHS, BAND_GLYPHS)}


def glyph_packets(model):
    """The packets that load a model's characters: one per line (3 frames at most, 46 bytes)."""
    packets = []
    for line, glyphs in enumerate(GLYPHS[model]):
        if glyphs is None:
            continue
        frames = []
        for first in range(0, 8, PER_FRAME):
            data = bytearray([CG_COMMANDS[line], first])
            for g in glyphs[first:first + PER_FRAME]:
                data += g
            frames.append(bytes(data))
        packets.append(frames)
    return packets


def text_packet(codes):
    """Both lines' text, as the amp sends a screen: line 1 then line 2, the rightmost column first."""
    return [bytes([LINE_COMMANDS[line], 0] + list(reversed(codes[line]))) for line in (0, 1)]


# -- the models ------------------------------------------------------------------------------------------------------

def _a1_line(name, level, peak):
    codes = [ord(name)] + [SPACE] * 15
    n = int(5 + x_of(level) / 80 * 75 + 0.5) - 5           # columns lit, 0 to 75
    marks = set(1 + min(74, int(x_of(d) / 80 * 75 + 0.5)) // 5 for d in MARKS_DB)
    peak_cell = 1 + min(74, int(x_of(peak) / 80 * 75 + 0.5)) // 5
    for cell in range(1, CELLS):
        lit = max(0, min(5, n - (cell - 1) * 5))
        if lit == 5:
            codes[cell] = A1_FULL_MARK if cell in marks else A1_FULL
        elif lit:
            codes[cell] = lit
        elif cell == peak_cell:
            codes[cell] = A1_PEAK
        elif cell in marks:
            codes[cell] = A1_MARK
    return codes


def a1(s):
    return [_a1_line("L", s.l, s.pl), _a1_line("R", s.r, s.pr)]


def a3(s):
    nl = int(x_of(s.l) / 80 * 32 + 0.5)
    nr = int(x_of(s.r) / 80 * 32 + 0.5)
    codes = []
    for cell in range(CELLS):
        l = max(0, min(2, nl - 2 * cell))
        r = max(0, min(2, nr - 2 * cell))
        codes.append(SPACE if (l, r) == (0, 0) else A3_PAIRS.index((l, r)))
    return [codes, list(RULER_CODES)]


def b1(s):
    top, bottom = [], []
    for i in range(CELLS):
        h = (s.b[i] * 14 + 500) // 1000
        p = (s.pb[i] * 14 + 500) // 1000
        hi, lo = max(0, h - 7), min(h, 7)
        t = hi if hi else SPACE
        if not hi and p > 7 and p > h:
            t = BAND_PEAK
        top.append(t)
        bottom.append(lo if lo else SPACE)
    return [top, bottom]


RENDER = {"a1": a1, "a3": a3, "b1": b1}


_ISIN = [int(1000 * math.sin(i * math.pi / 128)) for i in range(256)]       # a turn in 256 steps, +-1000
_DECAY = [[int(1000 * math.exp(-i / 256 * k)) for i in range(256)] for k in (7, 8, 11)]


def _wave(a):
    """A sum of three sines, +-1000; `a` in 1/256 turn."""
    return (_ISIN[a & 255] * 5 + _ISIN[(a * 231 // 100 + 69) & 255] * 3 + _ISIN[(a * 513 // 100 + 16) & 255] * 2) // 10


class Ballistics:
    """The meters' own movement, whatever the source: a bar rises at once and empties the whole scale in 0.5 s; the
    L and R peaks hold 1 s and then fall 43 dB a second; a band's peak holds 0.6 s. Levels in tenths of a dB (dBFS),
    bands in thousandths of the column. In whole numbers: on the Pico a decimal number is an object on the heap, and
    the decimal version left the collector 17 ms of garbage an update (2026-12-22).

    After step(): l, r, pl, pr in dBFS (what the L/R models read) and b, pb (what the band model reads)."""

    def __init__(self):
        self.l10 = self.r10 = self.pl10 = self.pr10 = -400
        self.hl = self.hr = 0
        self.b = [0] * 16
        self.pb = [0] * 16
        self.hb = [0] * 16
        self.l = self.r = self.pl = self.pr = -40.0
        self.last = None

    def follow(self, t_ms, raw_l, raw_r, raw_b):
        """One step towards these levels (tenths of a dB; bands 0..1000, or None to leave the bands alone)."""
        dt = 26 if self.last is None else max(5, min(200, t_ms - self.last))
        self.last = t_ms
        fall = 860 * dt // 1000                         # the whole 43 dB in 0.5 s
        self.l10 = raw_l if raw_l > self.l10 else max(raw_l, self.l10 - fall)
        self.r10 = raw_r if raw_r > self.r10 else max(raw_r, self.r10 - fall)
        if self.l10 >= self.pl10:
            self.pl10, self.hl = self.l10, 1000
        else:
            self.hl -= dt
            if self.hl < 0:
                self.pl10 -= 430 * dt // 1000
        if self.r10 >= self.pr10:
            self.pr10, self.hr = self.r10, 1000
        else:
            self.hr -= dt
            if self.hr < 0:
                self.pr10 -= 430 * dt // 1000
        self.l, self.r, self.pl, self.pr = self.l10 / 10, self.r10 / 10, self.pl10 / 10, self.pr10 / 10
        if raw_b is None:
            return
        bfall = 1000 * dt // 450
        for i in range(16):
            v, b = raw_b[i], self.b[i]
            self.b[i] = b = v if v > b else max(v, b - bfall)
            if b >= self.pb[i]:
                self.pb[i], self.hb[i] = b, 600
            else:
                self.hb[i] -= dt
                if self.hb[i] < 0:
                    self.pb[i] -= 900 * dt // 1000


class Sim(Ballistics):
    """Music made up: a kick twice a second, a snare between, hi-hats."""

    def __init__(self):
        super().__init__()
        self.raw_b = [0] * 16

    def step(self, t_ms):
        beat = t_ms * 525 // 1000                     # 2.05 beats a second, in 1/256
        kick = _DECAY[0][beat & 255]
        kick_r = _DECAY[0][(beat + 8) & 255]
        base = -150 + 40 * _ISIN[(t_ms * 13 // 1000) & 255] // 1000 + 20 * _wave(t_ms * 37 // 1000) // 1000
        raw_l = base + 90 * kick // 1000 + 25 * _wave(t_ms * 248 // 1000) // 1000
        raw_r = base - 8 + 90 * kick_r // 1000 + 25 * _wave(t_ms * 248 // 1000 + 90) // 1000
        hat = _DECAY[2][(t_ms * 1050 // 1000) & 255]
        snare = _DECAY[1][(beat + 128) & 255]
        gain = 850 + 100 * _ISIN[(t_ms * 13 // 1000) & 255] // 1000
        raw_b = self.raw_b
        for i in range(16):
            low = max(0, 1000 - i * 200)
            high = max(0, (i - 9) * 167)
            mid = 1000 - low - high
            v = 620 - i * 22 + 130 * _wave(t_ms * (53 + i * 15) // 1000 + i * 41) // 1000
            v += (420 * low // 1000 * kick + 300 * mid // 1000 * snare * (600 + 400 * _wave(t_ms * 122 // 1000 + i * 41)
                                                                         // 1000) // 1000 + 350 * high // 1000 * hat) // 1000
            raw_b[i] = max(30, min(1000, v * gain // 1000))
        self.follow(t_ms, raw_l, raw_r, raw_b)


class Live(Ballistics):
    """The music that plays, from the board that hears REC OUT (levels.py puts each frame in): the meters move from
    the last frame at each step, so a bar keeps falling between frames."""

    def __init__(self):
        super().__init__()
        self.raw_l = self.raw_r = -400
        self.raw_b = None

    def frame(self, l10, r10, bands):
        self.raw_l, self.raw_r, self.raw_b = l10, r10, bands

    def step(self, t_ms):
        self.follow(t_ms, self.raw_l, self.raw_r, self.raw_b)
