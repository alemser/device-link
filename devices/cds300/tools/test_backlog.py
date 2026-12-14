"""What the connections hold unconfirmed (firmware/backlog.py), on the computer, over a made-up piece of the Pico's
memory. The offsets themselves are checked on a Pico: /wifi's health, backlog.readable.

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_backlog.py
"""

import os
import socket
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware"))

import backlog      # noqa: E402

PRIO, LOCAL, REMOTE, MSS, SND_BUF = 0x3D, 0x3E, 0x40, 0x5A, 0x8C
memory = {}


class Memory:
    def __getitem__(self, address):
        return memory.get(address, 0)

    def __setitem__(self, address, value):
        memory[address] = value


backlog.mem8 = backlog.mem16 = backlog.mem32 = Memory()


class Sock:
    def __init__(self):
        self.options = []

    def setsockopt(self, *option):
        self.options.append(option)


class Writer:
    """A connection from port `peer` to the Pico's port 80, with its record at `pcb`."""

    def __init__(self, peer, pcb, full=6400):
        self.s, self.peer_port, self.pcb = Sock(), peer, pcb
        memory[id(self.s) + 4] = pcb
        memory[pcb + PRIO], memory[pcb + LOCAL], memory[pcb + REMOTE] = 64, 80, peer
        memory[pcb + MSS], memory[pcb + SND_BUF] = 800, full

    def get_extra_info(self, _):
        return ("10.0.0.2", self.peer_port)

    def hold(self, size):
        memory[self.pcb + SND_BUF] = self.full - size


def watched(peer, pcb, held=0):
    w = Writer(peer, pcb)
    assert backlog.watch(w, 80)
    w.hold(held)
    return w


def prio(w):
    return memory[w.pcb + PRIO]


# --- a connection whose record matches what is known of it is read ---
a = watched(50001, 0x20010000)
assert a.full == 6400 and a.mss == 800
assert a.s.options == [(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)], "its writes leave at once"
assert backlog.held(a) == 0 and backlog.room(a)
a.hold(400)
assert backlog.held(a) == 400
assert not backlog.room(a), "a listener gets nothing while it holds something"
assert backlog.room(a, True), "an answer runs one packet ahead"
a.hold(801)
assert not backlog.room(a, True), "and no further"
memory[id(a.s) + 4] = 0                         # closed: MicroPython clears the pointer
assert backlog.held(a) == 0
memory[id(a.s) + 4] = a.pcb
a.hold(0)
backlog.leave(a)

# --- one that does not match is served without the number, and its record is never written ---
for wrong in (LOCAL, REMOTE, MSS, SND_BUF):
    b = Writer(50002, 0x20011000)
    memory[b.pcb + wrong] += 5000
    assert not backlog.watch(b, 80) and b.full == 0 and not b.s.options
    memory[b.pcb + SND_BUF] = 100
    assert backlog.held(b) == 0 and backlog.room(b) and backlog.room(b, True)
    backlog.leave(b)
    assert prio(b) == 64
c = Writer(50003, 0x10000000)                   # not an address in the Pico's memory
assert not backlog.watch(c, 80)
backlog.leave(c)
assert backlog.watch(Writer(50004, 0x20012000, full=2400), 80), "the send buffer of firmware-base/micropython"
assert (backlog.checked, backlog.readable) == (6, 2), (backlog.checked, backlog.readable)

# --- each connection may always have one packet waiting; past that, EXTRA over them all ---
del backlog._open[:]
others = [watched(50010 + i, 0x20020000 + 0x1000 * i, 800) for i in range(3)]
assert backlog.waiting() == 3 and backlog.waiting(1) == 0
d = watched(50020, 0x20030000)
assert backlog.room(d), "its own packet, whatever the others hold"
assert backlog.room(others[0], True) and backlog.room(others[1], True), "a second packet: EXTRA is free"
others[0].hold(1600)
others[1].hold(1600)
assert backlog.waiting() == 5 and backlog.waiting(1) == 2
assert not backlog.room(others[2], True), "EXTRA is taken"
assert backlog.room(d), "one packet still goes"
others[0].hold(800)
assert backlog.room(others[2], True)
d.hold(2400)                                    # a state larger than a packet went out whole: it takes EXTRA
assert backlog.waiting(1) == 3 and not backlog.room(others[2], True)
d.hold(0)

# --- closing: lwIP may drop it for a new connection; what it holds is counted for LINGER_MS ---
backlog.leave(others[1])
memory[id(others[1].s) + 4] = 0
assert others[1] not in backlog._open and backlog.waiting() == 4 and backlog.waiting(1) == 1
assert prio(others[1]) == 1 and backlog.given_up == 1
backlog._leaving[0][0] -= 10000                 # MicroPython drops it only now
assert backlog.waiting() == 4
backlog._leaving[0][0] -= 1000
assert backlog.waiting() == 2 and backlog._leaving == []
others[2].hold(0)                               # everything confirmed: closed the same way, nothing counted
backlog.leave(others[2])
assert prio(others[2]) == 1 and backlog.given_up == 1 and backlog._leaving == []
memory[others[0].pcb + REMOTE] += 1             # the record is another connection's by now: left alone
backlog.leave(others[0])
assert prio(others[0]) == 64 and backlog.waiting() == 1
e = watched(50030, 0x20031000)
memory[e.pcb + PRIO] = 65                       # not the priority lwIP gives a connection: left alone
backlog.leave(e)
assert prio(e) == 65
backlog.leave(d)
backlog.leave(d)                                # twice does no harm
assert backlog._open == []

# --- the clock going round (every 12 days) does not keep a closed connection counted ---
backlog._leaving[:] = [[backlog.ms() + 5000, 2]]
assert backlog.waiting() == 0 and backlog._leaving == []

# --- connections never closed do not pile up ---
for i in range(20):
    backlog.watch(Writer(50100 + i, 0x20040000 + 0x1000 * i), 80)
assert len(backlog._open) == 16

h = backlog.health()
assert sorted(h) == ["checked", "given_up", "most", "readable", "waiting"] and h["most"] == 6, h

print("all good")
