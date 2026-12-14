"""The program's entry point: main.py imports this file when the Pico powers up.

main.py can only be replaced over the cable (ota.py), which is why the name is still "escuta". The program is the
proxy (proxy.py, docs/installation.md).
"""

import proxy                            # noqa: F401  (the program runs when imported)
