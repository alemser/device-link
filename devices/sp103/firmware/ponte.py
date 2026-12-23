"""The program, under the name main.py imports on every device: the proxy (proxy.py, docs/installation.md), through
escuta.py, the name this amp's first main.py imports. A program that can't start says so on the amp's display.
"""

try:
    import escuta                       # noqa: F401  (the program runs when imported)
except Exception as e:
    try:
        from lcd1602 import Lcd1602
        Lcd1602().show("Error, rebooting", str(e)[:16])
    except Exception:
        pass
    raise                               # main.py prints it, keeps it and restarts
