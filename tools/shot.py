#!/usr/bin/env python3
"""Take a screenshot from the phone, optionally after pressing keys or opening Home.

Usage: python3 tools/shot.py 01-home.png [HOME|BACK|APP_SWITCH|...]
A bare file name is saved to shots/<model>-<serial>/; a path with a folder is used as given.
The phone must be unlocked. Banking and DRM apps give black screenshots; that is the app, not damage.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        c.die(__doc__)
    c.require_device()
    out = Path(sys.argv[1])
    if out.parent == Path("."):
        out = c.REPO / "shots" / c.device_dir() / out
    for key in sys.argv[2:]:
        if not key.replace("_", "").isalnum():
            c.die(f"not a key name: {key}")
        c.shell(f"input keyevent KEYCODE_{key.upper()}")
        time.sleep(0.8)
    out.parent.mkdir(parents=True, exist_ok=True)
    png = subprocess.run(c._base() + ["exec-out", "screencap", "-p"], capture_output=True).stdout
    if len(png) < 100:
        c.die("Empty screenshot: the phone may be locked, or the app on screen blocks screenshots.")
    out.write_bytes(png)
    print(f"saved {out} ({len(png) // 1024} KB)")


if __name__ == "__main__":
    main()
