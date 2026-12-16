#!/usr/bin/env python3
"""Publishes an app as a GitHub release of this repository, for the app's self-update.

    python3 tools/publish_app.py --app mr780   # the MR 780's own: app-mr780-<versionCode>, mr780-<versionCode>.apk
    python3 tools/publish_app.py --app cds300  # the CD-S300's own: app-cds300-<versionCode>, cds300-<versionCode>.apk
    python3 tools/publish_app.py --app kx393   # the KX-393's own: app-kx393-<versionCode>, kx393-<versionCode>.apk
    python3 tools/publish_app.py --app sl3     # the SL-3's own: app-sl3-<versionCode>, sl3-<versionCode>.apk
    python3 tools/publish_app.py --app sp103   # the SP103's own: app-sp103-<versionCode>, sp103-<versionCode>.apk

Builds the APK from the committed code (the versionCode is the number of commits, android/<app>/build.gradle.kts), and
creates the release. Every installed copy of that app at a lower versionCode offers the update
(android/.../core/AppUpdate.kt), on its panel. There is one app per device; the generic DeviceLink app, which built
its screen from any device's description, was removed on 2026-12-13 (its releases, app-<n>, stay on GitHub).

The APK is signed with this computer's debug key (~/.android/debug.keystore). Android only installs an update signed
with the same key as the installed app: keep a copy of that file; with another key, the app must be uninstalled first.
"""

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANDROID = os.path.join(ROOT, "android")
# Per app: its Gradle module, the release's tag prefix, the APK's name and the release's title.
APPS = {
    "mr780": ("mr780", "app-mr780-", "mr780", "MR 780 app"),
    "cds300": ("cds300", "app-cds300-", "cds300", "CD-S300 app"),
    "kx393": ("kx393", "app-kx393-", "kx393", "KX-393 app"),
    "sl3": ("sl3", "app-sl3-", "sl3", "SL-3 app"),
    "sp103": ("sp103", "app-sp103-", "sp103", "SP103 app"),
}
REPO = "alemser/device-link"
JAVA_HOME = "/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home"


def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True, check=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--app", choices=sorted(APPS), required=True)
    module, prefix, name, title = APPS[ap.parse_args().app]
    apk = os.path.join(ANDROID, module, "build", "outputs", "apk", "debug", "%s-debug.apk" % module)
    if git("status", "--porcelain"):
        sys.exit("Commit first: the version comes from the commit count, and the release must match the code.")
    git("fetch", "-q", "origin")
    if git("rev-list", "--count", "origin/main..HEAD") != "0":
        sys.exit("Push first: the release should point at code that is on GitHub.")
    code = int(git("rev-list", "--count", "HEAD"))
    tag = "%s%d" % (prefix, code)
    if subprocess.run(["gh", "release", "view", tag, "--repo", REPO], capture_output=True).returncode == 0:
        sys.exit("Release %s already exists: commit something new first." % tag)
    env = dict(os.environ, JAVA_HOME=os.environ.get("JAVA_HOME", JAVA_HOME))
    subprocess.run([os.path.join(ANDROID, "gradlew"), "-p", ANDROID, "--console=plain", "-q",
                    ":%s:testDebugUnitTest" % module, ":%s:assembleDebug" % module], env=env, check=True)
    named = os.path.join(os.path.dirname(apk), "%s-%d.apk" % (name, code))
    os.replace(apk, named)
    notes = "%s %d. Latest change: %s" % (title, code, git("log", "-1", "--format=%s"))
    subprocess.run(["gh", "release", "create", tag, "--repo", REPO, "--title", "%s %d" % (title, code),
                    "--notes", notes, "--target", git("rev-parse", "HEAD"), named], check=True)
    print("Published %s. Installed apps below %d will offer it." % (tag, code))


if __name__ == "__main__":
    main()
