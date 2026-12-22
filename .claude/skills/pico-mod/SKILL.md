---
name: pico-mod
description: How to turn a piece of hi-fi into a DeviceLink device with a Raspberry Pi Pico 2 W inside it, from the manuals to the device's own app. Use when planning, wiring, bringing up or extending a device's mod (the Technics SL-3 is next); when choosing solder points or Pico pins; when writing a bridge's firmware (ponte.py, device.py, a /lines page, key pressing); when sending or publishing firmware; and when building or changing a device's Android app. For a fault, a smoke or a bench reading, use hifi-repair as well.
---

# Pico mod

A mod here is a Pico 2 W soldered to a device's own signal points with direct wires, a bridge program on it
(MicroPython, the shared base in `firmware-base/`), the DeviceLink contract (`docs/contract-v2.md`) on the network,
and an app drawn like the device's front panel. Five devices have taken this path: SP103, CD-S300, MR 780,
KX-393, and the SL-3, which is next. Most of what went wrong did so in the planning, not the soldering.
[lessons.md](references/lessons.md) lists what each device taught.

Safety, the owner's meter, the evidence tags and the bench method are in the `hifi-repair` skill. Follow them here
too. This skill adds what is specific to a mod.

## The owner's rules for a build

- **Parts may be suggested, but the owner chooses.** Resistors, capacitors, optocouplers or a small chip are fine to
  propose where they add safety or reliability. Whenever possible, also give a path with only the Pico and its wires,
  where protection comes from the firmware (pin modes, input buffers) and from bench tests. Put the two side by
  side: what each part protects against, what can go wrong without it and how likely that is, what the part costs
  in work, space and looks, and which bench test would show it is needed. Keep the risks plain and specific, never
  vague and never hidden. Don't add a part back quietly after the owner has chosen the simpler path.
- **Easy to undo.** Wires on existing through-hole joints, on the solder side. Nothing is cut or removed.
- **Nothing is bought until a test asks for it.** Salvaged parts first.
- **Hobby, not product.** Never argue a choice in terms of market, Oceano or selling.
- The device's own `docs/plan.md` ("Safety") wins over this file.

## The path

Each device has `docs/research.md` (what the manuals say), `docs/plan.md` (Safety, Goals, The wiring, What the
bridge publishes, Steps, Open decisions) and `docs/measurements.md` (expected against measured, then a dated log).
The steps, in order:

1. **Manuals.** Service manual into `docs/manual/` (gitignored). Read schematics as high-resolution images
   (`pdfimages -png`, crops), never from the OCR text. Pin tables can be wrong where the schematic is right.
2. **Plan, away from the device.** For each wanted fact or key, find the net that carries it, then a level of 5 V or
   less, then a through-hole pad on that net. Write the wiring table with these columns: signal, chip pin, solder at,
   levels, Pico pin. Get an independent review of the plan against the schematic before the device is opened. The
   SL-3's first draft had pin 25, pins 15/17 and the collectors wrong.
3. **Does it work and does a Pico fit.** Check it plays before modifying anything: a repair comes first. Use a clay
   test for height, take photos of both sides of every board, and confirm the solder side is mirrored.
4. **Bench page** (illustrated, one card per reading, "copiar para o chat"; see `feedback-bench-guide-page` in
   memory). Cover supplies, every planned pin in standby **and** on, each solder pad found with the beeper (power
   off), and the Pico's power budget. Results go to `measurements.md`.
5. **Capture** with the logic analyzer anything that changes faster than a meter can see (key scans, buses,
   pulses) into `captures/`.
6. **Decide with the owner:** the Pico's place, its power, the key interface.
7. **Bridge on the bench first** (`mpremote` over USB, Wi-Fi from the app), before it goes inside.
8. **State wires, two first** (the two that alone tell playing from stopped), then the rest. Add a `/lines` route
   with the raw levels and recent changes (`devices/kx393/firmware/lines.py`) before any state logic.
9. **Keys last**, with no record or tape in, and lines measured idle before the first press.
10. **App** checked against the real device: colours, lamps, positions.
11. **groove-rig** integration is raised in groove-*, never changed from this repo.

## Choosing a point to solder

- **Voltage:** measure it in standby and on. A Pico wire never goes on anything above 5 V or below 0 V. Transistor
  collectors at 12 V and VFD lines at −21 V sit right beside the logic.
- **Source:** "reads 5 V" can mean a supply, a push-pull output, open drain with a pull-up, or a logic line behind
  10 kΩ. Find which before reading from it and **never power anything from it** (MR 780 line 4).
- **Pad, not leg:** solder on a resistor, diode or connector pad of the same net, never on a fine-pitch chip leg
  (solder bridges on IC12 made the KX-393 run by itself). Unplugged, find the pad that beeps to the pin (on 200 Ω,
  within about 0.5 Ω of the probes-together reading, which is 0.7–1.0 on his meter), then after soldering check it against **both** neighbours.
- **Open-drain outputs** may never reach a usable high at the pin. Read after the transistor that follows (the
  SL-3's "playing" at Q309's collector, not pin 25).
- **Grounds:** a pin that beeps to chassis is not necessarily ground; a transformer winding beeps too. Prove each
  ground before joining it to the Pico's.

## Pins and firmware

- **A Pico pin never drives a line the device drives.** State wires are inputs, with no pull unless the line is open
  (then the Pico's pull-up). The tests assert that no state pin is ever made an output.
- **RP2350-E9:** a pad with its input buffer on leaks and can hold a released line near 2.2 V (the KX-393's motor
  line stayed on). Keep the input buffer off except at the moment of reading. Only lines that are driven hard keep
  it on.
- **Pressing a key, Pico only:** do what the real key does, and nothing else. A line pulled up to 5 V and active
  low (KX-393 KEY1, the IR lines): the output value stays 0 and only the direction changes, so 1 is never driven
  onto it (`devices/kx393/firmware/panel.py`, `ir.py`). An active-high input (the SL-3's matrix inputs, held low by
  33 kΩ): drive high or release, **never low**, with the buffer off from the program's first line. A matrix key is
  pressed by following the scan: PIO watches the scan output and drives the input line only during that key's
  pulse (planned for the SL-3, not yet proven). One bench test decides whether the device takes 3.3 V as high. A real key must still work, and lines must measure idle (under 0.1 V) through running, restart and
  update before the first press.
- **5 V inputs:** RP2350 pins tolerate 5 V only while the Pico is powered. The Pico must be fed from the same rail
  so the two come and go together.
- **Power budget:** work out what the device's 5 V can spare. Wi-Fi bursts draw about 250 mA. On a weak rail
  (the SL-3: a zener and a 39 Ω), delay Wi-Fi after power-up, turn power saving on with low transmit power, allow
  no update unless the device is idle, and let the Pico measure its own rail on an ADC pin (`/rail`, lowest
  reading). Pass/fail figures go in the plan before the test.
- **With VSYS fed by the device, never plug the Pico's USB into a computer.** Updates go over Wi-Fi. If USB is
  needed, unsolder or disconnect the VSYS wire first.
- **`device.py` lists only what is wired and tested.** A bridge must not offer a key it cannot press. `null` means
  not known, never "off".
- **Shared base:** change `firmware-base/`, run its tests, then `python3 firmware-base/copy_base.py --all`. Never
  edit a copy (`--check` before a commit).
- **A PIO program ends at the instruction before `wrap()`.** Never jump to a label placed after the last
  instruction: the state machine runs on into whatever sits next in the PIO's memory, with this program's pins (the
  MR 780's writer ran the IR sender's code and released two pins, 2026-12-22). A test interpreter must fail on it.
- **Nothing a timer or interrupt runs touches the file system, and an import statement does.** MicroPython runs
  the callback in the middle of the program's file operations, and builds relative paths in one shared buffer: an
  `import time` inside a function the callback reaches (it looks for `time.mpy` on the flash every time it runs)
  renames the file being written. The MR 780's settings were saved as `time.mpy` that way and the Pico was lost
  (2026-12-22); a write from a timer probably corrupted the SP103's file system. So: imports at the top of the
  module for anything a callback reaches, notes kept in RAM or registers and written from the loop, and every path
  through `at()` (`firmware/flash.py`). `tools/test_timers.py` checks both in every bridge; it must pass.
- **lwIP:** `backlog.py` reads offsets of MicroPython 1.29.0. A new MicroPython means rechecking them
  (`backlog.readable` in `/wifi` falls to 0). The base's watchdog and `/wifi` health are the first place to look
  when a bridge goes quiet.
- **Persistence:** owner data (`stylus.json`, `names.json`) lives in files that updates leave alone. If the power
  switch cuts the Pico, write the data periodically and say how much a cut can lose.

## Sending and releasing

The whole procedure, its failures and how to get a Pico back are in the `pico-update` skill: load it before any
`send.py`. In short:

```sh
python3 devices/<dev>/tools/test_*.py                     # every test, from the repo root
python3 devices/<dev>/tools/send.py                       # to the Pico over Wi-Fi; it confirms or rolls back
python3 devices/<dev>/tools/send.py --publish             # release <dev>-<version> for the app's "Update"
```

Publish only from a committed tree that is the newest of that device. Apps take the most recently published
release, so an older tree published later puts the old bugs back on every bridge (2026-12-19). Before installing
on a bridge, check `--status`: never install a version older than the one it runs.

## The app

- `android/<dev>`, sharing `android/core` (the contract client). Drawn as the device's own front panel, not as a
  generic app screen. It can be written ahead of the bridge against a fixture `src/test/resources/<dev>-device.json`
  and a demo or `tools/simulator.py`.
- Buttons never appear and disappear: always shown, dimmed when they cannot be used. No settings screen for
  something only the owner has: the app finds it by itself. New sections go on the panel's own material (the SL-3's
  brushed silver).
- `:<dev>:testDebugUnitTest` draws the screens to `android/<dev>/build/pictures/`. Show the owner a picture before
  publishing. Publish with `python3 tools/publish_app.py --app <dev>` after commit and push.

## Before a page or a plan goes to the owner

Check every expected value, count and connector position against the schematic or netlist, line by line: which
net, what hangs on it, which end of a flat, and whether the connector is reversed. Run the page's verdict logic with
awkward values. He trusts the page at the bench, so a wrong expectation reads as a fault.

## Technics SL-3, where it stands

Start from `devices/sl3/docs/plan.md` ("Safety", "The wiring", "Steps") and `measurements.md`. Ask whether the unit
has arrived and plays: the notes were written before it did. What is already there: the bridge skeleton (no pins),
`stylus.py` with tests, and the app `android/sl3` with demo, sleeve and tracks. Open: the Pico's place, the 5 V budget
test (`/rail`, never under 4.5 V; then twenty power cycles), the 3.3 V key test on pin 7's net, the arm's
millimetres per pulse, and `POST /arm`.
