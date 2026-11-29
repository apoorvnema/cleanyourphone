"""Offline tests: run the real tools against tests/fake_adb.py. `python3 -m unittest discover tests`"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"

UAD = {
    "com.miui.analytics": {"list": "Oem", "removal": "Recommended", "description": "MIUI analytics."},
    "com.miui.msa.global": {"list": "Oem", "removal": "Recommended", "description": "MIUI ad service."},
    "com.mi.globalbrowser": {"list": "Oem", "removal": "Recommended", "description": "Mi Browser."},
    "com.google.android.youtube": {"list": "Google", "removal": "Recommended", "description": "YouTube."},
    "com.miui.cloudservice": {"list": "Oem", "removal": "Advanced", "description": "Mi Cloud."},
    "com.miui.expertthing": {"list": "Oem", "removal": "Expert", "description": "Expert thing."},
    "com.miui.unsafething": {"list": "Oem", "removal": "Unsafe", "description": "Unsafe thing."},
    "com.miui.protected": {"list": "Oem", "removal": "Recommended", "description": "Protected app."},
    "com.miui.home": {"list": "Oem", "removal": "Recommended", "description": "Launcher."},
}

STATE = {
    "serial": "FAKE123",
    "packages": ["android", "com.android.systemui", "com.google.android.gms", "com.miui.analytics",
                 "com.miui.msa.global", "com.mi.globalbrowser", "com.google.android.youtube",
                 "com.miui.cloudservice", "com.miui.expertthing", "com.miui.unsafething",
                 "com.miui.protected", "com.miui.home", "com.vendor.mystery", "com.google.android.inputmethod.latin",
                 "com.google.android.dialer"],
    "system": ["android", "com.android.systemui", "com.google.android.gms", "com.miui.analytics",
               "com.miui.msa.global", "com.mi.globalbrowser", "com.miui.cloudservice", "com.miui.expertthing",
               "com.miui.unsafething", "com.miui.protected", "com.miui.home", "com.vendor.mystery",
               "com.google.android.inputmethod.latin", "com.google.android.dialer"],
    "disabled": [], "removed": [], "protected": ["com.miui.protected"],
    "home": "com.miui.home", "home_claimants": ["com.miui.home", "com.android.settings"],
    "launcher_icons": ["com.mi.globalbrowser", "com.google.android.youtube", "com.google.android.dialer"],
    "ime": "com.google.android.inputmethod.latin", "imes": ["com.google.android.inputmethod.latin"],
    "roles": {"DIALER": "com.google.android.dialer", "SMS": ""},
}


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.state = self.tmp / "state.json"
        self.state.write_text(json.dumps(STATE))
        self.uad = self.tmp / "uad.json"
        self.uad.write_text(json.dumps(UAD))
        fake = ROOT / "tests" / "fake_adb.py"
        if os.name == "nt":  # Windows cannot run a #!/bin/sh script, so use a .cmd wrapper
            adb = self.tmp / "adb.cmd"
            adb.write_text(f'@"{sys.executable}" -I "{fake}" %*\r\n')
        else:
            adb = self.tmp / "adb"
            adb.write_text(f"#!/bin/sh\nexec \"{sys.executable}\" -I \"{fake}\" \"$@\"\n")
            adb.chmod(adb.stat().st_mode | stat.S_IEXEC)
        self.env = dict(os.environ, ADB=str(adb), FAKE_ADB_STATE=str(self.state),
                        CLEANYOURPHONE_HOME=str(self.tmp / "home"))
        (self.tmp / "home").mkdir()
        (self.tmp / "home" / "uad_lists.json").write_text(json.dumps(UAD))

    def run_tool(self, *args):
        return subprocess.run([sys.executable, "-I", str(TOOLS / args[0]), *args[1:]],
                              capture_output=True, text=True, env=self.env, timeout=60)

    def lst(self, *lines):
        p = self.tmp / f"list{len(list(self.tmp.iterdir()))}.txt"
        p.write_text("\n".join(lines) + "\n")
        return str(p)

    def st(self):
        return json.loads(self.state.read_text())

    def test_disable_and_restore(self):
        r = self.run_tool("disable.py", self.lst("# comment", "com.miui.analytics  # x", "com.miui.msa.global"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(set(self.st()["disabled"]), {"com.miui.analytics", "com.miui.msa.global"})
        r = self.run_tool("restore.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.st()["disabled"], [])

    def test_core_refused(self):
        r = self.run_tool("disable.py", self.lst("com.miui.analytics", "com.google.android.gms"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("core packages", r.stderr)
        self.assertEqual(self.st()["disabled"], [])

    def test_unsafe_refused(self):
        r = self.run_tool("disable.py", self.lst("com.miui.unsafething"))
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.st()["disabled"], [])

    def test_bad_name_refused(self):
        r = self.run_tool("disable.py", self.lst("com.miui.analytics; reboot"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not a package name", r.stderr)

    def test_expert_home_ime_dialer_skipped(self):
        r = self.run_tool("disable.py", self.lst("com.miui.expertthing", "com.miui.home",
                                                 "com.google.android.inputmethod.latin",
                                                 "com.google.android.dialer", "com.miui.analytics"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.st()["disabled"], ["com.miui.analytics"])
        for word in ("Expert", "Home launcher", "keyboard", "dialer"):
            self.assertIn(word, r.stdout)

    def test_guards_on_old_android_and_blocked_ime_list(self):
        s = self.st()
        s.update({"old_android": True, "ime_list_only": True,
                  "roles": {"DIALER": "com.google.android.dialer", "SMS": "com.miui.analytics"}})
        self.state.write_text(json.dumps(s))
        r = self.run_tool("disable.py", self.lst("com.google.android.dialer", "com.miui.analytics",
                                                 "com.google.android.inputmethod.latin", "com.miui.msa.global"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.st()["disabled"], ["com.miui.msa.global"])
        self.assertIn("default dialer", r.stdout)
        self.assertIn("default sms", r.stdout)
        self.assertIn("keyboard", r.stdout)

    def test_disabled_keyboard_does_not_count_as_spare(self):
        s = self.st()
        s.update({"imes": ["com.google.android.inputmethod.latin", "com.miui.expertthing"],
                  "disabled": ["com.miui.expertthing"]})
        self.state.write_text(json.dumps(s))
        r = self.run_tool("disable.py", self.lst("com.google.android.inputmethod.latin"))
        self.assertIn("keyboard", r.stdout)
        self.assertNotIn("com.google.android.inputmethod.latin", self.st()["disabled"])

    def test_voice_typing_does_not_count_as_spare_keyboard(self):
        s = self.st()
        s["imes"] = ["com.google.android.inputmethod.latin",
                     "com.google.android.tts/.asr.voiceime.VoiceInputMethodService"]
        self.state.write_text(json.dumps(s))
        r = self.run_tool("disable.py", self.lst("com.google.android.inputmethod.latin"))
        self.assertIn("keyboard", r.stdout)
        self.assertNotIn("com.google.android.inputmethod.latin", self.st()["disabled"])

    def test_uninstall_fallback_and_restore(self):
        r = self.run_tool("disable.py", self.lst("com.miui.protected"))
        self.assertIn("FAILED", r.stdout)
        r = self.run_tool("disable.py", self.lst("com.miui.protected"), "--uninstall-fallback")
        self.assertIn("com.miui.protected", self.st()["removed"])
        self.run_tool("restore.py")
        self.assertEqual(self.st()["removed"], [])

    def test_already_disabled_not_recorded(self):
        s = self.st(); s["disabled"] = ["com.miui.analytics"]; self.state.write_text(json.dumps(s))
        self.run_tool("disable.py", self.lst("com.miui.analytics", "com.miui.msa.global"))
        self.run_tool("restore.py")
        self.assertEqual(self.st()["disabled"], ["com.miui.analytics"])

    def test_suggest_buckets(self):
        r = self.run_tool("suggest.py", "--uad-list", str(self.uad))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = ROOT / "lists" / "Redmi_Note_13-FAKE123"
        try:
            bg = (out / "10-background.txt").read_text()
            apps = (out / "20-apps.txt").read_text()
            google = (out / "30-google.txt").read_text()
            adv = (out / "40-advanced.txt").read_text()
            rep = (out / "report.md").read_text()
            self.assertIn("\ncom.miui.analytics", bg)
            self.assertIn("# com.mi.globalbrowser", apps)
            self.assertIn("# com.google.android.youtube", google)
            self.assertIn("# com.miui.cloudservice", adv)
            self.assertNotIn("unsafething", bg + apps + google + adv)
            self.assertNotIn("gms", bg)
            self.assertIn("com.vendor.mystery", rep)
            # the generated active list must pass disable.py's own checks
            r = self.run_tool("disable.py", str(out / "10-background.txt"), "--dry-run")
            self.assertEqual(r.returncode, 0, r.stderr)
        finally:
            for f in out.glob("*"):
                f.unlink()
            out.rmdir()

    def test_check_finds_reenabled(self):
        self.run_tool("disable.py", self.lst("com.miui.analytics"))
        s = self.st(); s["disabled"] = []; self.state.write_text(json.dumps(s))  # an OTA turned it back on
        r = self.run_tool("check.py", self.lst("com.miui.analytics"), "--fix")
        self.assertIn("com.miui.analytics", r.stdout)
        self.assertEqual(self.st()["disabled"], ["com.miui.analytics"])

    def test_check_ignores_kept_packages(self):
        r = self.run_tool("check.py", self.lst("com.miui.analytics", "# com.mi.globalbrowser  # kept",
                                                "# HOLD com.miui.msa.global  # kept"))
        self.assertEqual(r.returncode, 0, r.stderr)
        new = r.stdout.split("not in your lists", 1)[1]
        self.assertNotIn("com.mi.globalbrowser", new)
        self.assertNotIn("com.miui.msa.global", new)
        self.assertIn("com.miui.home", new)  # never reviewed, still reported

    def _wifi_state(self, **extra):
        s = self.st()
        s.update({"online": False, "paired": False, "pair_code": "123456",
                  "connect_addr": "192.168.1.50:41235", "mdns_name": "adb-FAKE123-abc",
                  "mdns": [["adb-FAKE123-abc", "_adb-tls-pairing._tcp", "192.168.1.50:37001"]], **extra})
        self.state.write_text(json.dumps(s))

    def test_connect_pairs_and_connects(self):
        self._wifi_state()
        r = self.run_tool("connect.py", "--code", "123456", "--wait", "20", "--model", "redmi note 13")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PHONE_SERIAL=192.168.1.50:41235", r.stdout)

    def test_connect_already_paired(self):
        self._wifi_state(paired=True,
                         mdns=[["adb-FAKE123-abc", "_adb-tls-connect._tcp", "192.168.1.50:41235"]])
        r = self.run_tool("connect.py", "--wait", "20")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Connected: 192.168.1.50:41235", r.stdout)

    def test_connect_wrong_model_skipped(self):
        self._wifi_state(paired=True,
                         mdns=[["adb-FAKE123-abc", "_adb-tls-connect._tcp", "192.168.1.50:41235"]])
        r = self.run_tool("connect.py", "--wait", "5", "--model", "Pixel 9")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("is not 'Pixel 9'", r.stdout)

    def test_connect_bad_code_refused(self):
        r = self.run_tool("connect.py", "--code", "12; reboot")
        self.assertNotEqual(r.returncode, 0)

    def test_shot(self):
        r = self.run_tool("shot.py", str(self.tmp / "a.png"), "HOME")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.tmp / "a.png").exists())

    def test_shot_bare_name_goes_to_device_folder(self):
        out = ROOT / "shots" / "Redmi_Note_13-FAKE123"
        try:
            r = self.run_tool("shot.py", "zz-test.png")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((out / "zz-test.png").exists())
        finally:
            (out / "zz-test.png").unlink(missing_ok=True)
            if out.exists() and not any(out.iterdir()):
                out.rmdir()

    def test_backup_goes_to_device_folder(self):
        dev = ROOT / "backup" / "Redmi_Note_13-FAKE123"
        before = set(dev.glob("*")) if dev.exists() else set()
        try:
            r = self.run_tool("backup.py")
            self.assertEqual(r.returncode, 0, r.stderr)
            made = set(dev.glob("*")) - before
            self.assertEqual(len(made), 1)
            self.assertTrue((made.pop() / "packages-installed.txt").exists())
        finally:
            import shutil
            for d in set(dev.glob("*")) - before:
                shutil.rmtree(d)
            if dev.exists() and not any(dev.iterdir()):
                dev.rmdir()


if __name__ == "__main__":
    unittest.main()
