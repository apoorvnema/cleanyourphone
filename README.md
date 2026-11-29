# CleanYourPhone

Debloat an Android phone without root, with a coding agent (Claude Code) doing the work and asking
you the questions that matter. Inspired by [CleanYourTV](https://github.com/Gathin23/cleanyourtv), with
package data from [Universal Android Debloater Next Generation](https://github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation) (UAD-ng).

- **No root, nothing flashed.** Packages are disabled for your user with `pm disable-user --user 0`.
- **Reversible.** Every change is recorded, and `tools/restore.py` puts it back. A factory reset also restores everything.
- **Community-rated.** Each package is matched against UAD-ng's list of ~5,400 packages, rated
  Recommended / Advanced / Expert / Unsafe. Unsafe and core Android packages are refused outright.
- **You decide on apps.** Background trackers and ad services are proposed by default. Apps you can see
  (gallery, browser, Google apps) are only removed when you tick them.

## Quick start (with Claude Code)

1. Install [platform-tools](https://developer.android.com/tools/releases/platform-tools) so `adb` works, and Python 3.8+.
2. On the phone, turn on Developer options → **USB debugging** (Xiaomi: also **USB debugging (Security settings)**). Plug it in.
3. `git clone https://github.com/samgoku26/cleanyourphone && cd cleanyourphone && claude`
4. Paste the prompt from [PROMPT.md](PROMPT.md) with your phone model filled in.

**Windows:** the commands below say `python3`; on Windows use `python` (install Python from python.org or
`winget install Python.Python.3.12`, and platform-tools with `winget install Google.PlatformTools`).
Wireless debugging (`adb pair`) needs platform-tools 30 or newer; older copies bundled with other apps won't pair.

## By hand

```bash
python3 tools/connect.py --model "Note 10 Pro"              # find the phone on Wi-Fi by itself
python3 tools/backup.py                                   # save current state
python3 tools/suggest.py                                  # write lists/<model>-<serial>/*.txt + report.md
# review lists/<model>-<serial>/10-background.txt, uncomment apps you don't use in 20-apps.txt / 30-google.txt
python3 tools/disable.py lists/<model>-<serial>/10-background.txt --dry-run
python3 tools/disable.py lists/<model>-<serial>/10-background.txt
python3 tools/shot.py 01.png HOME                         # look at the result
adb reboot
python3 tools/check.py lists/<model>-<serial>/*.txt       # after reboot or a system update
```

## Connecting over Wi-Fi

Turn on Developer options → **Wireless debugging** on the phone (Android 11+, same Wi-Fi as the computer).
`tools/connect.py` finds the phone by listening for its own mDNS announcement (it does not scan your
network). The first time, tap **Pair device with pairing code** and type the 6-digit code when asked.
After that it reconnects without a code.
Android switches Wireless debugging **off at every restart**: turn it on again after a reboot and
run `connect.py`; no new code is needed. `--model` keeps only the phone you mean when others are around.

## Undo

```bash
python3 tools/restore.py                       # everything this tool ever changed on this phone
python3 tools/restore.py --package com.x.y     # one app
python3 tools/restore.py --list lists/<model>-<serial>/20-apps.txt
```

Or without these tools: `adb shell pm enable --user 0 <package>` (disabled) or
`adb shell cmd package install-existing --user 0 <package>` (removed with `--uninstall-fallback`).

## What the guards refuse or skip

| Case | What happens |
|---|---|
| Core Android, telephony, providers, WebView, Play Services/Store, Xiaomi security center | Refused, no override |
| UAD-ng `Unsafe` | Refused, no override |
| UAD-ng `Expert` | Skipped unless `--allow-expert` |
| Current Home launcher with no other launcher left | Skipped |
| Current keyboard with no other keyboard enabled | Skipped |
| Default Phone or SMS app | Skipped |
| Anything that isn't a bare package name | Whole list refused |

## After a system update

Updates can turn things back on or add new bloat. Run `python3 tools/check.py lists/<model>-<serial>/*.txt`,
and add `--fix` to disable what came back (with the same guards).

## Which phones and Android versions

| | Works? |
|---|---|
| Any brand (Xiaomi/Redmi/POCO, Samsung, Realme/OPPO/OnePlus, Vivo/iQOO, Motorola, Nothing, Pixel...) | Yes. UAD-ng rates about 5,400 packages across brands; packages it doesn't know are left alone. |
| Android 5 and newer | Yes, over USB. |
| Wi-Fi with `tools/connect.py` | Android 11 and newer (Wireless debugging). Older phones: use a USB cable. |
| Phone/SMS default-app guard | Android 10+ through roles, Android 6-9 through the older settings. |
| Keyboard guard | Uses the readable `enabled_input_methods` setting, so it also works where `ime list` is blocked (MIUI). |
| Some Samsung and Xiaomi system apps | The phone may refuse to disable them. `--uninstall-fallback` (only with the owner's OK) removes them for user 0; `restore.py` brings them back. |
| After a system update | Some skins turn packages back on. `tools/check.py ... --fix` turns them off again. |
| Python | 3.8 or newer, on Windows, macOS or Linux (tests run on 3.8 and 3.12). |

Apps can depend on each other in ways no list knows (MIUI Gallery needs Mi Account), so go one list at
a time and open the apps you kept after each one.

## Tested on

- Xiaomi Redmi Note 10 Pro (MIUI 13, Android 12), over Wi-Fi with `tools/connect.py`, from Windows 11:
  82 packages disabled, nothing re-enabled after a reboot.
  Found along the way: MIUI Gallery crashes without Mi Account (`com.xiaomi.account`); keep it if you use the Gallery.

## Tests

`python3 -m unittest discover tests` runs the tools against a fake `adb`, with no phone needed.

## Disclaimer

Use at your own risk. Test one list at a time, and check calls, SMS, data, camera and unlock between lists.
UAD-ng's list is GPL-3.0 and is downloaded at run time, not included in this repo.
The code in this repo is MIT-licensed (see [LICENSE](LICENSE)).
