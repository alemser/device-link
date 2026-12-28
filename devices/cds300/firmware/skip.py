"""When the player is sent elsewhere on the disc: the contract's `skip` (docs/contract-v2.md, Announcements), for
ponte.py to announce. No hardware here.

    a key through the bridge    next, previous or a number, while a track plays or is paused: told as it goes out. Not
                                the bridge's own keys at the end of a hold (hold.py), which start the same track again
    the display (vfd.Player)    the remote and the panel: an earlier track, one further than the next, the start of the
                                same one, or any other track while paused. Playing on gives none of these.

What the display can't tell: "next" on the remote or the panel while it plays looks the same as the track ending, and is
not told. With an icon lit that isn't mapped (docs/protocol.md) nothing is concluded from the display: in repeat, shuffle
or a program the player jumps by itself, and with the time remaining the clock runs backwards.
"""

# Chosen: what the display shows this soon after a key of the bridge's is that key's doing. hold.py has a SETTLE_MS of its
# own, about another thing: how long the transport may still move after a pause.
SETTLE_MS = 3000
UNDER_WAY = ("playing", "paused")


class Skips:
    def __init__(self, since):
        self.since = since              # since(later, earlier): ms between two times (time.ticks_diff)
        self._at = None                 # (track, seconds into it, paused) as the display last showed
        self._key_ms = None             # when a key that skips last went out through the bridge
        self._digit = False             # that key was a number a person asked for: another one makes it two digits

    def key(self, name, transport, now, asked):
        """A key has gone out, asked for over the network or the bridge's own. True when a person's skip starts."""
        digit = name.startswith("digit_")
        if transport not in UNDER_WAY or not (digit or name in ("next", "previous")):
            return False
        again = digit and self._digit and self._own(now)        # track 12 is two keys
        self._key_ms, self._digit = now, digit and asked
        return asked and not again

    def seen(self, player, now):
        """The display changed. True when it shows a skip that no key of the bridge's explains."""
        own = self._own(now)
        state = player.state
        if state["transport"] not in UNDER_WAY or player.unmapped:
            self._at = None
            return False
        if state["track"] is None:
            return False                        # the disc's totals, or a text: where it is isn't shown
        was, self._at = self._at, (state["track"], state["elapsed_s"], state["transport"] == "paused")
        return was is not None and not own and _elsewhere(was, self._at)

    def _own(self, now):
        if self._key_ms is not None and not 0 <= self.since(now, self._key_ms) < SETTLE_MS:
            self._key_ms = None                 # long ago, also when ticks_diff turned negative (nothing asked for 6 days)
        return self._key_ms is not None


def _elsewhere(was, at):
    """Whether playing on can't have led from one place to the other."""
    (track, elapsed_s, paused), (to, to_s, still_paused) = was, at
    if to == track:
        return to_s == 0 and elapsed_s > 0
    return to != track + 1 or (paused and still_paused)
