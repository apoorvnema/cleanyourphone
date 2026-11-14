#!/usr/bin/env python3
"""Find the phone over Wi-Fi by itself and connect to it (Wireless debugging, Android 11+).

Usage: python3 tools/connect.py [--model "Redmi Note 10 Pro"] [--code 123456] [--wait 90]

How it finds the phone: with Wireless debugging on, Android announces itself on the local network
over mDNS (`adb mdns services`). This tool only listens for those announcements; it never scans IP
ranges or ports, so it only sees phones whose owner has turned Wireless debugging on.

  1. Phone already paired with this computer: it is connected right away.
  2. Not paired yet: on the phone open Developer options -> Wireless debugging ->
     "Pair device with pairing code". The tool sees the pairing offer, asks for the 6-digit code
     (or takes --code), pairs, and connects.

With --model, only a phone whose model or market name contains that text is kept; other devices are
disconnected again. Prints the serial to use as PHONE_SERIAL for the other tools.
"""
from __future__ import annotations

import argparse

import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402

ADDR_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}:\d{1,5}$|^\[[0-9a-fA-F:]+\]:\d{1,5}$")
CODE_RE = re.compile(r"^\d{6}$")


def adb(*args: str, timeout: int = 30) -> str:
    try:
        p = subprocess.run([c.adb_bin(), *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "timeout"
    return (p.stdout + p.stderr).replace("\r", "")


def mdns_services() -> list[tuple[str, str, str]]:
    """(instance name, service type, ip:port) for every adb service announced on the network."""
    rows = []
    for line in adb("mdns", "services").splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[1].startswith("_adb-tls-") and ADDR_RE.match(parts[-1]):
            rows.append((parts[0], parts[1].rstrip("."), parts[-1]))
    return rows


def online() -> list[str]:
    return [s for s, state in c.devices() if state == "device"]


def label(serial: str) -> str:
    def prop(k: str) -> str:
        return adb("-s", serial, "shell", "getprop", k).strip()
    return " / ".join(x for x in (prop("ro.product.marketname"), prop("ro.product.model"),
                                  prop("ro.product.manufacturer")) if x)


def matches(serial: str, model: str) -> bool:
    return not model or model.lower() in label(serial).lower()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="", help="keep only a phone whose model/market name contains this")
    ap.add_argument("--code", help="the 6-digit pairing code shown on the phone")
    ap.add_argument("--wait", type=int, default=90, help="seconds to keep looking (default 90)")
    a = ap.parse_args()
    if a.code and not CODE_RE.match(a.code):
        c.die("The pairing code is the 6 digits shown on the phone.")

    adb("start-server")
    if "mdns daemon" not in adb("mdns", "check") and "running" not in adb("mdns", "check"):
        print("note: adb's mDNS discovery does not seem to be running; update platform-tools (30+).",
              file=sys.stderr)

    print("Looking for a phone with Wireless debugging on (same Wi-Fi as this computer)...")
    deadline = time.time() + a.wait
    tried_connect: set[str] = set()
    paired: set[str] = set()
    hinted = False
    while time.time() < deadline:
        # Already connected (USB or Wi-Fi)?
        for s in online():
            if matches(s, a.model):
                print(f"Connected: {s}  ({label(s)})")
                print(f"Use it with: PHONE_SERIAL={s}")
                return
        services = mdns_services()
        for name, typ, addr in services:
            if typ == "_adb-tls-connect._tcp" and addr not in tried_connect:
                tried_connect.add(addr)
                out = adb("connect", addr)
                if "connected" in out and "cannot" not in out and "failed" not in out:
                    if matches(addr, a.model):
                        print(f"Connected: {addr}  ({label(addr)})")
                        print(f"Use it with: PHONE_SERIAL={addr}")
                        return
                    print(f"skip {addr}: {label(addr)} is not '{a.model}'")
                    adb("disconnect", addr)
        for name, typ, addr in services:
            if typ == "_adb-tls-pairing._tcp" and addr not in paired:
                code = a.code
                if not code:
                    try:
                        code = input(f"Found a phone offering to pair at {addr}. "
                                     "Type the 6-digit code shown on it: ").strip()
                    except EOFError:
                        c.die("A pairing code is needed: run again with --code <6 digits>.")
                if not CODE_RE.match(code or ""):
                    c.die("The pairing code is the 6 digits shown on the phone.")
                out = adb("pair", addr, code, timeout=60)
                paired.add(addr)
                if "Successfully paired" in out:
                    print(f"Paired with {addr}. Connecting...")
                    a.code = None
                else:
                    print(f"Pairing failed: {out.strip().splitlines()[-1] if out.strip() else 'no answer'}")
                    print("Open 'Pair device with pairing code' again for a new code.")
        if not services and not hinted:
            print("Nothing yet. On the phone: Developer options -> Wireless debugging (on; Android turns it off\n"
                  "at every restart). If it was never paired with this computer, tap 'Pair device with pairing code' and keep that screen open.\n"
                  "On Windows, allow adb through the firewall on private networks if asked.")
            hinted = True
        time.sleep(2)
    c.die("No phone found. Check that the phone and this computer are on the same Wi-Fi, that Wireless\n"
          "debugging is on, and that the network allows devices to see each other (guest Wi-Fi often does not).\n"
          "You can also connect by hand: adb pair <ip:port> <code>, then adb connect <ip:port>.")


if __name__ == "__main__":
    main()
