# device-link (DeviceLink)

DeviceLink is a hobby project that connects audio equipment—such as amplifiers, CD players, and cassette decks—to Wi-Fi.
Supported devices can report their state and, where implemented, accept commands. A shared protocol lets the Android app
discover compatible devices and build a control screen for each one.

The same protocol also makes it possible for other apps to discover these devices and build additional integrations.

Each device is modified internally by soldering a Raspberry Pi Pico 2 W to selected signal points. This is an invasive
hardware modification that may void the device's warranty or damage it if done incorrectly. Attempt it only if you have
the necessary electronics experience; otherwise, consult a qualified technician.

| Where | What |
|---|---|
| [docs/contract-v2.md](docs/contract-v2.md) | The DeviceLink contract, `api` 2: multi-device, self-describing devices |
| `android/` | The apps: `app` is DeviceLink, `mr780` is the Magnat MR 780's own app, `core` is what they share |
| [firmware-base/](firmware-base/README.md) | What every bridge has (Wi-Fi, discovery, server, updates), copied into each device |
| [devices/sp103/](devices/sp103/README.md) | Acoustic Solutions SP103 amplifier: display, VU meter, IR control (installed) |
| [devices/cds300/](devices/cds300/README.md) | Yamaha CD-S300 CD player: state and IR remote (installed) |
| [devices/mr780/](devices/mr780/README.md) | Magnat MR 780 hybrid receiver: power, warm-up and IR control, input select (installed, read-only phase) |
| [devices/kx393/](devices/kx393/README.md) | Yamaha KX-393 tape deck: power and IR control, no state yet (on the deck since 2026-11-18) |
| [devices/sl3/](devices/sl3/README.md) | Technics SL-3 linear-tracking turntable: manuals read, bridge skeleton and its own app, nothing wired yet (started 2026-12-12) |

The app lists every device on the Wi-Fi by itself, marks a new one, and opens each one's screen, built from the
device's own description. It sets up a new device's Wi-Fi through the `DeviceLink-…` network the device opens, and
updates each device from its GitHub releases.

Each device folder holds its bridge's firmware (`firmware/`, exactly what goes on its Pico, base copies included), its
tools and tests (`tools/`), its docs and its captures. The devices had their own repositories until 2026-11-17
(`sp103-mod`, `cds300-mod`, `mr780-mod`, `kx393-mod`, now archived); the CD-S300's, MR 780's and KX-393's history came
along, the SP103 came as its latest version only.

## Working on a device

```sh
cd devices/sp103
python3 tools/test_device.py                     # its tests (each tools/test_*.py)
python3 tools/send.py                          # send what changed to its Pico over Wi-Fi
python3 tools/send.py --publish                # release sp103-<version> here, for the app's "Update"
cd ../.. && python3 firmware-base/copy_base.py --all --check   # base copies up to date in every device?
```

A base file is changed in `firmware-base/` and copied with `python3 firmware-base/copy_base.py --all`, never edited in a
device.

A personal project: the app is Android-only, not on the Play Store.

## Build

Needs JDK 17 (`brew install openjdk@17`) and the Android SDK, with `sdk.dir` in `android/local.properties`.

```sh
export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
android/gradlew -p android testDebugUnitTest assembleDebug
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```

**Updates without a cable.** `python3 tools/publish_app.py` (after commit and push) builds the APK and publishes it as
the release `app-<n>` of this repository, where `n` is the commit count (the devices' firmware releases share the
repository, tagged `<device>-<version>` and never marked "latest"). Every installed app below `n` shows "App update
available" on its device list; Android asks to confirm, and the first time, to allow installs from DeviceLink. The APK
is signed with this computer's debug key (`~/.android/debug.keystore`): keep a copy, since Android only accepts an
update signed with the same key.

**The MR 780's own app** (`android/mr780`, "MR 780" on the phone) is for that one amp and is drawn like its front
panel: the display dot by dot, the valves, the volume knob, the panel's buttons, and the inputs. It speaks the same
contract through `android/core`, and offers what the amp's bridge lists: the panel's DIRECT, DIM and MONO and the
temperature come with the interposer board (`devices/mr780/docs/interposer.md`). Without the amp it runs against
`devices/mr780/tools/simulator.py`. `android/gradlew -p android :mr780:assembleDebug` builds it;
`:mr780:testDebugUnitTest` also draws its screens to `android/mr780/build/pictures/`, without a phone.

The app's tests run against a fake device (MockWebServer) with the SP103's real description
(`android/core/src/test/resources/sp103-device.json`, written by `devices/sp103/firmware/device.py`).
