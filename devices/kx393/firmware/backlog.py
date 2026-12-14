"""What each connection was handed and has not confirmed yet, read from lwIP's own memory.

Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

lwIP keeps what a client has not confirmed in a memory shared by every connection: 8 kB and 5 connections in
MicroPython's own build (48 kB and 12 in firmware-base/micropython's). When it is full, socket.write waits up to 10 s
and nothing else runs. MicroPython has no call that tells how much a connection holds, so the number is read from
the connection's record (struct tcp_pcb). The offsets are MicroPython 1.29.0's for the Pico 2 W; every new connection
is checked against what is known of it (its two ports, a send buffer not yet used), and one that fails the check is
served without the number, as before.

    backlog.watch(writer, 80)       # a new connection, before anything is written to it
    backlog.held(writer)            # bytes handed to it and not confirmed; 0 when it cannot be read
    backlog.room(writer)            # may its next packet be written now?
    backlog.leave(writer)           # it is about to be closed

One byte is written too. MicroPython keeps a closed connection for up to 10 s while the client has not answered, and
with every connection taken lwIP refuses new ones. A connection being closed gets lwIP's lowest priority, and lwIP
then drops it the moment a new connection needs its place (tcp_kill_prio).
"""

try:
    import socket
except ImportError:
    socket = None

try:
    from machine import mem8, mem16, mem32, disable_irq, enable_irq
except ImportError:                 # the computer's Python
    mem8 = mem16 = mem32 = None

    def disable_irq():
        return 0

    def enable_irq(state):
        pass

try:
    from time import ticks_ms as ms, ticks_diff

    def since(start):
        return ticks_diff(ms(), start)
except ImportError:                 # the computer's Python
    from time import monotonic

    def ms():
        return int(monotonic() * 1000)

    def since(start):
        return ms() - start

_PCB = 4                            # lwip_socket_obj_t: the pointer to the connection's struct tcp_pcb
_PRIO = 0x3D                        # struct tcp_pcb
_LOCAL_PORT = 0x3E
_REMOTE_PORT = 0x40
_MSS = 0x5A
_SND_BUF = 0x8C                     # room left in the send buffer: all of it once everything is confirmed
FULL = (6400, 2400)                 # the whole send buffer: MicroPython's build, and firmware-base/micropython's
NORMAL, LOWEST = 64, 1              # lwIP's priorities: every connection's, and the first to go
RAM = (0x20000000, 0x20082000)

MSS = 800                           # the largest packet, when the connection's own is not known
# A packet waiting for confirmation takes up to 900 bytes of lwIP's memory. Every connection may always have one
# waiting, so a dead client never takes a live one's turn; over them all, this many more may wait (an answer's
# second packet). In MicroPython's build: 5 + 2 packets, 6.3 of the 8 kB.
EXTRA = 2
LINGER_MS = 11000                   # a closed connection's packets are counted this long: MicroPython drops it at 10 s

checked = 0                         # connections looked at since the Pico started
readable = 0                        # of those, the ones whose number could be read
given_up = 0                        # closed while still holding data
most = 0                            # the most packets counted as waiting at once
_open = []                          # the connections being served
_leaving = []                       # [closed at (ms), packets]: closed while still holding some


def _pcb(writer):
    """The address of the connection's record, or 0: closed, or not on a Pico."""
    if mem32 is None:
        return 0
    pcb = mem32[id(writer.s) + _PCB]
    return pcb if RAM[0] <= pcb < RAM[1] and not pcb & 3 else 0


def watch(writer, port):
    """A new connection to `port`, nothing written yet. True when its number can be read."""
    global checked, readable
    writer.full = 0
    _open.append(writer)
    if len(_open) > 16:             # more than lwIP has connections: ones that were never closed
        _open.pop(0)
    try:
        peer = writer.get_extra_info("peername")[1]
    except Exception:
        return False
    irq = disable_irq()             # nothing in lwIP runs meanwhile: the record stays this connection's
    try:
        pcb = _pcb(writer)
        if not pcb:
            return False
        checked += 1
        full, size = mem16[pcb + _SND_BUF], mem16[pcb + _MSS]
        if mem16[pcb + _LOCAL_PORT] != port or mem16[pcb + _REMOTE_PORT] != peer:
            return False
        if full not in FULL or not 256 <= size <= 1460:
            return False
        try:
            # Each write leaves at once in a buffer of its own size. Without this lwIP holds a short last packet
            # back until the one before is confirmed.
            writer.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception:
            pass
    finally:
        enable_irq(irq)
    writer.full, writer.mss, writer.peer = full, size, peer
    readable += 1
    return True


def mss(writer):
    """The connection's largest packet."""
    return getattr(writer, "mss", MSS)


def held(writer):
    """Bytes handed to this connection and not confirmed yet. 0 when it is closed or the number cannot be read."""
    full = getattr(writer, "full", 0)
    pcb = _pcb(writer) if full else 0
    return max(0, full - mem16[pcb + _SND_BUF]) if pcb else 0


def _packets(writer):
    return -(-held(writer) // mss(writer))


def waiting(beyond=0):
    """Packets waiting for confirmation now, over every connection; with beyond=1, those past each one's first."""
    while _leaving and not 0 <= since(_leaving[0][0]) < LINGER_MS:
        _leaving.pop(0)
    total = 0
    for w in _open:
        total += max(0, _packets(w) - beyond)
    for entry in _leaving:
        total += max(0, entry[1] - beyond)
    return total


def room(writer, ahead=False):
    """May the next packet be written to this connection now? Always when it holds nothing unconfirmed. With `ahead`
    (an answer), also while it holds one packet at most and EXTRA is not taken."""
    global most
    mine = held(writer)
    if mine and not (ahead and mine <= mss(writer) and waiting(1) < EXTRA):
        return False
    most = max(most, waiting() + 1)
    return True


def _mark(writer):
    """Gives the connection lwIP's lowest priority, if the record is still its own."""
    irq = disable_irq()             # nothing in lwIP runs between the check and the write
    try:
        pcb = _pcb(writer)
        if pcb and mem16[pcb + _REMOTE_PORT] == writer.peer and mem8[pcb + _PRIO] == NORMAL:
            mem8[pcb + _PRIO] = LOWEST
    finally:
        enable_irq(irq)


def leave(writer):
    """The connection is about to be closed: lwIP may drop it for a new one, and what it still holds stays counted
    for LINGER_MS."""
    global given_up
    n = _packets(writer)
    if writer in _open:
        _open.remove(writer)
    if n:
        given_up += 1
        _leaving.append([ms(), n])
    if getattr(writer, "full", 0):
        _mark(writer)


def health():
    """For /wifi's health."""
    return {"checked": checked, "readable": readable, "waiting": waiting(), "most": most, "given_up": given_up}
