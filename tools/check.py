#!/usr/bin/env python3
"""After a system update: see which packages from your lists came back, and what new bloat arrived.

Usage: python3 tools/check.py lists/<model>-<serial>/10-background.txt [more lists...] [--fix]
--fix runs disable.py again on the packages that came back (same safety checks).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def reviewed(path: str) -> set[str]:
    """Package names on commented-out lines: the owner saw them and chose to keep them."""
    out = set()
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        words = line.lstrip("#").split()
        if line.lstrip().startswith("#") and words:
            name = words[1] if words[0] == "HOLD" and len(words) > 1 else words[0]
            if c.PKG_RE.match(name):
                out.add(name)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lists", nargs="+")
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args()

    c.require_device()
    wanted, kept = [], set()
    for l in a.lists:
        wanted += c.read_list(l)
        kept |= reviewed(l)
    installed, disabled = c.packages(), c.packages("-d")
    back = [p for p in dict.fromkeys(wanted) if p in installed and p not in disabled]

    uad = c.uad_list()
    known = set(wanted) | disabled | kept
    new = sorted(p for p in installed - known
                 if uad.get(p, {}).get("removal") == "Recommended" and uad[p].get("list") != "Google"
                 and not c.CORE_RE.match(p))

    print(f"{c.device_label()}")
    print(f"Enabled again ({len(back)}):" + ("" if back else " none"))
    for p in back:
        print(f"  {p}")
    print(f"New Recommended-to-remove packages not in your lists ({len(new)}):" + ("" if new else " none"))
    for p in new:
        print(f"  {p}")
    if new:
        print("  -> run tools/suggest.py again to review them.")

    if a.fix and back:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("\n".join(back) + "\n")
        subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("disable.py")), f.name], check=False)


if __name__ == "__main__":
    main()
