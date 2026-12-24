#!/usr/bin/env python3
"""Writes page.h, the C program's copy of firmware/config_page.py's page. --check: only compares."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
import config_page   # noqa: E402

out = "// firmware/config_page.py's page, cut where the bridge's name goes. Written by page.py.\nstatic const char *const PAGE[] = {\n"
for part in config_page.PAGE.split("NAME"):
    lines = part.splitlines(True) or [""]
    out += "".join("    %s\n" % json.dumps(line) for line in lines)[:-1] + ",\n"
out += "};\n"
path = os.path.join(HERE, "page.h")
if "--check" in sys.argv:
    sys.exit(0 if open(path).read() == out else "page.h is not config_page.py's page: run page.py")
with open(path, "w") as f:
    f.write(out)
