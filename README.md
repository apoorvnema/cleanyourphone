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
3. `git clone <this repo> && cd cleanyourphone && claude`
4. Paste the prompt from [PROMPT.md](PROMPT.md) with your phone model filled in.

## By hand

```bash
python3 tools/backup.py                                   # save current state
python3 tools/suggest.py                                  # write lists/<serial>/*.txt + report.md
# review lists/<serial>/10-background.txt, uncomment apps you don't use in 20-apps.txt / 30-google.txt
python3 tools/disable.py lists/<serial>/10-background.txt --dry-run
python3 tools/disable.py lists/<serial>/10-background.txt
python3 tools/shot.py shots/01.png HOME                   # look at the result
adb reboot
python3 tools/check.py lists/<serial>/*.txt               # after reboot or a system update
```

## Undo

```bash
python3 tools/restore.py                       # everything this tool ever changed on this phone
python3 tools/restore.py --package com.x.y     # one app
python3 tools/restore.py --list lists/<serial>/20-apps.txt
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

Updates can turn things back on or add new bloat. Run `python3 tools/check.py lists/<serial>/*.txt`,
and add `--fix` to disable what came back (with the same guards).

## Tests

`python3 -m unittest discover tests` runs the tools against a fake `adb`, with no phone needed.

## Disclaimer

Use at your own risk. Test one list at a time, and check calls, SMS, data, camera and unlock between lists.
UAD-ng's list is GPL-3.0 and is downloaded at run time, not included in this repo.
