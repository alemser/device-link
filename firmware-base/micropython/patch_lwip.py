"""The two changes DeviceLink makes to MicroPython's own source, applied to a checkout by build.sh.

usage: python3 patch_lwip.py <micropython checkout>

Each change replaces one exact piece of text and fails if it is not there exactly once, so a different MicroPython
version stops the build instead of being patched wrongly.
"""

import sys

CHANGES = [
    # A non-blocking socket is told to try again when lwIP has no memory for a write. Upstream waits here for up to
    # 10 s (200 x 50 ms) with nothing else running, non-blocking or not.
    ("extmod/modlwip.c",
     """        if (err != ERR_MEM) {
            break;
        }
        err = tcp_output(socket->pcb.tcp);
        if (err != ERR_OK) {
            break;
        }
        MICROPY_PY_LWIP_EXIT
        mp_hal_delay_ms(50);
""",
     """        if (err != ERR_MEM) {
            break;
        }
        if (socket->timeout == 0) {
            // DeviceLink: non-blocking, so EAGAIN now instead of the wait below.
            tcp_output(socket->pcb.tcp);
            MICROPY_PY_LWIP_EXIT
            *_errno = MP_EAGAIN;
            return MP_STREAM_ERROR;
        }
        err = tcp_output(socket->pcb.tcp);
        if (err != ERR_OK) {
            break;
        }
        MICROPY_PY_LWIP_EXIT
        mp_hal_delay_ms(50);
"""),
    # The board may turn lwIP's counters on (lwip_sizes.h), for the lwipstat module.
    ("extmod/lwip-include/lwipopts_common.h",
     "#define LWIP_STATS                      0\n",
     "#ifndef LWIP_STATS\n#define LWIP_STATS                      0\n#endif\n"),
]


def main(root):
    for path, old, new in CHANGES:
        full = root.rstrip("/") + "/" + path
        with open(full) as f:
            text = f.read()
        if text.count(old) != 1:
            sys.exit("patch_lwip: %s does not have the expected text exactly once (found %d)" % (path, text.count(old)))
        with open(full, "w") as f:
            f.write(text.replace(old, new))
        print("patched", path)


if __name__ == "__main__":
    main(sys.argv[1])
