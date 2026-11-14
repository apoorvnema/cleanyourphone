# AGENTS.md

Instructions for coding agents (Claude Code, Codex, Gemini CLI, Cursor...) working in this repo.

## Which job are you doing?

| You were asked to | Do this |
|---|---|
| Clean up a phone | Follow [PROMPT.md](PROMPT.md) exactly, on the real phone, using `tools/`. Don't write your own `pm` commands for disabling, and don't edit the tools or their guards. |
| Change this repo | Read on. |

## Rules for cleaning a phone (not negotiable)

- **Disable, don't uninstall.** `tools/disable.py` uses `pm disable-user --user 0`. `--uninstall-fallback`
  (uninstall for user 0, APK kept) only with the owner's OK. No root, no flashing.
- **Back up first** with `tools/backup.py`. Every change is recorded in `~/.cleanyourphone/records/`
  and `tools/restore.py` must be able to undo it.
- **Core packages are off-limits**: `common.CORE_RE` (framework, System UI, telephony, providers,
  permission controller, package installer, mainline modules, WebView, Play Services/Store/GSF, Xiaomi
  security center). UAD-ng `Unsafe` packages are refused too. There is no override, so don't add one.
- **Ask before anything the owner can see or use.** Visible preinstalled apps and Google apps are
  commented out in the generated lists. Uncomment only what the owner ticks in a checklist question.
- **One list at a time**, screenshot and a quick function check (calls, SMS, data, camera, unlock)
  between lists.
- **Stop and say so** when the phone refuses everything. Don't retry in a loop.
- `backup/`, `lists/`, `shots/` and `work/` hold the owner's device data and are git-ignored. Never commit them.

## Repo map

| Path | What it is |
|---|---|
| `PROMPT.md` | The procedure people paste into their agent. |
| `tools/common.py` | ADB wrapper, UAD-ng list download/cache, `CORE_RE` guard, list parsing, records. |
| `tools/connect.py` | Finds the phone over Wi-Fi via mDNS, pairs with a code, connects. |
| `tools/backup.py` | Saves package lists, settings and default-app roles. Read-only. |
| `tools/suggest.py` | Matches installed packages against UAD-ng and writes draft lists + report. Read-only. |
| `tools/disable.py` | Applies one list with all guards (core, Unsafe, Expert, Home, keyboard, dialer/SMS). |
| `tools/restore.py` | Undoes records, a list, or one package. |
| `tools/check.py` | After an OTA: what came back, what new bloat arrived. |
| `tools/shot.py` | Screenshot from the phone, optionally after key presses. |
| `tests/` | Offline tests against a fake `adb`. Run `python3 -m unittest discover tests`. |

The package data comes from UAD-ng (GPL-3.0) and is downloaded at run time, not shipped here.
Fix wrong package descriptions or ratings upstream in UAD-ng, not here.
