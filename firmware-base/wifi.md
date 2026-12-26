# A bridge's Wi-Fi: set up without a cable, found without an IP

Every bridge keeps the home network in `wifi.json` and is set up through a Wi-Fi network of its own. The program is
`firmware/wifi.py`. The routes, discovery and what an app does are in the contract
([`docs/contract-v2.md`](../docs/contract-v2.md), "Discovery" and "Wi-Fi setup"); this page is the bridge's side.

Decided on 2026-11-08, after testing both approaches on the bench:

- **Bluetooth, like Oceano: rejected.** Android asks for pairing, but it never completes: the official MicroPython
  for the Pico 2 W ships with pairing disabled (`MICROPY_PY_BLUETOOTH_ENABLE_PAIRING_BONDING = 0`). Without pairing, the
  Wi-Fi password would travel over the air in the clear.
- **The Pico's own network: chosen.** It works with the official MicroPython and with the Wi-Fi the Pico already uses.

## How it works

1. **With no saved network**, the Pico immediately opens the setup network **`DeviceLink-<DEVICE>-XXXX`** (XXXX = the end of
   the chip's address). The password is **`amplink-setup`**, the same on every Pico; the app knows it. The app also
   recognizes the legacy `AmpLink-` prefix for devices that have not yet been updated, without needing location
   permission to scan for networks.
2. **With a saved network that does not connect** (router password changed, router off), the Pico keeps trying every
   30 s and, after 2 minutes without success, also opens the setup network.
3. Whoever joins the setup network (the app, or the phone's browser at `http://192.168.4.1/`) picks the network and
   sends the password. The Pico connects **without closing the setup network**, so whoever set it up can read the IP, and closes it 60 s
   later. If the new network fails, it goes back to the previous one and says why.
4. **Changing network with the Pico connected:** `POST /wifi/setup` opens the setup network for 10 minutes, without leaving the
   home network.

The setup network is only open when the Pico has no Wi-Fi (or for 10 minutes, when requested). Its password is public
(it is on this page), and whoever is in range and joins it reaches **every route of the bridge, `/update` included**, not only
the network's settings. Known, not closed.

## Pico details found on the bench

- In MicroPython's `WLAN.scan()` for the Pico, the 6th field is a count (always 1 or more), not "hidden network". A hidden
  network only shows up with an empty name.
- Scanning works with the setup network open.
- A request body must be read before the response: if the Pico closes the connection with unread bytes, the client
  loses the response.
- Networks with a login page or with a username (hotel, company) do not work: the Pico has no way to fill them in.
