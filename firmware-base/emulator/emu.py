"""The Pico's pins, PIO, DMA, Wi-Fi and sockets, faked, for the emulator (README.md). Frozen into its MicroPython, so
that it takes none of the memory being measured but for a few objects. The network is always there; the clients are the
requests start.py gives, one after another.
"""
import sys, gc, os, time, uctypes, micropython

class Any:
    def __init__(self, *a, **k): pass
    def __getattr__(self, n): return Any()
    def __call__(self, *a, **k): return Any()

class Pin:
    IN = 0; OUT = 1; OPEN_DRAIN = 2; ALT = 3; PULL_UP = 1; PULL_DOWN = 2; IRQ_FALLING = 4; IRQ_RISING = 8
    def __init__(self, n, *a, **k): self.n = n; self.v = k.get("value", 1) or 0
    def init(self, *a, **k): pass
    def value(self, *a):
        if a: self.v = a[0]
        return self.v
    __call__ = value
    def on(self): self.v = 1
    def off(self): self.v = 0
    high = on; low = off
    def irq(self, *a, **k): pass

class Timer:
    ONE_SHOT = 0; PERIODIC = 1
    def __init__(self, *a, **k): self.k = k
    def init(self, *a, **k): self.k = k
    def deinit(self): pass

class ADC:
    CORE_TEMP = 4
    def __init__(self, *a): pass
    def read_u16(self): return 14000

class I2C:
    def __init__(self, *a, **k): pass
    def scan(self): return []
    def writeto(self, *a): raise OSError(5)
    readfrom = readfrom_mem = readfrom_mem_into = writeto_mem = readfrom_into = writeto

class WDT:
    def __init__(self, *a, **k): pass
    def feed(self): pass

class Mem:
    def __getitem__(self, a): return 0
    def __setitem__(self, a, v): pass

class Machine:
    Pin = Pin; Timer = Timer; ADC = ADC; I2C = I2C; WDT = WDT
    mem8 = mem16 = mem32 = Mem()
    PWRON_RESET = 1; WDT_RESET = 3
    def reset(self): print("EMU RESET");
    def reset_cause(self): return 1
    def unique_id(self): return b"12345678"
    def freq(self, *a): return 150000000
    def disable_irq(self): return 0
    def enable_irq(self, s): pass

class SM:
    def __init__(self, *a, **k): pass
    def init(self, *a, **k): pass
    def active(self, *a): return 1
    def get(self, *a): return 0
    def put(self, *a): pass
    def exec(self, *a): pass
    def restart(self): pass
    def rx_fifo(self): return 0
    def tx_fifo(self): return 0
    def irq(self, *a, **k): pass

class DMA:
    channel = 0
    def __init__(self): self.count = 0; self.read = 0; self.write = 0; self.ctrl = 0; self.registers = [0] * 16
    def config(self, read=None, write=None, count=None, ctrl=None, trigger=False):
        if isinstance(write, int): self.write = write
    def pack_ctrl(self, *a, **k): return 0
    def unpack_ctrl(self, *a): return {}
    def active(self, *a): return False
    def close(self): pass
    def irq(self, *a, **k): pass

class PIO:
    IN_LOW = 0; IN_HIGH = 1; OUT_LOW = 2; OUT_HIGH = 3; SHIFT_LEFT = 0; SHIFT_RIGHT = 1
    JOIN_NONE = 0; JOIN_TX = 1; JOIN_RX = 2; IRQ_SM0 = 256
    def __init__(self, *a): pass
    def __getattr__(self, n): return Any()

class RP2:
    PIO = PIO; StateMachine = SM; DMA = DMA
    def bootsel_button(self): return 0

class WLAN:
    IF_STA = 0; IF_AP = 1; PM_NONE = 0; PM_PERFORMANCE = 1; PM_POWERSAVE = 2
    def __init__(self, i=0): self.i = i; self.on = False
    def active(self, *a):
        if a: self.on = bool(a[0])
        return self.on
    def connect(self, *a, **k): pass
    def disconnect(self): pass
    def isconnected(self): return self.i == 0
    def status(self, *a): return -50 if a else (3 if self.i == 0 else 0)
    def ifconfig(self, *a): return ("192.0.2.10", "255.255.255.0", "192.0.2.1", "192.0.2.1")
    def ipconfig(self, *a, **k): return ("192.0.2.10", "255.255.255.0")
    def config(self, *a, **k): return b"\x28\xcd\xc1\x01\x02\x03" if a and a[0] == "mac" else 0
    def scan(self): return []

class Network:
    WLAN = WLAN; STA_IF = 0; AP_IF = 1; STAT_GOT_IP = 3; STAT_IDLE = 0; STAT_CONNECTING = 1
    STAT_WRONG_PASSWORD = -3; STAT_NO_AP_FOUND = -2; STAT_CONNECT_FAIL = -1
    def hostname(self, *a): return "emu"
    def country(self, *a): return "IE"

queue = []          # requests to come in: (text)
server = None

class Conn:
    def __init__(self, req): self.req = req; self.pos = 0; self.out = 0; self.head = b""; self.dead = False
    def setsockopt(self, *a): pass
    def setblocking(self, *a): pass
    def settimeout(self, *a): pass
    def read(self, n=-1):
        d = self.req[self.pos:] if n < 0 else self.req[self.pos:self.pos + n]
        self.pos += len(d); return d
    recv = read
    def readinto(self, b, n=None):
        d = self.read(n or len(b)); b[:len(d)] = d; return len(d)
    def readline(self):
        i = self.req.find(b"\n", self.pos); j = len(self.req) if i < 0 else i + 1
        d = self.req[self.pos:j]; self.pos = j; return d
    def write(self, b):
        if len(self.head) < 12: self.head += bytes(b[:12 - len(self.head)])
        self.out += len(b); return len(b)
    send = write
    def close(self):
        if not self.dead: self.dead = True; done.append((self.req[:40].split(b" HTTP")[0], self.head, self.out))
    def ready(self, w): return True

done = []

class Socket:
    def __init__(self, *a): self.a = a; self.listening = False
    def setsockopt(self, *a): pass
    def setblocking(self, *a): pass
    def settimeout(self, *a): pass
    def bind(self, *a): pass
    def listen(self, *a):
        global server
        self.listening = True; server = self
    def connect(self, *a): raise OSError(113)
    def accept(self):
        if not queue: raise OSError(11)
        return Conn(queue.pop(0)), ("192.0.2.20", 5000)
    def recv(self, *a): raise OSError(11)
    recvfrom = readinto = read = recv
    def sendto(self, d, a): return len(d)
    def write(self, d): return len(d)
    send = write
    def close(self): self.listening = False
    def fileno(self): return 1
    def ready(self, w): return w or (self.listening and bool(queue))

class SocketMod:
    AF_INET = 2; SOCK_STREAM = 1; SOCK_DGRAM = 2; SOL_SOCKET = 1; SO_REUSEADDR = 4; SO_BROADCAST = 32
    IPPROTO_TCP = 6; TCP_NODELAY = 1; socket = Socket
    def getaddrinfo(self, h, p, *a): return [(2, 1, 0, "", (h, p))]

class Poll:
    def __init__(self): self.m = {}
    def register(self, s, f=5): self.m[id(s)] = [s, f]
    def modify(self, s, f): self.m[id(s)][1] = f
    def unregister(self, s): self.m.pop(id(s), None)
    def ipoll(self, dt=-1, *a):
        step()
        t = time.ticks_ms()
        while True:
            r = [(s, f & (4 if f & 4 else 1)) for s, f in self.m.values() if f and s.ready(f & 4)]
            if r or dt == 0 or (dt > 0 and time.ticks_diff(time.ticks_ms(), t) >= dt): return iter(r)
            if dt < 0: step()
    poll = ipoll

class Select:
    POLLIN = 1; POLLOUT = 4; POLLERR = 8; POLLHUP = 16; poll = Poll

class RamFlash:
    def __init__(self, base, size): self.b = uctypes.bytearray_at(base, size); self.v = memoryview(self.b); self.n = size // 4096
    def readblocks(self, n, buf, off=0): a = n * 4096 + off; buf[:] = self.v[a:a + len(buf)]
    def writeblocks(self, n, buf, off=0): a = n * 4096 + off; self.v[a:a + len(buf)] = buf
    def ioctl(self, op, arg):
        if op == 4: return self.n
        if op == 5: return 4096
        if op == 6:
            a = arg * 4096; self.v[a:a + 4096] = FF
            return 0

FF = b"\xff" * 4096

plan = []; t0 = None; at_ = 0; n = 0; plan_file = None

def report(tag):
    a = gc.mem_free(); gc.collect()
    print("EMU", tag, "free", gc.mem_free(), "used", gc.mem_alloc(), "before-gc", a)
    print("EMUMAX"); micropython.mem_info()

def step():
    """Called at each pass of the event loop: the requests, one after another, then the end."""
    global t0, n
    now = time.ticks_ms()
    if t0 is None:
        t0 = now; report("loop")
        return
    if time.ticks_diff(now, t0) < 1500: return
    if n == 0: report("running")
    if queue or (server is None) or len(done) < n:
        if time.ticks_diff(now, t0) < 20000: return
        print("EMU STUCK", server, len(done), n)
    if n < len(plan) and len(done) == n:
        queue.append(plan[n]); n += 1; return
    for d in done: print("EMUREQ", d)
    report("after")
    print("EMU END");
    while True: pass

def go(base, size, reqs=()):
    global plan
    plan = [r if isinstance(r, bytes) else ("%s HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n" % r).encode() for r in reqs]
    for k, v in {"machine": Machine(), "_rp2": RP2(), "network": Network(), "socket": SocketMod(), "select": Select()}.items():
        sys.modules[k] = v
    import vfs
    vfs.mount(vfs.VfsLfs2(RamFlash(base, size), progsize=256), "/")
    sys.path[:] = ["", ".frozen", "/lib"]
    os.chdir("/")
    import rp2
    gc.collect()
    print("EMU start free", gc.mem_free())
