"""Writes the image of a Pico's flash (littlefs, as on the Pico). Run by start.py with MicroPython's unix build:

    micropython -X heapsize=64m flash_image.py <image> <bytes> <name on the flash>=<file, or DIR>...
"""
import sys, os, vfs
class RAM:
    def __init__(s, n): s.d = bytearray(b"\xff" * n)
    def readblocks(s, n, b, o=0): a = n * 4096 + o; b[:] = s.d[a:a + len(b)]
    def writeblocks(s, n, b, o=0): a = n * 4096 + o; s.d[a:a + len(b)] = b
    def ioctl(s, op, a):
        if op == 4: return len(s.d) // 4096
        if op == 5: return 4096
        if op == 6: s.d[a * 4096:a * 4096 + 4096] = b"\xff" * 4096; return 0
r = RAM(int(sys.argv[2])); vfs.VfsLfs2.mkfs(r, progsize=256); fs = vfs.VfsLfs2(r, progsize=256)
for a in sys.argv[3:]:
    dst, src = a.split("=", 1)
    if src == "DIR": fs.mkdir(dst); continue
    with open(src, "rb") as f, fs.open(dst, "wb") as g: g.write(f.read())
s = fs.statvfs("/"); print("flash free", s[0] * s[3], "of", s[0] * s[2])
with open(sys.argv[1], "wb") as f: f.write(r.d)
