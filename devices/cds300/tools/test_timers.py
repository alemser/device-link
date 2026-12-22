#!/usr/bin/env python3
"""Two rules about the flash, checked in every file of the bridge's firmware/ (flash.py tells why).
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_timers.py

1. Nothing a timer callback can reach touches the file system: no import statement, no open(), no os call.
   MicroPython runs a timer's callback in the middle of the program's file operations, and an `import time` there
   (it looks for time.py and time.mpy on the flash, every time it runs) leaves its path where the interrupted
   operation keeps its own. On 2026-12-22 the MR 780's settings were written as "time.mpy" that way, and the Pico
   was lost.

   "Can reach" follows the code as far as it says what a name is (a function of the file, an imported one, a
   method of self, of an object the code makes, a table of functions), and where it doesn't say (a call on an object
   that came from elsewhere) takes every method of that name in the firmware. Too many is safe; too few is not.

2. Every path given to the file system is absolute: wrapped in at() (flash.py), _at() (main.py) or _path() (ota.py).
   MicroPython passes those to littlefs as they are; a relative one is built in a buffer the callbacks share.
"""

import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIRMWARE = os.path.join(HERE, "..", "firmware")

FILE_CALLS = ("remove", "rename", "mkdir", "rmdir", "listdir", "ilistdir", "stat", "statvfs", "chdir", "unlink")
ABSOLUTE = ("at", "_at", "_path")
# Paths in each call: all of them for rename, the first for the rest.
PATHS = {"rename": 2}

# Rule 1, the one way out: main.py's timers ask confirmed() and healthy(), which read memory (`told`) and fall back
# to the file only when a program from before 2026-12-22 runs, which doesn't tell. By an absolute path, which leaves
# the shared buffer alone, and reading only. Nothing else may be added here without the same proof.
MAY_READ = {("main.py", "confirmed"), ("main.py", "healthy")}
# Names so common that following them says nothing (dict.get, list.append ...): a function of the firmware with one
# of these names is reached only if it is named some other way too. Kept short on purpose.
COMMON = {"get", "pop", "append", "items", "keys", "values", "update", "format", "join", "split", "encode", "decode",
          "sort", "index", "count", "copy", "clear", "extend", "insert", "strip", "replace", "setdefault"}


def modules(folder):
    out = {}
    for name in sorted(os.listdir(folder)):
        if name.endswith(".py"):
            with open(os.path.join(folder, name)) as f:
                out[name] = ast.parse(f.read(), name)
    return out


DEFS = (ast.FunctionDef, ast.AsyncFunctionDef)


class Firmware:
    """What each name means, as far as the code itself says: enough to follow a callback to what it runs."""

    def __init__(self, mods):
        self.mods = mods
        self.funcs, self.classes, self.tables, self.imports, self.froms = {}, {}, {}, {}, {}
        for file, tree in mods.items():
            self.funcs[file] = {n.name: n for n in ast.walk(tree) if isinstance(n, DEFS)}       # nested ones too,
            self.funcs[file].update({n.name: n for n in tree.body if isinstance(n, DEFS)})      # the module's first
            self.classes[file] = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
            self.tables[file] = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign)
                                 for t in n.targets if isinstance(t, ast.Name)}
            self.imports[file], self.froms[file] = {}, {}
            for n in ast.walk(tree):                        # wherever in the file: a name means the same module
                if isinstance(n, ast.Import):
                    for al in n.names:
                        if al.name + ".py" in mods:
                            self.imports[file][al.asname or al.name] = al.name + ".py"
                elif isinstance(n, ast.ImportFrom) and n.module and n.module + ".py" in mods:
                    for al in n.names:
                        self.froms[file][al.asname or al.name] = (n.module + ".py", al.name)
        self.attr_types, self.attr_values = {}, {}          # (file, class): {attribute: class / [expressions]}
        for file, classes in self.classes.items():
            for cname, cnode in classes.items():
                types, values = {}, {}
                for n in ast.walk(cnode):
                    if not isinstance(n, ast.Assign):
                        continue
                    for t in n.targets:
                        for t in (t.elts if isinstance(t, ast.Tuple) else [t]):
                            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                                k = self.made(file, n.value)
                                if k:
                                    types[t.attr] = k
                                values.setdefault(t.attr, []).append(n.value)
                self.attr_types[(file, cname)], self.attr_values[(file, cname)] = types, values

    def made(self, file, value):
        """The class an expression makes an object of (K(...), mod.K(...)), or None."""
        if not isinstance(value, ast.Call):
            return None
        f = value.func
        if isinstance(f, ast.Name):
            return self.klass(file, f.id)
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in self.imports[file]:
            return self.klass(self.imports[file][f.value.id], f.attr)
        return None

    def klass(self, file, name):
        if name in self.classes[file]:
            return (file, name)
        if name in self.froms[file]:
            f2, n2 = self.froms[file][name]
            if n2 in self.classes[f2]:
                return (f2, n2)
        return None

    def method(self, k, name, depth=0):
        """The class's method of that name, its bases' included: (file, class, node) or None."""
        file, cname = k
        cnode = self.classes[file][cname]
        for n in cnode.body:
            if isinstance(n, DEFS) and n.name == name:
                return (file, cname, n)
        for base in cnode.bases:
            b = self.klass(file, base.id) if isinstance(base, ast.Name) else None
            if b and depth < 5:
                got = self.method(b, name, depth + 1)
                if got:
                    return got
        return None

    def named(self, file, name):
        """What a plain name means in a file: [(file, class, node)] to look into next."""
        if name in self.funcs[file]:
            return [(file, None, self.funcs[file][name])]
        if name in self.tables[file]:
            return [(file, None, self.tables[file][name])]
        if name in self.froms[file]:
            f2, n2 = self.froms[file][name]
            return self.named(f2, n2) if f2 != file else []
        k = self.klass(file, name)
        if k:
            init = self.method(k, "__init__")
            return [init] if init else []
        return []

    def anywhere(self, name):
        """Every method of that name, in any class: for a call on an object whose class the code doesn't say."""
        out = []
        for file, classes in self.classes.items():
            for cname, cnode in classes.items():
                for n in cnode.body:
                    if isinstance(n, DEFS) and n.name == name:
                        out.append((file, cname, n))
        return out

    def runs(self, file, cls, node):
        """What this code can run next: [(file, class, node)]."""
        local = bound(node)
        types = {}
        for n in ast.walk(node):
            if isinstance(n, ast.Assign):
                k = self.made(file, n.value)
                for t in n.targets:
                    if k and isinstance(t, ast.Name):
                        types[t.id] = k
        called = {id(n.func) for n in ast.walk(node) if isinstance(n, ast.Call)}
        out = []
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in local:
                out += self.named(file, n.id)
            elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load):
                r, k = n.value, None
                if isinstance(r, ast.Name) and r.id == "self" and cls:
                    m = self.method((file, cls), n.attr)
                    if m:
                        out.append(m)
                    else:                                   # an attribute that holds a function: self.find = self._find
                        for value in self.attr_values[(file, cls)].get(n.attr, ()):
                            if not self.made(file, value):  # an object made then, not something that runs now
                                out.append((file, cls, value))
                    continue
                if isinstance(r, ast.Name) and r.id in self.imports[file] and r.id not in local:
                    out += self.named(self.imports[file][r.id], n.attr)
                    continue
                if isinstance(r, ast.Attribute) and isinstance(r.value, ast.Name) and r.value.id == "self" and cls:
                    k = self.attr_types[(file, cls)].get(r.attr)
                elif isinstance(r, ast.Name):
                    k = types.get(r.id)
                if k:
                    m = self.method(k, n.attr)
                    if m:
                        out.append(m)
                elif id(n) in called and n.attr not in COMMON:
                    out += self.anywhere(n.attr)
        return out


def bound(node):
    """The names a piece of code binds itself (parameters, assignments, loop and with variables): its own variables,
    not the firmware's functions."""
    names = set()
    for n in ast.walk(node):
        if isinstance(n, DEFS + (ast.Lambda,)):
            a = n.args
            for arg in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
                names.add(arg.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
    for n in ast.walk(node):                    # but a global is the module's
        if isinstance(n, (ast.Global, ast.Nonlocal)):
            names -= set(n.names)
    return names


def callbacks(mods):
    """What is given as a timer's or an interrupt's callback: [(file, class, expression, line)]."""
    roots = []
    for file, tree in mods.items():
        inside = {}
        for c in tree.body:
            if isinstance(c, ast.ClassDef):
                for n in ast.walk(c):
                    inside[id(n)] = c.name
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            given = [k.value for k in n.keywords if k.arg in ("callback", "handler")]
            f = n.func
            if isinstance(f, ast.Attribute) and f.attr in ("schedule", "irq") and n.args:
                given.append(n.args[0])
            for g in given:
                roots.append((file, inside.get(id(n)), g, n.lineno))
    return roots


def reach(mods, roots):
    """Every function the callbacks can run: {(file, line of the def): (file, class, node, through)}."""
    fw = Firmware(mods)
    seen, todo = {}, []
    for file, cls, expr, line in roots:
        todo.append((file, cls, expr, "the callback set at %s:%d" % (file, line)))
    while todo:
        file, cls, node, via = todo.pop()
        key = (file, getattr(node, "lineno", 0), getattr(node, "col_offset", 0), type(node).__name__)
        if key in seen:
            continue
        seen[key] = (file, cls, node, via)
        name = getattr(node, "name", None)
        if (file, name) in MAY_READ:
            continue
        here = "%s() in %s" % (name, file) if name else via
        for f2, c2, n2 in fw.runs(file, cls, node):
            if isinstance(n2, ast.AsyncFunctionDef):        # calling one runs nothing: its body is the loop's
                continue
            todo.append((f2, c2, n2, here))
    return seen


def names(roots):
    return sorted({ast.unparse(expr).replace("self.", "") for _, _, expr, _ in roots})


def touches(node):
    """What in this function touches the file system: [(line, what)]."""
    out = []
    for n in ast.walk(node):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            out.append((n.lineno, "an import statement"))
        elif isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and f.id in ("open", "__import__"):
                out.append((n.lineno, "%s()" % f.id))
            elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "os":
                out.append((n.lineno, "os.%s()" % f.attr))
    return out


def rule_1(mods):
    bad = []
    for _, (file, cls, node, via) in sorted(reach(mods, callbacks(mods)).items()):
        if not isinstance(node, DEFS) or (file, node.name) in MAY_READ:
            continue
        for line, what in touches(node):
            bad.append("%s:%d  %s in %s(), which a timer can run (through %s)" % (file, line, what, node.name, via))
    return bad


def rule_2(mods):
    bad = []
    for file, tree in mods.items():
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            if isinstance(f, ast.Name) and f.id == "open":
                what = "open"
            elif (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "os"
                  and f.attr in FILE_CALLS):
                what = f.attr
            else:
                continue
            args = n.args[:PATHS.get(what, 1)]
            if not args:
                bad.append("%s:%d  %s() with no path: it lists the shared buffer itself" % (file, n.lineno, what))
            for a in args:
                if isinstance(a, ast.BoolOp):               # at(folder) or "."  (the "." is the computer's)
                    a = a.values[0]
                ok = (isinstance(a, ast.Call) and isinstance(a.func, ast.Name) and a.func.id in ABSOLUTE) or (
                    isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.startswith("/"))
                if not ok:
                    bad.append("%s:%d  %s() with a path that is not at(...): %s"
                               % (file, n.lineno, what, ast.unparse(a)))
    return bad


def check(folder):
    mods = modules(folder)
    return callbacks(mods), rule_1(mods), rule_2(mods)


def self_test():
    """The checks catch what happened: the same shapes as the MR 780's code of 2026-12-22."""
    src = {
        "glass.py": "import machine\nclass G:\n    def arm(self):\n        machine.Timer().init(callback=self._fire)\n"
                    "    def _fire(self, t):\n        self.w._send(1)\n",
        "writer.py": "class W:\n    def _send(self, f):\n        import time\n        return time.ticks_ms()\n",
        "settings.py": "import os\ndef save():\n    open('settings.json.tmp', 'w')\n"
                       "    os.rename('settings.json.tmp', 'settings.json')\n    os.listdir()\n",
        "meter.py": "def bars(s):\n    open(at('x'))\nRENDER = {'b1': bars}\n",
        "draw.py": "import machine\nfrom meter import RENDER\ndef go():\n    machine.Timer(callback=lambda t: RENDER['b1'](t))\n",
    }
    mods = {name: ast.parse(text, name) for name, text in src.items()}
    one, two = rule_1(mods), rule_2(mods)
    assert any("writer.py:3" in b and "import statement" in b for b in one), one
    assert any("meter.py:2" in b and "open()" in b for b in one), one       # through a table of functions
    assert len(one) == 2, one
    assert [b.split("  ")[0] for b in two] == ["settings.py:3", "settings.py:4", "settings.py:4", "settings.py:5"], two


if __name__ == "__main__":
    self_test()
    roots, one, two = check(FIRMWARE)
    for b in one + two:
        print(b)
    if one or two:
        print("\n%d against rule 1 (a timer touches the file system), %d against rule 2 (a path that is not absolute)"
              % (len(one), len(two)))
        sys.exit(1)
    reached = [v for v in reach(modules(FIRMWARE), roots).values() if isinstance(v[2], DEFS)]
    print("OK: %d timer callbacks (%s) run %d functions: no import, open() or os call in any; every path is absolute"
          % (len(roots), ", ".join(names(roots)), len(reached)))
