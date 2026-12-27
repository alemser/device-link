# The bridges' shared base

What every bridge has, whatever the device: cable-free Wi-Fi setup, discovery, updates over Wi-Fi and the HTTP server.
It lives here in one place. Each bridge project gets an **identical copy**, made by `copy_base.py`, and the Pico's
MicroPython runs the copy.

## What's in it

| File | What it does |
|---|---|
| `firmware/wifi.py` | The home network, the `DeviceLink-…` setup network and discovery (`docs/contract-v2.md`, Discovery). How the setup works: [`wifi.md`](wifi.md). Also the hardware watchdog: a program that stops running restarts the Pico, in 8 s when the firmware itself is dead and after 25 s when the loop is only held up (a write can sit 10 s in lwIP). `/wifi`'s health tells what happened: `reset`, `last_stall` (the task that held the loop), `last_crash` (main.py's traceback), `slow_writes`, `backlog` and, on the build of `micropython/`, `lwip` (lwIP's memory). The stall is noted in registers that outlive the restart, and the loop writes it to the flash later. Not started while the Pico is on USB, so the bench's REPL is left alone. On a device with a weak supply, `Wifi(max_dbm=..., delay_s=..., pm=PM_SAVE)` limits the radio; the limits go to `radio.json`, which `main.py`'s rescue obeys |
| `firmware/main.py` | The gatekeeper: it starts the bridge, takes a version on trial back to `old/` if it doesn't confirm, and starts the rescue ("Updates", below). It has its own way over Wi-Fi, below. At every start it moves any `.mpy`, and any file named as a built-in module, to `stray/`: such a file would stand in for the module |
| `firmware/boot.py`, `firmware/gatekeeper.py` | What lets `main.py` itself change over Wi-Fi: `boot.py` runs before it and takes a new one back unless it is confirmed; `gatekeeper.py` puts both in place, in the order that keeps a way back |
| `firmware/room.py` | Keeps the memory in one piece, measures the largest free piece (`memory` in `/wifi`'s health) and refuses to confirm a version that leaves too little |
| `firmware/ota.py` | Receives an update, applies it, goes back (`GET /update`) |
| `firmware/flash.py` | Absolute paths (`at()`), and the names the flash lists but can't find |
| `firmware/waits.py`, `firmware/udp.py`, `firmware/pio_ring.py` | Waiting without holding the loop; reading a UDP socket without waiting; a PIO's output kept by DMA in a ring |
| `firmware/web.py` | The HTTP server: `/state`, `/events` and the routes the bridge registers. A listener is written to only after it confirmed the last packet, and an answer runs one packet ahead at most (`backlog.py`); a client that confirms nothing for 5 s is dropped, and so is one that sends no request within `HEAD_S` (5 s) or stops midway through a body for `BODY_S` (15 s): lwIP never ends a connection that is only read from, and with four of them held the bridge answers nobody (measured 2026-12-23). Should a write still get stuck in lwIP (MicroPython then waits up to 10 s inside `write`), every listener is dropped and the live ones come back. Also `/device` from the bridge's `describe()` (`serve_description`), JSON errors (`not_found`), query decoding (`hex_byte` for `/ir/send?code=`) |
| `firmware/listeners.py` | Who may stay on `/events` |
| `firmware/backlog.py` | What each connection holds unconfirmed, read from lwIP's own memory: MicroPython has no call for it. The offsets are MicroPython 1.29.0's, checked on every connection. A connection being closed is marked so lwIP drops it when a new one needs its place. In `/wifi`'s health as `backlog` |
| `firmware/clocked_bus.py` | Only for the CD-S300 and the MR 780 (`ONLY` in `copy_base.py`): listening to a chip-select/clock/data VFD bus (`Sniffer`) and cutting the words into frames (`Framer`). The chip select and the data can be on either outer pin (`cs`, `data`): the MR 780's interposer has them the other way round from the CD-S300 |
| `firmware/hold.py` | Only for sources that can be held (`ONLY`; the CD-S300 and the KX-393 today): announces "playing" and waits when an amplifier asks (`docs/contract-v2.md`, Announcements and Hold). The device gives its own pause and resume; one with no pause waits stopped (`waits_stopped`) |
| `firmware/ntp.py` | Only for bridges with a clock (`ONLY`; the MR 780 and the SP103 today): the time from the network, without stopping the bridge |
| `firmware/pads.py` | Only for bridges that read level lines wired straight on (`ONLY`; the KX-393 and the SL-3): a pad's input buffer on only while it is read |
| `firmware/client.py` | Only for bridges that ask other bridges (`ONLY`; the MR 780 and the SP103): one HTTP request on a socket of its own, tried every 30 ms, whole at its `Content-Length` and always closed: no stream is left cancelled in the event loop when the other bridge is late |
| `tools/send.py` | Sends the new program to the Pico over Wi-Fi; `--publish` makes the GitHub release the device's app updates from |
| `tools/test_*.py` | The base's tests, on the computer |
| `emulator/` | Starts the real programs on an emulated Pico, to measure the memory they need ([its README](emulator/README.md)) |
| `check_gate_on_micropython.py` | A change of `main.py` cut at every write to the flash, on MicroPython's littlefs |
| `tools/test_clocked_bus.py` | `clocked_bus.py`'s PIO program run on the computer, instruction by instruction, against a drawn bus in both pin orders |

## Rules for a bridge's program

1. **Nothing a timer or an interrupt runs touches the file system**, and an `import` statement does. MicroPython runs the
   callback in the middle of the program's file operations and builds relative paths in one shared buffer, so the file
   being written can come out under another name.
2. **Every path is absolute**: `at("settings.json")` (`flash.py`).
3. A file the owner would miss is written whole under another name and then renamed: an error half way through a direct
   write leaves it cut short. A power cut does not (measured 2026-12-23 on MicroPython 1.29.0's littlefs, on the
   computer: cut at every step of a save, the old file or the new one was there, written directly or not).
4. A time from `ticks_ms()` is right for 6 days only: clear a deadline once it has passed.
5. **`import room` comes before the rest of the program**, and a large buffer is taken early, while the memory is empty.
   Free memory in small holes is no use: the SP103 could not start with over 200 KB free (2026-12-23).

Either of the first two prevents the fault that lost the MR 780's Pico on 2026-12-22
(`devices/mr780/docs/history/pico-lost-2026-12-22.md`; reproduced by `repro_flash_names.py`). `tools/test_timers.py`
checks both in every bridge. The hardware's rules (which pin may drive what) are in the `pico-mod` skill.

## What each device needs

- `firmware/device.py` with `NAME` (e.g. `"mr780"`, the bridge's name in discovery and on the network) and, for
  `--publish`, `FIRMWARE` (`alemser/device-link/<device>`: releases of this repository tagged `<device>-<version>`).
  `tools/send.py` reads both.
- `firmware/ponte.py`: the bridge's program, which `main.py` imports.

## Changing a base file

Change it here, run the tests here, copy it, run every device's tests, and make one commit with the base and its copies:

```sh
python3 firmware-base/copy_base.py --all           # copies what changed into every device
python3 firmware-base/copy_base.py --all --check   # only checks (before a commit)
```

Never change a copy: the next copy overwrites it, and `--check` reports it.

The program file keeps its Portuguese name, `ponte.py` ("bridge"): a Pico's `main.py` imports it, so another name means
changing every Pico's `main.py` first. The SP103's `ponte.py` goes through `escuta.py`, the name its first `main.py` imports.

## Tests

On the computer, from the repository's root (about 5 s; prints only what fails):

```sh
ls firmware-base/tools/test_*.py devices/*/tools/test_*.py | xargs -P 6 -I{} sh -c \
  'cd $(dirname {})/.. && python3 tools/$(basename {}) >/dev/null 2>&1 || echo "FAILED {}"'
```

## Installing on a new Pico

Over USB, once, with the Pico **out of the device**, from the device's folder:

```sh
mpremote fs cp firmware/*.py : + reset
```

With no saved network the Pico opens its own, `DeviceLink-<DEVICE>-XXXX` (key `amplink-setup`): join it and open
`http://192.168.4.1/`. After that everything goes over Wi-Fi.

## Updates

`python3 tools/send.py` from the device's folder sends what changed. The new version is on trial until, for 20 s in a row, the
program runs, the Wi-Fi is up and someone has talked to the bridge. Otherwise the Pico goes back by itself:

| The new version | The Pico goes back |
|---|---|
| fails as it starts | at the next start |
| hangs, or doesn't get onto the Wi-Fi | after 3 minutes |
| loses its power during the trial | at the next start: it counts as a failure |

Whatever the version, boots that never get healthy are counted (`health.json`): the 3rd crash or hang in a row goes back
to `old/`, and the 6th boot starts a **rescue** that only joins the home Wi-Fi and takes files
(`tools/send.py --rescue`). Switching the device off and on six times, about 20 s on each time, also
starts it (a minute on the network clears the count). Starts the update itself explains
don't count.

`main.py` goes with `python3 tools/send.py --main`, after the program: first `boot.py` and a restart that shows it runs,
then the new `main.py`, on trial. The computer confirms it once the Pico has been a minute on the network with it. If it
never does, the Pico restarts after 5 minutes with the old one, kept as `main.old`; so does cutting its power once. The
apps don't send it. A Pico that already has this `main.py` but not its guard gets `boot.py` alone.

Never sent over Wi-Fi: `secrets.py` (refused), and the bridge's own data (`wifi.json`, settings, names).

**What to check before sending, how to publish, what each failure means and how to get a Pico back: the `pico-update`
skill** (`.claude/skills/pico-update/SKILL.md`). Read it before any send.

## Who uses it

All five devices, with the same files. What each Pico runs today is in the `pico-update` skill's table.
