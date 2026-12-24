"""Receives what is playing from the source (docs/api-screens.md), found by itself (source.py).

The Pico subscribes every 2 s ("SUB2" with the screens bit) and receives an "NP" packet when something changes and
every 5 s:

    "NP" 0x01 flags  field 0x1F field ...     (flags: bit 0 = playing, bit 1 = the side has ended)

The clock's question goes out by this socket too (ask_time): MicroPython has five UDP sockets in all, and this bridge
uses every one (DHCP, sp103.local, discovery, the VU, this one).

Only the stream's name is used (screens.py puts it on the amp screen's input line); the other fields are read and
ignored. Empty field = None.
"""

import socket
import time

import ntp
import udp
from source import Source

SUBSCRIBE = b"SUB2\x02"         # only the screens; the VU subscribes separately (vu.py)
SUBSCRIBE_MS = 2000             # the source forgets the subscription after 6 s
STALE_MS = 15000                # no packet for 15 s: the data is no longer valid
FLAG_PLAYING = 1
FIELDS = ("artist", "title", "position", "elapsed", "duration", "side", "side_track", "side_tracks",
          "side_left", "stylus_hours", "stylus_wear", "stream", "codec", "sample_rate", "bit_depth", "bitrate")
NUMBERS = ("elapsed", "duration", "side_track", "side_tracks", "side_left", "stylus_hours", "stylus_wear",
           "sample_rate", "bit_depth", "bitrate")
STREAM_FIELDS = ("stream", "codec", "sample_rate", "bit_depth", "bitrate")


class Info:
    def __init__(self, source=None):
        self.source = source or Source()
        self.on = False
        self.sock = None
        self._poll = None
        self.last_sub = None
        self.last_packet = None
        self.packets = 0
        self.playing = False
        self.data = {name: None for name in FIELDS}
        self.time = None                # (Unix seconds, the ticks_ms they began at): the answer to ask_time()
        self._time_host = None          # who was asked
        self.stream_seq = 0             # changes when the streaming (AirPlay, Bluetooth) or the quality changes

    def configure(self, on):
        if not on:
            self.close()
        self.on = on
        self.last_sub = None            # subscribe right away

    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None
            self._poll = None
        self.last_packet = None

    def ask_time(self, host):
        """Asks an NTP server for the time; poll() puts the answer in self.time."""
        self.time = None
        self._time_host = host
        if self.sock is not None:
            try:
                self.sock.sendto(ntp.REQUEST, (host, ntp.PORT))
            except OSError:
                pass                    # Wi-Fi down: no answer, and the caller asks again later

    def poll(self, now):
        """Subscribes and reads the packets (without waiting). True if a new packet arrived."""
        if not self.on:
            return False
        if self.sock is None:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setblocking(False)
            self._poll = udp.poller(self.sock)
            try:                        # the request goes to the whole network until a source answers
                self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            except Exception:
                pass                    # a port without the option sends broadcasts anyway
        if self.last_sub is None or time.ticks_diff(now, self.last_sub) >= SUBSCRIBE_MS:
            self.last_sub = now
            try:
                self.sock.sendto(SUBSCRIBE, self.source.target(now))
            except OSError:
                pass                    # no Wi-Fi yet: tries again in 2 s
        new = False
        while udp.ready(self._poll):
            try:
                packet, sender = self.sock.recvfrom(512)
            except OSError:
                break                   # nothing in the queue
            if sender[1] == ntp.PORT:
                secs = ntp.unix(packet) if sender[0] == self._time_host else None
                if secs is not None:    # the fraction of the second that had gone, in 1/256
                    self.time = (secs, time.ticks_add(now, -(packet[44] * 1000 >> 8)))
                    self._time_host = None
                continue
            if len(packet) >= 4 and packet[:3] == b"NP\x01" and self.source.heard(sender[0], now):
                try:
                    self.feed(packet, now)
                except UnicodeError:
                    continue            # outside the contract (ASCII only): ignore the packet
                new = True
        return new

    def feed(self, packet, now):
        flags = packet[3]
        parts = str(packet[4:], "ascii").split("\x1f")
        data = {}
        for i, name in enumerate(FIELDS):
            v = parts[i] if i < len(parts) else ""
            if not v:
                v = None
            elif name in NUMBERS:
                try:
                    v = int(v)
                except ValueError:
                    v = None
            data[name] = v
        if any(data[k] != self.data[k] for k in STREAM_FIELDS):
            self.stream_seq += 1
        self.data = data
        self.playing = bool(flags & FLAG_PLAYING)
        self.last_packet = now
        self.packets += 1

    def fresh(self, now):
        return self.on and self.last_packet is not None and time.ticks_diff(now, self.last_packet) < STALE_MS

    def status(self, now):
        age = None if self.last_packet is None else time.ticks_diff(now, self.last_packet)
        return {"on": self.on, "packets": self.packets, "last_packet_ms": age, "playing": self.playing,
                "stream": self.data["stream"]}
