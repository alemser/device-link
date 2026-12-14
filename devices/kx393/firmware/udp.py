"""Read a UDP socket without waiting, and without an error when the queue is empty (each OSError from recv() on an
empty socket is garbage for the collector).
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    p = poller(sock)            # once, when the socket is opened
    while ready(p):
        data = sock.recv(...)   # still inside a try (Wi-Fi may drop midway)
"""

try:
    import select
except ImportError:
    select = None


def poller(sock):
    """The socket's poll, or None when there is none (a fake socket, the computer's Python)."""
    try:
        p = select.poll()
        p.register(sock, select.POLLIN)
    except Exception:
        return None
    return p if hasattr(p, "ipoll") else None


def ready(p):
    """Is there a packet waiting? Without poll, always yes (recv() decides, with an error)."""
    if p is None:
        return True
    for _ in p.ipoll(0):            # ipoll: MicroPython doesn't build a list on every call
        return True
    return False
