#!/usr/bin/env python3
"""Save the phone's package and settings state before anything is changed.

Usage: python3 tools/backup.py            -> backup/<model>-<serial>/<time>/
Nothing on the phone is changed.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def main() -> None:
    c.require_device()
    out = c.REPO / "backup" / c.device_dir() / c.now()
    out.mkdir(parents=True)
    dumps = {
        "packages-all.txt": "pm list packages -u -f",
        "packages-installed.txt": "pm list packages",
        "packages-disabled.txt": "pm list packages -d",
        "packages-system.txt": "pm list packages -s",
        "getprop.txt": "getprop",
        "settings-global.txt": "settings list global",
        "settings-secure.txt": "settings list secure",
        "settings-system.txt": "settings list system",
        "home.txt": "cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME",
        "ime.txt": "ime list -s",
    }
    for name, cmd in dumps.items():
        (out / name).write_text(c.shell(cmd, timeout=120))
    roles = []
    for role in ("HOME", "DIALER", "SMS", "BROWSER", "ASSISTANT"):
        holders = c.role_holders(f"android.app.role.{role}")
        roles.append(f"{role}: {' '.join(sorted(holders)) or '-'}")
    (out / "roles.txt").write_text("\n".join(roles) + "\n")
    (out / "device.txt").write_text(c.device_label() + "\n")
    n = len(c.packages())
    d = len(c.packages("-d"))
    print(f"Backed up {c.device_label()}: {n} packages installed, {d} already disabled.")
    print(f"Saved to {out}")
    print(f"Device folder: {c.device_dir()} (used in backup/, lists/, shots/ and work/)")


if __name__ == "__main__":
    main()
