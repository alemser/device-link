# The bridges' shared base

What every bridge has, whatever the device: cable-free Wi-Fi setup, discovery, updates over Wi-Fi and the HTTP server.
It lives here in one place. Each bridge project gets an **identical copy**, made by `copy_base.py`, and the Pico's
MicroPython runs the copy.

## What's in it

| File | What it does |
|---|---|
| `firmware/wifi.py` | The home network, the `DeviceLink-…` setup network and discovery (`docs/contract-v2.md`, Discovery). Also the hardware watchdog (since 2026-12-14): a program that stops running restarts the Pico, in 8 s when the firmware itself is dead and after 25 s when the loop is only held up (a write can sit 10 s in lwIP). `/wifi`'s health tells what happened: `reset`, `last_stall` (the task that held the loop), `last_crash` (main.py's traceback) and `slow_writes`. Not started while the Pico is on USB, so the bench's REPL is left alone |
| `firmware/web.py` | The HTTP server: `/state`, `/events` and the routes the bridge registers; a `/events` listener that stops taking data is dropped after 3 s, and a write that got stuck in lwIP (no memory left: MicroPython then waits up to 10 s inside `write`) drops them all, the live ones coming back by themselves; `/device` from the bridge's `describe()` (`serve_description`), JSON errors (`not_found`), query decoding (`hex_byte` for `/ir/send?code=`) |
| `firmware/listeners.py` | Who may stay on `/events` |
| `firmware/ota.py` | Updates over Wi-Fi, with automatic rollback, no password |
| `firmware/main.py` | The update gatekeeper. Imports the project's `ponte.py`. Goes to the Pico by USB only |
| `firmware/udp.py` | Reading a UDP socket without waiting |
| `firmware/waits.py` | `until(ready, ms)`: waiting for something (an IR key to go out, a screen) without stopping the bridge |
| `firmware/pio_ring.py` | A PIO state machine's words copied nonstop into a ring buffer by DMA (`PioRing`), and the RP2350's PIO and DMA addresses |
| `firmware/clocked_bus.py` | Only for the CD-S300 and the MR 780 (`ONLY` in `copy_base.py`): listening to a chip-select/clock/data VFD bus (`Sniffer`) and cutting the words into frames (`Framer`) |
| `firmware/hold.py` | Only for sources that can be held (`ONLY`; the CD-S300 and the KX-393 today): announces "playing" and waits when an amplifier asks (`docs/contract-v2.md`, Announcements and Hold). The device gives its own pause and resume; one with no pause waits stopped (`waits_stopped`) |
| `firmware/client.py` | Only for bridges that ask other bridges (`ONLY`; the MR 780): one HTTP request on a socket of its own, tried every 30 ms and always closed: no stream is left cancelled in the event loop when the other bridge is late |
| `tools/send.py` | Sends the new program to the Pico over Wi-Fi; `--publish` makes the GitHub release the device's app updates from |
| `tools/test_wifi.py`, `tools/test_listeners.py`, `tools/test_web.py` | The base's tests, on the computer |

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
`test_listeners.py` and `test_web.py`), and copy it with `--all`. Never change a copy: the next copy overwrites it, and `--check`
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
