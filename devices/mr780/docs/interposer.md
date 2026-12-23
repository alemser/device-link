# Interposer board

A small PCB between the main board's CN8 and the display board, on the two halves of the 21-line flat, with a socket
for the Pico 2 W. It is meant to let the Pico write to the VFD and press the panel buttons, while a missing or dead
Pico leaves the amp as it is without the board.

Everything about the board is in this file: what it is for, the board as it is now, every reading taken on it, what
is left, the rules, the design as made, and its history. Readings on the amp itself are in `measurements.md`; the
amp's circuit is in `circuit.md`.

## Status (2026-12-22, evening)

**In the amp since 2026-12-22, with the Pico, after the line 5 fix, the bench checks and the connection test
(`measurements.md`). The display works through U1. **Writing to the display works** (three shows, seen by the owner,
2026-12-22) and **DIRECT is pressed by its presser** (twice, read back on the display).** Firmware `b01d48c2`: shows
on request (`POST /writer?show=1`), the remote's line listened to, SOURCE read, DIRECT in `/device` and the app
("What the firmware uses of the board"). Next: DIM and MONO with the owner's go-ahead; then the names and the welcome
on the glass (the writer passing the main board's screens through, requirement 9). DIM's presser did nothing
(2026-12-22); **the brightness is written by the Pico instead** (`0x50` and a level, seen by the owner at four levels),
and the app's DIM key does that (`/device` group `panel`: `direct`, `dim`; `/state` `brightness`). MONO: not wanted
by the owner (2026-12-22), never to be pressed.

**The owner's names are on the display** (2026-12-22, firmware `ff62097f`, `glass.py`): while a renamed input is shown
the Pico holds the display and passes the main board's screens on with line 1 renamed; the welcome replaces
`MAGNAT MR780` during the warm-up (not seen yet: no welcome set). Every send must start in the gap after one of the
main board's screens: sent at any time they came with wrong characters (`measurements.md`).

The list below is the status of 2026-12-21, kept for the history of the rework:

- Rev 2.2 was fabricated with three design errors (line 4 used as U1's supply, lines 17 and 5 tied to ground). Its
  install on 2026-12-14 was followed by two burnt parts on the amp, R46 and Q20 (`repair-2026-12.md`). The amp is
  repaired.
- The owner reworked both boards by hand (2026-12-18 to 2026-12-20). The **main board** has line 17 off ground and U1
  fed from line 18. The **spare board** lost U1's pin 16 and can't be used without a new 74HCT157.
- Left on the main board: decide line 5 (one reading on the amp), finish insulating, the acceptance tests, then one
  power-up.
- The owner's condition (2026-12-18): about €150 spent; nothing more is invested unless writing to the display is
  still possible, nothing goes back in before the amp works fully, and every change must be provably harmless to
  the amp.
- A new board, rev 3 (now 3.2), is designed and will not be ordered by the owner (2026-12-23); its files are there for
  anyone who wants to build one, never tried: `interposer-rev3.md`. It fixes the three errors by
  design, drops the pressers and the taps, and is smaller with four M3 holes.
- First, the amp is used for a few days as repaired. The six-wire bridge for state and control (decided 2026-12-21)
  may go in before the board; it uses no line 4.

## What the board is for, and where each purpose stands

Assessed on 2026-12-21 against what the repair showed of the circuit. Likelihoods are estimates, each with the
reading that settles it.

| Purpose | Stands | Likelihood | Settled by |
|---|---|---|---|
| Pass the display's lines and leave the amp as without the board | Possible once line 5 is settled | 85–95 % | Acceptance test; the connection test in the amp with both flats seated |
| U1 still works after 2026-12-14 | **Yes** (measured 2026-12-22: the display shows the main board's screens with the board in, and every screen passes through U1) | — | — |
| Read the screens, IR, temperature, line 18, VOLUME | **Done through this board** on 2026-12-14 | > 90 % | — |
| Read SOURCE | **Done** 2026-12-22 (`board.Gated`, requirement 8): `GET /board` `source`, 1 / 1 at rest. Not yet seen turning | high | The owner turns SOURCE; the recorder's `src` events |
| **Write to the VFD** | **Works** (2026-12-22): three shows of 5 s, S switched in the gap after a screen and back, the owner saw all three; the main board's text back each time. Then the owner's names held on the display, clean once every send started in a gap | — | Still to see: hours of use with no stray character |
| Press DIRECT | **Works** (2026-12-22): two pulses of 150 ms, the display showed `Direct off` then `Direct on` | — | — |
| Press ON/STBY, DIM, MONO, ◄◄, ►► | **DIM: no** (one pulse 2026-12-22, no brightness frame, owner saw no change). The pressers pull to ground; these buttons return through line 5, which is ground on neither board. MONO not tried, likely the same. ON/STBY, ◄◄, ►► are on the remote | DIM < 10 %, MONO 10–30 % | Each button's second leg against line 5 and against M, unplugged |

Why writing is plausible (inferred): the protocol is decoded (`protocol.md`); U1 only chooses the source and gives the
display to the main board while S is low. What can go wrong: the tube's exact controller is not known; U1's
decoupling is weaker than designed (an electrolytic about 4 cm away behind 47 Ω); S switching can give a short pulse
(review 3, #8). While S is on the Pico the main board's own frames (DIM, brightness, volume) don't reach the display,
so the writer has to pass them on.

Why the pressers are in doubt: on 2026-11-07 only ON/STBY's ground-side leg beeped with a flat pin, pin 5. If the
buttons connect their line to line 5 and the microcontroller reads them by pulling line 5 low, pulling the line to
ground works like a press. If it drives the button line and reads line 5, the presser does nothing and loads a driven
pin (about 10 mA through 470 Ω). A weak hint for the first case (inferred): on 2026-12-14 the amp went from standby to on
with the board grounding line 5 (whether by the panel key or the remote is not recorded). The guide `interposer-fix-guide/` (step 4) leaves open taking the six 470 Ω
(R27–R32) off, which makes the board read and write only.

## The board as it is now

### Changes from the fabricated design, main board

| Change | How | Status |
|---|---|---|
| **Line 17 off ground** | J1 leg 17 and J2 leg 5 (J2 is reversed: its leg 5 is line 17) lifted off their pads, joined by an insulated wire; pads covered | Done, measured |
| **U1 off line 4** | U1 pin 16 lifted off its pad | Done, measured |
| **U1 fed from line 18** | D1's anode (the C3 end; TP9's pad came off while soldering) → orange wire → 47 Ω (read 46.9) → yellow wire looped over J1 → capacitor node → orange wire under tape → U1 pin 16 | Done, measured |
| **U1's decoupling** | A 0.1 µF 50 V electrolytic, not the 100 nF ceramic designed, about 4 cm from U1 on two wires to pins 16 and 15. Polarity checked by eye only | Done. Move it to U1, or use a 100 nF ceramic, if writing glitches |
| **Line 5 off ground** | J1 leg 5 and J2 leg 17, the same way as line 17 | Done 12-22 on the finished board: line 5 is not ground on the display side either (`measurements.md`). Checked through the J1 flat: owner reports every reading as expected |
| Insulation | The wire tip under D1 trimmed and covered; the yellow loop taped; every bare end covered (nail polish on pads) | **To finish** |

So **U1 is powered from the standby 5 V and stays on in standby**, like the tube's own logic (joint G is line 18).
The design kept U1 off in standby to protect the tube; with both on one rail that reason is gone. It also makes the
board pass lines 1–3 as the original flat does in the ~0.8 s around power-on when the main board drives them before
line 4 rises.

### Kept as fabricated

- **Line 4**: still on J1 leg 4 → J2 leg 18, with C1 (100 nF) to ground and R12 (1 kΩ) to GP5, as inputs only. With the
  Pico in its socket but unpowered (D1 open or its regulator dead), GP5's clamp diode would hold line 4 near 0.6 V and
  the display would go dark; nothing would burn. Decided 2026-12-21: **R12 stays** (removing a 0603 between U1 and
  the socket risks more than that unlikely fault). Without the Pico, R12 connects to nothing.
- The six pressers (Q1–Q6, R27–R32): fitted, never driven. See "What the board is for".
- Lines 19 and 20 on the board's ground: real grounds (0.8 Ω to CN5 `DGND`, measured 2026-12-21).

### Where things are on the board

- **U1**: the 16-leg chip marked `HCT157`, between the Pico socket's two rows. Pin 1 by the triangle; pin 16 the
  opposite corner on the same side (the lifted one). Under the owner's tape.
- **U2**: the 8-leg chip marked `LM75`, by the corner of the two connectors: the temperature sensor.
- **R12**: in the column of resistors right of U1, level with U1's lower legs (`interposer-fix-guide/u1.jpg`).
- **J1** (to CN8) on the 42 mm edge, **J2** (to the display) on a 76 mm edge; pin 1 of each by its printed triangle.
  J2 pad *k* carries line 22 − *k*.
- Photos of the rework: `img/interposer-2026-12/` (`main-*` the board to install, `spare-*` the other,
  `board-before-rework` as delivered).

### The spare board

Line 17 rework done and measured. U1 pin 16 broke off while being lifted: U1 can't be powered, so the display would be
dark with it. Its 0.1 µF electrolytic rests by the LM75 under tape. Usable only with a new 74HCT157 (SOIC-16).

## Readings on the board

Bench, no power, 200 Ω unless said. Leads 00.7 at first, 00.1 later on 2026-12-18; through-paths 1.2 to 1.5 against
that, flat contacts and connector included.

| Date | Reading | Result |
|---|---|---|
| 12-14 | U1 and U2, by photo | right way round |
| 12-14 | Pico on USB alone | joins the Wi-Fi |
| 12-14 | TP9, TP10, TP11 against each other with both flats in, before the mains (second install) | silent |
| 12-18 | Line 17, both boards: J1 17 ↔ J2 5 through the wire | low |
| 12-18 | 17 to J1 20 (ground); 17 to 16 and 18; J2 5 to 4 and 6 | `1`; `1`; `1` |
| 12-18 | J1 16 ↔ J2 6; J1 18 ↔ J2 4 | low; low |
| 12-18 | The same, again through a flat in each connector | as above (first "all `1`" was flux on the legs) |
| 12-18 | Main board, before the 47 Ω, twice: contacts 4, 17, 18 to 20 | `1` each |
| 12-18 | 17 to J2 5; TP9 to 18; 18 to U1 pin 16; pin 16 to pin 15; pin 16 to contact 4; TP9 to TP8 and to TP10 | low; low; low; `1`; `1`; `1` |
| 12-19/20 | The 47 Ω (yellow-violet-black-gold) | 46.9 |
| 12-19/20 | TP9 to contact 18 (after its pad lifted) / D1's C3 end to contact 18 | `1` / 01.0 |
| 12-19/20 | U1 pin 16 to the flat's contact 18 | about 47 Ω |
| 12-19/20 | Display board on J2, at the J1 flat's free end: 17–20 / 4–20 / 18–4 | `1` / **10.06 kΩ** / `1` |
| 12-19/20 | Anchors: J1 flat position 18 beeps with D1's end, 19 with ground; J2 flat position 4 beeps with D1's end, 3 with ground | as expected |
| 12-19/20 | J1 4 ↔ J2 18 / J1 4 ↔ J2 4 | low / `1` |
| — | Acceptance test 5.2 (every J1 position to ground), 5.3 (every line end to end), 5.4 (neighbours) | **Not done yet** |

## What is left, in order

Steps 1 and 4 are on the bench page `connection-test-guide/` (https://claude.ai/artifact/9EsW9vX67YkV22QMqYPuTz).
That page also takes a reference first: ten readings on the amp as it is, with the original flat. Step 4 repeats the
same ten readings with the board in and compares each one to the reference, so no expected value has to be guessed.

1. **Line 5 on the display side** (on the amp, not the board). Unplugged, original flat loose from CN8 only, 200 Ω:
   contact 5 of the free end against joint M (count from contact 18, which beeps with joint G; 19 and 20 beep with M).
   - About the leads' value: line 5 is ground on the display side, as in the original amp. The board may keep it on
     ground; nothing more is lifted, and the pressers' model is right (the buttons return to ground).
   - `1` or a high value: lift J1 leg 5 and J2 leg 17 and join them by a wire, as for line 17.

   The line 5 reading of 2026-12-21 on the bare main board (`1` to every ground) does not answer this: something
   outside the main board made line 5 beep with the chassis in November.
2. **Finish the board**: the wire tip under D1, the yellow loop, every bare end insulated.
3. **Acceptance test on the bench** (`interposer-fix-guide/`, step 5): 5.2, 5.3, 5.4, no Pico, no power.
4. **Connection test in the amp, unplugged, without the Pico**: both flats seated as they will stay, the board on dry
   cardboard. The same ten readings as the reference, on 200 Ω:
   - R150's two ends against I and against G (line 4 and, inferred, line 18 end to end);
   - joint 19 against M and against G (line 17 to ground, and line 17 to line 18);
   - G against M, I against M, I against G;
   - M against PHONO GROUND.

   Then the board's GND pad against M and against PHONO GROUND. A through-path may read up to 4 above the reference,
   and an open path must stay `1`.

   Line 17 against ground is **not** expected to read `1` with everything connected: R46 (10 Ω) and the winding are
   behind it (inferred), and in November it beeped with the chassis. What matters is that it matches the reference
   and doesn't drop to the leads' value.

   Not covered: lines 1–3 go through U1, which is unpowered, and lines 6–16 and 21 have no point on both sides; the
   bench acceptance test covers them. No connector leg is probed. Any change to a flat afterwards voids the test.
5. **U1**, either on the bench (the Pico on USB sets fixed levels on lines 1–3, read at J2 with the meter) or at the
   first power-up. Never by feeding line 18 in the amp: that rail feeds the microcontroller, the tube's logic and
   the IR receiver.
6. Insulating sheet on the back, a hold that leaves the amp untouched (draft: `hardware/interposer-mount/`). One
   power-up: no speakers, hand on the plug.
7. Firmware: the writer, then each presser with the owner at the panel.

## Rules for this board

- Nothing on the board ever feeds, bridges or jumpers a line of the amp. No test points joined by a wire.
- Before powering anything from an amp line: its source and what current it can give, not its voltage.
- A line is not ground because it beeps with the chassis.
- Any change to a flat voids the connection test: repeat it.
- The board goes in only after every step above, the amp working fully, and with the owner's go-ahead.

## Firmware requirements

1. GP7–GP10 low (S on the main board) unless the display is on. Since the rework U1 is powered in standby too, so
   this is no longer what protects U1's inputs; it stays as good practice. "On" comes from LIGA (GP5) or, with the
   six-wire approach, from screens arriving.
2. S switched only while chip select (line 3) idles high between screens.
3. **Watchdog on**: a hung Pico with S high would leave the display on its last frame. The watchdog resets the chip,
   its pins go back to inputs, R11 pulls S low. It is fed from one place only, after checking that the reader and the
   writer have both made progress since the last feed.
4. S goes to the Pico only once the reader and the writer are up and the reader has seen a full screen.
5. GP6 never driven high (open drain).
6. Pressers: a press is a pulse (~150 ms), never held.
7. **GP7–GP16 never released to inputs** (RP2350 erratum E9, stepping A2): each set once as an output at 0 and kept
   so; a pulse ends by driving 0.
8. **GP18 and GP19 (100 kΩ in series) read with the input buffer on only for the read** (E9). GP17 (4.7 kΩ) and
   GP2–GP6 (1 kΩ or less) are read normally; GP26–GP28 are ADC inputs.
9. The writer passes the main board's DIM, brightness and volume frames on while S is on the Pico. **Done**
   (`glass.py`): line frames as they change, DIM's brightness frames; any other frame gives the display back.
10. Every frame of the Pico's starts in the gap after a main-board screen (2026-12-22: sent at any time, the tube
    showed wrong characters).
11. **The wait for that gap runs with interrupts ON.** They go off only to start the frames, after checking the gap
    is still there (`glass._gap_send`). With them off for the whole wait (up to 80 ms when no screen came), the
    meters starved the Wi-Fi: updates failed, and the Pico was lost (below).
12. No meters for 90 s after the Pico starts, nor for a minute after any request to `/update`.

## The Pico lost, 2026-12-22

**What happened (measured):** with the live meters running, four updates over Wi-Fi in a row lost their answers.
Firmware `58a8e122` was confirmed with the meters off. A fifth update, sent with the meters on at about 20:08, never
finished. The Oceano's log shows the Pico's last answer at 20:08. From then on it was on no address of the network,
not after the owner switched the amp off at its rear switch, and not after 10 minutes unplugged. Nothing else changed:
the amp played on normally, showing its own input names.

**Why the Pico didn't come back (measured over USB, the same evening):** the fifth update had been applied
(`update.json`: version `4e7f7639` on trial, "boots": 0), but no boot of it was ever recorded, and there was no
`crash.txt`. On the root of the flash was a file `time.mpy` of 282 bytes holding **the settings** (`settings.json`
with the meters off): a save of the settings had come out under that name. MicroPython took it for the `time` module,
so `main.py` died at `import time`, on its first lines, at every boot: before the Wi-Fi, before counting the boot,
before going back. Running `import main` by hand showed `ValueError: incompatible .mpy file`.

**How a save came out as `time.mpy` (found 2026-12-22, late; reproduced on the computer with MicroPython 1.29.0's
own file system code, `firmware-base/repro_flash_names.py`):**

- MicroPython runs a timer's callback in the middle of the program's file operations too: on the Pico, after every
  block of flash it reads, erases or programs (measured in its source, `ports/rp2/rp2_flash.c`).
- It builds every relative path ("settings.json.tmp") in **one buffer the whole file system shares**, and littlefs
  works from a pointer into it (`extmod/vfs_lfsx.c`, `make_path()`).
- An `import time` statement looks for `time.py` and `time.mpy` on the flash **every time it runs**, even with the
  module long loaded (`py/builtinimport.c`: in 1.29 `time`, `machine`, `os`, `json`, `socket` are "extensible", looked
  up on the file system first). That look-up writes "time.mpy" into the shared buffer.
- The meters' timer (`glass._fire`, about 20 times a second) called `writer._send()`, which had `import time` inside
  it. So while the meters ran, any file the program wrote could have its name swapped mid-operation. The app turned
  the meters off, the settings were saved, and the new file was created as `time.mpy`. Measured on the copy of the
  flash: `time.mpy` holds the settings with the meters **off**, `settings.json` still the ones with them **on**.

The reproduction fires a callback once at each of the 1641 flash accesses of one save: with `import time` in the
callback, 42 of them end wrong, 19 with exactly these two files; with a callback that touches no file, none; with
absolute paths in the program, none. It also leaves names that are **listed but can't be found** (the directory is
sorted, and a name filed in the wrong place hides others): what `new/` showed that night, ENOENT on every PUT.

The meters brought it out (commit 6502d7a, 19:28), but the same fault was in every bridge since 2026-12-16: the
watchdog's timer (`wifi._look`) ran `from machine import mem32` four seconds into any stall of the loop, and applying
an update is one (the files are copied in one go). Inferred, not measured: that is what refused two updates with
ENOENT that afternoon (`measurements.md`, 15:22 and 15:37).

**Two rules since, each enough by itself (`firmware/flash.py`):** nothing a timer runs touches the file system, no
import statement included (`tools/test_timers.py` follows every callback through the code; the tests watch the
meters' timer as it fires); and every path the program gives the file system is absolute (`at()`), which MicroPython
hands to littlefs as it is. Every file the Pico held is kept on the computer (`diag-logs/pico-lost-2026-12-22/`, not
in git: it has the Wi-Fi password).

**Recovered over USB (2026-12-22, ~21:30):** the Pico out of its socket, on the computer only; `time.mpy` moved to
`stray/`; the whole `firmware/` copied (every file's hash checked), the meters off in the settings, `update.json`
"ok". `import main` ran it: on the Wi-Fi at once, version `4533a3d2`.

**Lost again the same night, recovered 2026-12-23 (measured over USB, out of the amp):** the root listed 25 entries
that could not be found by name, `main.py` among them, and `time.mpy` was listed again. With no `main.py` nothing ran
at power-on, so the Pico was on no network. The flash was copied whole (`diag-logs/pico-lost-2026-12-23/`, not in git:
it has the Wi-Fi password), reformatted, and given the new `main.py` and firmware `a5dee70e`; settings, counters and
Wi-Fi were put back. On the bench: 60 saves of the settings with reads in parallel, a full update over Wi-Fi
(confirmed in 35 s) and the rescue after six real power cycles (`send.py --rescue`) all passed, with no damaged name.
Not covered there: the meters do not run without the amp, so the fix for the cause is still to be seen working in it.

**Fixed in the firmware (2026-12-22):**

- the meters' wait for the gap runs with interrupts on (requirement 11), gives up after 30 ms, and starts a few ms
  before the gap instead of 12;
- no meters at start-up or during an update (requirement 12);
- `main.py` imports its built-ins with the flash off `sys.path`, so no file can stand in for them, and moves any
  `.mpy` or built-in-named file to `stray/` at every start;
- `main.py` (shared base) counts boots that never get healthy, whatever the version: the 3rd goes back to `old/`,
  the 6th starts a rescue that only joins the Wi-Fi and takes files (`tools/send.py --rescue`). This `main.py`
  reaches the Pico only over USB, so it goes on in the recovery below.

**Recovery, at the bench (the owner's decision when):**

1. Amp in standby and unplugged. The Pico's VSYS is fed by the amp: **never connect its USB while that wire is on**.
2. Open the amp and disconnect the Pico's 5 V (VSYS) from the amp, or take the board out.
3. Pico on the computer by USB only. Read `crash.txt`, `update.json`, `health.json` and the file list
   (`.venv/bin/mpremote fs ls`); keep a copy of the flash's files before changing anything.
4. Copy `firmware/main.py` and the whole `firmware/` folder over USB; check `wifi.json` is still there.
5. Off USB, VSYS back on, amp closed; the Pico should be on the network within a minute (`tools/send.py --status`).
6. The meters stay off (`vu.on` false in the settings) until the owner has watched a full start with them on.

### What the firmware uses of the board (2026-12-14)

| On the board | Firmware | State |
|---|---|---|
| Lines 1–3 read (GP2–GP4), LIGA (GP5), IR by wire (GP6) | `display.py`, `power.py`, `ir.py` | In use, with the line order corrected (`Sniffer(cs=2, data=0)`) |
| U2, the temperature (GP20, GP21) | `board.py` | Read every 2 s: `temperature_c` in `/state`, `GET /temperature` |
| Line 18 (GP26) | `board.py` | Read every 2 s: `GET /board` |
| VOLUME's two lines (GP27, GP28) | `board.py` | Read on `GET /board` only. Each line swings ~0.3 to ~3.2 V as the knob turns (2026-12-14) |
| Line 6, the standby flag (GP17) | `power.py` | Shown in `GET /power`; decides nothing until seen right in both states |
| GP7–GP16 held low from the start (rule 7) | `hold.py`, imported first by `ponte.py` (on the Pico since 2026-12-22) | The owner keeps the pressers fitted (2026-12-22): with line 5 not ground their model is more in doubt, so nothing drives them; held low, E9 can't turn one on |
| The six pressers (GP11–GP16) | none | Not written. The buttons' lines have never been measured powered (the "3 to 10.5 V" once written here was a misreading of the November resistances, 3.00 to 10.4 kΩ) |
| U1's I1 inputs, the writer (GP7–GP9) | `writer.py` | Frames with the main board's timing, read back from the same pins; dry runs (`POST /writer?dry=1`) only while the display is the main board's |
| U1's S (GP10) | `glass.py` (the keeper, PIO2 SM 2) | A PIO program owns S: it switches only in the gap after a screen, holds it for a 400 ms lease the program renews every 50 ms, and gives the display back by itself, in a gap, when the lease runs out. Taken only while there is something of the Pico's to show (a renamed input, the welcome, `POST /writer?show=1`, a brightness), and only after 10 screen lines since the amp came on (its start-up frames). `POST /writer?mirror=0` gives it back until the Pico restarts |
| The pressers (GP13, GP15, GP16: MONO, DIM, DIRECT) | `panel.py` | `POST /panel?key=…`: a 150 ms pulse that always ends at 0, one at a time, amp on only; the display read back. Only DIRECT is proven and offered in `/device` (group `panel`). ON/STBY, ◄◄, ►► left to the remote |
| SOURCE's two lines (GP18, GP19) | `board.py` (`Gated`) | Read with the pad's input buffer on only for the read (requirement 8): `GET /board` `source`; the recorder's `src` |
| The remote's line, heard (GP6, input) | `heard.py` | `GET /heard`: the NEC codes the amp's receiver hears, the bridge's own marked. To learn the remote's other keys |

## Pin map, Pico 2 W

| Pico pin | GPIO | Net | Direction |
|---|---|---|---|
| 1, 2 | GP0, GP1 | UART TX, RX to J3 | — |
| 4 | GP2 | Line 1, data, from the main board | in |
| 5 | GP3 | Line 2, clock, from the main board | in |
| 6 | GP4 | Line 3, chip select, from the main board | in |
| 7 | GP5 | LIGA, line 4, through R12 | in |
| 9 | GP6 | IR, line 21 | open drain |
| 10, 11, 12 | GP7, GP8, GP9 | To U1 I1 for lines 1, 2, 3 (the net names say CS, CLK, DATA: see "The order of lines 1–3") | out |
| 14 | GP10 | U1 S (0 = main board, 1 = Pico) | out |
| 15–17, 19–21 | GP11–GP16 | Q1–Q6 gates: lines 7, 8, 9, 10, 11, 12 | out |
| 22 | GP17 | Line 6, standby flag | in |
| 24, 25 | GP18, GP19 | SOURCE, lines 15, 16 | in |
| 26, 27 | GP20, GP21 | I²C SDA, SCL (U2, J3) | I²C |
| 31 | GP26 / ADC0 | Line 18 through 20k/10k | analog |
| 32, 34 | GP27, GP28 / ADC1, ADC2 | VOLUME, lines 13, 14, through 200k/100k | analog |
| 33 | AGND | GND through R46 (0 Ω) | — |
| 36 | 3V3 | U2, I²C pull-ups, J3 | power out |
| 39 | VSYS | Line 18 through D1 | power |
| 3, 8, 13, 18, 23, 28, 38 | GND | GND | — |

## The design as fabricated (rev 2.2, 2026-12-02)

The KiCad files, the fab files and the netlist below are rev 2.2 **as made**. The rework is by hand and is not in
them. Do not order this board again as it is: a rev 3 would power U1 from line 18, take lines 5 and 17 off ground,
and use line 4 as a high-impedance input only.

### Blocks (rev 2.2; the rework's changes marked ✱)

```
 main board CN8 ──flat──► J1 ═══════ lines 4, 6–16, 18–21 straight ═══════ J2 ──flat──► display board
                           │                                                ▲
                lines 1–3  ├─4.7 kΩ─► U1 74HCT157, I0 ── Y ──100 Ω─────────┘ lines 1–3
                           │         I1 ◄── Pico GP7–GP9 (4.7 kΩ), 100 kΩ pull-down each
                           │         S  ◄── Pico GP10 (4.7 kΩ), 47 kΩ pull-down: main board by default
                           └──1 kΩ──► Pico GP2–GP4 (reads the main board's side)

 line 4 ──► C1 to GND, 1 kΩ ──► GP5           (designed: also U1 VCC ✱ removed)
 line 18 ──► D1 B5819W ──► Pico VSYS;  20k/10k ──► GP26;  ✱ 47 Ω ──► U1 VCC, 0.1 µF to GND
 line 17 ✱ J1 leg 17 ── wire ── J2 leg 5, off GND   (designed: on GND)
 line 5      on GND (designed); to be decided ✱
 line 21 (IR) ◄──220 Ω── GP6 (open drain)
 line 6 (standby flag) ──4.7 kΩ──► GP17
 lines 7–12 (buttons) ◄──470 Ω── Q1–Q6 BSS138 to GND ◄── GP11–GP16
 lines 13, 14 (VOLUME) ──200k/100k──► GP27, GP28 (read only)
 lines 15, 16 (SOURCE) ──100 kΩ──► GP18, GP19 (read only)
 U2 LM75B (I²C 0x48) ◄── GP20 SDA, GP21 SCL (4.7 kΩ pull-ups to 3V3)
 J3 pads, not fitted: GND, 3V3, GP0 TX, GP1 RX, GP20 SDA, GP21 SCL
```

### Choices that still hold

- **J2 reversed**: J1 pad *n* carries line *n*, J2 pad *k* carries line 22 − *k*. Two identical connectors on one
  face, on two edges, would otherwise cross all the straight lines.
- **The mux defaults to the main board.** S has a 47 kΩ pull-down and the RP2350's pins come up as inputs, so with no
  Pico, a Pico booting or a crashed one, the display gets the main board's lines.
- **Series resistance on every U1 input**: I0 (R47–R49, 4.7 kΩ: the main board drives lines 1–3 for ~0.8 s before line
  4 rises and ~2.9 s after it falls, measured 2026-12-02), I1 and S (4.7 kΩ). Valid highs with U1 on: I1 3.15 V, S
  3.0 V (HCT needs 2.0 V). With U1 now always powered the clamp currents they were sized for no longer occur.
- **HCT**: the Pico's 3.3 V highs are above HCT's 2.0 V threshold, and U1's outputs swing the 5 V the display expects.
- **The Pico reads the main board's side** (I0), so it sees the real screens while writing its own.
- **Power from line 18** (4.82 V standby, 5.03 V on, no dip under commands, with the Pico on it, 2026-12-02). D1 stops
  USB's 5 V from feeding line 18 when a cable is in the Pico. C2 (10 µF) and, behind D1, C3 (22 µF).
- **Pressers through 470 Ω** to ground: the board never shorts a line hard. Against a 10 kΩ pull-up the line still
  reaches ~0.2 V. Whether pulling to ground is a press: see "What the board is for".
- **Knobs read, never driven**: VOLUME through 200k/100k into the ADC (not 5 V-tolerant), SOURCE through 100 kΩ.
- **Temperature**: LM75B in SOIC-8, top-right, away from the Pico.

### Choices that were wrong

- **U1 powered from line 4**, taken for "the display's switched 5 V" from its two voltages (0.02 V, 4.78 V). Line 4 is
  a logic line behind 10 kΩ (R150) and can give a fraction of a milliamp: U1 could never run from it, and its supply
  pin dragged line 4 down.
- **Lines 5, 17, 19, 20 on the board's ground**, because all four beeped with the chassis on 2026-11-07. Line 17 is
  `ACC16.5V`, the display supply's 14 V AC feed; line 5 is not ground on the main board.

### Netlist (as fabricated)

U1: 74HCT157 (1 S, 2 1I0, 3 1I1, 4 1Y, 5 2I0, 6 2I1, 7 2Y, 8 GND, 9 3Y, 10 3I1, 11 3I0, 12 4Y, 13 4I1, 14 4I0, 15 /E,
16 VCC). U2: LM75B (1 SDA, 2 SCL, 3 O.S., 4 GND, 5–7 A2–A0, 8 +Vs). The net names CS/CLK/DATA follow the design's
assumption that line 1 is chip select; the capture of 2026-12-14 showed line 1 = data, 2 = clock, 3 = chip select. The
three channels are identical, so only the names and the firmware's pin order change.

| Net | Connects | Since the rework |
|---|---|---|
| CS_M | J1.1, R47 (4.7 kΩ) → U1.2, R1 (1 kΩ) → GP2, TP1 | |
| CLK_M | J1.2, R48 (4.7 kΩ) → U1.5, R2 (1 kΩ) → GP3, TP2 | |
| DATA_M | J1.3, R49 (4.7 kΩ) → U1.11, R3 (1 kΩ) → GP4, TP3 | |
| CS_P / CLK_P / DATA_P | GP7 / GP8 / GP9 → R4 / R5 / R6 (4.7 kΩ) → U1.3 / U1.6 / U1.10; R33–R35 (100 kΩ) to GND | |
| CS_D / CLK_D / DATA_D | U1.4 / U1.7 / U1.9 → R7 / R8 / R9 (100 Ω) → J2.21 / J2.20 / J2.19, TP4 / TP5 / TP6 | |
| SEL | GP10 → R10 (4.7 kΩ) → U1.1; R11 (47 kΩ) to GND; TP7 | |
| L4 | J1.4, J2.18, U1.16, C1 (100 nF) to GND, R12 (1 kΩ) → GP5, TP8 | **U1.16 off** |
| L6 | J1.6, J2.16, R13 (4.7 kΩ) → GP17 | |
| L7…L12 | J1.n, J2.(22−n), R27…R32 (470 Ω) → Q1…Q6 drain | |
| GATE1…6 | GP11…GP16 → R14–R19 (100 Ω) → Q1–Q6 gate; R20–R25 (100 kΩ) to GND | |
| L13, L14 | J1.n, J2.(22−n); R38/R39 → GP27, R40/R41 → GP28 (200k/100k) | |
| L15, L16 | J1.n, J2.(22−n); R36, R37 (100 kΩ) → GP18, GP19 | |
| L18 | J1.18, J2.4, D1 anode, C2 (10 µF) to GND, R42/R43 (20k/10k) → GP26, TP9 | **+ 47 Ω → U1.16, 0.1 µF to U1.15 (GND)**; TP9's pad lifted |
| L17 | (on GND in the design) | **J1.17 ↔ J2.5 by a wire, both pads off** |
| VSYS | D1 cathode, Pico 39, C3 (22 µF), C4 (100 nF) to GND | |
| 3V3 | Pico 36, U2.8, C5 (100 nF), R44, R45 (4.7 kΩ) to GP20, GP21, J3.2 | |
| L21 (IR) | J1.21, J2.1, R26 (220 Ω) → GP6, TP10 | |
| GND | Lines 5, 17, 19, 20 at both ends: J1.5, J1.17, J1.19, J1.20 and J2.17, J2.5, J2.3, J2.2; J1, J2 mounting pads; U1.8, U1.15, U1.13, U1.14; Q1–Q6 sources; U2.4–7; Pico GND; R46 (0 Ω) to AGND; J3.1; TP11 | **17 off**; 5 to decide |
| Straight | J1.n ↔ J2.(22−n) for n = 4–21 | |

U1.12 (4Y) and U2.3 (O.S.) are not connected.

### BOM

LCSC numbers as in `hardware/interposer/make_fab.py`, checked in stock on 2026-12-02.

| Ref | Part | LCSC |
|---|---|---|
| J1, J2 | HDGC 1.0K-FX-21PWB, 21P 1.0 mm FFC, horizontal, bottom contacts, slide lock | C2914080 |
| U1 | 74HCT157 (SOIC-16), TI SN74HCT157DR (Nexperia 74HCT157D is C5969) | C6771 |
| U2 | LM75B (SOIC-8), NXP LM75BD,118 | C34565 |
| Q1–Q6 | BSS138 (SOT-23) | C52895 |
| D1 | B5819W (SOD-123) | C8598 |
| R1–R3, R12 | 1 kΩ 0603 | C21190 |
| R4–R6, R10, R13, R44, R45, R47–R49 | 4.7 kΩ 0603 | C23162 |
| R7–R9, R14–R19 | 100 Ω 0603 | C22775 |
| R43 | 10 kΩ 0603 | C25804 |
| R11 | 47 kΩ 0603 | C25819 |
| R20–R25, R33–R37, R39, R41 | 100 kΩ 0603 | C25803 |
| R26 | 220 Ω 0603 | C22962 |
| R27–R32 | 470 Ω 0603 | C23179 |
| R38, R40 | 200 kΩ 0603 | C25811 |
| R42 | 20 kΩ 0603 | C4184 |
| R46 | 0 Ω 0603 | C21189 |
| C1, C4, C5 | 100 nF 0603 X7R | C14663 |
| C2 | 10 µF 0805 X5R | C15850 |
| C3 | 22 µF 0805 X5R | C45783 |
| SK1, SK2 | 1 × 20 female header, 2.54 mm, 8.5 mm high | C2905423 |
| J3 | pads only, not fitted | — |
| Added by hand | 47 Ω 1/4 W; 0.1 µF 50 V electrolytic; insulated wire | — |
| Flats | 21P 1.0 mm, ~350 mm and ~100 mm, both types (same side, reversed) | 100 mm: C20616154, C20616096 |

The FFC connector: JLCPCB has no 21-way JUSHUO AFA07 (the footprint); the HDGC part matches it in every housing
dimension, and the footprint's mounting pads were widened to 2.75 × 3.50 mm to take either.

### Layout and files

42 × 76 mm, 2 layers, standing on its 42 mm edge, about 19 mm thick with the Pico. J1 on the top edge (pad 1 right),
J2 on the left edge (pad 1 top), the Pico on the right with its antenna up over a copper keep-out and USB down. U1 and
the GP2–GP10 resistors under the Pico; the pressers bottom-left; D1 and the supply capacitors along the bottom; U2 and
J3 top-right. Test points: 1 CS_M, 2 CLK_M, 3 DATA_M, 4 CS_D, 5 CLK_D, 6 DATA_D, 7 SEL, 8 L4, 9 L18 (pad lifted), 10
L21, 11 GND. GND poured on both faces. The back carries the sockets' 40 solder tails, bare: it needs an insulating
sheet before it goes in.

Spots measured in the amp: the floor between the heatsink and the toroid (45 × 25 mm, 100 mm high; flats 350 mm to
CN8, 100 mm to the display), or on the steel U bracket above the main board (flats swapped). A printed mount for the
bracket is drafted in `hardware/interposer-mount/` (nothing printed; dimensions to measure in its README).

Files in `hardware/interposer/`. `interposer.kicad_sch` is generated by `gen_schematic.py` (change the script, not the
sheet); `check_schematic.py` checks KiCad's netlist against it; `gen_pcb.py` places, `route.py` exports and imports
the routing, `make_fab.py` writes `fab/` (Gerbers, `bom-jlc.csv`, `cpl.csv`; `fab/ORDER.md` has the order options),
`lcsc_stock.py` checks the BOM against JLCPCB's stock.

```sh
KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3   # pcbnew
CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
python3 -I gen_schematic.py && python3 -I check_schematic.py
$KP route.py --export        # only if placement changed
./freeroute.sh               # Freerouting 1.9.0; the owner runs it (auto mode blocks running the jar)
$KP route.py --import
$CLI pcb drc --refill-zones --severity-all --schematic-parity -o drc.rpt interposer.kicad_pcb
$KP make_fab.py && python3 -I lcsc_stock.py 5
```

Removing items through KiCad 10's Python crashes the save: move them to another layer, and always rebuild from a
fresh board.

## History

### Design and order, 2026-11-23 to 2026-12-02

The owner's idea (2026-11-23): a board between the two halves of the flat, fab-assembled so nothing is soldered at
1.0 mm, to write to the display without breaking the read-only phase's rules. Measured for it: CN8 pin 1 at the left,
the flat standing up in CN8, the spot, pin 6, line 18 under the Pico's load (`measurements.md`). Three reviews:

| Review | Main points | Answer |
|---|---|---|
| 1 (external, on rev 1) | Pressers pull lines hard to ground; U1 unpowered with driven inputs; I1 floating while the Pico boots; a hung Pico freezes the display; Wi-Fi and heat at the spot | Rev 2: 470 Ω on the pressers, 100 kΩ pull-downs, watchdog required, LM75B added |
| 2 (external, on rev 2) | Four driven inputs into an unpowered U1, not one; SOURCE taps not 5 V-tolerant with the Pico off; watchdog fed by a task that survives a hang | Rev 2.1: 4.7 kΩ on I1 and S, 47 kΩ on S, 100 kΩ on SOURCE, watchdog rules |
| 3 (Claude, independent) | No 21-way JUSHUO at JLCPCB; U1's I0 straight on lines driven while line 4 is low; RP2350 erratum E9; nothing insulates or holds the board | Rev 2.2: HDGC connector, R47–R49, R13 4.7 kΩ, firmware rules 7–8 |

None of the reviews questioned line 4 as a supply, or lines 5 and 17 as grounds. Ordered from JLCPCB on 2026-12-02,
two boards assembled.

### The install of 2026-12-14

Told in full in `history/fault-finding-2026-12.md` and `repair-2026-12.md`; the guides of the day are in `history/`.

- The seven wires of the first bridge were pulled off the display board. The flats were swapped for a handier route
  after the beeps had passed, and the beeps were not repeated.
- First plug-in: no standby, the Pico off the network. Reseated: standby worked; **pressing ON gave smoke**. One
  conductor of a flat (pads 16–18) burnt end to end. Most likely R46 opened here, with line 17 on the board's ground.
- Reinstalled with a new flat: standby and on, the Pico at −44 dBm, but line 4 at 0 V and the display dark (U1's
  supply pin on line 4).
- **A jumper TP8–TP9 (line 4 to line 18), suggested by Claude, gave the second smoke**: it put the standby 5 V on line 4
  while Q20 held it low. Q20 burnt.
- The board came out on 2026-12-15. The lesson kept since: the beeps on the bare board and on the flat type don't
  catch a flat seated one pin off; the connection test must be done with both flats in, before the mains.

### The order of lines 1-3

The design named line 1 chip select. Readings of 2026-12-13 and a capture through the board on 2026-12-14 settled it:
**line 1 = data, 2 = clock, 3 = chip select**. The reader takes this order since 2026-12-14 (`firmware/display.py`,
`Sniffer(cs=2, data=0)`; tests `tools/test_clocked_bus.py`, `tools/test_screen.py`).

### Ideas the board allows (not decided)

- Listening on the IR line (GP6): learn the remote's other keys; let any remote drive the other devices.
- Now playing on line 2, from the bridge linked to each input.
- Looking after the VFD: blanking or dimming after a while; levels between DIM's three (`0x50` takes a level byte).
- Heat warnings or the sleep timer's countdown on the display.
- What the board cannot give: a VU meter (no audio input, no ADC left), MONO's state, headphones coming out.
