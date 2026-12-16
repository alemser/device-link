# device-link

DeviceLink is a hobby project that connects audio equipment—such as amplifiers, CD players, and cassette decks—to Wi-Fi.
Supported devices can report their state and, where implemented, accept commands. **DeviceLink** is the name of the
protocol they share: each device has its own Android app, drawn like its front panel, and all of them find their
device and talk to it the same way.

The same protocol also makes it possible for other apps to discover these devices and build additional integrations,
and for the devices to work together: a CD player that starts playing wakes the amplifier it plays into.

Each device is modified internally by soldering a Raspberry Pi Pico 2 W to selected signal points. This is an invasive
hardware modification that may void the device's warranty or damage it if done incorrectly. Attempt it only if you have
the necessary electronics experience; otherwise, consult a qualified technician.

| Where | What |
|---|---|
| [docs/contract-v2.md](docs/contract-v2.md) | The DeviceLink contract, `api` 2: multi-device, self-describing devices |
| `android/` | The apps, one per device: `mr780`, `sp103`, `cds300`, `kx393`, `sl3`; `core` is what they share (the protocol's client) |
| [firmware-base/](firmware-base/README.md) | What every bridge has (Wi-Fi, discovery, server, updates), copied into each device |
| [devices/sp103/](devices/sp103/README.md) | Acoustic Solutions SP103 amplifier: display, VU meter, IR control (installed), and its own app |
| [devices/cds300/](devices/cds300/README.md) | Yamaha CD-S300 CD player: state and IR remote (installed) |
| [devices/mr780/](devices/mr780/README.md) | Magnat MR 780 hybrid receiver: power, warm-up and IR control, input select (installed, read-only phase) |
| [devices/kx393/](devices/kx393/README.md) | Yamaha KX-393 tape deck: power and IR control, no state yet (on the deck since 2026-11-18) |
| [devices/sl3/](devices/sl3/README.md) | Technics SL-3 linear-tracking turntable: manuals read, bridge skeleton and its own app, nothing wired yet (started 2026-12-12) |

Each app finds its device on the Wi-Fi by itself and updates it from its GitHub releases. A new device's Wi-Fi is set
up on the Pico's own page: it opens a `DeviceLink-…` network, and `http://192.168.4.1/` there asks for the home Wi-Fi.

There was one generic app too, "DeviceLink", which listed every device and built each screen from the device's
description. The devices' own apps replaced it in use, and it was removed on 2026-12-13 (it is in the git history;
its releases, `app-<n>`, stay on GitHub).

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

A personal project: the apps are Android-only, not on the Play Store.

## Build

Needs JDK 17 (`brew install openjdk@17`) and the Android SDK, with `sdk.dir` in `android/local.properties`.

```sh
export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
android/gradlew -p android testDebugUnitTest assembleDebug
adb install -r android/mr780/build/outputs/apk/debug/mr780-debug.apk
```

**Updates without a cable.** `python3 tools/publish_app.py --app mr780` (after commit and push) builds that app's APK
and publishes it as the release `app-mr780-<n>` of this repository, where `n` is the commit count (the devices'
firmware releases share the repository, tagged `<device>-<version>` and never marked "latest"). Every installed copy
below `n` shows "App update available" on its panel; Android asks to confirm, and the first time, to allow installs
from the app. The APK
is signed with this computer's debug key (`~/.android/debug.keystore`): keep a copy, since Android only accepts an
update signed with the same key.

**The MR 780's own app** (`android/mr780`, "MR 780" on the phone) is for that one amp and is drawn like its front
panel: the display dot by dot, the valves, the volume knob, the panel's buttons, and the inputs. It speaks the same
contract through `android/core`, and offers what the amp's bridge lists: the panel's DIRECT, DIM and MONO and the
temperature come with the interposer board (`devices/mr780/docs/interposer.md`). Without the amp it runs against
`devices/mr780/tools/simulator.py`. `android/gradlew -p android :mr780:assembleDebug` builds it;
`:mr780:testDebugUnitTest` also draws its screens to `android/mr780/build/pictures/`, without a phone.

**The SP103's own app** (`android/sp103`, "SP103" on the phone, since 2026-12-16) is drawn like that amp's front as
its owner painted it, satin black: the green display dot by dot, the aluminium Control knob, the six input buttons,
Function and Power. Its Sound page holds what the amp keeps behind Function (bass, treble, balance, loudness,
speakers), and its Display page what was only on the bridge's web page: the input names, the boot and about screens,
the VU meter and the info screens, drawn from the bridge's own list (`GET /settings/fields`). Its Source page links
each input to the DeviceLink device that plays into it, as the MR 780's does: a linked device that starts playing
turns the amp on from standby and puts it on its input (`devices/sp103/firmware/wake.py`).
`android/gradlew -p android :sp103:assembleDebug` builds it; `:sp103:testDebugUnitTest` also draws its screens to
`android/sp103/build/pictures/`.

`core`'s tests run against a fake device (MockWebServer) with the SP103's real description
(`android/core/src/test/resources/sp103-device.json`, written by `devices/sp103/firmware/device.py`).
