#!/bin/bash
# Builds DeviceLink's MicroPython for the Pico 2 W: the official v1.29.0 with lwip_sizes.h, patch_lwip.py and the
# lwipstat module. See README.md.
#
# usage: build.sh <micropython checkout at v1.29.0, submodules fetched> <dir with arm-none-eabi-gcc> <output dir>
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
MPY="$1"
TOOLS="$2"
OUT="$3"
BOARD=DEVICELINK_PICO2_W
NAME=devicelink-pico2w-1.29.0-net1

export PATH="$TOOLS:$PATH"

[ "$(git -C "$MPY" describe --tags)" = "v1.29.0" ] || { echo "build.sh: $MPY is not at v1.29.0"; exit 1; }

# Start from the official source every time: the patch and the board are applied to a clean tree.
git -C "$MPY" checkout -q -- extmod/modlwip.c extmod/lwip-include/lwipopts_common.h
rm -rf "$MPY/ports/rp2/boards/$BOARD" "$MPY/ports/rp2/build-$BOARD"
cp -R "$MPY/ports/rp2/boards/RPI_PICO2_W" "$MPY/ports/rp2/boards/$BOARD"
cat "$HERE/lwip_sizes.h" >> "$MPY/ports/rp2/boards/$BOARD/mpconfigboard.h"
python3 "$HERE/patch_lwip.py" "$MPY"

make -C "$MPY/mpy-cross" -j8
make -C "$MPY/ports/rp2" -j8 BOARD=$BOARD USER_C_MODULES="$HERE/modules/lwipstat/micropython.cmake"

mkdir -p "$OUT"
cp "$MPY/ports/rp2/build-$BOARD/firmware.uf2" "$OUT/$NAME.uf2"
shasum -a 256 "$OUT/$NAME.uf2"
