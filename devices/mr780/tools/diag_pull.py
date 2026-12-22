#!/usr/bin/env python3
"""Downloads the diagnosis record from the Pico (firmware/diag.py) and writes it out readable, with the wall time.

    python3 tools/diag_pull.py                 # all files into diag-logs/ (not on GitHub: it holds track titles)
    python3 tools/diag_pull.py --host 192.168.1.50
    python3 tools/diag_pull.py --show          # only print the readable record of what is already downloaded

Files already downloaded are fetched again only from where they stopped. diag-logs/record.txt is the whole record,
one line per event, oldest first; a start of the Pico is a line of its own.
"""

import argparse
import json
import os
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "diag-logs")


def get(host, path, raw=False):
    with urllib.request.urlopen("http://%s%s" % (host, path), timeout=15) as r:
        data = r.read()
    return data.decode() if raw else json.loads(data)


def pull(host):
    info = get(host, "/diag")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "status.json"), "w") as f:
        json.dump(info, f, indent=1)
    for name, size in info["files"]:
        path = os.path.join(OUT, name)
        have = os.path.getsize(path) if os.path.exists(path) else 0
        with open(path, "a") as f:
            while have < size:
                chunk = get(host, "/diag?file=%s&offset=%d" % (name, have), raw=True)
                if not chunk:
                    break
                f.write(chunk)
                have += len(chunk.encode())
        print("%s  %d bytes" % (name, have))
    print("on the Pico: recording %s, start %d, up %d s, lost %d, dropped %d"
          % ("on" if info["on"] else "OFF", info["boot"], info["uptime_s"], info["lost"], info["dropped"]))
    print("now:", json.dumps(info["now"]))


def when(epoch, u):
    if epoch is None:
        return "start+%9.1fs" % (u / 1000)
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(epoch + u / 1000))


def readable():
    names = sorted(n for n in os.listdir(OUT) if n.endswith(".jsonl"))
    events = []
    for n in names:
        with open(os.path.join(OUT, n)) as f:
            for line in f:
                try:
                    events.append(json.loads(line))
                except ValueError:
                    pass                # a line cut by a mains loss
    # each start's wall time comes in its "clock" line, after its "boot" line
    epoch, boot, out = None, None, []
    clocks = {}
    for e in events:
        if e["e"] == "boot":
            boot = e["b"]
        elif e["e"] == "clock":
            clocks[boot] = e["epoch_at_boot"]
    for e in events:
        if e["e"] == "boot":
            boot = e["b"]
            epoch = clocks.get(boot)
            out.append("")
        u = e.pop("u", 0)
        kind = e.pop("e")
        out.append("%s  %-6s %s" % (when(epoch, u), kind, " ".join("%s=%s" % kv for kv in e.items())))
    text = "\n".join(out) + "\n"
    with open(os.path.join(OUT, "record.txt"), "w") as f:
        f.write(text)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.environ.get("MR780_HOST", "mr780.local"))
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    if not args.show:
        pull(args.host)
    text = readable()
    print("\n".join(text.splitlines()[-40:]))
    print("\nwhole record:", os.path.normpath(os.path.join(OUT, "record.txt")))


if __name__ == "__main__":
    main()
