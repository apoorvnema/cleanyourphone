#!/usr/bin/env python3
"""Undo what disable.py did.

Usage:
  python3 tools/restore.py                 # undo every record for this phone, newest first
  python3 tools/restore.py --record FILE   # undo one record
  python3 tools/restore.py --list FILE     # turn back on every package in a list (no record needed)
  python3 tools/restore.py --package NAME  # just one package
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def bring_back(pkg: str) -> bool:
    if not c.PKG_RE.match(pkg):
        print(f"skip {pkg!r}: not a package name")
        return False
    installed = c.packages()
    if pkg not in installed:
        out = c.shell(f"cmd package install-existing --user 0 {pkg}")
        if "installed" not in out.lower() and "success" not in out.lower():
            out = c.shell(f"pm install-existing --user 0 {pkg}")
    out = c.shell(f"pm enable --user 0 {pkg}")
    ok = pkg in c.packages() and pkg not in c.packages("-d")
    print(f"{'restored' if ok else 'FAILED  '}  {pkg}{'' if ok else ': ' + out.strip()}")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--record")
    g.add_argument("--list")
    g.add_argument("--package")
    a = ap.parse_args()

    serial = c.require_device()
    if a.package:
        pkgs = [a.package]
    elif a.list:
        pkgs = c.read_list(a.list)
    else:
        files = [Path(a.record)] if a.record else list(reversed(c.records_for(serial)))
        if not files:
            c.die(f"No records for {serial} in {c.RECORDS}. Use --list with the list you applied.")
        pkgs = []
        for f in files:
            data = json.loads(f.read_text())
            if data.get("serial") != serial:
                print(f"warning: {f} was written for {data.get('serial')}, not {serial}.", file=sys.stderr)
            pkgs += [ch["package"] for ch in data.get("changes", [])]
    ok = sum(bring_back(p) for p in dict.fromkeys(pkgs))
    print(f"\n{ok}/{len(set(pkgs))} restored. Reboot the phone to be sure everything starts normally.")


if __name__ == "__main__":
    main()
