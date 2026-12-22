"""Writes the files JLCPCB needs into fab/.

  interposer-gerbers.zip    Gerbers and drill files of the 2-layer board
  cpl.csv                   part positions (Designator, Mid X, Mid Y, Layer, Rotation)
  bom-jlc.csv               BOM in the assembler's format, one line per LCSC part

Run with KiCad's Python, after route.py --import and a clean DRC:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 make_fab.py
  (make_fab.py <board> <out dir> writes another board's files somewhere else, for a trial run)
Then lcsc_stock.py checks every BOM line against JLCPCB's parts library.

Rev 3.1. Everything fitted is on the front and is SMD: economic assembly, nothing soldered by hand. The test point
and the four holes carry no part. A1 is the Pico's footprint: what the fab fits there is four SMD 1x8 sockets, SK1 on
pins 1-8, SK2 on 13-20, SK3 on 21-28, SK4 on 33-40 (pins 9-12 and 29-32 have no socket and no pad); the Pico 2 WH
plugs in later.
"""
import csv, math, os, subprocess, sys, zipfile
from collections import OrderedDict
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "interposer.kicad_pcb")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "fab")
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"

R, C0603, C0805 = "R_0603_1608Metric", "C_0603_1608Metric", "C_0805_2012Metric"
FFC = "JUSHUO_AFA07-S21FCA-00_1x21-1MP_P1.0mm_Horizontal"

# LCSC numbers, checked in JLCPCB's parts library on 2026-12-02 (lcsc_stock.py repeats the check). Keyed by
# (value, footprint) as on the board. All the passives and D1 are "basic" parts (no setup fee).
LCSC = {
    ("1k", R): "C21190", ("4.7k", R): "C23162", ("100", R): "C22775", ("10k", R): "C25804", ("47k", R): "C25819",
    ("100k", R): "C25803", ("220", R): "C22962", ("470", R): "C23179", ("200k", R): "C25811", ("20k", R): "C4184", ("22k", R): "C31850",
    ("0", R): "C21189",                                              # UNI-ROYAL 0603WAF, 1 %
    ("100n", C0603): "C14663",                                       # CC0603KRX7R9BB104, 50 V X7R
    ("10u", C0805): "C15850",                                        # CL21A106KAYNNNE, 25 V X5R
    ("22u", C0805): "C45783",                                        # CL21A226MAQNNNE, 25 V X5R
    ("B5819W", "D_SOD-123"): "C8598",                                # B5819W SL
    ("BSS138", "SOT-23"): "C52895",                                  # onsemi BSS138
    ("74HCT157", "SOIC-16_3.9x9.9mm_P1.27mm"): "C6771",              # TI SN74HCT157DR (Nexperia 74HCT157D: C5969)
    ("LM75B (0x48)", "SOIC-8_3.9x4.9mm_P1.27mm"): "C34565",          # NXP LM75BD,118
    # rev 3, checked 2026-12-22
    ("1u", C0603): "C15849",                                         # CL10A105KB8NNNC, 50 V X5R (basic)
    ("350mA", "Fuse_1206_3216Metric"): "C70073",                     # nSMD035-24V: 350 mA hold, 750 mA trip, 24 V
}
# Parts whose BOM line is not the board's value text: footprint -> (LCSC, comment)
BY_FOOTPRINT = {
    # JLCPCB does not stock the 21-way JUSHUO AFA07; HDGC's part has the same housing (docs/interposer.md)
    FFC: ("C2914080", "1.0K-FX-21PWB (FFC 21P 1.0 mm, bottom contact, H2.5)"),
}
# Rev 3.1: SMD sockets, soldered by the fab with everything else (economic assembly). The "ZQ" (A type, left front)
# part: its mirror twin, the "YQ" (C46635844), does not fit the land pattern (gen_footprint.py).
SOCKET = ("C48641756", "HX PM2.54-1x8P TP H8.5-ZQ (SMD 1x8 female header, 2.54 mm, 8.5 mm high, staggered legs)",
          "PinSocket_1x08_P2.54mm_SMD_Staggered")
SOCKET_GROUPS = (("SK1", range(1, 9)), ("SK2", range(13, 21)), ("SK3", range(21, 29)), ("SK4", range(33, 41)))

# The assembler's part models differ from KiCad's footprints in their zero orientation: a KiCad SOIC
# has pin 1 top-left with the pins in columns, the assembler's has pin 1 bottom-left with the pins in rows.
# To be confirmed in the assembler's placement preview (fab/ORDER.md); a wrong one is fixed here, not by hand there.
JLC_ROTATION = {"SOIC-": 270, "SOT-23": 180}
# The assembler places the FFC connector by its own footprint's origin: halfway between the row of signal pads and
# the two mounting pads of ITS footprint, which are 2.75 mm apart (EasyEDA footprint of C2914080). So: the centre of
# the signal row, plus this much towards the mounting pads.
FFC_ORIGIN_FROM_SIGNAL_ROW = 1.375


def name(fp): return str(fp.GetFPID().GetLibItemName())


def fitted(fp):
    skip = pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES
    ref = fp.GetReference()
    return not (fp.GetAttributes() & skip) and not fp.IsDNP() and not ref.startswith("TP") \
        and not (ref.startswith("H") and ref[1:].isdigit())


def centre(pads):
    xs = [p.GetPosition().x for p in pads]; ys = [p.GetPosition().y for p in pads]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def placement_point(fp):
    """The point the assembler places the part by, KiCad sheet coordinates (internal units)."""
    if name(fp) == FFC:
        sx, sy = centre([p for p in fp.Pads() if p.GetNumber().isdigit()])
        mx, my = centre([p for p in fp.Pads() if p.GetNumber() == "MP"])
        k = pcbnew.FromMM(FFC_ORIGIN_FROM_SIGNAL_ROW) / math.hypot(mx - sx, my - sy)
        return sx + (mx - sx) * k, sy + (my - sy) * k
    return centre(list(fp.Pads()))


def rotation(fp):
    offset = next((deg for prefix, deg in JLC_ROTATION.items() if name(fp).startswith(prefix)), 0)
    return (fp.GetOrientationDegrees() + offset) % 360


def gerbers():
    tmp = os.path.join(OUT, "gerbers")
    os.makedirs(tmp, exist_ok=True)
    layers = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
    subprocess.run([CLI, "pcb", "export", "gerbers", "--layers", layers, "--subtract-soldermask", "--no-x2",
                    "-o", tmp + "/", PCB], check=True, capture_output=True)
    subprocess.run([CLI, "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
                    "--generate-map", "--map-format", "gerberx2", "-o", tmp + "/", PCB], check=True, capture_output=True)
    z = os.path.join(OUT, "interposer-gerbers.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for n in sorted(os.listdir(tmp)):
            f.write(os.path.join(tmp, n), n)
    names = sorted(os.listdir(tmp))
    for n in names: os.remove(os.path.join(tmp, n))
    os.rmdir(tmp)
    print(z, len(names), "files:", " ".join(names))


def cpl_and_bom():
    board = pcbnew.LoadBoard(PCB)
    mm = pcbnew.ToMM
    rows, groups = [], OrderedDict()

    def add(ref, x, y, rot, code, comment, footprint):
        # the same coordinates as the Gerbers (KiCad sheet, y up), so the assembler needs no alignment
        rows.append([ref, "%.3fmm" % mm(x), "%.3fmm" % -mm(y), "Top", "%.0f" % rot])
        g = groups.setdefault(code, {"comments": [], "fp": footprint, "refs": []})
        if comment not in g["comments"]: g["comments"].append(comment)
        g["refs"].append(ref)

    def key(ref): return (ref.rstrip("0123456789"), int("".join(c for c in ref if c.isdigit()) or 0))
    for fp in sorted(board.GetFootprints(), key=lambda f: key(f.GetReference())):
        ref = fp.GetReference()
        if not fitted(fp): continue
        assert fp.GetLayer() == pcbnew.F_Cu, ref
        if ref == "A1":         # two socket strips, one per row of the Pico's pins
            for sk, pins in SOCKET_GROUPS:
                x, y = centre([p for p in fp.Pads() if int(p.GetNumber()) in pins])
                add(sk, x, y, (fp.GetOrientationDegrees() + 90) % 180, SOCKET[0], SOCKET[1], SOCKET[2])
            continue
        code, comment = BY_FOOTPRINT.get(name(fp)) or (LCSC[(fp.GetValue(), name(fp))], fp.GetValue())
        x, y = placement_point(fp)
        add(ref, x, y, rotation(fp), code, comment, name(fp))

    with open(os.path.join(OUT, "cpl.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(rows)
    with open(os.path.join(OUT, "bom-jlc.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC"])
        for code, g in groups.items():
            w.writerow([" / ".join(g["comments"]), ",".join(g["refs"]), g["fp"], code])
    left_out = sorted(fp.GetReference() for fp in board.GetFootprints() if not fitted(fp))
    print("cpl.csv: %d placements; bom-jlc.csv: %d lines; no part: %s" % (len(rows), len(groups), " ".join(left_out)))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    gerbers()
    cpl_and_bom()
