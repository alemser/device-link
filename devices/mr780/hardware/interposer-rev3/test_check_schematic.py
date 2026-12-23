"""python3 -I test_check_schematic.py
Mutation test for check_schematic.py: each mutation of gen_schematic.py must make the checker fail."""
import os, shutil, subprocess, sys, tempfile
SRC = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(tempfile.mkdtemp(), "mut")
MUT = [
    ("line 17 to ground", 'GROUND_LINES = (19, 20)', 'GROUND_LINES = (17, 19, 20)'),
    ("line 5 to ground", 'GROUND_LINES = (19, 20)', 'GROUND_LINES = (5, 19, 20)'),
    ("U1 fed from line 4", '("R22", "100", "L18", "VU1")', '("R22", "100", "L4", "VU1")'),
    ("IR back to 220", '("R19", "1k", "L21", "GP11")', '("R19", "220", "L21", "GP11")'),
    ("S pull-down removed to 3V3", '("R11", "4.7k", "SEL", "GND")', '("R11", "4.7k", "SEL", "3V3")'),
    ("S pull-down back to 47k (E9)", '("R11", "4.7k", "SEL", "GND")', '("R11", "47k", "SEL", "GND")'),
    ("U1 fed after F1", '("R22", "100", "L18", "VU1")', '("R22", "100", "L18F", "VU1")'),
    ("reader back to 22k (E9)", '("R2", "4.7k", "L2_M", "GP3")', '("R2", "22k", "L2_M", "GP3")'),
    ("writer pull-down 100k", '("R16", "4.7k", "L2_P", "GND")', '("R16", "100k", "L2_P", "GND")'),
    ("part on line 4", '("R18", "4.7k", "L6", "GP10")', '("R18", "4.7k", "L4", "GP10")'),
    ("fuse bypassed", '{"1": "L18", "2": "L18F"}', '{"1": "L18F", "2": "L18F"}'),
    ("line 6 resistor to 100", '("R18", "4.7k", "L6", "GP10")', '("R18", "100", "L6", "GP10")'),
]
gen = open(os.path.join(SRC, "gen_schematic.py")).read()
fails = 0
for name, old, new in MUT:
    if gen.count(old) != 1:
        print("SKIP (pattern not found once):", name, gen.count(old)); fails += 1; continue
    shutil.rmtree(WORK, ignore_errors=True)
    shutil.copytree(SRC, WORK, ignore=shutil.ignore_patterns("fab", "*.kicad_pcb", "*.dsn", "*.ses", "__pycache__"))
    open(os.path.join(WORK, "gen_schematic.py"), "w").write(gen.replace(old, new))
    g = subprocess.run([sys.executable, "-I", os.path.join(WORK, "gen_schematic.py")], capture_output=True, text=True)
    c = subprocess.run([sys.executable, "-I", os.path.join(WORK, "check_schematic.py")], capture_output=True, text=True)
    caught = c.returncode != 0
    if not caught: fails += 1
    last = (c.stdout + c.stderr).strip().splitlines()
    print(("CAUGHT " if caught else "MISSED ") + name, "| gen rc", g.returncode, "|", last[-1][:110] if last else "")
print("all caught" if not fails else f"{fails} not caught")
sys.exit(1 if fails else 0)
