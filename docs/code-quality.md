# Engineering rules

These rules apply to every change in this repository, by a person or an agent: firmware, an app, a relay, a tool, a
test, a page. A change that breaks one is not done: fix it, or name it in the report, by number, with the reason it
stays. **Rule 7 (nothing exists twice) and rule 13 (timers and the flash) are never waived.**

An *Instance* is a real case in this repository.

## Structure

### 1. Decisions live in modules that touch no hardware

A module that owns a pin, a PIO, a socket or a file turns signals into plain values. What they mean is decided in
another module, which a test on the computer can call.

- *Good*: `vfd.py` (CD-S300), `screen.py` (MR 780) and `deck.py` (KX-393) decide the state; `display.py` and `lines.py` only read.

### 2. One module, one reason to change

You can describe it in one sentence without "and". Past about 800 lines, check it against this before adding to it.

### 3. Generalise for the second real case

A parameter, an interface or a setting needs two users today, or, for an interface, a hardware or network boundary or
a test that needs a fake. This never excuses a copy (rule 7).

### 4. Each piece of state has one owner

On a bridge the question is whether the **loop** or a **timer** owns it. The other side goes through the owner, or
through one value replaced whole. Two programs never drive the same line or the same display at once.

- *Open*: the MR 780's meters send from a timer while the loop decides who has the display (`devices/mr780/docs/plan.md`).

### 5. Devices couple only through the contract

A bridge, an app or a relay knows another device through [`contract-v2.md`](contract-v2.md), never by its model or its
address. What only one device has stays on routes of its own.

- *Good*: a source announces `playing` and can be held; it knows nothing of the amplifier.

### 6. Reuse what is here first

A shared base module, `android/core`, writing a file whole and renaming it, a PIO filled by DMA. Name a new pattern in the
report, with why none fitted.

## Code

### 7. Nothing exists twice

A decision, a table, a default, a conversion, a test's setup, a screen's part, **a paragraph of documentation**: one
copy, called or linked from everywhere else.

- **The one exception** is the shared base. A Pico has no packages, so `firmware-base/copy_base.py` copies those files
  into each device and `--check` compares them byte for byte. Never edit a copy, never copy by hand.
- *Before writing*, search the repository for one that does the job. *After writing*, search for the literals, keys and
  conditions of each new block. Every hit is the same thing (extract it now) or a different decision (name it).
- Shared by bridges: `firmware-base/`. Shared by apps: `android/core`.
- A copy your change touches is removed in the same change.
- *Good*: what an app does about updates is `core`'s `Updates`, once; each app only draws it.
- *Open (measured 2026-12-23)*: the SL-3's app still has its own `Updates`; `firmware/ir.py` is nearly the same in the CD-S300 and the MR 780, and shares blocks with the SP103's and
  the KX-393's.

### 8. Build values complete, and reads don't write

A producer returns a finished value and nobody patches it afterwards. A `GET`, a getter or a status reader changes nothing:
no file, no timer, no key pressed.

### 9. One source per value

A default, a threshold or a vocabulary is written once and referenced. One that depends on another is computed from it.

### 10. Every number explains itself

Next to a constant: **measured** (what, when, the reading), **derived** (the formula) or **chosen** (what it protects against).
Its name carries the unit (`_MS`, `_S`, `_DBM`).

- *Good*: `HEALTHY_CONNECTED_MS`, `TRIAL_S`. `quiet_dbm = 4` on the KX-393 points at the listening test that chose it.

### 11. No dead code

No unused function, ignored parameter, unreachable branch or option nobody sets. Code that only a test calls is dead.

### 12. Comments and docs say what is true now

- No history in them: git has it. A past incident stays only as the reason for a rule, in one line with a pointer.
- A dated measurement is evidence, not history: keep it, with its date.
- **Measured, inferred and not known** are never mixed. A withdrawn reading is marked as withdrawn, not left standing.
- A change of behaviour re-reads the comments around it and the docs in `CLAUDE.md`'s table, in the same change.
- *Bad*: a README said "read-only phase" for days after the bridge had written on the display.

### 13. Timers and interrupts don't touch the flash, and the loop never waits

`firmware-base/README.md`, "Rules for a bridge's program": no file system and no `import` from a callback, absolute paths,
whole-file writes, `ticks_ms()` deadlines cleared. `tools/test_timers.py` checks the first two. The loop feeds the
watchdog: what it waits for has a limit, well under 8 s. In an app, no network or disk on the main thread.

- *Bad*: an `import` in a timer's callback lost the MR 780's Pico on 2026-12-22.

### 14. Tests pin what can be observed

- Assert the state published, the bytes on the wire, the picture drawn. Not that a field was set.
- **Never a real device**: a fake or `tools/simulator.py`. A test sends nothing to an address on the home network.
- Extend a helper or a table; don't copy its setup.
- A refactor starts with tests that pin what must not change.

## Verification

### 15. Measure the quantity the constant governs

Name the quantity, and confirm the reading is that one. Decide whether the constant acts on the usual case or on the worst.
When what the owner saw or heard contradicts the logs, **the owner is right**: find out what the logs were describing.

- *Bad*: every read-back of the MR 780's display matched while the owner saw wrong characters on the glass. The
  read-back measured the Pico's own output, not what the tube took.

### 16. Split a number before acting on it

An average or a count mixes cases. Before a fix, and always before anything that can't be undone (a flash wiped, a part
desoldered), check that it means what it seems to, and take the smallest step that can be undone.

### 17. Build the rule as stated

What the owner asked, in their words. No substitute that sounds similar, no layer nobody asked for. An idea is offered, not built.

### 18. Replay real captures

For timing, buses and state decoding, a trace worked out by hand is not evidence. Put the capture (`captures/`) through
the decoder, with and without the fix, and keep it as a test.

### 19. Ship the missing half

What can be set can be cleared, from the same screen. What can be installed can go back.

### 20. A screen is looked at before it is done

Draw it with the app's picture tests and look at it. One app's decision isn't carried to another unseen: each is drawn
like its own device.

### 21. A defect first fails in a test

1. Write a test that shows the defect as reported, and see it fail on the old code.
2. Fix it; the same test passes, then all of them.
3. Report both. What needs the device to be shown is reported as **expected**, not as verified, until it is seen there.

- *Good*: `firmware-base/repro_flash_names.py` reproduces the file saved under another name.

## Before reporting work as done

1. Read the whole diff against `main`.
2. Do rule 7's search on every new block, and report what it found.
3. Go through the other rules by number; fix or list each deviation.
4. Run the checks in `CLAUDE.md`.
5. Name the docs updated, or say why none needed it.
6. Say what was tested on the device, what only on the computer, and what not at all.

## Reviewing someone else's change

Same rules, by number. Before raising a finding, confirm it:

- A guard was removed: does the function it calls already check?
- A fallback looks wrong: which phase reaches it?
- A "race": can the timer really interrupt there, and is that the design?
- A finding from reading only says so, until it is reproduced.
