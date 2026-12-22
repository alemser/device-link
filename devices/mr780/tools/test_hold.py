#!/usr/bin/env python3
"""Checks firmware/hold.py on the computer: the pins it holds low, and that ponte.py imports it first.

    python3 tools/test_hold.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FW)

import hold   # noqa: E402  (no machine module here: nothing is set, only the lists are checked)

# rev 2.2 pin map (docs/interposer.md): U1's I1 for lines 1-3, S, the six presser gates
assert hold.WRITER_PINS == (7, 8, 9)
assert hold.S_PIN == 10
assert hold.PRESSER_PINS == (11, 12, 13, 14, 15, 16)
# never one of the pins the bridge reads: the bus (2-4), LIGA (5), IR (6), line 6 (17), SOURCE (18, 19, diag.py),
# I2C (20, 21), ADC (26-28)
assert not set(hold.PINS) & {2, 3, 4, 5, 6, 17, 18, 19, 20, 21, 26, 27, 28}

# ponte.py imports hold before any other module
code = [l.strip() for l in open(os.path.join(FW, "ponte.py")) if l.strip().startswith(("import ", "from "))]
assert code[0].startswith("import hold"), code[:3]

# nothing else in the firmware touches the presser or writer pins
import re   # noqa: E402
# hold.held is the pins in order: writer.py and panel.py index it by GP number - 7
assert hold.PINS == tuple(range(7, 17))
for name in os.listdir(FW):
    if not name.endswith(".py") or name == "hold.py": continue
    src = open(os.path.join(FW, name)).read()
    for n in hold.PINS:
        assert not re.search(r"Pin\(\s*%d\s*[,)]" % n, src), (name, n)
print("all good")
