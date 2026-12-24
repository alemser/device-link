#!/bin/bash
# Builds the emulator's MicroPython. See README.md.
#
# usage: build.sh <clean micropython checkout at v1.29.0, kept only for this> <dir with arm-none-eabi-gcc> <output dir>
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
MPY="$(cd "$1" && pwd)"
export PATH="$2:$PATH"
mkdir -p "$3"
OUT="$(cd "$3" && pwd)"

[ "$(git -C "$MPY" describe --tags)" = "v1.29.0" ] || { echo "build.sh: $MPY is not at v1.29.0"; exit 1; }
git -C "$MPY" checkout -q -- ports/qemu
rm -rf "$MPY/ports/qemu/build-MPS2_AN500"
python3 "$HERE/patch_port.py" "$MPY"

# The Pico's own rp2.py (asm_pio assembles in Python, in memory), over emu.py's fake _rp2.
mkdir -p "$OUT/frozen"
cp "$HERE/emu.py" "$OUT/frozen/"
sed 's/^from _rp2 import \*$/import _rp2\
PIO = _rp2.PIO; StateMachine = _rp2.StateMachine; DMA = _rp2.DMA; bootsel_button = _rp2.bootsel_button/' \
    "$MPY/ports/rp2/modules/rp2.py" > "$OUT/frozen/rp2.py"
cat > "$OUT/frozen/manifest.py" <<EOF
freeze("$OUT/frozen", ("rp2.py", "emu.py"))
include("\$(MPY_DIR)/extmod/asyncio")
require("ntptime")
EOF

make -C "$MPY/mpy-cross" -j8
make -C "$MPY/ports/unix" -j8 VARIANT=standard MICROPY_PY_BTREE=0 MICROPY_PY_FFI=0 MICROPY_PY_SSL=0
make -C "$MPY/ports/qemu" -j8 BOARD=MPS2_AN500 MICROPY_HEAP_SIZE=1572864 CWARN="-Wall -Wno-error" \
    FROZEN_MANIFEST="$OUT/frozen/manifest.py"
cp "$MPY/ports/qemu/build-MPS2_AN500/firmware.elf" "$OUT/emulator.elf"
cp "$MPY/ports/unix/build-standard/micropython" "$OUT/micropython"
echo "Built in $OUT"
