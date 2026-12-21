# What each device taught

As of 2026-12-20. Each line is a mistake or a finding, then the rule it left. Details are in the device's
`docs/measurements.md` and in the git log.

| Device | What happened | Rule |
|---|---|---|
| KX-393 | Solder bridges between IC12's legs (1.78 mm pitch) made the mechanism run by itself | Solder on a larger pad of the same net. Check each joint against both neighbours |
| KX-393 | A released motor line stayed near 2.2 V and kept the capstan driver on (RP2350-E9) | Input buffer off except while reading (`lines.py`, `listen()`, firmware `483f5346`) |
| KX-393 | The display's −21 V runs on the flat next to the Pico's lines | Measure every neighbour of a planned point, not only the point |
| KX-393 | The manual's mode table had a wrong row | Confirm a table with a capture before building on it |
| MR 780 | Interposer rev 2.2 powered its mux from line 4, which reads 5 V but is a logic line behind 10 kΩ, so U1 could never run | Find a line's source and what current it can give before powering anything from it |
| MR 780 | Line 17 beeped to chassis and was taken as ground on the interposer. It is a feed (`ACC16.5V`). The display went dark: R46 in that feed found open (2026-12-18), probably from being held to ground | Prove a ground by its name and origin, not by a beep |
| MR 780 | First smoke: a flat seated wrongly burnt a conductor (pads 16–18) end to end | Check seating and pin 1 before power |
| MR 780 | A jumper proposed as a test was followed by smoke | Never feed, bridge or jumper a device line as a test |
| MR 780 | The acceptance page numbered J2 by line, but J2 is reversed (pad k = line 22 − k) | Check every count and position on a page against the netlist |
| MR 780 | A mux and level shifter were needed to write to the VFD, and the board cost about €150 | A mod that needs a board is a project of its own. Keep the read-only path working without it (mux defaults to the main board) |
| CD-S300, MR 780 | VFD buses read by sniffing CS/CLK/DATA with PIO (`clocked_bus.py`) | Reading a display bus is cheap and safe. Writing to it is not |
| All bridges | A phone that stopped ACKing `/events` filled lwIP's 8 KB heap, and every write blocked for 10 s | `backlog.py`: write only to a connection that confirmed its last packet. Recheck offsets on a new MicroPython |
| All bridges | A bridge stuck in a write never restarted itself | Watchdog in `wifi.py`, with `/wifi` health saying why it restarted |
| SP103 | File system damaged (a folder inside itself, `wifi.json` gone). Probable cause: the stall note written from a timer during an update | Flash writes only from the loop (e3ce09a). To recover, reformat over USB with VSYS off |
| SP103, CD-S300 | Older releases installed over newer ones: GitHub's list came sorted by tag, not date | Apps take the newest by date (fixed 2026-12-19, app 206). Check `send.py --status` before installing |
| SL-3 (plan) | The first review asked for nine resistors, four optocouplers and more, all at once and as requirements. The owner refused | Offer the parts, but beside a Pico-and-wires path with its risks spelled out, and let the owner choose (rule changed 2026-12-20) |
| SL-3 (plan) | Pin 25 is open drain and only reaches about 1.4 V | Read after the transistor (Q309's collector, `FC301` pin 1) |
| SL-3 (plan) | The 5 V rail can spare about 50 mA, against about 250 mA Wi-Fi bursts | Budget the rail. Let the Pico measure itself (`/rail`). Fallback capacitor only if the test fails |
| SL-3 app | A black sleeve window and a plain text line were rejected as off-style and "frio" | Everything new on the panel's own material, refined. Show a picture first |
