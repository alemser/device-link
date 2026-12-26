"""The music's levels for the meters on the display, from the board that hears the amp's REC OUT (mr780-vu-relay).

The Pico hears no sound. The board does (its groove-detector), and its relay sends each channel's level and the
music's level in 16 frequency bands, ~21 times a second, to whoever asked in the last 6 s. Nobody types the board's
address: the request goes to the whole network until a board answers, then to that board alone; with nothing from
it for LOST_MS the Pico asks everyone again. The relay's protocol is in docs/vu.md.

    request   Pico -> board, every SUBSCRIBE_MS     "MRV1"
    frame     board -> Pico                          "MV" 0x01 flags  float32 L  float32 R  16 x uint8 bands
              (28 bytes, little-endian; L and R the RMS 0..1; a band 0..255 = its level from the relay's floor to its
              top; flags: bit 0 music playing, bit 1 the gate was read, bit 2 the bands are there)

Only while the meters are wanted (want()): with the VU off nothing is sent or read.
"""

import math
import struct
import time

import udp

PORT = 7092                     # not the port of another amp's relay: two boards' levels never mix
SUBSCRIBE = b"MRV1"
SUBSCRIBE_MS = 2000             # the relay forgets a request after 6 s
LOST_MS = 15000
STALE_MS = 1000                 # no frame for 1 s: the music is taken as stopped
FRAME_SIZE = 28
FLAG_MUSIC, FLAG_GATE, FLAG_BANDS = 1, 2, 4
# The scale follows the music: its top sits AUTO_HEADROOM above the loudest frame, rises at once and falls
# AUTO_FALL_DB_S. Music moves little from one frame to the next: on a fixed scale the bars sat still.
AUTO_HEADROOM_10 = 30           # tenths of a dB
AUTO_FALL_10_S = 10
AUTO_TOP_10 = (-400, 0)


def tenths_db(rms):
    """An RMS 0..1 in tenths of a dBFS (-1000 for silence)."""
    return -1000 if rms <= 0.00001 else int(200 * math.log10(rms))


class Levels:
    def __init__(self, live, broadcast=lambda: "255.255.255.255", sock_factory=None):
        self.live = live                # meter.Live: each frame goes in
        self.broadcast = broadcast      # () -> the network's broadcast address, read at each request
        self.sock_factory = sock_factory
        self.sock = None
        self._poll = None
        self.wanted = False
        self.ip = None                  # the board, once one answered
        self.heard_at = None
        self.last_sub = None
        self.music = False
        self.frames = 0
        self.found = 0
        self.top10 = -150

    def want(self, on):
        if not on and self.sock is not None:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock, self.ip, self.music = None, None, False
        self.wanted = on

    def playing(self, now):
        """Music playing, with a frame in the last STALE_MS."""
        return self.wanted and self.music and self.heard_at is not None and \
            0 <= time.ticks_diff(now, self.heard_at) < STALE_MS      # 0 <=: see the note on times below

    def _open(self):
        if self.sock_factory is not None:
            self.sock = self.sock_factory()
        else:
            import socket
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setblocking(False)
            try:                        # the request goes to the whole network until a board answers
                self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            except Exception:
                pass
        self._poll = udp.poller(self.sock)

    def poll(self, now):
        """Request and read frames, without waiting. True if a frame came."""
        if not self.wanted:
            return False
        if self.sock is None:
            self._open()
        # Times: ticks_diff is only right for 6.2 days, then it comes out negative for as long. "Not within the
        # last N ms" is therefore asked as `not 0 <= diff < N`, never as `diff >= N`.
        if self.ip is not None and not 0 <= time.ticks_diff(now, self.heard_at) < LOST_MS:
            self.ip = None
        if self.last_sub is None or not 0 <= time.ticks_diff(now, self.last_sub) < SUBSCRIBE_MS:
            self.last_sub = now
            try:
                self.sock.sendto(SUBSCRIBE, (self.ip or self.broadcast(), PORT))
            except OSError:
                pass                    # no Wi-Fi yet: again in 2 s
        new = False
        while udp.ready(self._poll):
            try:
                data, sender = self.sock.recvfrom(64)
            except OSError:
                break
            if len(data) != FRAME_SIZE or data[:3] != b"MV\x01":
                continue
            if self.ip is None:
                self.ip = sender[0]
                self.found += 1
            if sender[0] != self.ip:
                continue                # another board's
            self._frame(data, now)
            new = True
        return new

    def _frame(self, data, now):
        _, _, flags, left, right = struct.unpack("<2sBBff", data[:12])
        dt = 46 if self.heard_at is None else max(10, min(200, time.ticks_diff(now, self.heard_at)))
        self.heard_at = now
        self.frames += 1
        self.music = bool(flags & FLAG_MUSIC)
        l10, r10 = tenths_db(left), tenths_db(right)
        if self.music:                  # the scale's top: AUTO_HEADROOM above the loudest frame, falling slowly
            want = max(l10, r10) + AUTO_HEADROOM_10
            top = want if want > self.top10 else max(want, self.top10 - AUTO_FALL_10_S * dt // 1000)
            self.top10 = max(AUTO_TOP_10[0], min(AUTO_TOP_10[1], top))
        bands = None
        if flags & FLAG_BANDS:
            bands = [b * 1000 // 255 for b in data[12:28]]
        self.live.frame(l10 - self.top10, r10 - self.top10, bands)    # on the meter, 0 dB is the scale's top

    def status(self, now):
        age = None if self.heard_at is None else time.ticks_diff(now, self.heard_at)
        return {"wanted": self.wanted, "board": self.ip, "last_frame_ms": age, "music": self.music,
                "frames": self.frames, "found": self.found, "top_db": self.top10 / 10}

    async def task(self):
        import asyncio
        while True:
            try:
                self.poll(time.ticks_ms())
            except Exception as e:
                print("levels:", repr(e))
            await asyncio.sleep_ms(20 if self.wanted else 500)
