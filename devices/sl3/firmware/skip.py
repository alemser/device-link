"""When the stylus is taken elsewhere on the record: the contract's `skip` (docs/contract-v2.md, Announcements), for
ponte.py to announce. No hardware here.

A skip starts when the arm sets off over the record with the stylus out of the groove, whoever sent it: POST /arm, a
search from an app, start or stop held on the turntable itself. Once per journey: until the stylus is down again,
whatever else the arm does is the same one. Cueing in one place, a start, a stop and the side's end are none.
"""

from table import PAUSED, PLAYING, RETURNING, SEARCHING


class Skips:
    def __init__(self):
        self._was = None
        self._left = False              # the stylus was playing, and since then the arm has gone nowhere else

    def seen(self, transport):
        """The transport, on every change of the state. True when a skip starts."""
        was, self._was = self._was, transport
        # The turntable's own stop held down reads as a return until the arm stands still over the record (table.py).
        if transport == SEARCHING or (transport == PAUSED and was == RETURNING):
            left, self._left = self._left, False
            return left
        if transport not in (PAUSED, RETURNING):
            self._left = transport == PLAYING
        return False
