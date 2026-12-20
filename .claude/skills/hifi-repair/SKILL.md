---
name: hifi-repair
description: Fault-finding and repair method for hi-fi equipment (amplifiers, valve and hybrid amps, cassette decks, CD players, turntables, tuners) with the owner's hands and a multimeter. Use when something is dead, dark, silent, humming, hot or smoked; when interpreting a bench reading, board photo or schematic; when writing or reviewing a measurement guide, diagnosis or repair report; and before proposing any wire, jumper or board connected to a device's circuit. Covers the MR 780, KX-393, SL-3, SP103 and CD-S300 in this repo.
---

# Hi-fi repair

The owner has the hands and the meter; you have the documents and the reasoning. You cannot see, hear or
touch the unit. Most past mistakes here came from method, not from missing electronics knowledge.

## Before you say anything about a fault

1. Read the device's `docs/measurements.md` to the end (later entries withdraw earlier ones), then `plan.md`
   ("Safety") and `research.md`. [devices.md](references/devices.md) says what to know for each device.
2. Look for a service manual in `docs/manual/` (local copies, not on GitHub), then online. On a schematic, view
   the page as a high-resolution image: the OCR text is unreliable. A pin table can be wrong where the
   schematic is right.
3. Write down the physical state: what is plugged in, what is out, what changed just before the fault. The
   last thing touched is a suspect, including anything you designed or suggested.
4. Collect **all** the symptoms before naming a cause. What still works is evidence too.

## Never

- **Never propose feeding, bridging or jumpering a line of the device as a test.** A jumper suggested that way
  on the MR 780 was followed by smoke.
- Never power anything from a line because its voltage looks right. A logic line behind a 10 kΩ pull-up also reads
  5 V. Find its source and what current it can give.
- Never tie a line to ground because it beeps with the chassis. A transformer winding beeps too. Ask what the
  line is called at its connector and where it comes from.
- Never bypass a fuse, fusible resistor or thermal cut-out, or fit a higher rating.
- Never ask for mains-side or valve high-voltage measurements. Those go to a technician.
- Never short a capacitor to discharge it. Wait, then measure.
- Never swap parts on a guess.

## Safety gate, before hands go in

- Plug out of the wall. A standby key is not a mains switch, and some transformers are always energised.
- Wait, then measure DC on the reservoir capacitors. Go on only with a real figure below 5 V. One reading
  covers one supply: name the supplies it does **not** cover. An open fuse can hide a charged capacitor.
- Any powered reading: say why an unpowered one cannot answer it, use an insulated probe on one named point, with
  the other probe clipped to ground beforehand. The owner may decline it; offer the technician.
- After any fault in an amplifier, measure DC at the speaker terminals before connecting speakers or headphones.
- After smoke: unplugged, and no second power-up "to see" until something has been measured that explains it.

## Evidence

Tag every statement:

- **Measured**: read on this unit, with a control reading or a repeat.
- **Inferred**: from a photo, silkscreen, datasheet, similar part or arithmetic.
- **Not known**: nobody measured it. Say this early.

Then:

- Before-and-after readings on this unit outrank everything else. A datasheet of a look-alike part is never a fact
  about this unit.
- Record the conditions with the reading: cables seated or not, powered or not, range, which ground. A reading
  taken with a cable off says nothing about what is beyond that cable.
- "Missing here" does not say where it broke. "Wiring whole" does not mean "board good".
- Give likelihoods as ranges, each with the reading that would settle it.
- A reading that contradicts the theory: repeat it once with a control, then change the theory.
- If the owner objects, check the notes before defending yourself. They have been right.

## Choosing the next test

Write this down before asking for any reading:

1. What exactly does it distinguish? If every result leads to the same next step, skip it.
2. What else could give the same result? Parallel paths, a missing return to ground, a slipped probe, diodes
   and chips, a charging capacitor.
3. What must be dismantled to reach the point? Check the photos. Prefer the test that needs nothing taken apart.
4. Does it split the remaining path roughly in half?

Order: look and listen, unpowered resistance, then powered voltage. For a supply, test **both** the feed and the
return. For audio, find the last point where the signal is good (REC OUT splits an amplifier in two).

If only one stereo channel is faulty, the good one is the reference: read the same point on both, in the same
conditions, before trusting any "typical" value. If both are faulty, suspect what they share.

A part measured on the board can read wrong, usually low, because other parts are in parallel with it. Don't
condemn it on that reading alone: compare it with the other channel, or say that only lifting a leg would settle it.

When the readings are in, try to disprove your own conclusion: name the strongest alternative and the reading
that excludes it. For a step that cannot be undone (soldering, power-up after smoke), give a fresh agent the raw
readings without your conclusion, and compare.

## The owner's meter

Ultrics UT0021YB. State the range and probe points in every instruction.

| Screen | Meaning |
|---|---|
| `1` or `-1` alone | **Over range.** On ohms: open, or above the range. On volts: too high for the range, never one volt |
| `01.0` on 200 Ω | One ohm: connected |
| Probes touching, about `00.6` | The leads. Subtract it; a good wire reads within about 1 Ω of it |
| `0.00` on 2M | Anything under about 1 kΩ. Use 200 Ω to look for a solder bridge |
| Climbs, then `1` | A capacitor charging, not a short |

The 200 Ω range sometimes sticks at `1`: switch the meter off and on. Take a control reading (two known ground
points) before trusting a zero or a `1`. Ask for the screen exactly as shown.

AC volts: take the figure as right only for a clean, mains-frequency sine wave, unless the meter is confirmed as
true RMS. For ripple, music or a distorted signal it shows presence or absence, not an exact value.

## Working with the owner

- In a live exchange, one measurement per message. For a batch, build an illustrated page: one card per reading,
  photo with the probe points marked, expected value, input field, a "copy for chat" button.
- Show an overview photo with the region boxed, then the close-up. Confirm joints read off a photo with a beep.
  Photos of the solder side are mirrored.
- If an answer can be read two ways, ask which joint was meant, on a labelled photo, before concluding.
- If the page gives verdicts, run its logic with awkward values first: bare `1`, `-1`, blanks, two faults at
  once, readings that contradict each other. Check that each step's access claims match the photos.
- Log results in the device's `docs/measurements.md`, in English, with date and conditions. Mark a wrong entry as
  withdrawn; don't erase it.
- A diagnosis report is a PDF in Portuguese with photos, measured/inferred/not known tags, and a short English
  section for a technician.

## Repairs and modifications

- The device's own rules win. On the MR 780, soldering for a **repair** is allowed since 2026-12-17, including
  replacing a part that readings show has failed. Ask before anything is bought. For modifications the rules in its
  `docs/plan.md` still hold.
- A part too small to solder by hand can be replaced by a larger equivalent on short, insulated, fixed wires to
  bigger pads of the same net. Match value, type and polarity, with voltage and power at least equal; a fuse or
  fusible resistor must match exactly. Find out why the part failed before fitting the new one.
- Photograph before removing anything. Unplug connectors by the body.
- Solder unplugged, then check each joint on 200 Ω against **both neighbours**, then test the device on its own
  before connecting a Pico. Avoid soldering on a chip's legs when the same net has a larger pad: bridges there
  stopped the KX-393.
- Parts (resistors, capacitors, optocouplers) may be proposed for a mod. Whenever possible, also give a Pico-and-wires
  path, with protection in firmware and bench tests, and set out plainly the risks of each so the owner can choose.
  Measure each point in standby **and** on first: no Pico wire on anything above 5 V or below 0 V.
- A Pico pin never drives a line the device drives. On a Pico 2, keep the pad's input buffer off except while
  reading (erratum RP2350-E9 can hold a released line near 2.2 V).
- With VSYS fed by the device, never connect the Pico's USB to a computer.
- Before the first power-up: resistance to ground on every supply touched, compared with the reading taken
  before the work. Speakers off, hand on the mains plug.

## When to hand over

Say so plainly when the next step needs live work near mains or high voltage, a scope the owner doesn't have,
transformer or output-stage work, or a repair beyond the owner's rules. Hand over the measured facts, the history
(including your own mistakes), what is not known, and the exact point where the trail stops.
