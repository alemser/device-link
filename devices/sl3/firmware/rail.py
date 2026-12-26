"""The turntable's 5 V rail, watched by the Pico itself (docs/plan.md, "Power"): is it strong enough for the Wi-Fi?

    GET  /rail             the readings as JSON (Rail.read())
    GET  /rail/page        the same as a page, for the bench (in Portuguese)
    POST /rail?volts=5.02  what the multimeter shows on the rail now: ties the readings to it (kept in rail.json)
    POST /rail?restart=1   forgets the lowest reading and starts again

One wire, from R304 (IC301's pin 17) to hole 32 (GP27). With the arm stopped that point is the rail through R304 (1 k)
and 470 ohm into a transistor's base, about 2.1 V: it moves by 470/1470 of what the rail moves. So a fall is known
without any calibration ("drop_v"), and the rail's own voltage after one multimeter reading.

The Wi-Fi's bursts last a fraction of a millisecond, too short to be caught by reading now and then: the converter
runs by itself at RATE_HZ, a DMA channel copies every reading into a ring, and the loop looks through the ring.

While the arm moves in, IC301 pulls the point to 0.2 V: those blocks say nothing of the rail and are only counted. A
rail that fell that low would restart the Pico anyway.

An analogue hole takes 3.3 V at most: the point is measured in the arm's three states before the wire goes on.
"""

import json
import time
import asyncio

from flash import at

ADC_PIN = 27                    # hole 32
RATE_HZ = 20_000
RING_BITS = 14                  # chosen: 16 KB, 8192 readings, 0.4 s. Aligned it asks for 32 KB in one piece, the
                                # most a bridge may ask for (room.py)
RING_MS = (1 << RING_BITS) // 2 * 1000 // RATE_HZ
BLOCK_MS = 50
FULL = 4095
VREF = 3.3
SLOPE = 1470 / 470              # the rail moves by this much for each volt at the point
ARM_IN_V = 1.0                  # under this the arm is moving in
PASS_V = 4.5                    # docs/plan.md: the rail never under it
FILE = "rail.json"

ADC_BASE = 0x400A0000           # RP2350 (datasheet, ADC)
CS, FCS, FIFO, DIV = 0x00, 0x08, 0x0C, 0x10
CLK_ADC = 48_000_000
DREQ_ADC = 48


class Sampler:
    """The converter running by itself, its readings in a ring. Only on the Pico."""

    def __init__(self):
        import rp2
        import uctypes
        from array import array
        from machine import ADC, mem32
        from pio_ring import ENDLESS

        ADC(ADC_PIN)                                    # the pad as an analogue input, the converter on
        size = 1 << RING_BITS
        self._buf = array("H", bytes(2 * size))         # the ring must be aligned to its size: twice the room
        start = uctypes.addressof(self._buf)
        self._first = ((-start) % size) // 2
        self._base = start + self._first * 2
        self._n = size // 2
        self._rd = 0
        mem32[ADC_BASE + CS] = 1 | (ADC_PIN - 26) << 12         # on, this input, not running yet
        while mem32[ADC_BASE + FCS] >> 16 & 0xF:                # empty the FIFO
            mem32[ADC_BASE + FIFO]
        mem32[ADC_BASE + DIV] = (CLK_ADC // RATE_HZ - 1) << 8
        mem32[ADC_BASE + FCS] = 1 | 1 << 3 | 1 << 24            # FIFO on, asks the DMA for each reading
        self.dma = rp2.DMA()
        ctrl = self.dma.pack_ctrl(size=1, inc_read=False, inc_write=True, ring_size=RING_BITS, ring_sel=True,
                                  treq_sel=DREQ_ADC)
        self.dma.config(read=ADC_BASE + FIFO, write=self._base, count=ENDLESS, ctrl=ctrl, trigger=True)
        mem32[ADC_BASE + CS] = mem32[ADC_BASE + CS] | 1 << 3    # START_MANY

    def blocks(self):
        """The readings since the last call: one or two pieces of the ring."""
        wr = ((self.dma.write - self._base) >> 1) % self._n
        rd, first, buf = self._rd, self._first, memoryview(self._buf)
        self._rd = wr
        if wr >= rd:
            return (buf[first + rd:first + wr],) if wr > rd else ()
        return tuple(b for b in (buf[first + rd:first + self._n], buf[first:first + wr]) if len(b))


def volts(raw):
    return raw * VREF / FULL


class Rail:
    def __init__(self, path=FILE):
        self.path = path
        self.offset = None              # rail = offset + SLOPE * point; None until the multimeter says
        try:
            with open(at(path)) as f:
                self.offset = float(json.load(f)["offset"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self.error = None               # the sampler could not start
        self.restart()

    def restart(self):
        self.level = None               # the point's usual level, smoothed
        self.lowest = None
        self.lowest_at = None
        self.readings = 0
        self.arm_blocks = 0             # blocks left out: the arm was moving in
        self.missed_ms = 0              # the program was held for longer than the ring lasts (the chip starting)
        self.since = time.ticks_ms()

    def take(self, block):
        """One piece of the ring, looked through. Every reading counts: a burst is a few of them."""
        low = min(block)
        if volts(low) < ARM_IN_V:
            self.arm_blocks += 1
            return
        mean = sum(block) / len(block)
        self.level = mean if self.level is None else self.level + (mean - self.level) / 16
        self.readings += len(block)
        if self.lowest is None or low < self.lowest:
            self.lowest = low
            self.lowest_at = time.ticks_ms()

    def calibrate(self, measured):
        """The multimeter's reading of the rail, now. ValueError when it can't be right."""
        if not 4.0 <= measured <= 5.6:
            raise ValueError("volts must be the 5 V rail's own reading, from 4.0 to 5.6")
        if self.level is None:
            raise ValueError("no reading yet, or the arm is moving in: stop it and try again")
        self.offset = measured - SLOPE * volts(self.level)
        with open(at(self.path), "w") as f:
            json.dump({"offset": self.offset}, f)

    def _rail(self, raw):
        return None if raw is None or self.offset is None else round(self.offset + SLOPE * volts(raw), 2)

    def read(self):
        now = time.ticks_ms()
        lowest = self._rail(self.lowest)
        return {"rail_v": self._rail(self.level), "lowest_v": lowest,
                "ok": None if lowest is None else lowest >= PASS_V,
                "drop_v": None if self.lowest is None else round(SLOPE * volts(self.level - self.lowest), 2),
                "point_v": None if self.level is None else round(volts(self.level), 3),
                "lowest_ago_s": None if self.lowest_at is None else time.ticks_diff(now, self.lowest_at) // 1000,
                "watched_s": time.ticks_diff(now, self.since) // 1000,
                "readings": self.readings, "arm_blocks": self.arm_blocks,
                "missed_ms": self.missed_ms, "calibrated": self.offset is not None, "error": self.error}

    async def task(self, sampler=Sampler):
        """Watches the rail for good. Started before the Wi-Fi, so that joining the network is seen too."""
        try:
            s = sampler()
        except Exception as e:          # the bridge must come up without it
            self.error = repr(e)
            print("rail:", self.error)
            return
        last = time.ticks_ms()
        while True:
            now = time.ticks_ms()
            self.missed_ms += max(0, time.ticks_diff(now, last) - RING_MS)
            last = now
            for block in s.blocks():
                self.take(block)
            await asyncio.sleep(BLOCK_MS / 1000)

    async def handle(self, req, writer):
        from web import discard, not_found, reply, reply_json
        await discard(req)
        path = req.path.rstrip("/")
        if path == "/rail/page" and req.method == "GET":
            return await reply(writer, "200 OK", "text/html; charset=utf-8", PAGE.encode())
        if path != "/rail" or req.method not in ("GET", "POST"):
            return await not_found(writer)
        if req.method == "POST":
            try:
                if req.query.get("restart"):
                    self.restart()
                else:
                    self.calibrate(float(req.query.get("volts") or "nan"))
            except ValueError as e:
                return await reply_json(writer, {"error": str(e)}, "400 Bad Request")
        await reply_json(writer, self.read())


# The page keeps its own lowest reading: an update restarts the Pico, which forgets, and the page doesn't.
PAGE = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>SL-3: o 5 V</title><style>
:root{color-scheme:light dark}body{font:17px/1.5 system-ui;max-width:30em;margin:0 auto;padding:20px}
b{display:block;font-size:52px;line-height:1.1}.bad{color:#c8102e}.ok{color:#1f8a4c}
input,button{font:inherit;padding:10px;min-height:44px}input{width:7em}small{opacity:.75}</style></head><body>
<h1>O 5 V do SL-3</h1><p>Mais baixo visto por esta p&aacute;gina<b id="l">...</b><span id="v"></span></p>
<p>Agora: <span id="n">...</span><br>Maior queda desde o rein&iacute;cio: <span id="d">...</span></p>
<p><button id="r">Zerar</button></p>
<p>O que o mult&iacute;metro mostra no 5 V, bra&ccedil;o parado:<br><input id="m" inputmode="decimal" placeholder="5,02">
<button id="c">Acertar</button></p><p id="e"></p><small id="s"></small><script>
let low=null;const $=i=>document.getElementById(i),f=x=>x==null?'?':x.toFixed(2).replace('.',',')+' V';
function show(d){if(d.lowest_v!=null&&(low==null||d.lowest_v<low))low=d.lowest_v;
$('l').textContent=f(low);$('l').className=low==null?'':low<4.5?'bad':'ok';
$('v').textContent=d.error?'Medidor parado: '+d.error:!d.calibrated?'Falta acertar com o mult\\u00edmetro.':low==null?'':low<4.5?'Abaixo de 4,5 V: n\\u00e3o passou.':'Acima de 4,5 V.';
$('n').textContent=f(d.rail_v);$('d').textContent=f(d.drop_v);
$('s').textContent='Medindo h\\u00e1 '+d.watched_s+' s, '+d.readings+' leituras. Ponto do R304: '+f(d.point_v)}
async function go(q){try{const r=await fetch('/rail'+(q||''),{method:q?'POST':'GET'}),d=await r.json();
if(d.error&&!r.ok)$('e').textContent=d.error;else{$('e').textContent='';show(d)}return r.ok}
catch(x){$('e').textContent='O Pico n\\u00e3o respondeu (reiniciando?). O mais baixo continua guardado aqui.'}}
$('r').onclick=()=>{low=null;go('?restart=1')};
$('c').onclick=async()=>{low=null;if(await go('?volts='+encodeURIComponent($('m').value.replace(',','.'))))low=null};
go();setInterval(go,2000)</script></body></html>"""
