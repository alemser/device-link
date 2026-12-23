# Interposer rev 3 (design, never built)

A new board to replace rev 2.2, designed on 2026-12-22, now at **rev 3.2** (2026-12-23). The owner will not make
another board (2026-12-23); the files are here for anyone who wants to build one.

**Before you build it:**

- **It has been checked on the computer only. Nobody has made or fitted one.** Rev 2.2 also passed its checks, and it
  damaged the amp. Order few, and do every bench check in "Rules for using it" before it goes near an amplifier.
- **The firmware in this repo is for rev 2.2 and must not run on this board.** The pins differ: it would hold the
  remote's line at ground through 1 kΩ, so the amp's remote would most likely stop working, and it would drive line 6.
  "Firmware changes needed" has the list; that work is not done.
- Everything known about the amp was measured on one MR 780. Another unit may differ.
- It has no key for DIRECT (below), which rev 2.2 can press.

**Rev 3.2 (2026-12-23), one fault corrected.** The readers R1–R3 (lines 1–3 to the Pico) were 22 kΩ. Erratum E9 of the
RP2350 needs 8.2 kΩ or less to pull an input low, and the PIO reads these pins all the time, so the firmware can't
switch their input buffers off between reads as it does for SOURCE. With 22 kΩ, a Pico with the A2 chip could miss
the lows and read the screens wrong. They are now **4.7 kΩ** (rev 2.2 reads through 1 kΩ and works). Tracks, pads and
placement are those of rev 3.1; only these three values and the revision text on the back changed.

Files: `hardware/interposer-rev3/`. Rev 2.2, its readings and its history stay in `interposer.md`.

**Rev 3.1 (2026-12-22).** The owner wants the fab's cheaper "economic" assembly and nothing
soldered by hand, with only what control, state and writing to the display need:

- The Pico's sockets are **SMD** (HANXIA HX PM2.54-1x8P TP H8.5-ZQ, LCSC C48641756, 8.5 mm high as before), fitted by
  the fab with everything else. Every part on the board is SMD and on the top.
- The temperature sensor U2, its pull-ups R20 and R21 and its capacitor C6 are gone. The Pico's 3V3 and I²C pins carry
  nothing.
- The SMD sockets' pads reach 3 mm either side of each pin row, so the board is **54 × 44 mm** (2 mm taller) to keep
  them clear of the connectors' pads.
- The back has no socket pads now: lines 4, 5 and 17 on the back are near no Pico pad at all.

## What changed from rev 2.2, and why

| Rev 2.2 | Rev 3 | Why |
|---|---|---|
| U1 powered from line 4 | U1 from line 18 through 100 Ω, with 100 nF and 1 µF at its pin | Line 4 is a logic line behind R150 (10 kΩ), not a supply (measured 2026-12-18) |
| Line 17 tied to ground | Line 17 passes straight, nothing else on it, 0.8 mm from ground and from the Pico | Line 17 is `ACC16.5V`, 14 V AC through R46 (measured; the tie burnt R46) |
| Line 5 tied to ground | Line 5 passes straight, as line 17 | Line 5 is not ground on the main board (measured). Straight is right whatever the display side turns out to be |
| Six pressers (Q1–Q6, 470 Ω) on lines 7–12 | None | Their model was in doubt when this was designed; control by the remote's line instead. Since then DIRECT's presser on rev 2.2 was seen working (2026-12-22), and DIM's did nothing. **So this board can't press DIRECT**; brightness is written to the display |
| Taps on lines 4, 13–16 and 18 | None | Not needed: "on" comes from line 6 and the screens; VOLUME and SOURCE show on the screen; the Pico measures its own VSYS |
| IR through 220 Ω | IR through 1 kΩ | Limits what a wrong drive can do on the line |
| Readers (lines 1–3 to the Pico) through 1 kΩ | Through 4.7 kΩ | Less load on a main-board line if a Pico pin is driven by mistake, and still under erratum E9's 8.2 kΩ |
| S pulled down by 47 kΩ | 4.7 kΩ (and the writer inputs too) | Erratum E9 (below) |
| 42 × 76 mm, no holes | **54 × 44 mm, four M3 holes** | 25 % less area; fixed by screws |
| Two 1 × 20 through-hole sockets | Four 1 × 8 SMD sockets, fitted by the fab | The lines pass under the Pico between pins 9–12 and 29–32, which have no socket and no pad. Nothing to solder by hand |
| Temperature sensor (LM75B) | None | Not needed for control, state or writing; one fee and three parts less |
| No fuse | F1, a 350 mA resettable fuse, between line 18 and the Pico | A short on the Pico's side trips F1; U1, fed before F1, keeps the display's lines 1–3 |
| 12 test points | One (GND) | Points under the Pico can't be reached. Lines are read at the amp's own joints (`connection-test-guide/`) |

## The rule the board is built on

With the Pico out, dead, resetting or misbehaving, the amp sees what it sees with the original flat, except that lines
1–3 pass through U1 (below). In detail:

- **Lines 4 to 21 pass straight** from J1 to J2. Only lines 19 and 20 are joined to the board's ground; they are the
  flat's own ground (measured 00.8 to CN5 DGND).
- **Lines 4, 5 and 17 have nothing on them** but their track. They run on the back of the board, alone, at least
  0.8 mm from all ground copper (0.88 mm at the closest), and their connector pads on the top at least 0.8 mm from
  every socket pad (0.83 mm at the closest, J1 pad 17 to pin 13).
- **No track on the top passes between two neighbouring socket pins.** A solder crumb between two of the sockets'
  pads can't reach an amp line. The back carries no socket pads.
- **Line 18** feeds U1 through 100 Ω, and the Pico through F1 and D1. Nothing else is fed from the amp.
- **Line 6** (standby flag) goes to a Pico input through 4.7 kΩ. It is never driven.
- **Line 21** (the remote's line) goes to a Pico pin through 1 kΩ. The firmware only ever pulls it low (open drain).
- **Lines 1–3** reach the display through U1, a 74HCT157. S is pulled to ground through 1 kΩ + 4.7 kΩ and chooses
  the main board whenever the Pico isn't driving it high: Pico absent, unpowered, in reset, crashed or in BOOTSEL.
  The display then gets the main board's lines through 1 kΩ, U1 and 100 Ω. The Pico reads the main board's side through
  4.7 kΩ each.

**Erratum E9** (RP2350): a pad released to an input can sit near 2.2 V against a weak pull-down. Through 47 kΩ that would
hold S above the 74HCT157's 2.0 V threshold after a reset, with the display stuck on the Pico. 1 kΩ + 4.7 kΩ = 5.7 kΩ is
under the 8.2 kΩ that pulls such a pad low. Driven high, S reaches 3.3 × 4.7 / 5.7 = 2.7 V. The writer's three inputs
to U1 have the same 1 kΩ + 4.7 kΩ. The same limit holds for every pin the Pico reads: lines 1–3 and 6 through 4.7 kΩ, line
21 through 1 kΩ.

What the board can still do to the amp, and what limits it (inferred, from the netlist):

| Fault | Effect on the amp | Limit |
|---|---|---|
| U1 dead or unpowered | Display dark or stuck; amp otherwise as normal | Taking the board out restores it |
| Pico holds S high and hangs | Display stuck on the Pico's last frame | Watchdog: the Pico resets, S drops low (5.7 kΩ, E9) |
| Short on the Pico's side (Pico, C3–C5, D1) | Line 18 loaded until F1 trips; U1 stays fed | F1: 350 mA hold, 750 mA trip; how fast depends on the current (seconds near 1 A) |
| U1's supply pin shorted inside | Line 18 loaded through 100 Ω | 50 mA at most. R22 would then take 0.25 W, over its 0.1 W rating: it overheats and most likely opens |
| Pico drives a reader pin low | The main-board line sees 4.7 kΩ to ground | About 1 mA. Against a 10 kΩ pull-up the line would fall to about 1.6 V and the display would show errors until the Pico resets (inferred, the drive of lines 1–3 not measured) |
| Pico drives line 21 high by mistake | Up to 3.3 mA into whatever pulls the line low | 1 kΩ |

**Not known, and to measure before ordering:** how much current the standby 5 V can give beyond its own load. Rev 2.2
ran the Pico from it from 2026-12-14 (U1 then on line 4) and nothing showed a problem from that side, but it was not
measured. The Pico 2 W takes about 30 to 100 mA, more in Wi-Fi peaks. A fault drawing less than 750 mA would not trip
F1 and would load the standby 5 V until it is unplugged.

## Rules for using it

- **Never plug the Pico's USB in while it is on the board in the amp.** With the amp unplugged, a Pico running from USB
  with an output high feeds a few mA through U1's input clamps onto line 18. Program it off the board.
- Before the first power-up, on the bare board with the Pico out (meter on 200 Ω, unplugged): J1 pad n to J2 pad
  22 − n for every line; each of lines 4, 5, 17 against GND and against its neighbours (`1`); line 18 against GND.
  Then the connection test of `connection-test-guide/` with the board in.
- The rules in `interposer.md`, "Rules for this board", hold.

## Board

- 54 × 44 mm, two layers, 1.6 mm, GND poured on both sides. Every part SMD, on the top.
- **The sockets' land pattern** is the one on the part's drawing ("A type, left front", top view): pads 1.02 × 3.00 mm,
  2.54 mm along the row, alternating sides, 6.00 mm across the outer ends. Only the "ZQ" part fits it; its mirror
  twin, the "YQ" (C46635844), does not, and must not be substituted.
- J1 (from CN8) on the top edge, J2 (to the display) on the bottom edge, both HDGC 1.0K-FX-21PWB as on rev 2.2, with
  the same widened mounting pads. J2 is reversed as on rev 2.2: its pad k carries line 22 − k, so the flats go in the
  same way as before. The board does not key the flats: their orientation is checked by eye, as on rev 2.2.
- The Pico lies across the board, USB to the right, antenna to the left. No tracks, vias or pour under the antenna:
  between the sockets' inner pad ends for its last 10.6 mm, the full width for its last 6.5 mm (pins 19–22 there are
  not connected). The sockets' own pads at pins 18, 20, 22 and 24 reach 3 mm into that area, 8.5 mm below the
  module, as a through-hole header's pins would.
- **Four M3 holes**, unplated, 3.2 mm, centres 3.5 mm from each edge: 47 × 35 mm apart. No copper within 3.3 mm of
  each centre. **Use nylon screws, nuts and washers** (or nylon standoffs): a metal screw head (5.5 mm) would end
  about 0.5 mm from the ground pour's edge, and the mount below is the amp's chassis.
- Silkscreen: "J1 CN8", "J2 DISPLAY", "GND", "USB", "ANT" on the front; "MR780 PONTE r3.2", the connector notes,
  "NO COPPER: ANTENNA" and "M3" on the back.
- The rev 2.2 floor spot was 45 mm; the 44 mm side fits it with 0.5 mm to spare each side. Whether 54 mm fits the
  spot, or the mount on the bracket (`interposer-mount` branch), needs the owner's measurement.

## Pin map, Pico 2 W

| Pico pin | GPIO | Net | Direction |
|---|---|---|---|
| 1, 2 | GP0, GP1 | To U1 I1 for lines 1, 2 (1 kΩ; 4.7 kΩ to ground at U1) | out |
| 34 | GP28 | To U1 I1 for line 3 (same) | out |
| 4, 5, 6 | GP2, GP3, GP4 | Lines 1, 2, 3 on the main board's side, through 4.7 kΩ | in |
| 7 | GP5 | U1 S (0 = main board, 1 = Pico), 1 kΩ, 4.7 kΩ to ground | out |
| 14 | GP10 | Line 6, standby flag, through 4.7 kΩ | in |
| 15 | GP11 | Line 21, IR, through 1 kΩ | open drain |
| 39 | VSYS | Line 18 through F1 and D1 | power in |
| 3, 8, 13, 18, 23, 28, 33, 38 | GND | GND | — |
| 9–12, 29–32 | — | No socket, no pad | — |
| the rest | — | Not connected | — |

VSYS can be read on the Pico's own ADC3 (GP29, through the module's 3:1 divider): it is line 18 less F1 and D1.

## Firmware changes needed

The bridge's firmware is written for rev 2.2 and **must not run on rev 3 as it is**. From its source (2026-12-23):

- `hold.py` holds GP7–GP16 low from the first second. Here GP11 is line 21, the remote's line, and GP10 is line 6.
- `glass.py` switches U1's S on GP10. Here S is GP5, and GP10 is line 6, which is never to be driven.
- `writer.py`'s PIO program sets clock and chip select as two **consecutive** pins. Here they are GP1 and GP28: with the
  pin numbers alone changed, it would drive GP2, the reader of line 1. The program itself has to change (clock by side-set,
  chip select by `set`, for example), and so does the read-back, which also takes three consecutive pins.

Before rev 3 is used:

1. The new pin map above (reader, writer, S, line 6, IR).
2. No LIGA (GP5 on rev 2.2): "on" from line 6 and from screens arriving.
3. No pressers, knob or SOURCE reads, no line 18 divider (VSYS on ADC3 instead), no temperature sensor (the
   RP2350's own sensor is there if wanted).
4. Kept from `interposer.md`, "Firmware requirements": S switched only while chip select idles high; S to the Pico
   only once reader and writer are up; watchdog on, fed from one place; IR open drain; the writer passes the main
   board's DIM, brightness and volume frames on.
5. GP2–GP4 and GP10 are never outputs. GP0, GP1, GP28 and GP5 are outputs, set once; the 5.7 kΩ to ground covers
   them through any reset.
6. Control (on, standby, input, volume) by sending the remote's codes on line 21, as the remote's receiver does.
   This is new and untested: the IR line's format is read on the bridge already, but nothing has been sent on it.
7. Reads through 4.7 kΩ: the bus is about 51 kHz with 6 µs phases (`protocol.md`); 4.7 kΩ with the pad's few pF is
   well under 0.1 µs. To confirm on the bench that the reader still sees every screen.
8. Every frame of the Pico's starts in the gap after a main-board screen (`interposer.md`, requirement 10). On rev 2.2
   frames sent at other times came out with wrong characters. The cause was not found, so don't assume this board cures
   it. (On this board no display-side track of lines 1–3 runs within 1 mm of a main-board-side one on the same layer.)

## Checks done (2026-12-22, repeated on rev 3.1 and, 2026-12-23, on rev 3.2)

| Check | Result |
|---|---|
| `check_schematic.py`: 45 nets against `expected_nets.json`, the safety rules above, and (rev 3.1) the exact part list with nothing on the Pico's 3V3 and I²C pins | OK |
| `test_check_schematic.py`: 12 harmful changes (line 17 or 5 to ground, U1 on line 4 or after F1, fuse bypassed, S pull-down 47 kΩ, readers 22 kΩ, …) | Every one caught |
| KiCad DRC with schematic parity and `interposer.kicad_dru` (0.8 mm for lines 4, 5, 17), after routing and pour fill | 0 errors, 0 unconnected. Left: the connectors' widened pads and the Pico footprint differ from the library (on purpose); the schematic's Pico has pins 9–12 and 29–32, the footprint has no pads there (on purpose) |
| `check_pcb.py`, measured on the routed board: lines 4, 5, 17 to the Pico and ground; no top track between socket pins (28 gaps); antenna; holes | OK (0.83 mm at the closest, connector pad to socket pad; 0.88 mm on the back to ground). Rev 3: moving line 17 0.5 mm toward the pins makes it fail. Rev 3.1: a line 6 track planted between pins 3 and 4 makes it fail |
| An independent review (a separate agent, not given the design's reasoning) | 8 findings; all fixed above except the two that need the amp: the standby 5 V's spare current, and the assembler's placement preview |
| KiCad ERC | 1 message, on purpose: the Pico's AGND (pin 33) and GND are joined, and its symbol calls both outputs |
| Rev 3.2 against rev 3.1: every track, via, pad and pour | Identical but for the values of R1–R3 |
| The sockets' land pattern against LCSC's own footprint of C48641756 (2026-12-23) | Same pitch, spacing and side of the first leg. Its twin C46635844 is the mirror image |
| JLCPCB stock (`lcsc_stock.py 10`) | Every line in stock for 10 boards |

## Rebuilding the files

From `hardware/interposer-rev3/`, KiCad 10 (`KP` = KiCad's Python):
`python3 gen_schematic.py`, `python3 check_schematic.py`, `python3 set_netclasses.py`, `KP gen_pcb.py`,
`KP route.py --export`, `./freeroute.sh` (or Freerouting on `interposer.dsn`), `KP route.py --import`, DRC,
`KP check_pcb.py`, `KP make_fab.py`, `python3 lcsc_stock.py 10`.

## Ordering notes

- Fab files: `hardware/interposer-rev3/fab/` (Gerbers zip, `bom-jlc.csv`, `cpl.csv`, renders). Assembly on the top.
- **PCBA type: Economic.** Every part is SMD and on the top; nothing is left to solder by hand. 2 boards assembled
  is enough (one to fit, one spare).
- Check the placement preview on the order page against the renders before paying, above all the two connectors'
  pin 1, U1, D1's stripe (cathode to VSYS) and the four sockets: each socket's legs on its eight staggered pads. A
  socket whose legs land beside the pads is the mirror part, not a rotation: stop and ask.
- Extended parts (one fee each): the sockets, the connectors, U1 and F1. Everything else is basic.
- The Pico 2 WH (with headers) is the one from rev 2.2, plugged in by hand. The flats are the ones already bought.
- Cost: not quoted yet. The fab's quote on the order page is the figure that counts; the owner decides.

## Why not put the RP2350 and the Wi-Fi on the board

Possible, not advised. It needs the RP2350, flash, a crystal, a 3.3 V regulator and a CYW43439 radio (or a radio
module) with its antenna layout and tuning. The radio is a 0.4 mm-pitch part; a board-made radio has no
certification; first boards often need a second spin. A socketed Pico 2 W is tested, certified and cheap, and
pulling it out turns the board into a plain flat with U1 on lines 1–3, which is itself a test.
