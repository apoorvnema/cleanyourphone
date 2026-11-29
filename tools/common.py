"""Shared helpers for the CleanYourPhone tools: ADB access, the UAD-ng list, safety guards, records.

Standard library only. Needs `adb` (Android platform-tools) on PATH, or ADB=/path/to/adb.
Pick the phone with PHONE_SERIAL=<serial from `adb devices`> when more than one is connected.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("CLEANYOURPHONE_HOME", Path.home() / ".cleanyourphone"))
RECORDS = STATE / "records"
UAD_URL = (
    "https://raw.githubusercontent.com/Universal-Debloater-Alliance/"
    "universal-android-debloater-next-generation/main/resources/assets/uad_lists.json"
)
UAD_CACHE = STATE / "uad_lists.json"

# A package name goes into a shell command on the phone, so only bare names are accepted.
PKG_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")

# Packages Android (or the OEM skin) needs to boot and stay usable. No flag overrides this list.
#  - framework, System UI, shell, telephony, settings, content providers, permission controller,
#    package installer, mainline modules, network stack, WebView, Play Services / Play Store / GSF
#  - Xiaomi: com.miui.securitycenter and com.lbe.security.miui are known to cause boot loops when off
CORE_RE = re.compile(
    r"^(android"
    r"|android\.ext\.(services|shared)"
    r"|com\.android\.(systemui|shell|phone|settings|server\.telecom|bluetooth|keychain"
    r"|inputdevices|externalstorage|sdksandbox|location\.fused|webview|networkstack.*"
    r"|providers\..*|wifi\..*|cellbroadcast.*)"
    r"|com\.(google\.)?android\.(permissioncontroller|packageinstaller|ext\.services|ext\.shared"
    r"|modulemetadata|networkstack.*|cellbroadcast.*|overlay\.modules.*)"
    r"|com\.google\.android\.(gms|gsf|webview|overlay\.modules.*)"
    r"|com\.android\.vending"
    r"|com\.miui\.securitycenter|com\.lbe\.security\.miui"
    r")$"
)

LEVELS = ["Recommended", "Advanced", "Expert", "Unsafe"]


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    sys.exit(code)


def now() -> str:
    return _dt.datetime.now().strftime("%Y%m%d-%H%M%S")


# --------------------------------------------------------------------------- adb

def adb_bin() -> str:
    exe = os.environ.get("ADB") or shutil.which("adb")
    if not exe:
        die("adb not found. Install Android platform-tools and put adb on PATH (or set ADB=...).")
    return exe


def _base() -> list[str]:
    cmd = [adb_bin()]
    serial = os.environ.get("PHONE_SERIAL")
    if serial:
        cmd += ["-s", serial]
    return cmd


def devices() -> list[tuple[str, str]]:
    out = subprocess.run([adb_bin(), "devices"], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2:
            rows.append((parts[0], parts[1]))
    return rows


def require_device() -> str:
    """Return the serial of the one phone we work on, or stop with a clear message."""
    rows = devices()
    serial = os.environ.get("PHONE_SERIAL")
    if serial:
        rows = [r for r in rows if r[0] == serial]
    if not rows:
        die("No phone found. Plug it in (or pair Wireless debugging) and check `adb devices`.")
    if len(rows) > 1:
        die("More than one device connected; set PHONE_SERIAL to one of: " + ", ".join(r[0] for r in rows))
    s, state = rows[0]
    if state == "unauthorized":
        die("The phone has not allowed this computer yet: unlock it and tap Allow on the USB debugging prompt.")
    if state != "device":
        die(f"Phone {s} is '{state}', not ready.")
    os.environ["PHONE_SERIAL"] = s
    return s


def shell(cmd: str, timeout: int = 60, check: bool = False) -> str:
    """Run one command on the phone and return stdout+stderr (pm prints errors on either)."""
    p = subprocess.run(_base() + ["shell", cmd], capture_output=True, text=True, timeout=timeout)
    out = (p.stdout + p.stderr).replace("\r", "")
    if check and p.returncode != 0:
        die(f"adb shell {cmd!r} failed:\n{out}")
    return out


def packages(flag: str = "") -> set[str]:
    """pm list packages [flag] as a set. flag: '' (installed), '-d' (disabled), '-u' (incl. uninstalled), '-s', '-e'."""
    out = shell(f"pm list packages {flag}".strip())
    return {l[8:].strip() for l in out.splitlines() if l.startswith("package:")}


def sdk() -> int:
    try:
        return int(shell("getprop ro.build.version.sdk").strip())
    except ValueError:
        return 0


def device_label() -> str:
    props = {k: shell(f"getprop {k}").strip() for k in
             ("ro.product.manufacturer", "ro.product.model", "ro.build.version.release")}
    return f"{props['ro.product.manufacturer']} {props['ro.product.model']} (Android {props['ro.build.version.release']})"


def device_dir() -> str:
    """Folder name for this phone's files in backup/, lists/, shots/ and work/: <model>-<serial>,
    e.g. Redmi_Note_7-4c6aca1e. Uses the hardware serial (ro.serialno), so a USB and a Wi-Fi
    connection to the same phone land in the same folder."""
    model = shell("getprop ro.product.model").strip() or "phone"
    sn = shell("getprop ro.serialno").strip() or os.environ.get("PHONE_SERIAL", "unknown")
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{model}-{sn}").strip("_")


# --------------------------------------------------------------------------- roles / guards

def role_holders(role: str) -> set[str]:
    out = shell(f"cmd role get-role-holders --user 0 {role}")
    if "Unknown command" in out or "Exception" in out:
        out = shell(f"cmd role get-role-holders {role}")
    found = {p for p in re.split(r"[;\s]+", out.strip()) if PKG_RE.match(p)}
    if found:
        return found
    # Android 9 and older have no role service ("Can't find service: role"): ask the older settings.
    if role.endswith(".DIALER"):
        out = shell("telecom get-default-dialer")
    elif role.endswith(".SMS"):
        out = shell("settings get secure sms_default_application")
    else:
        return set()
    return {p for p in out.split() if PKG_RE.match(p)}


def home_owner() -> str:
    out = shell("cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME")
    last = out.strip().splitlines()[-1] if out.strip() else ""
    pkg = last.split("/")[0].strip()
    return pkg if PKG_RE.match(pkg) and pkg != "android" else ""


def home_claimants() -> set[str]:
    out = shell("cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.HOME")
    found = set()
    for line in out.splitlines():
        m = re.match(r"^\s*([A-Za-z0-9_.]+)/[A-Za-z0-9_.$]+", line)
        if m:
            found.add(m.group(1))
    # Settings' FallbackHome and setup wizards answer HOME but are not launchers.
    return {p for p in found if p not in {"com.android.settings", "com.android.provision"}
            and "setupwizard" not in p.lower()}


def default_ime() -> str:
    out = shell("settings get secure default_input_method").strip()
    pkg = out.split("/")[0]
    return pkg if PKG_RE.match(pkg) else ""


def enabled_imes() -> set[str]:
    # Readable without extra permissions; `ime list` is blocked on some skins (MIUI throws SecurityException).
    # Voice typing and autofill services are input methods too, but you can't type with them,
    # so they don't count as a spare keyboard.
    def keyboards(entries) -> set[str]:
        return {e.split("/")[0] for e in entries if "/" in e
                and not re.search(r"voice|autofill", e, re.I)}
    out = shell("settings get secure enabled_input_methods").strip()
    found = keyboards(e.split(";")[0] for e in out.split(":"))
    if not found:
        found = keyboards(shell("ime list -s").split())
    return {p for p in found if PKG_RE.match(p)}


# --------------------------------------------------------------------------- UAD-ng list

def uad_list(refresh: bool = False, path: str | None = None) -> dict:
    """The Universal Android Debloater (Next Generation) package list, cached locally.

    Data: https://github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation (GPL-3.0).
    It is downloaded at run time, not shipped in this repo.
    """
    if path:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    STATE.mkdir(parents=True, exist_ok=True)
    if refresh or not UAD_CACHE.exists():
        try:
            with urllib.request.urlopen(UAD_URL, timeout=60) as r:
                data = r.read()
            json.loads(data)  # validate before caching
            UAD_CACHE.write_bytes(data)
        except Exception as e:  # noqa: BLE001
            if not UAD_CACHE.exists():
                die(f"Could not download the UAD-ng list ({e}). Download uad_lists.json yourself and pass --uad-list.")
            print(f"warning: could not refresh the UAD-ng list ({e}); using the cached copy.", file=sys.stderr)
    return json.loads(UAD_CACHE.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- lists and records

def read_list(path: str) -> list[str]:
    """One package per line, '#' comments allowed. Refuses anything that is not a bare package name."""
    p = Path(path)
    if not p.is_file():
        die(f"cannot read the list: {path}")
    text = p.read_text(encoding="utf-8-sig").replace("\r", "")
    pkgs, bad = [], []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name = line.split()[0]
        (pkgs if PKG_RE.match(name) else bad).append(name)
    if bad:
        die(f"refusing {path}: not a package name:\n  " + "\n  ".join(bad))
    seen, out = set(), []
    for x in pkgs:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def write_record(serial: str, entries: list[dict], source: str) -> Path:
    RECORDS.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", serial)
    path = RECORDS / f"{safe}-{now()}.json"
    path.write_text(json.dumps({"serial": serial, "source": source, "changes": entries}, indent=2))
    return path


def records_for(serial: str) -> list[Path]:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", serial)
    return sorted(RECORDS.glob(f"{safe}-*.json"))
