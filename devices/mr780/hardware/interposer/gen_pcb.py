"""Builds interposer.kicad_pcb from the schematic: board outline, placement, net classes and ground pours.
Routing is done by route.sh (Freerouting); this script only places.

Run with KiCad's own Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 gen_pcb.py

Board coordinates below are mm from the top-left corner, as the board stands in the amp: top edge up, J1 (to CN8)
on the top edge, J2 (to the display) on the left edge, the Pico on the right with its antenna end up.
"""
import os, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexp import parse

CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FPLIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
OUT = os.path.join(HERE, "interposer.kicad_pcb")
W, H = 42.0, 76.0
OX, OY = 100.0, 100.0          # board origin on the KiCad sheet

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
P = {"J1": (21.0, 5.0, 180), "J2": (5.0, 26.5, 270), "A1": (38.5, 72.0, 180), "U1": (29.6, 50.0, 0)}
# under the Pico, right column: the resistors that go to GP2..GP10 (right-hand pin row)
for i, r in enumerate(["R10", "R6", "R5", "R4", "R26", "R12", "R3", "R2", "R1"]):
    P[r] = (35.4, 37.0 + i * 3.4, 90)
# under the Pico, left column
for i, r in enumerate(["R13", "R11", "C1", "R7", "R8", "R9"]):
    P[r] = (23.8, 37.0 + i * 3.4, 90)
# left region: the button pressers, one row each: Q, gate resistor, pull-down
for k in range(6):
    y = 43.5 + k * 5.0
    P["Q%d" % (k + 1)] = (3.2, y, 0)
    P["R%d" % (14 + k)] = (7.4, y, 90)
    P["R%d" % (20 + k)] = (10.4, y, 90)
    P["R%d" % (27 + k)] = (13.4, y, 90)          # rev 2: the 470 R in series with the line
# power, bottom-left
P.update({"C2": (2.6, 73.4, 0), "D1": (7.2, 73.4, 0), "C3": (11.6, 73.4, 0), "C4": (15.2, 73.4, 0)})
# test points, one column between the pressers and the Pico
for i in range(11):
    P["TP%d" % (i + 1)] = (16.4, 43.0 + i * 2.6, 0)
# rev 2, under the Pico: U1's I1 pull-downs below U1, the AGND link by pin 33
P.update({"R33": (27.0, 58.6, 90), "R34": (29.6, 58.6, 90), "R35": (32.2, 58.6, 90), "R46": (23.8, 57.4, 90)})
# rev 2, still 76 mm tall: the knob, monitor and I2C resistors in two rows under the Pico, below U1's pull-downs;
# the temperature sensor top-right in the open (not under the Pico, which warms it), beside the I2C pads; the UART/I2C pads
# standing in the top-right corner beside J1
for i, r in enumerate(["R36", "R37", "R38", "R39", "R40", "R41", "R42", "R43", "R44", "R45"]):
    P[r] = (24.4 + (i % 4) * 2.6, 62.2 + (i // 4) * 3.6, 90)
P.update({"U2": (32.6, 15.5, 90), "C5": (33.0, 20.6, 0), "J3": (39.3, 3.0, 0)})
# rev 2.2, under the Pico, just above U1: the 4.7k in series with U1's I0 inputs (pins 2 and 5 on its left, 11 on its right)
P.update({"R47": (27.6, 42.6, 0), "R48": (27.6, 40.6, 0), "R49": (32.0, 42.6, 0)})

# J1, J2: the footprint is the JUSHUO AFA07's, the part fitted is HDGC 1.0K-FX-21PWB (same housing: 20.00 / 22.10 /
# 28.00 mm, 1.00 mm pitch, 0.60 mm signal pads). Their drawings put the two mounting tabs' pads a little apart, so each
# mounting pad here covers both: JUSHUO's 2.60 x 3.00 at (12.35, -1.205) grown 0.15 mm outwards and 0.50 mm towards
# the cable entry (HDGC: 2.3 x 2.6, up to 0.43 mm further that way). Footprint coordinates, mm.
FFC_MP = (12.425, -0.955, 2.75, 3.50)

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
ds.m_CopperEdgeClearance = pcbnew.FromMM(0.3)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetClearance(pcbnew.FromMM(0.2)); nc.SetTrackWidth(pcbnew.FromMM(0.25))
nc.SetViaDiameter(pcbnew.FromMM(0.6)); nc.SetViaDrill(pcbnew.FromMM(0.3))
pw = pcbnew.NETCLASS("Power")
pw.SetClearance(pcbnew.FromMM(0.2)); pw.SetTrackWidth(pcbnew.FromMM(0.5))
pw.SetViaDiameter(pcbnew.FromMM(0.8)); pw.SetViaDrill(pcbnew.FromMM(0.4))
ds.m_NetSettings.SetNetclass("Power", pw)
for n in ("/GND", "/L4", "/L18", "/VSYS"):
    ds.m_NetSettings.SetNetclassPatternAssignment(n, "Power")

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
    fp = pcbnew.FootprintLoad(FPLIB + lib + ".pretty", name)
    fp.SetReference(ref); fp.SetValue(value)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetPath(pcbnew.KIID_PATH("/" + sym_uuid))
    fp.SetSheetname("/"); fp.SetSheetfile("interposer.kicad_sch")
    if ref == "A1":
        # parts sit under the socketed Pico (8.5 mm sockets): its courtyard is not a keep-out here
        # (moved to a user layer, not removed: removing items through KiCad 10's Python crashes the save)
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_CrtYd: g.SetLayer(pcbnew.User_1)
        fp.SetAllowMissingCourtyard(True)
    if ref in ("J1", "J2"):
        mx, my, mw, mh = FFC_MP
        for pad in fp.Pads():           # the footprint is still at the origin, unrotated
            if pad.GetNumber() == "MP":
                side = 1 if pad.GetPosition().x > 0 else -1
                pad.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(side * mx), pcbnew.FromMM(my)))
                pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(pcbnew.FromMM(mw), pcbnew.FromMM(mh)))
        # the outline's two slanted ends now run onto the wider pads: off the silkscreen (to the fab layer)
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
    if ref.startswith("TP"):
        fp.Reference().SetVisible(False)    # the number beside the pad instead (silk below)
    if ref in ("R13", "R11", "C1", "R7", "R8", "R9"):      # under the Pico, left column: label on the right
        fp.Reference().SetPosition(pt(x + 1.5, y)); fp.Reference().SetTextAngleDegrees(90)
    if ref == "R46":
        fp.Reference().SetPosition(pt(x, y + 2.4)); fp.Reference().SetTextAngleDegrees(0)
    if ref == "Q1":
        fp.Reference().SetPosition(pt(x + 2.6, y - 1.6)); fp.Reference().SetTextAngleDegrees(0)

# GND pour on both layers (filled after routing). Left out of the board exported for the router (NO_ZONES=1),
# so GND is routed as a net and every GND pad gets a real path, as on the HAT.
for layer in (() if os.environ.get("NO_ZONES") else (pcbnew.F_Cu, pcbnew.B_Cu)):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer); z.SetNet(nets["/GND"])
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)):
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    z.SetLocalClearance(pcbnew.FromMM(0.3))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)

# a 0.5 mm band along the edges where the router may not put tracks or vias (it does not know the edge clearance)
for x1, y1, x2, y2 in ((0, 0, W, 0.5), (0, H - 0.5, W, H), (0, 0, 0.5, H), (W - 0.5, 0, W, H)):
    k = pcbnew.ZONE(b)
    k.SetIsRuleArea(True)
    k.SetDoNotAllowTracks(True); k.SetDoNotAllowVias(True)
    k.SetDoNotAllowZoneFills(False); k.SetDoNotAllowPads(False); k.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); k.SetLayerSet(ls)
    ol = k.Outline(); ol.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    b.Add(k)

# silkscreen notes
def text(s, x, y, size=1.0, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(pt(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    t.SetTextThickness(pcbnew.FromMM(size * 0.15))
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    b.Add(t)
    return t
text("J1: TO CN8", 9.0, 64.5, 0.9, pcbnew.B_SilkS)
text("J2: TO DISPLAY", 9.0, 66.5, 0.9, pcbnew.B_SilkS)
text("MR780 PONTE r2.2", 9.0, 68.5, 0.9, pcbnew.B_SilkS)
for i in range(11):
    x, y, _ = P["TP%d" % (i + 1)]
    t = text(str(i + 1), x + 1.5, y, 0.8)
# J3 pad names, below the pads (J3 runs left to right from pad 1)
for i, name in enumerate(("GND", "3V3", "TX", "RX", "SDA", "SCL")):
    text(name, P["J3"][0] - 2.6, P["J3"][1] + i * 2.54, 0.8)      # J3 runs down from pad 1; names on its left
# the Pico's USB-receptacle outline (silk, y 68.96-70.18) crosses R45's pad: moved to the fab layer
for g in b.FindFootprintByReference("A1").GraphicalItems():
    if g.GetLayer() == pcbnew.F_SilkS and hasattr(g, "GetStart"):
        ys = [pcbnew.ToMM(v.y) - 100 for v in (g.GetStart(), g.GetEnd())]
        if 68.9 < min(ys) and max(ys) < 70.2: g.SetLayer(pcbnew.F_Fab)
j3 = b.FindFootprintByReference("J3")       # pads only: nothing fitted, nothing in the BOM or the placement file
j3.SetAttributes(j3.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
j3.SetDNP(True)
j3.Reference().SetVisible(False)                 # the pad names say what it is
# the two rows of resistors under the Pico: reference on the right of each part, not between the rows
for r in ("R36", "R37", "R38", "R39", "R40", "R41", "R42", "R43", "R44", "R45", "R47", "R48", "R49"):
    f = b.FindFootprintByReference(r); x, y, _ = P[r]
    f.Reference().SetVisible(False)          # under the socketed Pico: a label there is never seen
b.FindFootprintByReference("U2").Reference().SetVisible(False)   # no room beside it; the doc names it
for r, dx, dy in (("C5", -2.4, 0),):
    f = b.FindFootprintByReference(r); x, y, _ = P[r]
    f.Reference().SetPosition(pt(x + dx, y + dy)); f.Reference().SetTextAngleDegrees(0)

b.Save(OUT)
# report pin positions that decide orientation
for ref, pins in (("J1", ("1", "21")), ("J2", ("1", "21")), ("A1", ("1", "20", "21", "39"))):
    fp = b.FindFootprintByReference(ref)
    for pad in fp.Pads():
        if pad.GetNumber() in pins:
            p = pad.GetPosition()
            print(ref, pad.GetNumber(), round(pcbnew.ToMM(p.x) - OX, 2), round(pcbnew.ToMM(p.y) - OY, 2))
print("saved", OUT, len(comps), "footprints")
