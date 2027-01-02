"""Draws template.pdf from rega.scad: the add-ons' outlines at full size on an A4, for the owner to cut out and lay on
the turntable. The page is in Portuguese, as the owner's bench pages are. Needs OpenSCAD.

    python3 devices/rega-p2/model/template.py WORK_FOLDER
"""
import re
import subprocess
import sys
from pathlib import Path

import export
import linkage

OUT = Path(__file__).parent / "template.pdf"
PT = 72 / 25.4  # points in a millimetre
PAGE = 210, 297
SHELL_AT, FORK_AT = (78, 152), (78, 84)  # chosen: where the arm's pivot falls on the page, mm from its bottom left
LEFT, FRONT = -56, -2  # chosen: the first piece's paper, just past the shell; mm from the pivot
CUT = 1  # chosen: the paper is cut this near the arm's base, about how well its outline is known, so that it centres itself
SHORT = 5  # chosen: the paper ends this much before the plinth's edges, so that what is left of the wood tells where the arm stands


def size(name):
    """A size that rega.scad sets, in mm."""
    return float(re.search(rf"\b{name} = ([\d.]+);", export.SCAD.read_text())[1])


def outlines(folder, name, body):
    """The closed lines of a flat OpenSCAD shape, in mm, y towards the back."""
    src, out = folder / f"{name}.scad", folder / f"{name}.svg"
    src.write_text(f"$fn = 96; {body}")
    done = subprocess.run(["openscad", "--backend=manifold", "-o", str(out), str(src)], capture_output=True, text=True, timeout=100)
    if done.returncode:
        raise SystemExit(f"{name}: {done.stderr}")
    path = " ".join(re.findall(r'<path d="([^"]*)"', out.read_text()))
    number = r"(-?[\d.]+(?:e-?\d+)?)"
    return [[(float(x), -float(y)) for x, y in re.findall(rf"{number},{number}", part)] for part in path.split("M") if "," in part]


def line(points, at=(0, 0), width=0.25, dash="", close=True, grey=0):
    p = [f"{(x + at[0]) * PT:.3f} {(y + at[1]) * PT:.3f}" for x, y in points]
    return f"{grey} G {width * PT:.3f} w [{dash}] 0 d {p[0]} m " + " ".join(f"{q} l" for q in p[1:]) + (" s" if close else " S")


def text(x, y, words, size=9, bold=False):
    safe = words.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    return f"BT /{'B' if bold else 'F'} {size} Tf {x * PT:.3f} {y * PT:.3f} Td ({safe}) Tj ET"


def pdf(content):
    font = "<< /Type /Font /Subtype /Type1 /BaseFont /%s /Encoding /WinAnsiEncoding >>"
    stream = content.encode("cp1252")
    objects = [b"<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None >> >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE[0] * PT:.3f} {PAGE[1] * PT:.3f}] /Contents 4 0 R "
                "/Resources << /Font << /F 5 0 R /B 6 0 R >> >> >>").encode(),
               b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
               (font % "Helvetica").encode(), (font % "Helvetica-Bold").encode()]
    data, places = b"%PDF-1.4\n", []
    for i, body in enumerate(objects, 1):
        places.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (i, body)
    table = b"".join(b"%010d 00000 n \n" % p for p in places)
    return data + b"xref\n0 %d\n0000000000 65535 f \n%strailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1, table, len(objects) + 1, len(data))


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    part = {n: f'import("{export.stl(n, folder)}");' for n in ("shell", "fork", "sleeves", "base")}
    right, back = size("right"), size("back")
    foot = f"offset({CUT}) projection(cut = true) translate([0, 0, -1]) {part['base']}"
    paper = outlines(folder, "paper", f"difference() {{ translate([{LEFT}, {FRONT}]) square([{right - SHORT - LEFT}, {back - SHORT - FRONT}]); {foot} }}")
    shell = outlines(folder, "shell_flat", f"projection() {part['shell']}")
    block = outlines(folder, "block_flat", f"hull() projection(cut = true) translate([0, 0, -14]) difference() {{ {part['shell']} translate([-100, -100, 0]) cube([200, 100, 40]); }}")
    fork = outlines(folder, "fork_flat", f"projection() {part['fork']}")
    pins = outlines(folder, "pins_flat", f"projection() {part['sleeves']}")
    sx, sy = SHELL_AT
    fx, fy = FORK_AT
    page = [text(15, 280, "Rega P2: molde de papel em tamanho real, versão 5", 16, True),
            text(15, 273, "Imprima em A4, em 100 % (\"tamanho real\"), sem \"ajustar à página\". Meça a régua lá embaixo antes de recortar.", 9.5),
            text(15, 267.5, "Linha grossa: recortar. Linha fina: contorno das peças. Tracejada: onde o arco fica parado.", 9.5)]
    page += [line(p, SHELL_AT, 0.2, "", True, 0.45) for p in shell + block]
    page += [line(p, SHELL_AT, 0.2, "4 3", True, 0.45) for p in fork]
    page += [line(p, SHELL_AT, 0.5) for p in paper]
    page += [line(p, FORK_AT, 0.5) for p in fork] + [line(p, FORK_AT, 0.25) for p in pins]
    page += [text(sx - 53, sy + 79, "1. CAIXA", 11, True), text(sx - 2, sy + back - SHORT + 1.5, f"daqui até a borda de trás da madeira: {SHORT} mm no desenho", 8),
             text(sx + right - SHORT + 2, sy + 45, "daqui até a borda direita", 8), text(sx + right - SHORT + 2, sy + 41.5, f"da madeira: {SHORT} mm no desenho", 8),
             text(sx + 2, sy + 71, f"caixa dos motores: {size('high'):g} mm de altura".replace(".", ","), 8), text(sx - 53, sy + 58, "parte baixa: 8 mm", 8),
             text(fx - 53, fy + 47, "2. ARCO", 11, True), text(fx + 54, fy + 36, "As duas bolinhas são os pinos,", 8),
             text(fx + 54, fy + 32.5, f"até {linkage.FORK['a']['top']} mm da madeira (esquerda)", 8), text(fx + 54, fy + 29, f"e {linkage.FORK['b']['top']} mm (direita).", 8)]
    steps = ["Toca-discos desligado, prato parado, braço preso no descanso e protetor na agulha.",
             "Peça 1: entre com ela por trás, por baixo do contrapeso, até o recorte abraçar a base do braço.",
             f"Centre o recorte na base do braço: a mesma folga dos dois lados e atrás, só {CUT} mm. Não use o canto da madeira.",
             "Deixe o papel paralelo à madeira. Meça do papel até a borda direita e até a de trás: deve dar uns 5 mm em cada uma.",
             "Peça 2: em cima da linha tracejada (a real fica 12 mm acima da madeira). Não force nada. Tire uma foto de cima."]
    page += [text(15, 68 - 5.2 * i, f"{i + 1}.  {s}", 9.5) for i, s in enumerate(steps)]
    page += [line([(15, 28), (115, 28)], close=False, width=0.3)]
    page += [line([(15 + 10 * i, 28), (15 + 10 * i, 32 if i % 5 else 34)], close=False, width=0.3) for i in range(11)]
    page += [text(15, 22.5, "Esta régua tem que medir 100 mm. Se não medir, a impressão saiu fora de escala: não use.", 9.5, True)]
    OUT.write_bytes(pdf("\n".join(page)))
    for name, lines in (("paper", paper), ("shell", shell), ("block", block), ("fork", fork), ("pins", pins)):
        xs, ys = zip(*[p for one in lines for p in one])
        print(name, len(lines), "lines, x", round(min(xs), 1), round(max(xs), 1), "y", round(min(ys), 1), round(max(ys), 1))
    print(OUT)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
