#!/usr/bin/env python3
"""Tests the remote's-line listener (firmware/heard.py) on the computer: the bridge's own codes, drawn as the line
would carry them, come back decoded; a held key's repeats; something that is not NEC; and that it only reads.

    python3 tools/test_heard.py
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FW)

import heard        # noqa: E402
import ir_codes     # noqa: E402

US = 1_000_000 // heard.RATE        # 100 µs a sample


def line(times, lead_us=3000, offset_us=0):
    """The line's samples for `times` (µs at 0, µs released, ...), sampled every US from `offset_us`."""
    edges = [(0, 1), (lead_us, 0)]
    t = lead_us
    for i, d in enumerate(times):
        t += d
        edges.append((t, 1 - i % 2))        # after a mark the line is released (1), after a space at 0
    total = t + 60_000
    out, k = [], 0
    for s in range(offset_us, total, US):
        while k + 1 < len(edges) and edges[k + 1][0] <= s:
            k += 1
        out.append(edges[k][1])
    return out


def words(samples):
    samples = samples + [1] * (-len(samples) % 32)
    return [sum(b << i for i, b in enumerate(samples[k:k + 32])) for k in range(0, len(samples), 32)]


def bursts(samples):
    d, out = heard.Decoder(), []
    for w in words(samples):
        b = d.feed(w)
        if b:
            out.append(b)
    return out


# Every key the bridge sends, at several sampling phases, with the marks 20 % short or long (a receiver stretches them)
for key, command in ir_codes.COMMANDS.items():
    for offset in (0, 37, 73):
        for stretch in (-110, 0, 110):
            times = ir_codes.frame(key)[:-1]            # without the closing silence
            times = [d + (stretch if i % 2 == 0 else -stretch) for i, d in enumerate(times)]
            got = bursts(line(times, offset_us=offset))
            assert len(got) == 1, (key, offset, stretch, len(got))
            assert heard.decode(got[0]) == {"address": "40", "address2": "BF", "command": "%02X" % command,
                                            "ok": True}, (key, offset, stretch, heard.decode(got[0]))

# A held key: the code, then repeats 108 ms apart
code = ir_codes.frame("volume_up")[:-1]
repeat = [9000, 2250, 560]
samples = line(code + [40_000] + repeat + [96_000] + repeat)
got = [heard.decode(b) for b in bursts(samples)]
assert got[0]["command"] == "1B" and got[1:] == [{"repeat": True}, {"repeat": True}], got

# Another remote's format is kept raw, in samples
other = [2400, 600, 1200, 600, 600, 600, 1200, 600, 600, 600, 1200]
got = [heard.decode(b) for b in bursts(line(other))]
assert len(got) == 1 and got[0]["runs"] == 11 and got[0]["raw"][0] in (23, 24, 25), got
# Noise is not a code: the short lows 16.5 ms apart seen on 2026-12-22 while Bluetooth paired
for noise in ([3], [2, 165, 1], [3, 164, 1, 165, 2], [1]):
    assert heard.decode(noise) is None, noise
got = bursts(line([200, 16_300, 100, 16_400, 300]))
assert len(got) == 3 and all(heard.decode(b) is None for b in got), got     # 16.5 ms apart: three bursts
# A code with the command's inverse wrong is not called good
bad = ir_codes.frame_command(0x12)[:-1]
bad[2 + 2 * 31 + 1] = ir_codes.SPACE_0 if bad[2 + 2 * 31 + 1] > 1000 else ir_codes.SPACE_1
assert heard.decode(bursts(line(bad))[0])["ok"] is False
# A quiet line gives nothing, however long
d = heard.Decoder()
assert all(d.feed(heard.IDLE) is None for _ in range(10_000))

# SAFETY: heard.py makes no Pin and writes nothing: it samples the pin ir.py holds as an input.
src = open(os.path.join(FW, "heard.py")).read()
code = re.sub(r'"""[\s\S]*?"""', "", "\n".join(l.split("  #")[0] for l in src.splitlines()))
assert "Pin(" not in code and "Pin.OUT" not in code and "mem32" not in code and "set(" not in code
assert "pindirs" not in code and "sideset" not in code and "out(" not in code
assert not re.search(r"\.value\(\s*[^)\s]", code), "a pin's value written"
assert heard.SM_ID == 9
print("all good")
