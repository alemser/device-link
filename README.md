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
| `android/` | The apps, one per device: `mr780`, `sp103`, `cds300`, `kx393`, `sl3`; `core` is what they share (the protocol's client, the updates) |
| [firmware-base/](firmware-base/README.md) | What every bridge has (Wi-Fi, discovery, server, updates), copied into each device |
| [devices/sp103/](devices/sp103/README.md) | Acoustic Solutions SP103 amplifier: display, VU meter, IR control (installed), and its own app |
| [devices/cds300/](devices/cds300/README.md) | Yamaha CD-S300 CD player: state and IR remote (installed) |
| [devices/mr780/](devices/mr780/README.md) | Magnat MR 780 hybrid receiver: state, control and writing on its display, through a board in the display's cable (installed) |
| [devices/kx393/](devices/kx393/README.md) | Yamaha KX-393 tape deck: state, power and IR control (installed) |
| [devices/sl3/](devices/sl3/README.md) | Technics SL-3 linear-tracking turntable: manuals read, bridge skeleton and its own app, nothing wired yet |
| [devices/rega-p2/](devices/rega-p2/README.md) | Rega Planar 2 belt-drive turntable: a plan and a 3D model to work it from an app without opening it, nothing mounted |
| [docs/code-quality.md](docs/code-quality.md) | The engineering rules every change follows |

**In progress: the SL-3.** The Rega Planar 2 is being planned. The other four are complete (2026-12-23); what each leaves undone is under "Open" in its
`docs/plan.md` (the SP103's in `docs/installation.md`).

Each app finds its device on the Wi-Fi by itself and updates it from its GitHub releases. A new device's Wi-Fi is set
up on the Pico's own page: it opens a `DeviceLink-…` network, and `http://192.168.4.1/` there asks for the home Wi-Fi.

Each device folder holds its bridge's firmware (`firmware/`, exactly what goes on its Pico, base copies included), its
tools and tests (`tools/`), its docs and its captures.

## Working on a device

How the bridges' program is shared, tested, installed and updated: [firmware-base/README.md](firmware-base/README.md).
`python3 tools/check_docs.py` finds references to files that are gone.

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

Each app is described in its device's README. `android/gradlew -p android :<app>:testDebugUnitTest` also draws its screens
to `android/<app>/build/pictures/`, without a phone. The MR 780's and the SL-3's run against a device on the computer
(`devices/<device>/tools/simulator.py`).

`core`'s tests run against a fake device (MockWebServer) with the SP103's real description
(`android/core/src/test/resources/sp103-device.json`, written by `devices/sp103/firmware/device.py`).

## Licence

[Apache License 2.0](LICENSE). You may use, copy, change and sell what is here. If you pass it on, include the licence,
keep the copyright notices and [NOTICE](NOTICE), and say which files you changed. NOTICE also lists what in this
repository, and in the apps, is not the project's own; every app shows both texts under "Licences". A library added to an
app goes into NOTICE in the same change.

**A personal hobby, published as a record.** It was made for its owner's own equipment. Nobody is encouraged to do the
same to theirs, and no help or support is promised.

**At your own risk.** All of it comes as it is, with no warranty. It was made for one unit of each device, and other
units of the same model may differ. These devices hold mains voltage, and some of them high voltage even after they are
unplugged: a mistake can kill, start a fire or destroy the device. The readings and steps are a record of what was done
here, not instructions checked for safety.

**Independent.** This project has no connection with Magnat, Yamaha, Technics, Rega, Acoustic Solutions or any other
maker named here. It was made by looking at and measuring equipment its owner bought. It holds no manufacturer's
firmware, and no manual or schematic of theirs: do not ask for them here. If something here is yours and should not be, open an
issue and it will be looked at.
