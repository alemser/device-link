"""The MR 780's display, rebuilt from the frames its microcontroller sends to the VFD, and what the bridge reads from
it: the input, the volume, mute and the valves' warm-up (docs/protocol.md).

A frame is one line: a command byte (LINE_COMMANDS), 0x00, then the 16 characters, the rightmost column first. Both
lines are resent about every 26 ms, so only a change of text counts.
"""

COLUMNS = 16
LINE_COMMANDS = {0x90: 0, 0x10: 1}      # the command byte -> the line it writes
FRAME_BYTES = 2 + COLUMNS
BLANK = " " * COLUMNS

# Line 1 names the input; while the selector is open the name sits between "<" and ">". FM and DAB name themselves
# only until the tuner settles (then a frequency or a station), which keeps the input read last.
SHOWN = {"USB AUDIO": "usb_audio", "BLUETOOTH": "bluetooth", "PHONO": "phono", "CD": "cd", "DVD": "dvd",
         "AUX 1": "aux1", "AUX 2": "aux2", "TAPE": "tape", "LINE IN": "line_in", "FM Input": "fm",
         "DAB Input": "dab", "DAB/DAB+": "dab", "DIGITAL OPT1": "opt1", "DIGITAL OPT2": "opt2",
         "DIGITAL COAX1": "coax1", "DIGITAL COAX2": "coax2"}
FM_PREFIX, FM_UNIT = "FM ", "MHz"

# Line 2: what last changed, for a few seconds. Mute On stays while muted: any other text in its place means the sound
# is on, but for the volume, DIRECT and PHONES, which only pass over it.
VOLUME_PREFIX, VOLUME_UNIT = "Volume", "dB"    # "   Volume  -36dB"
# The on/off texts line 2 shows for a key, and the Screen field each sets.
SWITCHES_SHOWN = {"Mute On": ("muted", True), "Mute Off": ("muted", False),
                  "Direct on": ("direct", True), "Direct off": ("direct", False)}
PHONES = "PHONES"                               # headphones going in, for ~3 s
WARM_UP_PREFIX = "WARM UP"                      # "  WARM UP  19   ", counting down after power-on
# The panel's DIM: a 2-byte frame, BRIGHTNESS_COMMAND then the level, sent only when it changes.
BRIGHTNESS_COMMAND = 0x50
BRIGHTNESS_LEVELS = {0x20: "low", 0x70: "medium", 0xFF: "high"}
OTHER_KEPT = 8                                  # chosen: enough distinct non-line frames to tell a DIM press apart


def line_of(frame):
    """(line index, text) for a frame that writes a line, else None."""
    if len(frame) != FRAME_BYTES or frame[1] != 0:
        return None
    line = LINE_COMMANDS.get(frame[0])
    if line is None:
        return None
    # The rightmost column comes first. (MicroPython slices bytearrays with step 1 only.)
    text = "".join(chr(frame[i]) if 32 <= frame[i] < 127 else "?" for i in range(FRAME_BYTES - 1, 1, -1))
    return line, text


def input_shown(text):
    """The input id line 1 names, or None when it names none (a DAB station, STANDBY, the warm-up's MAGNAT MR780)."""
    t = text.strip()
    if t.startswith("<") and t.endswith(">"):
        t = t[1:-1].strip()
    if t in SHOWN:
        return SHOWN[t]
    if t.startswith(FM_PREFIX) and t.endswith(FM_UNIT):
        return SHOWN["FM Input"]
    return None


def volume_shown(text):
    """The volume in dB line 2 shows, or None."""
    t = text.strip()
    if not (t.startswith(VOLUME_PREFIX) and t.endswith(VOLUME_UNIT)):
        return None
    try:
        return float(t[len(VOLUME_PREFIX):-len(VOLUME_UNIT)])
    except ValueError:
        return None


def warm_up_shown(text):
    """The warm-up's seconds left that line 2 shows, or None."""
    t = text.strip()
    if not t.startswith(WARM_UP_PREFIX):
        return None
    try:
        return int(t[len(WARM_UP_PREFIX):])
    except ValueError:
        return None


class Screen:
    """The two lines and what the bridge reads from them. None = not seen since the Pico started."""

    def __init__(self):
        self.lines = [BLANK, BLANK]
        self.seen = False               # a line has arrived since the Pico started
        self.input_id = None
        self.volume_db = None           # the last volume the display showed
        self.muted = None
        self.direct = None
        self.brightness = None          # low, medium, high (or "custom", a level the Pico set); None until DIM is
                                        # pressed or the Pico sets it (the amp sends it only when it changes)
        self.warmup_s = None
        self.frames = 0
        self.other = {}                 # frames that aren't a line write, as hex -> times seen (OTHER_KEPT at most)

    def apply(self, frame):
        """One frame. Returns True when the text on the display changed."""
        self.frames += 1
        got = line_of(frame)
        if got is None:
            if len(frame) == 2 and frame[0] == BRIGHTNESS_COMMAND and frame[1] in BRIGHTNESS_LEVELS:
                self.brightness = BRIGHTNESS_LEVELS[frame[1]]
                return False
            key = bytes(frame).hex()
            if key in self.other or len(self.other) < OTHER_KEPT:
                self.other[key] = self.other.get(key, 0) + 1
            return False
        line, text = got
        self.seen = True
        if self.lines[line] == text:
            return False
        self.lines[line] = text
        if line == 0:
            shown = input_shown(text)
            if shown is not None:
                self.input_id = shown
            return True
        volume = volume_shown(text)
        if volume is not None:
            self.volume_db = volume
        switch = SWITCHES_SHOWN.get(text.strip())
        if switch is not None:
            setattr(self, switch[0], switch[1])
        elif self.muted and volume is None and text.strip() != PHONES:
            self.muted = False          # unmuted on FM, the amp puts an old Mute On back for 57 ms (docs/protocol.md)
        self.warmup_s = warm_up_shown(text)
        return True

    def debug(self):
        return {"lines": self.lines, "brightness": self.brightness, "frames": self.frames, "other": self.other}


SCROLL_MAX = 10                 # a title moves several characters between two looks a second apart


def scrolled(old, new):
    """True when new is old moved 1 to SCROLL_MAX characters to the left: a long title scrolling, not a change.
    (At least 6 characters must overlap, so "Volume -36dB" to "-35dB" is never taken for a scroll.)"""
    if not old or len(old) != len(new):
        return False
    return any(old[k:] == new[:-k] for k in range(1, min(SCROLL_MAX, len(old) - 5) + 1))
