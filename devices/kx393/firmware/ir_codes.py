"""The KX-393's remote codes, as pulses on the IR line.

NEC format: a long leader, the address, its inverse, the command and its inverse, each LSB first, and a final pulse.
The commands are the service manual's table (docs/research.md).

The deck answers the addresses 7F (the manual's, the default) and 7A. It ignores a single frame: a key needs the
frame repeated, as a held remote key sends it, and while winding three frames sometimes miss. So frame_command()
repeats it REPEATS times. Power has no code (panel.py). The timings are the NEC standard's, not measured.
"""

ADDRESS = 0x7F                  # the service manual's custom code
ADDRESS_CAPTURED = 0x7A         # the KX-W421 remote's, captured: the other candidate

KEYS = ("play", "stop", "rewind", "fast_forward", "previous", "next", "record", "rec_mute",
        "intro_scan_back", "intro_scan_forward", "counter_reset")

COMMANDS = {"play": 0x00, "rewind": 0x01, "fast_forward": 0x02, "stop": 0x03, "record": 0x04, "rec_mute": 0x05,
            "next": 0x0A, "previous": 0x0B, "counter_reset": 0x0D,
            "intro_scan_back": 0x1E, "intro_scan_forward": 0x1F}

LEADER_MARK, LEADER_SPACE = 9000, 4500      # µs
MARK, SPACE_0, SPACE_1 = 560, 560, 1690
END_SPACE = 40000       # silence after the code: the receiver needs it to tell two keys in a row apart
REPEATS = 6             # the deck ignores one frame, and misses three while winding (2026-11-18)


def frame_command(command, address=ADDRESS, repeats=REPEATS):
    """A command byte's times in µs: line at 0, line released, and so on; the whole frame `repeats` times, each
    ending with a space."""
    words = [LEADER_MARK, LEADER_SPACE]
    for byte in (address, address ^ 0xFF, command, command ^ 0xFF):
        for bit in range(8):
            words += [MARK, SPACE_1 if byte >> bit & 1 else SPACE_0]
    words += [MARK, END_SPACE]
    return words * repeats


def frame(key):
    return frame_command(COMMANDS[key])
