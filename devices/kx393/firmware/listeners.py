"""Who may stay on /events: one connection per IP, and few in total.

Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

A dead connection (a phone that lost Wi-Fi) holds lwIP memory for minutes. A client that reconnects takes its old
connection's place; with too many clients the oldest goes.
"""

MAX_LISTENERS = 3


def make_room(listeners, ip, limit=MAX_LISTENERS):
    """Makes room for a new connection from ip. listeners: [(ip, writer)], oldest first. Whoever leaves the list
    closes by itself (web.py)."""
    for entry in [e for e in listeners if ip is not None and e[0] == ip]:
        listeners.remove(entry)
    while len(listeners) >= limit:
        listeners.pop(0)
