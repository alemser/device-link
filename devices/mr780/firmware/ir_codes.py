"""The MR 780's remote codes, as pulses on the IR line.

NEC format: a long leader, the address 40, its inverse (BF), the command and its inverse, each LSB first, and a final
pulse. The bytes are groove-rig's (its built-in profile and the codes learned on the board; the decoded table is in
tools/test_ir.py).

next and previous are the remote's ◄◄ and ►► (Bluetooth and USB); tune_down and tune_up are the tuner's. A new key
(tools/ir_try.py) goes in COMMANDS and KEYS, and in device.CONTROLS. The timings are the NEC standard's.
"""

ADDRESS = 0x40

KEYS = ("power_toggle", "volume_down", "volume_up", "mute", "prev_input", "next_input",
        "previous", "next", "tune_down", "tune_up")

COMMANDS = {"power_toggle": 0x12, "volume_down": 0x1F, "volume_up": 0x1B, "mute": 0x0D,
            "prev_input": 0x1E, "next_input": 0x1A, "previous": 0x13, "next": 0x58,
            "tune_down": 0x11, "tune_up": 0x5A}

LEADER_MARK, LEADER_SPACE = 9000, 4500      # µs
MARK, SPACE_0, SPACE_1 = 560, 560, 1690
END_SPACE = 40000       # silence after the code: the receiver needs it to tell two keys in a row apart


def frame_command(command, address=ADDRESS):
    """A command byte's times in µs: line at 0, line released, line at 0, and so on. Ends with a space."""
    words = [LEADER_MARK, LEADER_SPACE]
    for byte in (address, address ^ 0xFF, command, command ^ 0xFF):
        for bit in range(8):
            words += [MARK, SPACE_1 if byte >> bit & 1 else SPACE_0]
    words += [MARK, END_SPACE]
    return words


def frame(key):
    return frame_command(COMMANDS[key])
