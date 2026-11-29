#!/usr/bin/env python3
"""A tiny stand-in for `adb` used by the tests. State lives in $FAKE_ADB_STATE (JSON)."""
import json
import os
import sys

STATE = os.environ["FAKE_ADB_STATE"]
s = json.load(open(STATE))
args = sys.argv[1:]
if args[:1] == ["-s"]:
    args = args[2:]


def save():
    json.dump(s, open(STATE, "w"))


def plist(pkgs):
    return "".join(f"package:{p}\n" for p in sorted(pkgs))


if args == ["devices"]:
    print("List of devices attached")
    if s.get("online", True):
        print(f"{s['serial']}\tdevice")
    sys.exit(0)
if args[:1] == ["start-server"]:
    sys.exit(0)
if args[:1] == ["disconnect"]:
    s["online"] = False
    save()
    sys.exit(0)
if args[:2] == ["mdns", "check"]:
    print("mdns daemon version [fake]")
    sys.exit(0)
if args[:2] == ["mdns", "services"]:
    print("List of discovered mdns services")
    for name, typ, addr in s.get("mdns", []):
        print(f"{name}\t{typ}.\t{addr}")
    sys.exit(0)
if args[:1] == ["pair"]:
    if args[2] == s.get("pair_code"):
        s["paired"] = True
        s["mdns"] = [m for m in s["mdns"] if m[1] != "_adb-tls-pairing._tcp"]
        s["mdns"].append([s["mdns_name"], "_adb-tls-connect._tcp", s["connect_addr"]])
        save()
        print(f"Successfully paired to {args[1]} [guid=adb-FAKE]")
    else:
        print("Failed: Wrong password or connection was dropped.")
    sys.exit(0)
if args[:1] == ["connect"]:
    if args[1] == s.get("connect_addr") and s.get("paired"):
        s["online"] = True
        s["serial"] = args[1]
        save()
        print(f"connected to {args[1]}")
    else:
        print(f"failed to connect to {args[1]}")
    sys.exit(0)
if args[:3] == ["exec-out", "screencap", "-p"]:
    sys.stdout.buffer.write(b"\x89PNG" + b"0" * 500)
    sys.exit(0)
if args[0] != "shell":
    sys.exit(1)

cmd = args[1].split()
installed = [p for p in s["packages"] if p not in s["removed"]]
if cmd[:3] == ["pm", "list", "packages"]:
    flag = cmd[3] if len(cmd) > 3 else ""
    if flag == "-d":
        print(plist(s["disabled"]), end="")
    elif flag == "-s":
        print(plist([p for p in installed if p in s["system"]]), end="")
    elif flag == "-u":
        print(plist(s["packages"]), end="")
    else:
        print(plist(installed), end="")
elif cmd[:2] == ["pm", "disable-user"]:
    p = cmd[-1]
    if p in s.get("protected", []):
        print(f"Exception: java.lang.SecurityException: Cannot disable {p}", file=sys.stderr)
    else:
        s["disabled"] = sorted(set(s["disabled"]) | {p})
        save()
        print(f"Package {p} new state: disabled-user")
elif cmd[:2] == ["pm", "uninstall"]:
    s["removed"] = sorted(set(s["removed"]) | {cmd[-1]})
    save()
    print("Success")
elif cmd[:2] == ["pm", "enable"]:
    s["disabled"] = [x for x in s["disabled"] if x != cmd[-1]]
    save()
    print(f"Package {cmd[-1]} new state: enabled")
elif cmd[:3] == ["cmd", "package", "install-existing"]:
    s["removed"] = [x for x in s["removed"] if x != cmd[-1]]
    save()
    print(f"Package {cmd[-1]} installed for user: 0")
elif cmd[:3] == ["cmd", "package", "resolve-activity"]:
    print("priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true")
    print(f"{s['home']}/.Launcher")
elif cmd[:3] == ["cmd", "package", "query-activities"]:
    key = "home_claimants" if "android.intent.category.HOME" in cmd else "launcher_icons"
    for p in s[key]:
        if p in installed and p not in s["disabled"]:
            print(f"{p}/.Main")
elif cmd[:2] == ["settings", "get"]:
    if cmd[-1] == "default_input_method":
        print(f"{s['ime']}/.Ime")
    elif cmd[-1] == "enabled_input_methods" and not s.get("ime_list_only"):
        print(":".join(f"{p}/.Ime" for p in s["imes"]))
    elif cmd[-1] == "sms_default_application" and s["roles"].get("SMS"):
        print(s["roles"]["SMS"])
    else:
        print("null")
elif cmd[:2] == ["telecom", "get-default-dialer"]:
    print(s["roles"].get("DIALER", ""))
elif cmd[:3] == ["cmd", "role", "get-role-holders"] and s.get("old_android"):
    print("cmd: Can't find service: role")
elif cmd[:2] == ["settings", "list"]:
    print("a=1")
elif cmd[:2] == ["ime", "list"]:
    for p in s["imes"]:
        print(f"{p}/.Ime")
elif cmd[:3] == ["cmd", "role", "get-role-holders"]:
    print(s["roles"].get(cmd[-1].split(".")[-1], ""))
elif cmd[0] == "getprop":
    props = {"ro.product.manufacturer": "Xiaomi", "ro.product.model": "Redmi Note 13",
             "ro.product.marketname": "Redmi Note 13", "ro.serialno": "FAKE123",
             "ro.build.version.release": "14", "ro.build.version.sdk": "34"}
    print(props.get(cmd[1], "") if len(cmd) > 1 else "\n".join(f"[{k}]: [{v}]" for k, v in props.items()))
elif cmd[0] == "input":
    pass
else:
    print(f"/system/bin/sh: {cmd[0]}: not found", file=sys.stderr)
    sys.exit(127)
