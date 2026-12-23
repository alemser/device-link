# The bridges' shared base

What every bridge has, whatever the device: cable-free Wi-Fi setup, discovery, updates over Wi-Fi and the HTTP server.
It lives here in one place. Each bridge project gets an **identical copy**, made by `copy_base.py`, and the Pico's
MicroPython runs the copy.

## What's in it

| File | What it does |
|---|---|
| `firmware/wifi.py` | The home network, the `DeviceLink-…` setup network and discovery (`docs/contract-v2.md`, Discovery). Also the hardware watchdog (since 2026-12-14): a program that stops running restarts the Pico, in 8 s when the firmware itself is dead and after 25 s when the loop is only held up (a write can sit 10 s in lwIP). `/wifi`'s health tells what happened: `reset`, `last_stall` (the task that held the loop), `last_crash` (main.py's traceback), `slow_writes`, `backlog` and, on the build of `micropython/`, `lwip` (lwIP's memory). The stall is noted in registers that outlive the restart, and the loop writes it to the flash later: written from the timer, as until 2026-12-16, it could land in the middle of a file operation and damage the files. Not started while the Pico is on USB, so the bench's REPL is left alone |
| `firmware/main.py` | The gatekeeper, which only changes over USB. A version on trial that doesn't confirm goes back to the one before (`old/`). Since 2026-12-22 it also counts the boots in a row that never got healthy, whatever the version (`health.json`; `wifi.py` clears it after a minute on the home network or 10 minutes running): on the 3rd it goes back to `old/`, on the 6th it starts only a rescue, which joins the home network and takes files on `GET/PUT /rescue` (`tools/send.py --rescue --host IP`). A program that hangs before the watchdog runs restarts after 12 minutes, so the hang counts too, and so does switching the device off and on. Its own imports run with the flash off `sys.path`, and at every start it moves any `.mpy` or file named as a built-in module to `stray/`: the MR 780's Pico was lost on 2026-12-22 to a settings save that came out as `time.mpy`, which killed `main.py` at `import time` on every boot. A start the update itself explains counts nothing (since 2026-12-23): a new version's first start, and the start that goes back to `old/`, which also clears the faults. Before, a fix sent within a minute of a failed update was taken back on its first start, as the third fault |
| `firmware/web.py` | The HTTP server: `/state`, `/events` and the routes the bridge registers. A listener is written to only after it confirmed the last packet, and an answer runs one packet ahead at most (`backlog.py`); a client that confirms nothing for 5 s is dropped, and so is one that sends no request within `HEAD_S` (5 s) or stops midway through a body for `BODY_S` (15 s): lwIP never ends a connection that is only read from, and with four of them held the bridge answers nobody (measured 2026-12-23). Should a write still get stuck in lwIP (MicroPython then waits up to 10 s inside `write`), every listener is dropped and the live ones come back. Also `/device` from the bridge's `describe()` (`serve_description`), JSON errors (`not_found`), query decoding (`hex_byte` for `/ir/send?code=`) |
| `firmware/listeners.py` | Who may stay on `/events` |
| `firmware/backlog.py` | What each connection holds unconfirmed, read from lwIP's own memory: MicroPython has no call for it. The offsets are MicroPython 1.29.0's, checked on every connection. A connection being closed is marked so lwIP drops it when a new one needs its place. In `/wifi`'s health as `backlog` |
| `firmware/clocked_bus.py` | Only for the CD-S300 and the MR 780 (`ONLY` in `copy_base.py`): listening to a chip-select/clock/data VFD bus (`Sniffer`) and cutting the words into frames (`Framer`). The chip select and the data can be on either outer pin (`cs`, `data`): the MR 780's interposer has them the other way round from the CD-S300 |
| `firmware/hold.py` | Only for sources that can be held (`ONLY`; the CD-S300 and the KX-393 today): announces "playing" and waits when an amplifier asks (`docs/contract-v2.md`, Announcements and Hold). The device gives its own pause and resume; one with no pause waits stopped (`waits_stopped`) |
| `firmware/client.py` | Only for bridges that ask other bridges (`ONLY`; the MR 780 and the SP103): one HTTP request on a socket of its own, tried every 30 ms, whole at its `Content-Length` and always closed: no stream is left cancelled in the event loop when the other bridge is late |
| `tools/send.py` | Sends the new program to the Pico over Wi-Fi; `--publish` makes the GitHub release the device's app updates from |
| `tools/test_wifi.py`, `tools/test_listeners.py`, `tools/test_backlog.py`, `tools/test_web.py`, `tools/test_main.py` | The base's tests, on the computer (`test_main.py` not on the SP103, which keeps its own `main.py` and so has no rescue) |
| `tools/test_clocked_bus.py` | `clocked_bus.py`'s PIO program run on the computer, instruction by instruction, against a drawn bus in both pin orders |

## What each device needs

- `firmware/device.py` with `NAME` (e.g. `"mr780"`, the bridge's name in discovery and on the network) and, for
  `--publish`, `FIRMWARE` (`alemser/device-link/<device>`: releases of this repository tagged `<device>-<version>`).
  `tools/send.py` reads both.
- `firmware/ponte.py`: the bridge's program, which `main.py` imports.

## Use

From the repository's root:

```sh
python3 firmware-base/copy_base.py --all           # copies what changed into every device
python3 firmware-base/copy_base.py --all --check   # only checks (before a commit)
```

Then the devices' tests, and one commit with the base and its copies.

**Changing a base file:** change it here, run the tests here (`python3 firmware-base/tools/test_wifi.py`,
`test_listeners.py`, `test_backlog.py` and `test_web.py`), and copy it with `--all`. Never change a copy: the next copy overwrites it, and `--check`
reports it.

The program file keeps its Portuguese name, `ponte.py` ("bridge"; the SP103's is `escuta.py`, "listener"): a Pico's
`main.py` imports it and only changes over USB, so renaming it means re-copying `main.py` to every Pico by USB first.

## Who uses it

| Device | Status |
|---|---|
| `devices/mr780` | Uses the base (2026-11-16) |
| `devices/cds300` | Uses the base (2026-11-16) |
| `devices/kx393` | Uses the base (2026-11-17) |
| `devices/sl3` | Uses the base (2026-12-12) |
| `devices/sp103` | Uses the base (2026-11-17) except `main.py` (its own imports `escuta.py` and shows errors on the LCD): `copy_base.py` keeps it (`KEEP`) |
