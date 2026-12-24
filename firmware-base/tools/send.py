#!/usr/bin/env python3
"""Sends the new program to the Pico over Wi-Fi (firmware/ota.py) and follows it until it confirms.

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/send.py                    # sends what changed in firmware/, deletes from the Pico the .py
                                               # files that no longer exist, and applies
    python3 tools/send.py ponte.py web.py    # only these files (if they changed)
    python3 tools/send.py --status           # only shows the Pico's version and state
    python3 tools/send.py --rollback         # goes back to the previous version (kept on the Pico)
    python3 tools/send.py --main             # main.py and its guard, boot.py, once the program is up to date
    python3 tools/send.py --publish          # publishes firmware/ as a GitHub release, for the device's app
    python3 tools/send.py --rescue --host IP # a Pico in main.py's rescue (boot after boot it never came up):
                                               # writes every file of firmware/, then restarts it into the program

Options: --host and --force (send even unchanged files). The bridge's name comes from NAME in firmware/device.py (e.g.
"mr780"): the default host is <name>.local, or the <NAME>_HOST variable. If the host doesn't answer, the Pico is found
by discovery (UDP broadcast, as the app does).

No password (contract v2).

main.py goes only when asked (--main): what it takes back is a bad program, and only boot.py takes a bad main.py back
(firmware/gatekeeper.py). secrets.py goes by USB only, with mpremote.
"""

import argparse
import glob
import hashlib
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FIRMWARE = os.path.join(HERE, "..", "firmware")
LOCKED = ("main.py", "boot.py", "secrets.py")     # the same as ota.py

sys.path.insert(0, FIRMWARE)
from device import NAME   # noqa: E402  (this bridge's name in discovery and on the network)
from room import MIN_PIECE  # noqa: E402
TRIAL_S = 180                   # the same as main.py
WAIT_S = TRIAL_S + 90           # restart + Wi-Fi + trial
GUARD_S = 300                   # the same as boot.py


def request(host, method, path, body=None, timeout=10):
    req = urllib.request.Request("http://%s%s" % (host, path), data=body, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e).get("error", e.reason)
        except (ValueError, OSError):   # the Pico answered before reading everything and closed the connection
            msg = e.reason
        sys.exit("The Pico refused (%d): %s" % (e.code, msg))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def version(files):
    """The same version code as ota.version()."""
    h = hashlib.sha256()
    for name in sorted(files):
        if name in LOCKED:
            continue
        h.update((name + files[name]).encode())
    return h.hexdigest()[:8]


def show(st):
    print("Version on the Pico: %s   state: %s%s" % (
        st["version"], st["state"], "  (%s)" % st["why"] if st.get("why") else ""))
    print("Previous version kept: %s" % (st["previous"] or "none"))
    if st.get("damaged"):
        print("!! The Pico's flash lists files it can't find: %s" % ", ".join(st["damaged"]))
        print("!! Its directory is damaged. The bridge runs, but it takes no update: reformat it over USB, with the")
        print("!! Pico out of the device (.claude/skills/pico-update).")


def release_place(firmware):
    """device.FIRMWARE -> (repository, tag prefix). "alemser/device-link/sp103": the releases of alemser/device-link
    tagged "sp103-<version>" (docs/contract-v2.md, Updates)."""
    parts = firmware.split("/")
    if len(parts) != 3 or not all(parts):
        sys.exit("device.FIRMWARE must be owner/repository/device, like alemser/device-link/sp103: %r" % firmware)
    return parts[0] + "/" + parts[1], parts[2] + "-"


def publish(firmware):
    """Publishes firmware/ as a GitHub release, for the device's app (docs/contract-v2.md, Updates): in the
    repository and with the tag prefix device.FIRMWARE names, tag = prefix + version, assets = the program files and
    firmware.json {"version", "files": {name: sha256}}. Never marked "latest": that one is the app's own release."""
    import subprocess
    import tempfile
    repo, prefix = release_place(firmware)
    ready_to_publish()
    files = local_files(None)
    digests = {n: sha(d) for n, d in files.items()}
    ver = version(digests)
    tag = prefix + ver
    if subprocess.run(["gh", "release", "view", tag, "--repo", repo], capture_output=True).returncode == 0:
        sys.exit("Release %s already exists in %s: nothing changed in firmware/." % (tag, repo))
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for name, data in files.items():
            path = os.path.join(tmp, name)
            with open(path, "wb") as f:
                f.write(data)
            paths.append(path)
        manifest = os.path.join(tmp, "firmware.json")
        with open(manifest, "w") as f:
            json.dump({"version": ver, "files": digests}, f, indent=1, sort_keys=True)
        subprocess.run(["gh", "release", "create", tag, "--repo", repo, "--latest=false",
                        "--title", "%s firmware %s" % (NAME.upper(), ver),
                        "--notes", "Bridge firmware %s (%d files)." % (ver, len(files)), manifest] + paths,
                       check=True)
    print("Published %s as release %s of %s." % (", ".join(sorted(files)), tag, repo))


def ready_to_publish():
    """A release is what the app installs: only from committed, pushed code, with the base copies up to date."""
    import subprocess
    root = os.path.normpath(os.path.join(HERE, "..", "..", ".."))

    def git(*args):
        return subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True).stdout.strip()
    if git("status", "--porcelain", "--", os.path.normpath(FIRMWARE)):
        sys.exit("firmware/ has uncommitted changes: commit them first, so the release matches the repository.")
    if git("rev-list", "--count", "@{upstream}..HEAD") not in ("0", ""):
        sys.exit("There are commits not pushed yet: push first, so the release matches GitHub.")
    copier = os.path.join(root, "firmware-base", "copy_base.py")
    if os.path.exists(copier) and subprocess.run([sys.executable, copier, "--all", "--check"],
                                                 capture_output=True).returncode != 0:
        sys.exit("The base copies are out of date: python3 firmware-base/copy_base.py --all, then commit.")


def local_files(names):
    paths = [os.path.join(FIRMWARE, n) for n in names] if names else \
        sorted(glob.glob(os.path.join(FIRMWARE, "*.py")))
    out = {}
    for path in paths:
        name = os.path.basename(path)
        if not name[:-3].replace("_", "").isalnum():
            continue                        # secrets.example.py and the like: not part of the program
        if name in LOCKED:
            if names:
                print("%s left out: %s" % (name, "USB only (.venv/bin/mpremote cp firmware/%s :%s)" % (name, name)
                                           if name == "secrets.py" else "it goes with --main"))
            continue
        with open(path, "rb") as f:
            data = f.read()
        try:
            compile(data, name, "exec")     # a typo: better found here
        except SyntaxError as e:
            sys.exit("Syntax error in %s, line %s: %s" % (name, e.lineno, e.msg))
        out[name] = data
    return out


def rollback_trial(host, timeout=60):
    """Asks for the rollback once the trial started, even when the POST's answer was lost."""
    try:
        request(host, "POST", "/update/rollback", b"")
    except (http.client.RemoteDisconnected, ConnectionError, OSError, urllib.error.URLError):
        pass                            # confirmed by the state below; the answer may have been lost
    started = time.time()
    while time.time() - started < timeout:
        time.sleep(2)
        try:
            st = request(host, "GET", "/update", timeout=5)
        except (OSError, urllib.error.URLError):
            continue
        if st["state"] == "rolled_back":
            return st
    return None


def wait(host, expected, expected_files, started):
    """Follows the restart and the new version's trial, until it confirms or goes back."""
    last = None
    while time.time() - started < WAIT_S:
        time.sleep(2)
        try:
            st = request(host, "GET", "/update", timeout=5)
        except (OSError, urllib.error.URLError):
            msg = "Pico restarting (no answer yet)..."
        else:
            if st["state"] == "ok" and st["version"] == expected:
                mismatched = sorted(n for n, digest in expected_files.items()
                                    if st["files"].get(n) != digest)
                if mismatched:
                    print("\nThe version has the expected code, but the hashes don't match: %s." %
                          ", ".join(mismatched))
                    return False
                print("\nDone: version %s confirmed. The previous one (%s) is kept on the Pico." % (
                    expected, st["previous"]))
                return True
            # "tried": the version that rolled back; a bridge from before 2026-11-18 doesn't say, so trust it.
            if st["state"] == "rolled_back" and st.get("tried", expected) == expected:
                print("\nThe new version FAILED and the Pico went back to the previous one (%s): %s." % (
                    st["version"], st["why"]))
                print("See the error over USB: .venv/bin/mpremote (the Pico shows it at boot).")
                return False
            if st["state"] == "trial":
                mismatched = sorted(n for n, digest in expected_files.items()
                                    if st["files"].get(n) != digest)
                if mismatched:
                    print("\nRemote hash differs during the trial: %s. Asking for a rollback..." %
                          ", ".join(mismatched))
                    old = rollback_trial(host)
                    if old:
                        print("The Pico went back safely to version %s." % old["version"])
                    else:
                        print("Couldn't confirm the rollback; check with --status before deploying again.")
                    return False
                msg = "Version %s on trial; hashes match (the Pico confirms after 20 s running)..." % st["version"]
            else:
                msg = "State: %s, version %s" % (st["state"], st["version"])
        if msg != last:
            print("  %3d s  %s" % (time.time() - started, msg))
            last = msg
    print("\nThe Pico didn't confirm within %d s. It goes back to the previous version by itself;" % WAIT_S)
    print("check with: python3 tools/send.py --status")
    return False


def discover(model=NAME, tries=3, listen_s=0.7):
    """The Pico's IP from wifi.py's discovery (UDP broadcast "DEVICELINK?", port 47800), or None."""
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(listen_s)
    try:
        for _ in range(tries):
            sock.sendto(b"DEVICELINK?", ("255.255.255.255", 47800))
            try:
                while True:
                    data, _addr = sock.recvfrom(256)
                    answer = json.loads(data)
                    if answer.get("model") == model and answer.get("ip"):
                        return answer["ip"]
            except (socket.timeout, ValueError):
                pass
    finally:
        sock.close()
    return None


def put_gate(host, name):
    """Sends boot.py or main.py and has the Pico put it in place and restart. Returns its sha256."""
    with open(os.path.join(FIRMWARE, name), "rb") as f:
        data = f.read()
    compile(data, name, "exec")             # a typo: better found here
    got = request(host, "PUT", "/update/gate/" + name, data, timeout=30)
    if got["sha256"] != sha(data):
        sys.exit("%s arrived different; nothing was changed. Try again." % name)
    print("  %-20s %6d bytes  ok" % (name, len(data)))
    try:
        request(host, "POST", "/update/gate/%s?sha256=%s" % (name, sha(data)), b"", timeout=30)
    except (http.client.RemoteDisconnected, ConnectionError, OSError, urllib.error.URLError):
        pass                                # the answer may be lost in the restart: the state tells
    return sha(data)


def until(host, done, limit_s):
    """GET /update again and again until done(its answer) is not None: that, or None after limit_s."""
    started = time.time()
    while time.time() - started < limit_s:
        time.sleep(2)
        try:
            found = done(request(host, "GET", "/update", timeout=5))
        except (OSError, http.client.HTTPException, urllib.error.URLError, ValueError):
            continue                        # restarting
        if found is not None:
            return found
    return None


def send_main(host, st):
    """boot.py, then main.py, each only if it differs; main.py confirmed once the Pico is healthy with it. If this
    computer never asks for that, the Pico goes back to the old main.py by itself (gatekeeper.py, boot.py)."""
    if "gate" not in st or st["version"] != version({n: sha(d) for n, d in local_files(None).items()}):
        sys.exit("Send the program first (tools/send.py): the new main.py must find this version running.")
    with open(os.path.join(FIRMWARE, "main.py"), "rb") as f:
        want = sha(f.read())
    with open(os.path.join(FIRMWARE, "boot.py"), "rb") as f:
        guard = sha(f.read())
    same = st["files"].get("main.py") == want
    unguarded = st["gate"]["boot.py"] != guard or not st["gate"]["guarded"]
    if same and not unguarded:
        print("Nothing changed: the Pico already has this main.py, and its guard.")
        return True
    # A Pico at the edge of its memory may not start again, and nothing here would bring it back (2026-12-23, the SP103).
    memory = request(host, "GET", "/wifi").get("health", {}).get("memory") or {}
    if not memory.get("piece"):
        sys.exit("The Pico hasn't measured its memory yet: it does a minute after it starts. Try again then.")
    if memory["piece"] < MIN_PIECE:
        sys.exit("Only %d KB free in one piece on the Pico, and %d are needed. Nothing was changed." % (
            memory["piece"] // 1024, MIN_PIECE // 1024))
    if unguarded:
        print("\nThe guard, and a restart to see it run:")
        was_up = [st["gate"]["guarded"]]    # an older guard answers "guarded" until the restart

        def guarded(now):
            if not now["gate"]["guarded"] or not now["gate"]["healthy"]:
                was_up[0] = False
            return now if now["gate"]["guarded"] and not was_up[0] and now["gate"]["boot.py"] == guard else None
        put_gate(host, "boot.py")
        if not until(host, guarded, WAIT_S):
            print("The Pico didn't come back guarded within %d s. main.py was not touched." % WAIT_S)
            return False
        print("  guarded")
    if same:
        print("The Pico already has this main.py.")
        return True
    print("\nmain.py, on trial until the Pico has been a minute on the network with it:")
    put_gate(host, "main.py")

    def settled(now):
        if now["gate"]["state"] == "rolled_back":
            return now
        on = now["gate"]["state"] == "trial" and now["files"].get("main.py") == want
        return now if on and now["gate"]["healthy"] else None
    now = until(host, settled, GUARD_S + 90)
    if not now or now["gate"]["state"] == "rolled_back":
        print("The new main.py did not prove itself: %s." % (
            "the Pico is back on the old one" if now else "no answer. Cutting its power once brings the old one back"))
        return False
    request(host, "POST", "/update/gate/confirm", b"")
    now = request(host, "GET", "/update")
    print("\nmain.py %s, %s. The old one is kept on the Pico." % (want[:8], now["gate"]["state"]))
    return now["gate"]["state"] == "ok" and now["files"].get("main.py") == want


def find_rescue():
    """A Pico in rescue on this computer's network (/24): it has no name there and answers no discovery."""
    import concurrent.futures
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))        # no packet goes out: only picks the interface
        mine = s.getsockname()[0]
    finally:
        s.close()
    base = mine.rsplit(".", 1)[0]

    def ask(i):
        try:
            return request("%s.%d" % (base, i), "GET", "/rescue", timeout=2).get("rescue") and "%s.%d" % (base, i)
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(64) as ex:
        found = [ip for ip in ex.map(ask, range(1, 255)) if ip]
    if len(found) > 1:
        sys.exit("More than one Pico in rescue (%s): give --host" % ", ".join(found))
    return found[0] if found else None


def rescue(host):
    """main.py's rescue (GET/PUT /rescue): every file of firmware/, written as it is, then /rescue/done. The whole
    folder, since the Pico's own files may be anything by then."""
    try:
        st = request(host, "GET", "/rescue", timeout=15)
    except (OSError, urllib.error.URLError):
        print("%s doesn't answer: looking for a Pico in rescue on the network..." % host)
        host = find_rescue()
        if not host:
            sys.exit("No Pico in rescue on this network. It waits only 3 min for the Wi-Fi and 30 min for files.")
        print("Found at %s" % host)
        st = request(host, "GET", "/rescue", timeout=15)
    if not st.get("rescue"):
        sys.exit("%s is not in rescue: use send.py without --rescue" % host)
    print("In rescue after %s boots. Files on the Pico: %s" % (st["boots"], ", ".join(st["files"])))
    if st.get("crash"):
        print("The last crash:\n" + st["crash"])
    for name, data in local_files([]).items():
        got = request(host, "PUT", "/rescue/" + name, data, timeout=30)
        if got.get("bytes") != len(data):
            sys.exit("%s arrived incomplete (%s of %d bytes); nothing restarted, run again" % (
                name, got.get("bytes"), len(data)))
        print("  %-20s %6d bytes  ok" % (name, len(data)))
    request(host, "POST", "/rescue/done", b"", timeout=15)
    print("Restarting into the program: python3 tools/send.py --status in a minute.")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="*", help="files from firmware/ (default: every .py)")
    ap.add_argument("--host", default=os.environ.get(NAME.upper() + "_HOST", NAME + ".local"))
    ap.add_argument("--status", dest="status", action="store_true", help="only show the state")
    ap.add_argument("--rollback", dest="rollback", action="store_true",
                    help="go back to the previous version")
    ap.add_argument("--force", dest="force", action="store_true", help="send even unchanged files")
    ap.add_argument("--main", action="store_true", help="send main.py and its guard, boot.py (the program first)")
    ap.add_argument("--rescue", action="store_true",
                    help="a Pico in main.py's rescue: send every file of firmware/ and restart it into the program")
    ap.add_argument("--publish", action="store_true",
                    help="publish firmware/ as a GitHub release (where device.FIRMWARE says), for the device's app")
    args = ap.parse_args()
    if args.rescue:
        return rescue(args.host)
    if args.publish:
        import device       # not "from device import FIRMWARE": that would make FIRMWARE local to all of main()
        return publish(device.FIRMWARE)
    host = args.host

    try:
        st = request(host, "GET", "/update")
    except (OSError, urllib.error.URLError) as e:
        found = discover()
        if not found:
            sys.exit("Couldn't find the Pico at %s (%s), nor by discovery. Is it on and on the Wi-Fi? "
                     "Try --host with its IP." % (host, getattr(e, "reason", e)))
        host = found
        print("Found the Pico by discovery: %s" % host)
        st = request(host, "GET", "/update")
    show(st)
    if args.status:
        return

    if args.rollback:
        if not st["previous"]:
            sys.exit("No previous version kept on the Pico.")
        if st["previous"] == st["version"]:
            sys.exit("The Pico already runs the kept version (%s): nothing to go back to." % st["version"])
        request(host, "POST", "/update/rollback", b"")
        print("Going back to version %s..." % st["previous"])
        started = time.time()
        while time.time() - started < 60:
            time.sleep(2)
            try:
                st = request(host, "GET", "/update", timeout=5)
            except (OSError, urllib.error.URLError):
                continue
            if st["state"] == "rolled_back":
                print("Done: the Pico runs version %s." % st["version"])
                return
        sys.exit("The Pico didn't answer within 60 s.")

    if st["state"] == "trial":
        sys.exit("The last update is still on trial. Wait a few minutes and try again.")

    if args.main:
        sys.exit(0 if send_main(host, st) else 1)

    files = local_files(args.files)
    if not args.files:
        with open(os.path.join(FIRMWARE, "main.py"), "rb") as f:
            if sha(f.read()) != st["files"].get("main.py"):
                print("Note: the Pico's main.py differs from firmware/main.py: afterwards, tools/send.py --main")
    send = {n: d for n, d in files.items() if args.force or sha(d) != st["files"].get(n)}
    # Only with the whole firmware/ can we tell what is left over on the Pico.
    remove = [] if args.files else sorted(n for n in st["files"] if n not in LOCKED and n not in files)
    if remove and not st.get("can_delete"):
        print("Left over on the Pico: %s, but its ota.py can't delete yet.\n"
              "Send this version and run again to delete them." % ", ".join(remove))
        remove = []
    if not send and not remove:
        print("Nothing changed: the Pico already has these files.")
        return

    if send:
        print("\nSending %d file(s):" % len(send))
    request(host, "POST", "/update/cancel", b"")
    for name, data in send.items():
        try:
            got = request(host, "PUT", "/update/" + name, data, timeout=30)
        except (http.client.RemoteDisconnected, ConnectionError, OSError, urllib.error.URLError) as e:
            # Some MicroPython builds close the connection after writing the body, before the JSON answer reaches
            # the computer. The staged name only proves it reached the temporary file; integrity is checked by the
            # active SHA-256s during the trial, before the update may confirm.
            check = request(host, "GET", "/update", timeout=5)
            if name not in check["staged"]:
                sys.exit("Answer lost while sending %s, and the file is not staged (%s). Nothing was applied." % (
                    name, e))
            print("  %-20s HTTP answer lost; staged, hash checked during the trial" % name)
        else:
            if got["sha256"] != sha(data):
                sys.exit("%s arrived different; nothing was applied. Try again." % name)
            print("  %-20s %6d bytes  ok" % (name, len(data)))
    if remove:
        print("\nDeleting from the Pico %d file(s) no longer in firmware/:" % len(remove))
        for name in remove:
            request(host, "DELETE", "/update/" + name, None)
            print("  %-20s marked" % name)

    expected_files = dict(st["files"])
    expected_files.update({n: sha(d) for n, d in send.items()})
    for name in remove:
        del expected_files[name]
    expected = version(expected_files)
    try:
        request(host, "POST", "/update/apply", b"")
    except (http.client.RemoteDisconnected, ConnectionError, OSError, urllib.error.URLError):
        # The answer may vanish if the Pico starts its reset right after accepting the apply.
        pass
    print("\nApplied. New version: %s. The Pico restarts and tries the new version:" % expected)
    sys.exit(0 if wait(host, expected, expected_files, time.time()) else 1)


if __name__ == "__main__":
    main()
