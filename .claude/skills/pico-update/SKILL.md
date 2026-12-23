---
name: pico-update
description: How to put new firmware on a DeviceLink bridge's Pico (MR 780, SP103, CD-S300, KX-393, SL-3) over Wi-Fi and publish it, what to check before, what each failure means, and how to get a Pico back that stopped answering. Use before any send.py run, any --publish, any change to ota.py or main.py, and whenever an update fails, rolls back or a bridge goes quiet after one.
---

# Updating a bridge's Pico

An update goes over Wi-Fi from `devices/<dev>/tools/send.py` to `ota.py` on the Pico. The Pico keeps the running
version in `old/`, applies `new/`, and restarts. The new version is **on trial** until it proves healthy (Wi-Fi up
and the server answering for 20 s). If it doesn't, `main.py` goes back to `old/`. `main.py` is the gatekeeper:
it only goes on by USB and must always bring the Pico back onto the network.

The owner's rule: **an update must never be able to lose a Pico**. If a step below only holds because "nobody sends
that", it doesn't hold. Fix the mechanism (`firmware-base/`), test it, and say what is still not covered.

## Before sending

1. **Tests:** every `devices/<dev>/tools/test_*.py`, and `python3 firmware-base/copy_base.py --check --all` (a shared
   file changed only in a device copy is a bug: change `firmware-base/`, run its tests, `copy_base.py --all`).
2. **Where the Pico stands:** `python3 devices/<dev>/tools/send.py --status`. Note its version, state and "previous".
   - `trial`: wait. Never stack an update on one still on trial.
   - Never install a version older than the one it runs. The version is a hash, so compare by git history: the tree you
     send must contain everything the running one had.
3. **What the device is doing:** `GET /state`. On the MR 780, never send with the meters on the glass (`"meters"` not
   null). `/update` turns them off, but only from firmware that has this (2026-12-22). Prefer the device idle: a
   restart drops the display and the bridge for about 10 s.
4. **Power:** with VSYS fed by the device, **never plug the Pico's USB into a computer**. Updates go over Wi-Fi.

## Sending

```sh
python3 devices/<dev>/tools/send.py            # only the changed files; it applies, waits, confirms or reports
python3 devices/<dev>/tools/send.py --status   # afterwards: the new version, state "ok"
```

Then check the change on the real device: a `GET` of the route it touched and, for the display, what the owner sees.
Only then commit (if not yet), push, and publish.

## Publishing (the apps' "Update")

```sh
python3 devices/<dev>/tools/send.py --publish
```

Publish only from a **committed** tree that is the **newest** of that device. The apps install whatever was published
last, so an older tree published later puts old bugs back on every bridge (2026-12-19). Never publish what hasn't
run on the real Pico.

## When it fails

| What you see | What it means | What to do |
|---|---|---|
| `The Pico refused (400): ... syntax error` | the file doesn't compile; nothing was applied | fix it, run again |
| `The Pico refused (400): [Errno 2] ENOENT` | `new/` takes no file. Since 9999771 `ota.py` moves a broken `new/` to `stray/` and makes it again; older firmware can't | the Pico's `ota.py` is older: it needs the rescue or USB below, **once** |
| `... takes no file, even made again: the flash needs a look over USB` | the file system itself refuses | USB, with the Pico out of the device; read before writing anything |
| `state: rolled_back` | the new version didn't prove healthy | read `why`, `/wifi` `last_crash`, the device's `/diag`; fix, never resend as is |
| the Pico doesn't answer at all after an update | it crashes before the Wi-Fi (2026-12-22: a file `time.mpy` stood in for the `time` module) | wait: `main.py` goes back to `old/` at the 3rd crash or hang in a row and starts the rescue at the 6th boot; then `send.py --rescue` |
| `Note: the Pico's main.py differs` | `main.py` goes only by USB | plan a USB session; don't work around it |

Do not retry a write that failed for an unknown reason. Find out first: every write to a damaged flash can make it
worse (the SP103's file system needed a reformat, 2026-12-19).

## Getting a Pico back

- **Rescue, no USB.** After 6 boots in a row that never got healthy (each less than a minute on the network),
  `main.py` runs only itself. `GET /rescue` lists the files and the last crash. `send.py --rescue` finds the Pico on
  the network by itself (it has no name there), writes every file of `firmware/` straight to the root (not through
  `new/`) and restarts.
  - The owner can bring it on by cutting the supply the Pico lives on 6 times, about 20 s on each time (the table
    below says which switch). Power cycles never roll back a confirmed version: only crashes and hangs count for
    that.
  - Since 0417477 the rescue clears the count as it starts, gives the Wi-Fi 3 min and waits 30 min for files, all
    under a watchdog. Whatever happens, the next start is the program's.
  - **Before that main.py, the rescue could stay off the network for ever, and every power-up went back to it:**
    the MR 780, 2026-12-22, recovered only over USB. Check `main.py` on the Pico is the base's (send.py prints a note
    if it differs) **before** offering the rescue.
  - Worked on a real Pico on 2026-12-23 (the MR 780's, on the bench, USB power): six power cycles, then
    `send.py --rescue`. Not yet tried inside a device, on the device's own supply.
  - Three restarts in a row that are not power cycles, each before the bridge was a minute on the network, take a
    confirmed version back ("boot loop"): `mpremote reset` counts. On the bench, wait a minute between them, or
    write `{"boots": 0}` to `health.json` first (close the file: an unclosed write is lost at the reset).
  - Tell him exactly what to do, one step at a time, and name the power state. **Not on the SP103** (below).
- **USB:** the Pico out of its socket and on the computer only (never with VSYS fed). Copy everything off the flash
  first (`diag-logs/<what>-<date>/`, not in git: it holds the Wi-Fi password), then look (`os.listdir()`,
  `os.stat(name)`: mode `0x4000` is a folder and `0x8000` is a file), then mend. Write down what was found in the device's
  docs: what was **measured**, and what is only inferred.
  - `os.stat("/" + name)` on **every** name the root lists. One that raises is listed but can't be found: the
    directory is damaged (a name was filed in the wrong place and hides others). Don't mend it file by file: copy
    off what is wanted (`wifi.json`, the owner's files), reformat as MicroPython's own `_boot.py` does
    (`import vfs, rp2; vfs.umount("/"); vfs.VfsLfs2.mkfs(rp2.Flash(), progsize=256)`, then a reset mounts it), and
    install everything again.
  - Before the Pico goes back into its device, try what failed, on the bench: the update that was refused, and the
    rescue if it is to be relied on (six power cycles, then `send.py --rescue`).

## Device by device

`ota.py` and `send.py` are the shared base on all five. What differs:

| Device | `main.py` | The Pico's supply (cut it for the rescue) | Before sending |
|---|---|---|---|
| MR 780 | base: rollback, boot-loop, rescue, stray files | the amp's standby 5 V (flat line 18): the rear switch, amp left in standby | no meters on the glass |
| KX-393 | base | the deck's `+5V`, there in standby: its mains | no tape playing |
| CD-S300 | base | `D+5` on `CB301`: the player's mains | no disc playing |
| SL-3 | base | the turntable's own weak 5 V (`Q1`): its mains | the arm at rest; the plan allows no update unless the deck is idle (rail) |
| SP103 | **its own** (KEEP in `copy_base.py`): trial rollback only | the display's 5 V, there in standby | idle |

**SP103:** its `main.py` goes back only from a version on trial. It has no boot-loop count, no rescue, and no guard
against a file that stands in for a module. `send.py --rescue` gets nothing from it, and a Pico that stops coming back
after a confirmed version needs USB. Bringing its `main.py` up to the base's (keeping its LCD error screen) is
open: raise it with the owner before relying on the rescue there.

## What lost the MR 780's Pico (2026-12-22), and the two rules since

A timer callback that touched the file system while the program was writing a file. MicroPython runs callbacks in
the middle of file operations and builds relative paths in one shared buffer, and an `import` statement inside a
function looks on the flash every time it runs. The meters' timer reached an `import time`: the settings were saved
as `time.mpy`, which stood in for the `time` module, and the Pico died at boot. The same fault can leave names the
flash lists but can't find (`new/` taking no file, ENOENT on every PUT). The whole account, with the reproduction:
`devices/mr780/docs/interposer.md` and `firmware-base/repro_flash_names.py`.

1. Nothing a timer or interrupt runs touches the file system: no import statement, no `open()`, no `os` call.
2. Every path is absolute: `at("settings.json")` (`firmware/flash.py`; `_at()` in `main.py`).

`tools/test_timers.py` checks both in each bridge's firmware. If it fails, fix the code, never the test's lists.
`GET /update` now has `"damaged"`: names listed that can't be found. Not empty: the bridge takes no update (apply is
refused) and needs a reformat over USB; send.py says so.

Until these fixes have run on a bridge, the old code is there: keep "no meters on the glass" for the MR 780, and
send to the other bridges only when they are idle (the first send carries the fix; it is the last exposed one).

## Still open (review of 2026-12-22)

- The rescue has worked only on the bench, with the new `main.py` (the MR 780's Pico, 2026-12-23). The other bridges
  still run their old `main.py`: don't offer it there before a USB session.
- A bridge's `main.py` changes only over USB: every Pico still runs its old one, whose two timers read a file. With
  the program's paths absolute (rule 2) that read can't rename anything; the new `main.py` asks the program in
  memory instead. Put it on whenever a Pico is out of its device.
- The rescue writes over the program's files directly; a send broken midway leaves a mix (send.py stops and
  says so; run it again before the 30 min end).
- In the rescue no project file runs, so device pins (the MR 780's IR line on GP6) stay at the RP2350's defaults.
- The rescue needs the home network: with `wifi.json` lost it reaches nothing. A network of its own for that case
  is not built (an open network that accepts program files: the owner's decision).
- send.py doesn't refuse an older tree or another branch's: check by hand (Before sending, 2).
- The watchdog in wifi.py is off when `on_usb()` sees VBUS: check `/wifi` health `watchdog` on each bridge.

## Changing the update mechanism

`ota.py` and `main.py` live in `firmware-base/` and go to every bridge. A change there:
- has a test in `firmware-base/tools/test_ota.py` or `test_main.py` that reproduces the failure it fixes;
- assumes the flash can hold anything: a file where a folder should be, a name that shadows a module, an empty file;
- passes `tools/test_timers.py`, and adds no import inside a function a timer can reach (see the two rules);
- reaches a Pico whose `ota.py` is broken only by the rescue or USB. Say so to the owner; never claim "it won't
  happen again" when it depends on nobody sending something.
