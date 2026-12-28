# device-link

Bridges for hi-fi equipment: a Raspberry Pi Pico 2 W inside each device, and an Android app for each. Start with `README.md`.

@docs/code-quality.md

## Ground rules

- **Everything in the repository is in English**, except the bench pages the owner uses, which are in Portuguese.
- **The repository is public.** Never commit a Wi-Fi password (`wifi.json`), a key, a recorder log
  (`devices/mr780/diag-logs/`), a copyrighted manual, a photo or drawing from a website or a manual (not even
  annotated), or a photo with its location in it.
- **Nothing goes to a real device without the owner's go-ahead**, and never while it plays. Read the `pico-update` skill
  before any `send.py`, and `hifi-repair` or `pico-mod` before anything touches a circuit.
- **Never plug a Pico's USB into a computer while it is wired into a device.**
- Commit, push and publish only when asked. Other agents may be working here: use a branch and a worktree of your own.

## Where each fact lives

One home per fact; everywhere else links to it. A change updates its rows in the same change.

| Fact | Home |
|---|---|
| What the project is, how to build and publish the apps | `README.md` |
| The licence; what here is someone else's, and its licence | `LICENSE`, `NOTICE` |
| Routes, fields, discovery, announcements, updates as a client sees them | `docs/contract-v2.md` |
| The shared program, its files, tests, installing, how an update goes back | `firmware-base/README.md` |
| Wi-Fi setup on the bridge's side | `firmware-base/wifi.md` |
| Sending and publishing firmware, failures, getting a Pico back | skill `pico-update` |
| How to modify a device; how to find a fault | skills `pico-mod`, `hifi-repair` |
| What a device's bridge does today, its own routes, its app | `devices/<device>/README.md` |
| Safety, wiring, decisions, what is open | `devices/<device>/docs/plan.md` |
| Readings, with date and whether they still hold | `devices/<device>/docs/measurements.md` |
| What the manuals say | `devices/<device>/docs/research.md` |
| Finished plans, bench logs, accounts of a fault | `devices/<device>/docs/history/`: never the present, never updated |

## Checks

```sh
python3 firmware-base/copy_base.py --all --check    # the base's copies
python3 tools/check_docs.py                         # links and files named in the docs
android/gradlew -p android testDebugUnitTest        # the apps, when android/ changed
```

The bridges' tests: the command in `firmware-base/README.md`, "Tests". The relays': `go vet ./... && go test -race ./...`
in `devices/mr780/relay` and `devices/sp103/relay`.
