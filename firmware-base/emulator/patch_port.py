#!/usr/bin/env python3
"""Turns MicroPython's qemu port (v1.29.0) into a Pico 2 W as far as memory goes: the rp2 port's options that change
what the heap holds, littlefs, a clock, and a heap whose size start.py gives at each start.

usage: patch_port.py <micropython checkout, clean>
"""

import os
import re
import sys

PORT = os.path.join(sys.argv[1], "ports", "qemu")
OPTIONS = """#define MICROPY_VFS_ROM             (0)
#define MICROPY_ALLOC_PATH_MAX      (128)
#define MICROPY_QSTR_BYTES_IN_HASH  (1)
#define MICROPY_OPT_COMPUTED_GOTO   (1)
#define MICROPY_PY_BUILTINS_EXECFILE (1)
#define MICROPY_PY_HASHLIB_SHA1     (0)
#define MICROPY_EPOCH_IS_1970       (1)
#define MICROPY_GC_STACK_ENTRY_TYPE uint16_t
#define MICROPY_USE_INTERNAL_ERRNO  (1)
#define MICROPY_PY_TIME_GMTIME_LOCALTIME_MKTIME (1)
#define MICROPY_PY_TIME_TIME_TIME_NS (1)
#define MICROPY_PY_TIME_INCLUDEFILE "ports/qemu/modtime.c\""""
MODTIME = """#include "py/obj.h"
#include "py/mphal.h"
#include "shared/timeutils/timeutils.h"
static mp_obj_t mp_time_time_get(void) { return mp_obj_new_int_from_uint((uint32_t)(mp_hal_time_ns() / 1000000000ULL)); }
static void mp_time_localtime_get(timeutils_struct_time_t *tm) { timeutils_seconds_since_epoch_to_struct_time(mp_hal_time_ns() / 1000000000ULL, tm); }
"""
CLOCK = """
uint64_t mp_hal_time_ns(void) {
    return 1798000000ULL * 1000000000ULL + (uint64_t)ticks_ms() * 1000000ULL;
}
"""


def change(name, *pairs):
    path = os.path.join(PORT, name)
    with open(path) as f:
        s = f.read()
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit("patch_port.py: %s is not v1.29.0's (%r)" % (name, old))
        s = s.replace(old, new)
    with open(path, "w") as f:
        f.write(s)


change("main.c",
       ("static uint32_t gc_heap[MICROPY_HEAP_SIZE / sizeof(uint32_t)];",
        "static uint32_t gc_heap[MICROPY_HEAP_SIZE / sizeof(uint32_t)] __attribute__((aligned(16)));\n"
        "#define EMU_HEAP (*(volatile uint32_t *)0x60BFF000)     // written by start.py"),
       ("(char *)gc_heap + MICROPY_HEAP_SIZE", "(char *)gc_heap + (EMU_HEAP ? EMU_HEAP : MICROPY_HEAP_SIZE)"))
change("mpconfigport.h", ("#define MICROPY_PY_ASYNCIO          (0)", "#define MICROPY_PY_ASYNCIO          (1)"),
       ("#define MICROPY_VFS_ROM             (1)", OPTIONS))
change("Makefile", ("include $(TOP)/extmod/extmod.mk", "MICROPY_VFS_LFS2 = 1\ninclude $(TOP)/extmod/extmod.mk"),
       ("\tuart.c \\\n", "\tuart.c \\\n\tshared/timeutils/timeutils.c \\\n"))
board = os.path.join(PORT, "boards", "MPS2_AN500", "mpconfigboard.mk")
with open(board) as f:
    text = re.sub(r"MICROPY_HW_ROMFS.*\n", "", f.read()).replace("MICROPY_FLOAT_IMPL = double", "MICROPY_FLOAT_IMPL = float")
with open(board, "w") as f:
    f.write(text)
with open(os.path.join(PORT, "modtime.c"), "w") as f:
    f.write(MODTIME)
with open(os.path.join(PORT, "mphalport.c"), "a") as f:
    f.write(CLOCK)
