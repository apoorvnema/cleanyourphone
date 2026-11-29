#!/usr/bin/env python3
"""Disable every package in a debloat list, for user 0, one package per adb call.

Usage: python3 tools/disable.py lists/<model>-<serial>/10-background.txt [--dry-run] [--allow-expert]
                                [--uninstall-fallback]
Undo with tools/restore.py (uses the record this writes to ~/.cleanyourphone/records/).

Refuses, with no override:
  - anything that is not a bare package name
  - core Android / Play Services / known boot-loop packages (common.CORE_RE)
  - packages UAD-ng rates Unsafe
Skips (with a message):
  - Expert packages unless --allow-expert
  - the current Home launcher while no other launcher outside the list is installed
  - the current keyboard while no other keyboard is enabled
  - the default Phone and SMS apps
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("list")
    ap.add_argument("--dry-run", action="store_true", help="show what would happen, change nothing")
    ap.add_argument("--allow-expert", action="store_true", help="allow packages UAD-ng rates Expert")
    ap.add_argument("--uninstall-fallback", action="store_true",
                    help="if the phone refuses to disable a package, uninstall it for user 0 instead "
                         "(the APK stays on the phone; restore.py brings it back with install-existing)")
    ap.add_argument("--uad-list", help="use this uad_lists.json instead of the cached download")
    a = ap.parse_args()

    pkgs = c.read_list(a.list)
    if not pkgs:
        c.die(f"refusing {a.list}: no package names in it (every line is a comment or blank). Nothing changed.")

    core = [p for p in pkgs if c.CORE_RE.match(p)]
    if core:
        c.die("refusing the list: it contains core packages the phone needs to boot or work:\n  "
              + "\n  ".join(core) + "\nTake them out and run again. Nothing was changed.")

    uad = c.uad_list(path=a.uad_list)
    unsafe = [p for p in pkgs if uad.get(p, {}).get("removal") == "Unsafe"]
    if unsafe:
        c.die("refusing the list: UAD-ng rates these Unsafe (they can break the phone):\n  "
              + "\n  ".join(unsafe) + "\nTake them out and run again. Nothing was changed.")

    serial = c.require_device()
    installed = c.packages()
    disabled = c.packages("-d")
    skip: dict[str, str] = {}

    for p in pkgs:
        if uad.get(p, {}).get("removal") == "Expert" and not a.allow_expert:
            skip[p] = "UAD-ng rates it Expert (use --allow-expert only after the owner agrees)"
        elif p not in installed:
            skip[p] = "not installed for this user"
        elif p in disabled:
            skip[p] = "already disabled (left out of the record, so restore will not turn it on)"
        elif p not in uad:
            print(f"note: {p} is not in the UAD-ng list; make sure `dumpsys package {p}` was checked.", file=sys.stderr)

    todo = [p for p in pkgs if p not in skip]

    # Home guard: never leave the phone without a launcher.
    home = c.home_owner()
    if home and home in todo:
        others = c.home_claimants() - set(todo) - disabled - {home}
        if not others:
            skip[home] = "it is the Home launcher and no other launcher would be left"
        else:
            print(f"note: {home} is the current Home; other launchers present: {', '.join(sorted(others))}."
                  " Set one as default first, or Home will ask which to use.", file=sys.stderr)
    # Keyboard guard.
    ime = c.default_ime()
    if ime and ime in todo:
        if not (c.enabled_imes() - set(todo) - disabled - {ime}):
            skip[ime] = "it is the keyboard and no other keyboard is enabled (install and enable one first)"
    # Phone / SMS role guard.
    for role in ("DIALER", "SMS"):
        for holder in c.role_holders(f"android.app.role.{role}"):
            if holder in todo:
                skip[holder] = f"it is the default {role.lower()} app; pick another default first"

    todo = [p for p in todo if p not in skip]
    for p, why in skip.items():
        print(f"skip {p}: {why}")
    if not todo:
        print("Nothing to disable.")
        return
    if a.dry_run:
        print(f"Would disable {len(todo)} package(s) on {c.device_label()}:")
        for p in todo:
            print(f"  {p}")
        return

    changes, failed = [], []
    for p in todo:
        out = c.shell(f"pm disable-user --user 0 {p}")
        if "disabled-user" in out or p in c.packages("-d"):
            changes.append({"package": p, "method": "disable"})
            print(f"disabled  {p}")
            continue
        if a.uninstall_fallback:
            out2 = c.shell(f"pm uninstall -k --user 0 {p}")
            if "Success" in out2:
                changes.append({"package": p, "method": "uninstall-user"})
                print(f"removed   {p}  (for user 0; restore.py reinstalls it)")
                continue
            out = out + out2
        failed.append(p)
        print(f"FAILED    {p}: {out.strip().splitlines()[-1] if out.strip() else 'no answer'}")

    rec = c.write_record(serial, changes, str(Path(a.list).resolve())) if changes else None
    time.sleep(1)
    print()
    print(f"{len(changes)} changed, {len(failed)} failed, {len(skip)} skipped.")
    if rec:
        print(f"Record: {rec}  (undo: python3 tools/restore.py --record {rec})")
    if failed and len(failed) == len(todo):
        print("Every package was refused. This firmware may block pm disable-user; stop here and "
              "report it rather than retrying. --uninstall-fallback is the other option.", file=sys.stderr)
    print("Android writes package state about 10 s after a change: wait ~15 s before rebooting.")


if __name__ == "__main__":
    main()
