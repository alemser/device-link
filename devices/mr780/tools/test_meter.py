#!/usr/bin/env python3
"""Tests meter.py on the computer: a tube stood in for (8 custom characters a line, the format measured on
2026-12-22) takes each model's characters, then its text, and what it would show is checked dot by dot against the
levels the simulation gave.

    python3 tools/test_meter.py
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import meter    # noqa: E402
import writer   # noqa: E402


class FakeTube:
    def __init__(self):
        self.cg = [[None] * 8, [None] * 8]
        self.codes = [[32] * 16, [32] * 16]

    def take(self, frame):
        cmd = frame[0]
        if cmd in (0xA0, 0x20):
            line = 0 if cmd == 0xA0 else 1
            addr, data = frame[1], frame[2:]
            assert len(data) % 5 == 0 and addr + len(data) // 5 <= 8, frame.hex()
            for k in range(len(data) // 5):
                self.cg[line][addr + k] = bytes(data[k * 5:k * 5 + 5])
        elif cmd in (0x90, 0x10):
            assert len(frame) == 18 and frame[1] == 0
            self.codes[0 if cmd == 0x90 else 1] = list(reversed(frame[2:]))
        else:
            raise AssertionError(hex(cmd))

    def dots(self, line):
        """The line's dots, columns of 7 bits; None where a font character shows."""
        out = []
        for code in self.codes[line]:
            if code < 8:
                assert self.cg[line][code] is not None, "a character shown before it was written"
                out += list(self.cg[line][code])
            elif code == 32:
                out += [0] * 5
            else:
                out += [None] * 5
        return out


def lit(cols, rows):
    """How many columns light every one of `rows`."""
    return sum(1 for c in cols if c is not None and all(c >> r & 1 for r in rows))


for model in meter.MODELS:
    glyphs = meter.GLYPHS[model]
    assert all(g is None or (len(g) == 8 and all(len(x) == 5 and all(b < 128 for b in x) for x in g)) for g in glyphs)
    fake = FakeTube()
    packets = meter.glyph_packets(model)
    assert len(packets) == sum(g is not None for g in glyphs)
    for packet in packets:
        assert writer.send_ms(packet) <= writer.GAP_MS and {f[0] for f in packet} in ({0xA0}, {0x20})
        for f in packet:
            assert writer.raw_frame(f) == f
            fake.take(f)
    sim, t, last = meter.Sim(), 0.0, None
    while t < 30:
        sim.step(int(t * 1000))
        t += 0.026
        codes = meter.RENDER[model](sim)
        assert len(codes) == 2 and all(len(c) == 16 for c in codes)
        assert all(0 <= x < 8 or 32 <= x < 127 for c in codes for x in c), codes
        packet = meter.text_packet(codes)
        assert writer.send_ms(packet) <= writer.GAP_MS
        for f in packet:
            assert writer.raw_frame(f) == f
            fake.take(f)
        d = [fake.dots(0), fake.dots(1)]
        if model == "a1":
            for line, (name, lv, pk) in enumerate((("L", sim.l, sim.pl), ("R", sim.r, sim.pr))):
                assert fake.codes[line][0] == ord(name)
                n = int(5 + meter.x_of(lv) / 80 * 75 + 0.5) - 5
                bar_end = 5 + max(0, n)
                assert lit(d[line][5:bar_end], (2, 3, 4)) == max(0, n), (t, line, n)
                peak_cell = 1 + min(74, int(meter.x_of(pk) / 80 * 75 + 0.5)) // 5
                beyond = [c for c in range(bar_end, 80) if d[line][c] is not None and d[line][c] & 0b0011100]
                if peak_cell * 5 >= bar_end:
                    assert d[line][peak_cell * 5 + 2] == 0b0111110, "the peak column"
                    assert beyond == [peak_cell * 5 + 2], beyond
                else:
                    assert beyond == [], beyond
        elif model == "a3":
            for rows, lv in (((0, 1, 2), sim.l), ((4, 5, 6), sim.r)):
                n = int(meter.x_of(lv) / 80 * 32 + 0.5)
                steps = sum(1 for cell in range(16) for half in (0, 3) if all(d[0][cell * 5 + half] >> r & 1 for r in rows))
                assert steps == min(32, n), (t, steps, n)
            assert codes[1] == meter.RULER_CODES
        else:
            tall = model == "b1"
            for i in range(16):
                h = (sim.b[i] * (14 if tall else 7) + 500) // 1000
                col = [d[0][i * 5 + 2]] + ([d[1][i * 5 + 2]] if tall else [])
                height = sum(bin(c & ~(1 << 6) if (tall and k == 0 and c == 1 << 6 and h <= 7) else c).count("1")
                             for k, c in enumerate(col))
                assert height in (h, h + 1), (model, t, i, h, col)     # + 1: b1's peak dot in the cell above
                assert d[0][i * 5] == 0 and d[0][i * 5 + 4] == 0, "a gap between the columns"
            if not tall:
                assert fake.codes[1] == [ord(c) for c in " 60  250  1k 16k"]
        last = codes
    print(model, "ok")

assert meter.RULER_CODES[0] < 8 and len([g for g in meter.RULER_GLYPHS if any(g)]) <= 8

# glass.py: the route, one packet a gap
g = open(os.path.join(HERE, "..", "firmware", "glass.py")).read()
assert '"demo" in q' in g and "self._gap_send(frames, prepared, METERS_FIND_US)" in g and "def _fire" in g and "meter.glyph_packets(model)" in g
look = subprocess.run([sys.executable, os.path.join(HERE, "meter_look.py"), "--check"], capture_output=True, text=True)
assert look.returncode == 0, "the app's meter pictures (MeterLook.kt) are not what meter.py makes: run tools/meter_look.py"
print("all good")
