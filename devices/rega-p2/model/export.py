"""Turns rega.scad and linkage.json into the model.json that the 3D page draws. Needs OpenSCAD.

    python3 devices/rega-p2/model/export.py OUT_FOLDER
"""
import array
import base64
import json
import math
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import linkage

HERE = Path(__file__).parent
SCAD = HERE / "rega.scad"
CREASE = math.cos(math.radians(32))  # chosen: flatter joints than this are shaded as one surface
JOBS = 4  # chosen: leaves the computer usable


def names():
    return re.findall(r'part == "(\w+)"', SCAD.read_text())


def stl(name, folder):
    f, p, crank, w, lever = linkage.FORK, *(linkage.LINK[k] for k in ("pull", "crank", "weight", "lever"))
    values = {"part": f'"{name}"', "crank_y": crank["y"], "crank_z": crank["z"], "crank_r": p["crank_r"], "pull_x": p["low"][1][0], "crank_pin_x": p["crank_x"],
              "pin_r": f["pin_r"], "sleeve_d": f["sleeve_d"], "rim_r": f["rim_r"], "guide_r": linkage.LINK["guide_r"], "teeth": f["teeth"], "pinion_teeth": f["pinion_teeth"],
              "fork_deg": [f["from_deg"], f["to_deg"], f["tip_deg"]], "post_deg": f["post_deg"], "pad_r": f["pad_r"], "pads_deg": f["pads_deg"],
              "rest_gap": f["rest_gap"], "plate_z": f["z"], "plate_r": [f["inner_r"], f["outer_r"]], "tip_r": f["tip_r"], "ear_r": f["ear_r"],
              "weight_d": 2 * w["half_width"], "weight_y": [w["from"], w["to"]], "axis_z": w["axis_z"], "stub": w["stub"],
              "lever_foot": lever["foot"], "lever_up": lever["up"], "peg_r": lever["peg_r"], "peg_lag": lever["peg_lag_deg"],
              "tab_gap": f["tab_gap"], "tab_r": f["tab_r"], "tab_x": f["tab_x"], "lip_r": f["lip_r"], "lip_deg": f["lip_deg"],
              "pins": [[f[k][v] for v in ("parked_deg", "top", "foot_deg", "foot_r")] for k in "ab"]}
    out = folder / f"{name}.stl"
    args = [x for k, v in values.items() for x in ("-D", f"{k}={v}")]
    done = subprocess.run(["openscad", "--backend=manifold", "--export-format", "binstl", *args, "-o", str(out), str(SCAD)],
                          capture_output=True, text=True, timeout=100)
    if done.returncode or "WARNING" in done.stderr:
        raise SystemExit(f"{name}: {done.stderr}")
    return out


def mesh(path):
    """Positions and shaded normals, one triangle after another."""
    data = path.read_bytes()
    tris = []
    for i in range(struct.unpack_from("<I", data, 80)[0]):
        p = struct.unpack_from("<9f", data, 84 + 50 * i + 12)
        v = [tuple(round(c, 3) for c in p[k:k + 3]) for k in (0, 3, 6)]
        u, w = [[v[k][c] - v[0][c] for c in range(3)] for k in (1, 2)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        size = math.hypot(*n)
        if size > 1e-9:
            tris.append((v, n, [c / size for c in n]))
    around = {}
    for v, n, unit in tris:
        for p in v:
            around.setdefault(p, []).append((n, unit))
    pos, nor = array.array("f"), array.array("b")
    for v, _, unit in tris:
        for p in v:
            s = [0.0, 0.0, 0.0]
            for n, other in around[p]:
                if sum(x * y for x, y in zip(unit, other)) > CREASE:
                    s = [x + y for x, y in zip(s, n)]
            size = math.hypot(*s) or 1
            pos.extend(p)
            nor.extend(round(127 * c / size) for c in s)
    return {"p": base64.b64encode(pos.tobytes()).decode(), "n": base64.b64encode(nor.tobytes()).decode()}


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    linkage.check()
    linkage.check_pull()
    parts = names()
    with ThreadPoolExecutor(JOBS) as pool:
        files = list(pool.map(lambda n: stl(n, folder), parts))
    model = {"parts": {n: mesh(f) for n, f in zip(parts, files)}, "link": linkage.LINK, "turns": linkage.turns()}
    out = folder / "model.json"
    out.write_text(json.dumps(model, separators=(",", ":")))
    print(len(parts), "parts,", round(out.stat().st_size / 1024), "KB,", out)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
