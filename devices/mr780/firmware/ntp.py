"""The time from the network, asked for without stopping the bridge.
Shared base (firmware-base/), for the bridges that keep a clock (ONLY in copy_base.py): change it there, never here.

MicroPython's own ntptime looks the server's name up and waits for the answer with the whole bridge stopped: 7 to 14 s
on the MR 780 with the internet down (until 2026-12-23). So no name here, and nothing here waits: the bridge sends
REQUEST to (host, PORT) from a UDP socket it has, and reads the answer when it comes, WAIT_MS at most.
"""

PORT = 123
WAIT_MS = 2000                  # chosen: an answer takes tens of ms; then the next host is asked
REQUEST = b"\x1b" + bytes(47)
SERVERS = ("162.159.200.1", "216.239.35.0")     # time.cloudflare.com, time.google.com


def hosts(net):
    """Where to ask, by number: the router first (many answer NTP), then SERVERS. net is wifi.py's Wifi."""
    try:
        gateway = net.sta.ifconfig()[2]
    except Exception:                   # no Wi-Fi yet
        gateway = None
    first = [gateway] if gateway and gateway != "0.0.0.0" else []
    return first + [h for h in SERVERS if h not in first]


def unix(data):
    """Unix seconds from an NTP answer; None when it is not one (too short, not a server's, no time in it)."""
    if len(data) < 48 or data[0] & 7 != 4:
        return None
    secs = (data[40] << 24) | (data[41] << 16) | (data[42] << 8) | data[43]
    if not secs:
        return None
    if secs < 0x80000000:               # NTP's seconds start again in 2036
        secs += 1 << 32
    return secs - 2_208_988_800
