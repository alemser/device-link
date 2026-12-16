"""What takes the display's turn when the amp's own screen does not have it, and the streaming name on the amp screen.

proxy.py calls pick() when the amp screen does not have the turn: the VU while music plays, otherwise the amp screen.
The two info screens that also took turns here, the stylus hours and the Bluetooth quality, were removed on
2026-12-16: the Oceano's own app shows both.

What is left of the "now playing" packets (info.py) is the name of the stream playing, "AirPlay" or "ᛒ Bluetooth",
which takes the place of the streaming input's name on the amp screen (names.rewrite). Character 7 becomes the
Bluetooth symbol.
"""

BT = 7                          # the code of the Bluetooth symbol (ᛒ) among the custom characters
BT_GLYPH = bytes((0x04, 0x06, 0x15, 0x0E, 0x0E, 0x15, 0x06, 0x04))
STREAM_NAMES = {"airplay": "AirPlay", "bluetooth": chr(BT) + " Bluetooth"}


def with_bt_glyph(cgram):
    """The controller's characters with the Bluetooth symbol at 7 (for the amp screen)."""
    return bytes(cgram[:8 * BT]) + BT_GLYPH


class Screens:
    def __init__(self, info):
        self.info = info
        self.key = None

    def stream_label(self, now):
        """The name of the stream playing ("AirPlay", "ᛒ Bluetooth") for the amp screen's input line, or None."""
        if not self.info.fresh(now):
            return None
        return STREAM_NAMES.get(self.info.data["stream"])

    def pick(self, now, standby, vu_active):
        """The current screen: "vu", or None (the amp screen)."""
        self.key = "vu" if vu_active and not standby else None
        return self.key
