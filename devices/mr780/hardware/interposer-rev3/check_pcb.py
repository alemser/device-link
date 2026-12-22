"""Checks the routed board for what DRC can't be trusted to say alone. Run with KiCad's Python.

1. Lines 4, 5 and 17: their copper, measured edge to edge, at least 0.8 mm from every Pico pad and from all ground
   copper (tracks, vias, pads, filled pours), on the same layer.
2. No amp line (1-21, either side of U1) passes on the top between two adjacent socket pins of the same row: each
   crosses a pin row only in the gap of pins 9-12 / 29-32, on the back, or not at all.
3. No copper under the antenna end (the keep-out areas of gen_pcb.py) except the socket pads.
4. Nothing within 3.3 mm of a mounting hole's centre.
"""
import math, os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "interposer.kicad_pcb"))
OX = OY = 100.0
mm = lambda v: pcbnew.ToMM(v)
bad = 0
def fail(s):
    global bad
    print("FAIL", s); bad += 1

ISO = ("/L4", "/L5", "/L17")
filler = pcbnew.ZONE_FILLER(b); filler.Fill(b.Zones())

def shapes(net_pred, layer):
    out = []
    for t in b.Tracks():
        if net_pred(t.GetNetname()) and t.IsOnLayer(layer):
            out.append((t.GetNetname(), t.GetEffectiveShape(layer)))
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if net_pred(p.GetNetname()) and p.IsOnLayer(layer):
                out.append((fp.GetReference() + "." + p.GetNumber(), p.GetEffectiveShape(layer)))
    return out

for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    iso = shapes(lambda n: n in ISO, layer)
    pico = [(fp_ref, s) for fp in b.GetFootprints() if fp.GetReference() == "A1"
            for p in fp.Pads() if p.IsOnLayer(layer) for fp_ref, s in [("A1." + p.GetNumber(), p.GetEffectiveShape(layer))]]
    gnd = shapes(lambda n: n == "/GND", layer)
    worst = {}
    for name, s in iso:
        for oname, o in pico + gnd:
            d = mm(s.GetClearance(o)) if hasattr(s, "GetClearance") else None
            if d is None: continue
            key = (name, oname)
            worst[key] = min(worst.get(key, 99), d)
    lname = b.GetLayerName(layer)
    m = min(worst.values()) if worst else 99
    for (n, o), d in sorted(worst.items(), key=lambda kv: kv[1])[:3]:
        print("%s: %s to %s %.2f mm" % (lname, n, o, d))
    if m < 0.8 - 1e-3: fail("%s: isolated line %.2f mm from Pico/GND" % (lname, m))

# pours: sample points along every isolated track and check against the fill
for z in b.Zones():
    if z.GetNetname() != "/GND" or z.GetIsRuleArea(): continue
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        if not z.IsOnLayer(layer): continue
        poly = z.GetFilledPolysList(layer)
        worst = 99
        for t in b.Tracks():
            if t.GetNetname() not in ISO or not t.IsOnLayer(layer): continue
            r = mm(t.GetWidth()) / 2 if t.Type() != pcbnew.PCB_VIA_T else mm(t.GetWidth(layer)) / 2
            a, c = t.GetStart(), t.GetEnd()
            n = max(2, int(mm((c - a).EuclideanNorm()) / 0.05))
            for k in range(n + 1):
                p = pcbnew.VECTOR2I(int(a.x + (c.x - a.x) * k / n), int(a.y + (c.y - a.y) * k / n))
                d = mm(int(math.sqrt(poly.SquaredDistance(p)))) - r
                worst = min(worst, d)
        for fp in b.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() in ISO and p.IsOnLayer(layer):
                    # the pad's real outline (the connector's pads have rounded corners), not its bounding box
                    ps = pcbnew.SHAPE_POLY_SET()
                    p.TransformShapeToPolygon(ps, layer, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_INSIDE)
                    for i in range(ps.OutlineCount()):
                        o = ps.Outline(i)
                        for k in range(o.PointCount()):
                            worst = min(worst, mm(int(math.sqrt(poly.SquaredDistance(o.CPoint(k))))))
        print("%s GND pour to isolated copper: %.2f mm" % (b.GetLayerName(layer), worst))
        if worst < 0.8 - 0.06: fail("pour %.2f mm from an isolated line on %s" % (worst, b.GetLayerName(layer)))

# 2. amp lines between socket pins, on the top (the SMD sockets have no pads on the back): no track of an amp line
#    inside the box between two neighbouring pins of a row, as wide as the gap between their pads and as tall as the
#    pads reach (3 mm either side of the row)
H = 44.0
ROWS = (H / 2 - 8.89, H / 2 + 8.89)
a1 = b.FindFootprintByReference("A1")
rows = {r: [] for r in ROWS}
for p in a1.Pads():
    c = p.GetPosition(); y = mm(c.y) - OY
    rows[min(ROWS, key=lambda r: abs(r - y))].append((mm(c.x) - OX, int(p.GetNumber())))
assert all(len(v) == 16 for v in rows.values()), {k: len(v) for k, v in rows.items()}
amp = lambda n: n.startswith("/L")
checked = 0
for y, pins in rows.items():
    pins.sort()
    for (x1, n1), (x2, n2) in zip(pins, pins[1:]):
        if x2 - x1 > 3: continue          # the gap of pins 9-12 / 29-32
        bx1, bx2, by1, by2 = x1 + 0.51, x2 - 0.51, y - 3.0, y + 3.0
        checked += 1
        for t in b.Tracks():
            if not amp(t.GetNetname()) or t.Type() == pcbnew.PCB_VIA_T or not t.IsOnLayer(pcbnew.F_Cu): continue
            r = mm(t.GetWidth()) / 2
            a, e = t.GetStart(), t.GetEnd()
            n = max(2, int(mm((e - a).EuclideanNorm()) / 0.05))
            for k in range(n + 1):
                px = mm(a.x + (e.x - a.x) * k / n) - OX; py = mm(a.y + (e.y - a.y) * k / n) - OY
                if bx1 - r < px < bx2 + r and by1 - r < py < by2 + r:
                    fail("%s between pins %d and %d" % (t.GetNetname(), n1, n2)); break
print("%d gaps between neighbouring socket pins checked" % checked)

# 3. antenna end
ANT = [(0.0, ROWS[0] + 3.2, 10.6, ROWS[1] - 3.2), (0.0, ROWS[0] - 1.8, 6.5, ROWS[1] + 1.8)]
for t in b.Tracks():
    for v in (t.GetStart(), t.GetEnd()):
        x, y = mm(v.x) - OX, mm(v.y) - OY
        if any(x1 < x < x2 and y1 < y < y2 for x1, y1, x2, y2 in ANT): fail("copper under the antenna: %s" % t.GetNetname())
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        if not z.IsOnLayer(layer): continue
        poly = z.GetFilledPolysList(layer)
        for x1, y1, x2, y2 in ANT:
            for i in range(11):
                for j in range(11):
                    p = pcbnew.VECTOR2I(pcbnew.FromMM(OX + x1 + 0.3 + (x2 - x1 - 0.6) * i / 10),
                                        pcbnew.FromMM(OY + y1 + 0.3 + (y2 - y1 - 0.6) * j / 10))
                    if poly.Contains(p): fail("pour under the antenna at %s" % p)

# 4. holes
for ref in ("H1", "H2", "H3", "H4"):
    c = b.FindFootprintByReference(ref).GetPosition()
    for t in b.Tracks():
        r = mm(t.GetWidth()) / 2
        a, e = t.GetStart(), t.GetEnd()
        n = max(2, int(mm((e - a).EuclideanNorm()) / 0.1))
        for k in range(n + 1):
            p = (a.x + (e.x - a.x) * k / n, a.y + (e.y - a.y) * k / n)
            if mm(int(math.hypot(p[0] - c.x, p[1] - c.y))) - r < 3.3 - 0.05:
                fail("%s near %s" % (t.GetNetname(), ref)); break
    for z in b.Zones():
        if z.GetIsRuleArea(): continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if z.IsOnLayer(layer):
                d = mm(int(math.sqrt(z.GetFilledPolysList(layer).SquaredDistance(c))))
                if d < 3.3 - 0.05: fail("pour %.2f mm from %s" % (d, ref))

print("OK: board checks hold" if not bad else "%d problems" % bad)
sys.exit(1 if bad else 0)
