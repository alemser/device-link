"""Routing in three steps, with Freerouting run separately (freeroute.sh, needs a desktop session):

  route.py --export   fresh board from gen_pcb.py -> interposer.dsn
  freeroute.sh        interposer.dsn -> interposer.ses
  route.py --import   fresh board from gen_pcb.py + the tracks and vias of interposer.ses, ground pours filled

Run with KiCad's Python: /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
The import reads the session file itself and always starts from a fresh board:
removing tracks through KiCad 10's Python leaves the track list unusable.
"""
import math, os, re, subprocess, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexp import parse

PCB = os.path.join(HERE, "interposer.kicad_pcb")
DSN, SES = os.path.join(HERE, "interposer.dsn"), os.path.join(HERE, "interposer.ses")
MIN_SEGMENT_NM = 10_000


def fresh(zones=True):
    env = dict(os.environ, **({} if zones else {"NO_ZONES": "1"}))
    subprocess.run([sys.executable, os.path.join(HERE, "gen_pcb.py")], check=True, capture_output=True, env=env)
    return pcbnew.LoadBoard(PCB)


def add_routes(board, path):
    ses = parse(open(path).read())
    routes = next(x for x in ses if isinstance(x, list) and x[0] == "routes")
    res = next(x for x in routes if isinstance(x, list) and x[0] == "resolution")
    scale = 1e3 / float(res[2])
    layers = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
    netout = next(x for x in routes if isinstance(x, list) and x[0] == "network_out")
    nt = nv = 0
    for net in netout[1:]:
        ni = board.FindNet(net[1].strip('"'))
        for item in net[2:]:
            if item[0] == "wire":
                p = item[1]
                layer, width = layers[p[1].strip('"')], int(float(p[2]) * scale)
                v = [float(a) for a in p[3:] if not isinstance(a, list)]
                pts = [(int(v[i] * scale), int(-v[i + 1] * scale)) for i in range(0, len(v), 2)]
                kept = pts[:1]
                for q in pts[1:]:
                    if math.dist(q, kept[-1]) >= MIN_SEGMENT_NM: kept.append(q)
                    elif len(kept) > 1: kept[-1] = q
                for a, b in zip(kept, kept[1:]):
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(pcbnew.VECTOR2I(*a)); t.SetEnd(pcbnew.VECTOR2I(*b))
                    t.SetWidth(width); t.SetLayer(layer); t.SetNet(ni)
                    board.Add(t); nt += 1
            elif item[0] == "via":
                dia, drill = (int(x) for x in re.findall(r"(\d+):(\d+)", item[1])[0])
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pcbnew.VECTOR2I(int(float(item[2]) * scale), int(-float(item[3]) * scale)))
                v.SetWidth(dia * 1000); v.SetDrill(drill * 1000)
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(ni)
                board.Add(v); nv += 1
    print(nt, "track segments,", nv, "vias")


# ---- GND stitching ----------------------------------------------------------------------------------------------------
OX, OY, W, H = 100.0, 100.0, 54.0, 44.0
ANTENNA = (0.0, 15.31, 11.6, 28.69)    # gen_pcb.py's antenna keep-out plus 1 mm, board mm
HOLES = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]
HOLE_KEEP = 3.3 + 0.4                  # gen_pcb.py's copper keep-out round each hole, plus a margin
# gen_pcb.py's keep-outs between neighbouring socket pins (no via there either), board mm
PIN_GAPS = [(51.0 - (k + 1) * 2.54 + 0.6, row - 3.0, 51.0 - k * 2.54 - 0.6, row + 3.0)
            for row in (H / 2 - 8.89, H / 2 + 8.89) for k in list(range(0, 7)) + list(range(12, 19))]
VIA_R, VIA_DRILL, VIA_KEEP, FRAGMENT_KEEP = 0.3, 0.3, 0.3, 0.2


def via_site_test(board, keep=VIA_KEEP):
    segs, boxes = [], []
    for t in board.Tracks():
        if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() == "/GND": continue
        pts = [(pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY) for v in (t.GetStart(), t.GetEnd())]
        w = t.GetWidth(pcbnew.F_Cu) if t.Type() == pcbnew.PCB_VIA_T else t.GetWidth()
        # the isolated lines (4, 5, 17) keep 0.8 mm from everything: count the extra as width
        extra = 0.8 - keep if t.GetNetname() in ("/L4", "/L5", "/L17") else 0.0
        segs.append((pts[0], pts[1], pcbnew.ToMM(w) / 2 + extra))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            boxes.append((pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetTop()) - OY,
                          pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY))

    def seg_dist(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        t = 0 if l2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
        return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

    def clear(x, y):
        ax1, ay1, ax2, ay2 = ANTENNA
        ok = not (ax1 < x < ax2 and ay1 < y < ay2) and not (x < 7.5 and 10.3 < y < H - 10.3)
        ok = ok and 1.0 < x < W - 1.0 and 1.0 < y < H - 1.0
        ok = ok and all(math.hypot(x - hx, y - hy) > HOLE_KEEP for hx, hy in HOLES)
        ok = ok and not any(x1 - VIA_R - keep < x < x2 + VIA_R + keep and y1 - VIA_R - keep < y < y2 + VIA_R + keep
                            for x1, y1, x2, y2 in PIN_GAPS)
        ok = ok and all(seg_dist((x, y), a, b) > w + VIA_R + keep for a, b, w in segs)
        return ok and all(not (x1 - VIA_R - keep < x < x2 + VIA_R + keep and y1 - VIA_R - keep < y < y2 + VIA_R + keep)
                          for x1, y1, x2, y2 in boxes)

    def add(x, y): segs.append(((x, y), (x, y), VIA_R))
    return clear, add


def add_gnd_via(board, x, y):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y)))
    v.SetWidth(pcbnew.FromMM(2 * VIA_R)); v.SetDrill(pcbnew.FromMM(VIA_DRILL))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(board.FindNet("/GND"))
    board.Add(v)


def gnd_on_both(board):
    """inside(x, y): the via's whole pad lands on filled GND on both layers (needs a fill first)."""
    polys = [z.GetFilledPolysList(l) for z in board.Zones() if not z.GetIsRuleArea()
             for l in (pcbnew.F_Cu, pcbnew.B_Cu) if z.IsOnLayer(l)]
    def inside(x, y):
        c = pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
        pts = [c] + ring(c.x, c.y, VIA_R)
        return all(any(all(p.Outline(i).PointInside(q) for q in pts) for i in range(p.OutlineCount())) for p in polys)
    return inside


def stitch(board, pitch=2.5):
    clear, add = via_site_test(board)
    inside = gnd_on_both(board)
    n, y = 0, 1.5
    while y < H - 1.2:
        x = 1.5
        while x < W - 1.2:
            if clear(x, y) and inside(x, y): add_gnd_via(board, x, y); add(x, y); n += 1
            x += pitch
        y += pitch
    print(n, "GND stitching vias")


def ring(cx, cy, r):
    return [pcbnew.VECTOR2I(int(cx + pcbnew.FromMM(r) * math.cos(k * math.pi / 8)),
                            int(cy + pcbnew.FromMM(r) * math.sin(k * math.pi / 8))) for k in range(16)]


def stitch_fragments(board, step=0.25):
    vias = [t.GetPosition() for t in board.Tracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "/GND"]
    clear, add = via_site_test(board, FRAGMENT_KEEP)
    added = 0
    for zone in board.Zones():
        if zone.GetIsRuleArea(): continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not zone.IsOnLayer(layer): continue
            polys = zone.GetFilledPolysList(layer)
            for i in range(polys.OutlineCount()):
                outline = polys.Outline(i)
                if any(outline.PointInside(q) for v in vias for q in ring(v.x, v.y, 0.9)): continue
                box, found = outline.BBox(), None
                x = pcbnew.ToMM(box.GetLeft()) - OX
                while found is None and x < pcbnew.ToMM(box.GetRight()) - OX:
                    y = pcbnew.ToMM(box.GetTop()) - OY
                    while y < pcbnew.ToMM(box.GetBottom()) - OY:
                        c = pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
                        if clear(x, y) and all(outline.PointInside(q) for q in [c] + ring(c.x, c.y, VIA_R)):
                            found = (x, y); break
                        y += step
                    x += step
                if found:
                    add_gnd_via(board, *found); add(*found)
                    vias.append(pcbnew.VECTOR2I(pcbnew.FromMM(OX + found[0]), pcbnew.FromMM(OY + found[1])))
                    added += 1
    return added


ISO_NETS, ISO_KEEP = ("/L4", "/L5", "/L17"), 0.8


def drop_gnd_near_isolated(board):
    """The router keeps only 0.2 mm from lines 4, 5 and 17 (it can't read interposer.kicad_dru). Ground tracks it put
    closer than 0.8 mm are taken out: the pours and the stitching vias join the ground instead, and DRC then says
    whether every ground pad is still connected."""
    def segs_of(pred):
        out = []
        for t in board.Tracks():
            if not pred(t): continue
            a = (pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetStart().y))
            e = (pcbnew.ToMM(t.GetEnd().x), pcbnew.ToMM(t.GetEnd().y))
            r = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu) if t.Type() == pcbnew.PCB_VIA_T else t.GetWidth()) / 2
            lay = None if t.Type() == pcbnew.PCB_VIA_T else t.GetLayer()
            out.append((t, a, e, r, lay))
        return out
    def d_seg(p1, p2, q1, q2):
        def d_pt(p, a, b):
            dx, dy = b[0] - a[0], b[1] - a[1]; l2 = dx * dx + dy * dy
            u = 0 if l2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
            return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)
        return min(d_pt(p1, q1, q2), d_pt(p2, q1, q2), d_pt(q1, p1, p2), d_pt(q2, p1, p2))
    iso = segs_of(lambda t: t.GetNetname() in ISO_NETS)
    for fp in board.GetFootprints():          # the connectors' pads of lines 4, 5, 17, as segments along their length
        for p in fp.Pads():
            if p.GetNetname() in ISO_NETS:
                bb = p.GetBoundingBox(); w = pcbnew.ToMM(bb.GetWidth()); h = pcbnew.ToMM(bb.GetHeight())
                cx, cy = pcbnew.ToMM(bb.GetCenter().x), pcbnew.ToMM(bb.GetCenter().y)
                r = min(w, h) / 2
                a, e = ((cx, cy - h / 2 + r), (cx, cy + h / 2 - r)) if h > w else ((cx - w / 2 + r, cy), (cx + w / 2 - r, cy))
                iso.append((None, a, e, r, p.GetLayer() if not p.IsOnLayer(pcbnew.B_Cu) else None))
    gone = []
    for t, a, e, r, lay in segs_of(lambda t: t.GetNetname() == "/GND"):
        for _, ia, ie, ir, ilay in iso:
            if lay is not None and ilay is not None and lay != ilay: continue
            if d_seg(a, e, ia, ie) - r - ir < ISO_KEEP + 0.01:
                gone.append(t); break
    for t in gone: board.Remove(t)
    print(len(gone), "ground tracks/vias removed for being within 0.8 mm of lines 4, 5, 17")


if sys.argv[1:] == ["--export"]:
    b = fresh(zones=False)
    assert pcbnew.ExportSpecctraDSN(b, DSN)
    # the router's own gap a little over the board's 0.2 mm, so its rounding never lands under it
    d = open(DSN).read().replace("(clearance 200)", "(clearance 230)")
    open(DSN, "w").write(d)
    print("wrote", DSN)
elif sys.argv[1:] == ["--import"]:
    b = fresh()
    add_routes(b, SES)
    drop_gnd_near_isolated(b)
    filler = pcbnew.ZONE_FILLER(b)
    filler.Fill(b.Zones())
    stitch(b)
    filler.Fill(b.Zones())
    extra = stitch_fragments(b)
    if extra: filler.Fill(b.Zones())
    print(extra, "GND vias for pour fragments that had none")
    b.Save(PCB)
    print("saved", PCB)
else:
    sys.exit(__doc__)
