"""Builds interposer.kicad_pcb (rev 3) from the schematic: outline, mounting holes, placement, net classes, pours.
Routing is done by route.py and Freerouting; this script only places.

Run with KiCad's own Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 gen_pcb.py

Board mm from the top-left corner, y down. 54 x 44 mm. J1 (to CN8) on the top edge, J2 (to the display) on the
bottom edge, the straight lines run top to bottom under the middle of the Pico, which lies across the board on four
1x8 sockets: USB end right, antenna end left over the board's left edge, with no copper under it.

Rev 3.1: the sockets are SMD (gen_footprint.py), their pads reach 3 mm either side of each pin row, so the board is
2 mm taller than rev 3 (42 mm) to keep them 0.8 mm from the connectors' pads. Nothing is soldered by hand.
"""
import os, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexp import parse

CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FPLIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
LOCAL = {"interposer": os.path.join(HERE, "footprints", "interposer.pretty")}
OUT = os.path.join(HERE, "interposer.kicad_pcb")
W, H = 54.0, 44.0
OX, OY = 100.0, 100.0
CX = W / 2

# ---- netlist from the schematic -------------------------------------------------------------------------------------
net_file = os.path.join(tempfile.mkdtemp(), "i.net")
subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", net_file,
                os.path.join(HERE, "interposer.kicad_sch")], check=True, capture_output=True)
tree = parse(open(net_file).read())
def field(e, k):
    for c in e:
        if isinstance(c, list) and c[0] == k: return c[1].strip('"')
comps, pin_net = {}, {}
for sec in tree:
    if isinstance(sec, list) and sec[0] == "components":
        for c in sec[1:]:
            comps[field(c, "ref")] = (field(c, "value"), field(c, "footprint"), field(c, "tstamps"))
    if isinstance(sec, list) and sec[0] == "nets":
        for n in sec[1:]:
            name = field(n, "name")
            for node in n:
                if isinstance(node, list) and node[0] == "node":
                    pin_net[(field(node, "ref"), field(node, "pin"))] = name

# ---- placement: ref -> (x, y, rotation) in board mm ----------------------------------------------------------------
ROW_A, ROW_B = H / 2 - 8.89, H / 2 + 8.89          # the Pico's two pin rows: pins 1-20 (top), 21-40 (bottom)
PIN1_X = 51.0                                      # pin 1 (and 40) at the right, pin 20 (and 21) at the left
P = {"J1": (CX, 5.0, 180), "J2": (CX, H - 5.0, 0), "A1": (PIN1_X, ROW_A, 270)}
# right of the lines, between the Pico's rows (under it): U1 and its resistors
P["U1"] = (43.0, H / 2, 0)
# two columns of seven, between the inner ends of the socket pads (row + 3 mm) with 0.6 mm to spare
COL = [H / 2 - 4.95 + i * 1.65 for i in range(7)]
for ref, y in zip(("R10", "R11", "R6", "R17", "R7", "R8", "R9"), COL): P[ref] = (37.0, y, 0)
for ref, y in zip(("R22", "C1", "C2", "R4", "R5", "R15", "R16"), COL): P[ref] = (48.8, y, 0)
for ref in ("R4", "R5"):                 # their Pico end (pad 1) to the right, where GP0 and GP1 come down
    P[ref] = P[ref][:2] + (180,)
# top-right corner, outside the Pico: lines 1-3 from J1 to U1 (1k) and to the Pico's reader
for i, ref in enumerate(("R1", "R2", "R3", "R12", "R13", "R14")):
    P[ref] = (42.3 + i * 1.75, 8.6, 90)
# bottom-right corner, outside the Pico: D1 to VSYS, its capacitors
P.update({"D1": (45.5, H - 9.0, 0), "C4": (44.2, H - 5.6, 90), "C5": (46.2, H - 5.6, 90)})
# left of the lines, between the rows (clear of the antenna keep-out): F1 on line 18, C3, the line 6 and line 21
# resistors
P.update({"F1": (12.8, H / 2 - 2.5, 90), "C3": (12.8, H / 2 + 2.8, 90),
          "R18": (18.0, H / 2 - 4.0, 90), "R19": (15.6, H / 2 - 4.0, 90)})
# the one test point, GND, top-left corner
P["TP1"] = (10.0, 2.6, 0)
# M3 holes, 3.5 mm from each corner
HOLES = {"H1": (3.5, 3.5), "H2": (W - 3.5, 3.5), "H3": (3.5, H - 3.5), "H4": (W - 3.5, H - 3.5)}
for r, (x, y) in HOLES.items(): P[r] = (x, y, 0)
HOLE_KEEP = 3.3          # radius kept clear of copper: an M3 nylon screw head (5.5 mm) and a washer's edge

FFC_MP = (12.425, -0.955, 2.75, 3.50)               # as on rev 2.2: mounting pads that take the JUSHUO or the HDGC part

missing = set(comps) - set(P)
assert not missing, missing

# ---- board -----------------------------------------------------------------------------------------------------------
b = pcbnew.BOARD()
b.SetCopperLayerCount(2)
ds = b.GetDesignSettings()
ds.m_MinClearance = pcbnew.FromMM(0.15)
ds.m_TrackMinWidth = pcbnew.FromMM(0.15)
ds.m_ViasMinSize = pcbnew.FromMM(0.5)
ds.m_MinThroughDrill = pcbnew.FromMM(0.3)
ds.m_CopperEdgeClearance = pcbnew.FromMM(0.5)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetClearance(pcbnew.FromMM(0.2)); nc.SetTrackWidth(pcbnew.FromMM(0.25))
nc.SetViaDiameter(pcbnew.FromMM(0.6)); nc.SetViaDrill(pcbnew.FromMM(0.3))
pw = pcbnew.NETCLASS("Power")
pw.SetClearance(pcbnew.FromMM(0.2)); pw.SetTrackWidth(pcbnew.FromMM(0.4))
pw.SetViaDiameter(pcbnew.FromMM(0.8)); pw.SetViaDrill(pcbnew.FromMM(0.4))
ds.m_NetSettings.SetNetclass("Power", pw)
for n in ("/GND", "/L18", "/L18F", "/VSYS", "/VU1"):
    ds.m_NetSettings.SetNetclassPatternAssignment(n, "Power")
iso = pcbnew.NETCLASS("Isolated")           # lines 4, 5, 17: see set_netclasses.py (the project file is what counts)
iso.SetClearance(pcbnew.FromMM(0.2)); iso.SetTrackWidth(pcbnew.FromMM(0.4))
iso.SetViaDiameter(pcbnew.FromMM(0.8)); iso.SetViaDrill(pcbnew.FromMM(0.4))
ds.m_NetSettings.SetNetclass("Isolated", iso)
for n in ("/L4", "/L5", "/L17"):
    ds.m_NetSettings.SetNetclassPatternAssignment(n, "Isolated")

def pt(x, y): return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
rect = pcbnew.PCB_SHAPE(b)
rect.SetShape(pcbnew.SHAPE_T_RECT)
rect.SetStart(pt(0, 0)); rect.SetEnd(pt(W, H))
rect.SetLayer(pcbnew.Edge_Cuts); rect.SetWidth(pcbnew.FromMM(0.1))
b.Add(rect)

nets = {}
for name in sorted(set(pin_net.values())):
    ni = pcbnew.NETINFO_ITEM(b, name); b.Add(ni); nets[name] = ni

for ref, (value, fpid, sym_uuid) in sorted(comps.items()):
    lib, name = fpid.split(":")
    fp = pcbnew.FootprintLoad(LOCAL.get(lib, FPLIB + lib + ".pretty"), name)
    assert fp is not None, fpid
    fp.SetReference(ref); fp.SetValue(value)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetPath(pcbnew.KIID_PATH("/" + sym_uuid))
    fp.SetSheetname("/"); fp.SetSheetfile("interposer.kicad_sch")
    if ref == "A1":
        fp.SetAllowMissingCourtyard(True)
        # its outline crosses the pads of the parts under it: to the fab layer; the silk marks below say USB and antenna
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS: g.SetLayer(pcbnew.F_Fab)
    if ref in ("J1", "J2"):
        mx, my, mw, mh = FFC_MP
        for pad in fp.Pads():
            if pad.GetNumber() == "MP":
                side = 1 if pad.GetPosition().x > 0 else -1
                pad.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(side * mx), pcbnew.FromMM(my)))
                pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(pcbnew.FromMM(mw), pcbnew.FromMM(mh)))
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS and hasattr(g, "GetStart"):
                if any(mx - mw / 2 - 0.2 < abs(pcbnew.ToMM(v.x)) < mx + mw / 2 + 0.2 and
                       my - mh / 2 - 0.2 < pcbnew.ToMM(v.y) < my + mh / 2 + 0.2 for v in (g.GetStart(), g.GetEnd())):
                    g.SetLayer(pcbnew.F_Fab)
    x, y, rot = P[ref]
    fp.SetPosition(pt(x, y)); fp.SetOrientationDegrees(rot)
    b.Add(fp)
    for pad in fp.Pads():
        n = pin_net.get((ref, pad.GetNumber()))
        if n: pad.SetNet(nets[n])
    fp.Value().SetVisible(False)
    fp.Reference().SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.8), pcbnew.FromMM(0.8)))
    fp.Reference().SetTextThickness(pcbnew.FromMM(0.12))
    # under the socketed Pico a reference is never seen and there is no room for one: the doc's drawing names the parts
    fp.Reference().SetVisible(False)

# GND pour on both layers (filled after routing), except under the antenna (the Pico footprint's own keep-out) and
# around the holes. Left out of the board exported for the router (NO_ZONES=1).
for layer in (() if os.environ.get("NO_ZONES") else (pcbnew.F_Cu, pcbnew.B_Cu)):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer); z.SetNet(nets["/GND"])
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)):
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    z.SetLocalClearance(pcbnew.FromMM(0.3))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)

def keepout(points, tracks=True, vias=True, pour=True, layers=(pcbnew.F_Cu, pcbnew.B_Cu)):
    k = pcbnew.ZONE(b)
    k.SetIsRuleArea(True)
    k.SetDoNotAllowTracks(tracks); k.SetDoNotAllowVias(vias)
    k.SetDoNotAllowZoneFills(pour); k.SetDoNotAllowPads(False); k.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for l in layers: ls.AddLayer(l)
    k.SetLayerSet(ls)
    ol = k.Outline(); ol.NewOutline()
    for x, y in points: ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    b.Add(k)

import math
# a 0.6 mm band along the edges where the router may not put tracks or vias
for x1, y1, x2, y2 in ((0, 0, W, 0.6), (0, H - 0.6, W, H), (0, 0, 0.6, H), (W - 0.6, 0, W, H)):
    keepout(((x1, y1), (x2, y1), (x2, y2), (x1, y2)), pour=False)
# no copper at all around the mounting holes
for x, y in HOLES.values():
    keepout([(x + HOLE_KEEP * math.cos(a * math.pi / 12), y + HOLE_KEEP * math.sin(a * math.pi / 12)) for a in range(24)])
# the antenna: no copper under the Pico's antenna end, between the inner ends of the socket pads, out to the board's
# left edge (the pads themselves are allowed: pin 18's inner pad is GND and takes the pour beside it)
ANT = (0.0, ROW_A + 3.2, 10.6, ROW_B - 3.2)
keepout(((ANT[0], ANT[1]), (ANT[2], ANT[1]), (ANT[2], ANT[3]), (ANT[0], ANT[3])))
# no track on the top between two neighbouring socket pins (a solder crumb would join it to the pin): tracks reach
# each pad from its own end, and cross the rows only in the gap of pins 9-12 / 29-32. The back has no socket pads.
for y in (ROW_A, ROW_B):
    xs = sorted(PIN1_X - k * 2.54 for k in list(range(0, 8)) + list(range(12, 20)))
    for xa, xb in zip(xs, xs[1:]):
        if xb - xa < 3:
            keepout(((xa + 0.6, y - 3.0), (xb - 0.6, y - 3.0), (xb - 0.6, y + 3.0), (xa + 0.6, y + 3.0)),
                    pour=False, layers=(pcbnew.F_Cu,))
# and the whole width of the Pico for its last 6.5 mm (pins 19-22 there are not connected)
keepout(((0, ROW_A - 1.8), (6.5, ROW_A - 1.8), (6.5, ROW_B + 1.8), (0, ROW_B + 1.8)))

# Lines 4, 5 and 17 drawn by hand and locked (the router can't keep the 0.8 mm of interposer.kicad_dru from the Pico's
# pins and from ground, and the connector's own pads are 0.4 mm apart). Each drops to the back through a via under the
# connector's body and crosses the Pico's rows in the gap left by pins 9-12 and 29-32: line 17 at x 22.4, line 5 at
# 30.0 and line 4 at 31.2. Rev 3.1: the SMD sockets have no pads on the back, so there only ground is near them.
ISO_W = 0.4
ISO = {  # net: (connector x, via y at J1, x through the gap)
    "/L17": (21.0, 6.6, 22.4),
    "/L5": (33.0, 5.6, 30.0),
    "/L4": (34.0, 6.6, 31.2),
}
PAD_Y1, PAD_Y2 = 8.375, H - 8.375          # J1 and J2 pad centres
def track(net, layer, pts):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(pt(x1, y1)); t.SetEnd(pt(x2, y2))
        t.SetWidth(pcbnew.FromMM(ISO_W)); t.SetLayer(layer); t.SetNet(nets[net]); t.SetLocked(True); b.Add(t)
def via(net, x, y):
    v = pcbnew.PCB_VIA(b); v.SetPosition(pt(x, y)); v.SetWidth(pcbnew.FromMM(0.8)); v.SetDrill(pcbnew.FromMM(0.4))
    v.SetNet(nets[net]); v.SetLocked(True); b.Add(v)
for net, (cx, vy, gx) in ISO.items():
    vy2 = H - vy
    d = abs(gx - cx)                       # 45 degree jogs
    track(net, pcbnew.F_Cu, [(cx, PAD_Y1), (cx, vy)])
    track(net, pcbnew.F_Cu, [(cx, PAD_Y2), (cx, vy2)])
    via(net, cx, vy); via(net, cx, vy2)
    track(net, pcbnew.B_Cu, [(cx, vy), (gx, vy + d), (gx, vy2 - d), (cx, vy2)])

def text(s, x, y, size=1.0, layer=pcbnew.F_SilkS, angle=0):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(pt(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    t.SetTextThickness(pcbnew.FromMM(size * 0.15)); t.SetTextAngleDegrees(angle)
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    b.Add(t)
    return t
text("MR780 PONTE r3.1", CX, H / 2 - 3.0, 1.2, pcbnew.B_SilkS)
text("J1 CN8", 10.0, 8.3, 0.8)
text("J2 DISPLAY", 46.0, H - 1.4, 0.8)
text("USB", 52.6, H / 2, 0.8, pcbnew.F_SilkS, 90)
text("ANT", 1.4, H / 2, 0.8, pcbnew.F_SilkS, 90)
text("J1: TO CN8 (top)", CX, H / 2, 1.0, pcbnew.B_SilkS)
text("J2: TO DISPLAY (bottom)", CX, H / 2 + 2.2, 1.0, pcbnew.B_SilkS)
text("NO COPPER: ANTENNA", 5.3, H / 2, 0.8, pcbnew.B_SilkS, 90)
text("GND", 10.0, 4.6, 0.8)
for (x, y) in HOLES.values():
    text("M3", x, y + 4.4 if y < H / 2 else y - 4.4, 0.8, pcbnew.B_SilkS)

b.Save(OUT)
for ref, pins in (("J1", ("1", "21")), ("J2", ("1", "21")), ("A1", ("1", "20", "21", "40", "39", "36", "7", "14", "15", "26", "27", "34"))):
    fp = b.FindFootprintByReference(ref)
    for pad in fp.Pads():
        if pad.GetNumber() in pins:
            p = pad.GetPosition()
            print(ref, pad.GetNumber(), round(pcbnew.ToMM(p.x) - OX, 2), round(pcbnew.ToMM(p.y) - OY, 2), pad.GetNetname())
for z in b.FindFootprintByReference("A1").Zones():
    bb = z.GetBoundingBox()
    print("A1 zone", [round(pcbnew.ToMM(v) - o, 2) for v, o in ((bb.GetLeft(), OX), (bb.GetTop(), OY), (bb.GetRight(), OX), (bb.GetBottom(), OY))])
print("saved", OUT, len(comps), "footprints")
