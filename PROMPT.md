# The prompt

Paste this into Claude Code (or another coding assistant with shell access) on a computer with
[Android platform-tools](https://developer.android.com/tools/releases/platform-tools) (`adb`) installed.
Works on most Android phones (Xiaomi/Redmi/POCO, Samsung, Realme/OPPO/OnePlus, Vivo/iQOO, Motorola,
Nothing, Pixel...). No root. Nothing is flashed. Everything is reversible.

Before you start, on the phone: Settings → About phone → tap **Build number** 7 times (on Xiaomi:
**MIUI/OS version**), go back → Developer options → turn on **USB debugging**. Xiaomi also needs
**USB debugging (Security settings)**, which asks you to sign in to a Mi account. Plug the phone in with a
data cable and keep it unlocked.

---

I want to debloat my Android phone: turn off the manufacturer's ads, trackers and preinstalled apps I
don't use, without root. My phone is: <BRAND AND MODEL HERE>. Work on the real phone, step by step,
and ask me before anything that depends on what I use.
If `tools/` is not in your working folder, clone it first:
`git clone https://github.com/samgoku26/cleanyourphone` and work from there, so the tools keep their safety checks. Don't write
your own disable commands instead of `tools/disable.py`.

Connect
- Run `adb devices`. If the phone shows `unauthorized`, tell me to unlock it and tap **Allow** on the
  "Allow USB debugging?" prompt (and tick "Always allow from this computer").
- No cable? On Android 11+ use Wireless debugging: run `python3 tools/connect.py --model "<model>"`.
  It finds the phone from its own mDNS announcement. If it isn't paired yet, ask me to open
  Developer options → Wireless debugging → Pair device with pairing code and give you the 6 digits
  (`--code`). Don't scan my network for IPs or ports.
- With more than one device attached, set `PHONE_SERIAL` for every tool.
- On Windows, run the tools with `python` instead of `python3`.

Back up first
- `python3 tools/backup.py`. It saves the package lists, settings and default apps to `backup/<model>-<serial>/` (e.g. `Redmi_Note_7-4c6aca1e`). Every tool uses that same device folder name in `backup/`, `lists/`, `shots/` and `work/`, so several phones can be cleaned from one checkout.
- Tell me the record of every change lives in `~/.cleanyourphone/records/`, and that
  `python3 tools/restore.py` undoes all of it.

Build the lists
- `python3 tools/suggest.py`. It downloads the community list from
  [Universal Android Debloater Next Generation](https://github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation)
  (UAD-ng) and writes draft lists to `lists/<model>-<serial>/` plus a `report.md`. Read all of it.
- `10-background.txt` (Recommended, no app icon: telemetry, ad services, OEM daemons) is active.
  Show me a short summary of what's in it, grouped by what it does, and take out anything I object to.
- `20-apps.txt` and `30-google.txt` are commented out. Ask me with a checklist question which of these
  apps I **don't** use (use the app names, not package names) and uncomment only those. Things people
  often forget they rely on: the OEM gallery and file manager, the theme store (some skins reset the
  wallpaper without it), the FM radio, the OEM cloud backup, Google Wallet/Pay for tap-to-pay, Android
  Auto, Find My Device, the emergency/SOS app.
- `40-advanced.txt`: only touch it if I ask for more. Ask about each feature in plain words first.
  Known dependency: on Xiaomi (MIUI 13) the Gallery crashes at start without Mi Account
  (`com.xiaomi.account`), so keep it if I keep the Xiaomi Gallery. After each list, open the apps I kept
  (gallery, camera, file manager) once, not just the home screen.
- Packages listed as unknown or Expert in `report.md`: leave them alone. If I insist on one, read
  `dumpsys package <name>` first, tell me what it does, and use `--allow-expert` only with my OK.
- Never edit `tools/common.py` to get around a refusal. If the tool refuses a package, that package stays.

Debloat
- Dry run first: `python3 tools/disable.py <list> --dry-run`, then for real. One list at a time,
  background list first.
- After each list: take a screenshot (`python3 tools/shot.py NN-name.png HOME`; it goes to `shots/<model>-<serial>/`) and look at it,
  and ask me to check that calls, SMS, mobile data, Wi-Fi, the camera, notifications from my main apps
  and the fingerprint/face unlock still work. Fix it (`tools/restore.py --package <name>`) before moving on.
- If `pm disable-user` is refused for a package (some Samsung and Xiaomi system apps are protected),
  ask me before re-running that list with `--uninstall-fallback`. That removes the package for user 0
  only. The APK stays on the phone, and `restore.py` brings it back with `install-existing`.
  If every package is refused, stop and say so. Don't retry in a loop.
- After the last list, wait 15 seconds (Android writes package state about 10 s after a change), then
  `adb reboot`. When the phone is back up (over Wi-Fi: ask me to turn Wireless debugging on again, since
  Android turns it off at restart, then run `tools/connect.py`; no new code is needed), run `python3 tools/check.py lists/<model>-<serial>/*.txt` and confirm
  nothing came back on its own. Some skins re-enable a few packages at every boot. Note those in the
  list header and don't fight them.

Optional extras (offer them, don't do them unasked)
- Ad-blocking Private DNS (Android 9+):
  `adb shell settings put global private_dns_specifier dns.adguard-dns.com` then
  `adb shell settings put global private_dns_mode hostname`. Tell me it doesn't block YouTube ads, and
  that the undo is `settings put global private_dns_mode opportunistic`. Ask first whether I use a VPN
  or Pi-hole/AdGuard Home at home, because Private DNS goes around it.
- Turn off the OEM's ad switches the shell can't reach. Tell me where they are for my brand. On
  Xiaomi: Settings → Passwords & security → Authorization & revocation → revoke **msa**, and turn off
  "Receive recommendations" in each Xiaomi app's settings. On Samsung: turn off Customization Service and
  the "Marketing information" switches. On Realme/OPPO/Vivo: turn off "Personalized recommendations"
  and the App Market / Hot apps folders.
- A clean launcher (e.g. Lawnchair from F-Droid/GitHub). Only disable the stock launcher after the new
  one is set as default Home and I've confirmed it works, and tell me that on some skins (Xiaomi,
  Samsung) gesture navigation needs the stock launcher, so it's usually better to just leave it enabled.

Finish
- Turn USB debugging off again (or Wireless debugging), unless I ask to keep it. Remind me to revoke
  USB debugging authorizations in Developer options.
- Give me a short README in `work/<model>-<serial>/` with what was disabled, how to bring any app back
  (`python3 tools/restore.py --package <name>`), and what to run after a system update
  (`python3 tools/check.py ...`).

---

Expect two or three checklist questions (which preinstalled apps you use, which Google apps you use,
and whether you want the optional extras). Everything is reversible, and a factory reset also brings
back everything.
