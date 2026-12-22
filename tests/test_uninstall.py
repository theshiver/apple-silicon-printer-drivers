"""Test uninstall.sh, packaging integration, AirPrint app uninstall wiring, and docs."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
UNINSTALL_SRC = ROOT / "uninstall.sh"
MAKE_PKG_SRC = ROOT / "build/make-pkg.sh"
MAIN_SWIFT_SRC = ROOT / "build/airprint-app/main.swift"
CONCLUSION_HTML = ROOT / "build/installer/conclusion.html"
DOCS = ROOT / "docs"
LANGS = ["en", "de", "es", "fr", "it", "pl", "ru", "tr"]


class UninstallScriptTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fake = self.root / "bin"
        self.fake.mkdir()

        self.gp = self.root / "Library/Printers/Gutenprint"
        self.cups_ppd = self.root / "etc/cups/ppd"
        self.sys_ppd = self.root / "Library/Printers/PPDs/Contents/Resources"
        self.daemons = self.root / "Library/LaunchDaemons"
        self.logs = self.root / "Library/Logs"
        self.usr_local_bin = self.root / "usr/local/bin"
        self.apps = self.root / "Applications"
        self.backup = self.root / "Library/Printers/printer-driver-backup"
        self.extensions = self.root / "Library/Extensions"
        self.printers_dir = self.root / "Library/Printers"
        self.user_home = self.root / "Users/alice"

        for d in (
            self.gp / "bin",
            self.cups_ppd,
            self.sys_ppd,
            self.daemons,
            self.logs,
            self.usr_local_bin,
            self.apps,
            self.extensions,
            self.user_home / "Library/LaunchAgents",
            self.user_home / "Library/Caches/com.macprinterdrivers.airprint",
        ):
            d.mkdir(parents=True, exist_ok=True)

        self.lpadmin_log = self.root / "lpadmin.log"
        self.launchctl_log = self.root / "launchctl.log"
        self.pkgutil_log = self.root / "pkgutil.log"
        self.kmutil_log = self.root / "kmutil.log"
        self.sudo_log = self.root / "sudo.log"

        self.make_cmd(
            "id",
            'if [ "${1:-}" = "-u" ] && [ -n "${2:-}" ]; then echo 501; else echo "${TEST_UID:-0}"; fi',
        )
        self.make_cmd("lpadmin", f'printf "%s\\n" "$*" >> "{self.lpadmin_log}"')
        self.make_cmd("launchctl", f'printf "%s\\n" "$*" >> "{self.launchctl_log}"')
        self.make_cmd("pkgutil", f'printf "%s\\n" "$*" >> "{self.pkgutil_log}"')
        self.make_cmd("kmutil", f'printf "%s\\n" "$*" >> "{self.kmutil_log}"')
        self.make_cmd("sudo", f'printf "%s\\n" "$*" >> "{self.sudo_log}"')
        self.make_cmd(
            "dscl",
            f'if [ "$3" = "/Users/alice" ]; then echo "NFSHomeDirectory: {self.user_home}"; fi',
        )
        self.make_cmd(
            "stat",
            """
target=""
fmt=""
while [ $# -gt 0 ]; do
  case "$1" in
    -c|-f) fmt="$2"; shift 2 ;;
    *) target="$1"; shift ;;
  esac
done
case "$fmt" in
  *%u*)
    if [ -n "${TEST_NONROOT_PATH:-}" ] && [ "$target" = "$TEST_NONROOT_PATH" ]; then
      echo 501
    else
      echo "${TEST_STAT_UID:-0}"
    fi
    ;;
  *%a*|*%Lp*)
    if [ -n "${TEST_WRITABLE_PATH:-}" ] && [ "$target" = "$TEST_WRITABLE_PATH" ]; then
      echo 775
    else
      echo "${TEST_STAT_MODE:-755}"
    fi
    ;;
esac
""",
        )

        # Build isolated copy of uninstall.sh with paths pointed into self.root
        script_text = UNINSTALL_SRC.read_text()
        replacements = {
            "GP=/Library/Printers/Gutenprint": f'GP="{self.gp}"',
            "CUPS_PPD_DIR=/etc/cups/ppd": f'CUPS_PPD_DIR="{self.cups_ppd}"',
            "SYSTEM_PPD_DIR=/Library/Printers/PPDs/Contents/Resources": f'SYSTEM_PPD_DIR="{self.sys_ppd}"',
            "LAUNCH_DAEMONS_DIR=/Library/LaunchDaemons": f'LAUNCH_DAEMONS_DIR="{self.daemons}"',
            "LOGS_DIR=/Library/Logs": f'LOGS_DIR="{self.logs}"',
            "USR_LOCAL_BIN=/usr/local/bin": f'USR_LOCAL_BIN="{self.usr_local_bin}"',
            "APPLICATIONS_DIR=/Applications": f'APPLICATIONS_DIR="{self.apps}"',
            "BACKUP_ROOT=/Library/Printers/printer-driver-backup": f'BACKUP_ROOT="{self.backup}"',
            "EXTENSIONS_DIR=/Library/Extensions": f'EXTENSIONS_DIR="{self.extensions}"',
            "PRINTERS_DIR=/Library/Printers": f'PRINTERS_DIR="{self.printers_dir}"',
        }
        for old, new in replacements.items():
            self.assertIn(old, script_text, f"missing expected constant {old}")
            script_text = script_text.replace(old, new, 1)
        self.uninstall = self.root / "uninstall"
        self.uninstall.write_text(script_text)
        self.uninstall.chmod(0o755)

        self.env = {
            "PATH": f"{self.fake}:/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": str(self.root),
        }

    def make_cmd(self, name, body):
        p = self.fake / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(0o755)

    def run_uninstall(self, *args, extra_env=None):
        env = dict(self.env)
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            [str(self.uninstall), *args],
            env=env,
            capture_output=True,
            text=True,
        )

    def populate_installed_state(self):
        airprint_share = self.gp / "bin/airprint-share"
        airprint_share.write_text("#!/bin/sh\nexit 0\n")
        airprint_share.chmod(0o755)
        (self.user_home / "Library/LaunchAgents/com.macprinterdrivers.airprint.Canon_MP250.plist").write_text("plist")
        (self.user_home / "Library/LaunchAgents/com.github.apple-silicon-printer-drivers.airprint.Old.plist").write_text("old")
        (self.user_home / "Library/LaunchAgents/com.other.unrelated.plist").write_text("keep")

        (self.cups_ppd / "Canon_MP250.ppd").write_text('*cupsFilter: "application/vnd.cups-raster 100 rastertogutenprint.5.3"\n')
        (self.cups_ppd / "Brother_HL.ppd").write_text('*cupsFilter: "application/vnd.cups-raster 0 /Library/Printers/Gutenprint/libexec/rastertobrlaser"\n')
        (self.cups_ppd / "Dell_HBPL.ppd").write_text('*cupsFilter: "application/vnd.cups-raster 0 /Library/Printers/Gutenprint/libexec/rastertohbpl1"\n')
        (self.cups_ppd / "HP_DeskJet.ppd").write_text('*cupsFilter: "application/vnd.cups-raster 0 /Library/Printers/Gutenprint/libexec/hpcups"\n')
        (self.cups_ppd / "Brother_PS.ppd").write_text('*NickName: "Brother HL-L2340D BR-Script3 - macprinterdrivers.com"\n')
        (self.cups_ppd / "Office_AirPrint.ppd").write_text('*cupsFilter: "application/pdf 0 -"\n')

        (self.daemons / "com.macprinterdrivers.foo2-firmware.plist").write_text("fw")
        (self.daemons / "com.github.apple-silicon-printer-drivers.foo2-firmware.plist").write_text("old-fw")
        (self.logs / "foo2-firmware-loader.log").write_text("log")
        (self.usr_local_bin / "gutenprint-add").write_text("helper")
        (self.apps / "Mac Printer Drivers AirPrint.app").mkdir()
        (self.apps / "Mac Printer Drivers AirPrint.app/marker").write_text("app")
        (self.sys_ppd / "Gutenprint-bjc-MP250-series.ppd.gz").write_text("ppd")
        (self.sys_ppd / "Gutenprint-brlaser-hl-1210w.ppd").write_text("ppd")
        (self.sys_ppd / "OtherVendor.ppd.gz").write_text("keep")

    def test_shell_syntax_is_valid(self):
        for script in (UNINSTALL_SRC, MAKE_PKG_SRC):
            r = subprocess.run(["sh", "-n", str(script)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{script}: {r.stderr}")

    def test_requires_root_and_rejects_invalid_args(self):
        self.populate_installed_state()
        r = self.run_uninstall("--unknown-flag")
        self.assertEqual(r.returncode, 2)
        r = self.run_uninstall("--user")
        self.assertEqual(r.returncode, 2)
        for bad_user in ("../root", "-alice", "alice;rm", "alice bob"):
            r = self.run_uninstall("--user", bad_user)
            self.assertEqual(r.returncode, 2, bad_user)

        r = self.run_uninstall("--user", "alice", extra_env={"TEST_UID": "501"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("run with sudo", r.stderr)
        # Nothing removed when not root
        self.assertTrue((self.apps / "Mac Printer Drivers AirPrint.app").exists())
        self.assertTrue((self.gp / "bin/airprint-share").exists())

    def test_full_uninstall_with_user_flag_without_sudo_user(self):
        self.populate_installed_state()
        sub = self.backup / "20260101-120000.abcdef"
        (sub / "Canon").mkdir(parents=True)

        r = self.run_uninstall("--user", "alice")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("removed", r.stdout)

        # AirPrint LaunchAgents and cache removed; unrelated LaunchAgent kept
        self.assertFalse((self.user_home / "Library/LaunchAgents/com.macprinterdrivers.airprint.Canon_MP250.plist").exists())
        self.assertFalse((self.user_home / "Library/LaunchAgents/com.github.apple-silicon-printer-drivers.airprint.Old.plist").exists())
        self.assertTrue((self.user_home / "Library/LaunchAgents/com.other.unrelated.plist").exists())
        self.assertFalse((self.user_home / "Library/Caches/com.macprinterdrivers.airprint").exists())
        self.assertIn("bootout gui/501/com.macprinterdrivers.airprint.Canon_MP250", self.launchctl_log.read_text())
        self.assertIn("-H -u alice", self.sudo_log.read_text())

        # Driver-backed queues removed; unrelated queue preserved
        lpadmin_calls = self.lpadmin_log.read_text().splitlines()
        self.assertIn("-x Canon_MP250", lpadmin_calls)
        self.assertIn("-x Brother_HL", lpadmin_calls)
        self.assertIn("-x Dell_HBPL", lpadmin_calls)
        self.assertIn("-x HP_DeskJet", lpadmin_calls)
        self.assertIn("-x Brother_PS", lpadmin_calls)
        self.assertNotIn("-x Office_AirPrint", lpadmin_calls)

        # LaunchDaemons, logs, helpers, app, Gutenprint dir, bundled PPDs, receipts removed
        self.assertFalse((self.daemons / "com.macprinterdrivers.foo2-firmware.plist").exists())
        self.assertFalse((self.daemons / "com.github.apple-silicon-printer-drivers.foo2-firmware.plist").exists())
        self.assertIn(f"bootout system {self.daemons / 'com.macprinterdrivers.foo2-firmware.plist'}", self.launchctl_log.read_text())
        self.assertFalse((self.logs / "foo2-firmware-loader.log").exists())
        self.assertFalse((self.usr_local_bin / "gutenprint-add").exists())
        self.assertFalse((self.apps / "Mac Printer Drivers AirPrint.app").exists())
        self.assertFalse(self.gp.exists())
        self.assertFalse((self.sys_ppd / "Gutenprint-bjc-MP250-series.ppd.gz").exists())
        self.assertFalse((self.sys_ppd / "Gutenprint-brlaser-hl-1210w.ppd").exists())
        self.assertTrue((self.sys_ppd / "OtherVendor.ppd.gz").exists())
        pkg_calls = self.pkgutil_log.read_text().splitlines()
        self.assertIn("--forget com.macprinterdrivers", pkg_calls)
        self.assertIn("--forget com.github.apple-silicon-printer-drivers", pkg_calls)

        # Without --restore-backup, backup stays untouched
        self.assertTrue((sub / "Canon").exists())
        self.assertFalse((self.printers_dir / "Canon").exists())

    def test_restore_backup_moves_vendor_files_safely_and_does_not_overwrite(self):
        self.populate_installed_state()
        sub = self.backup / "20260201-120000.abcdef"
        (sub / "BJUSBLoad.kext").mkdir(parents=True)
        (sub / "BJUSBLoad.kext/Info.plist").write_text("kext")
        (sub / "Canon/BJPrinter").mkdir(parents=True)
        (sub / "Canon/BJPrinter/driver").write_text("canon")
        (sub / "CanonIJMP250.ppd.gz").write_text("old-ppd")
        (sub / "CanonIJExisting.ppd.gz").write_text("older-ppd")
        (self.sys_ppd / "CanonIJExisting.ppd.gz").write_text("newer-ppd")

        r = self.run_uninstall("--user", "alice", "--restore-backup")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("REBOOT REQUIRED", r.stdout)
        self.assertTrue((self.extensions / "BJUSBLoad.kext/Info.plist").exists())
        self.assertTrue((self.printers_dir / "Canon/BJPrinter/driver").exists())
        self.assertEqual((self.sys_ppd / "CanonIJMP250.ppd.gz").read_text(), "old-ppd")
        # Existing destination file must not be overwritten
        self.assertEqual((self.sys_ppd / "CanonIJExisting.ppd.gz").read_text(), "newer-ppd")
        self.assertIn("install --update-all", self.kmutil_log.read_text())

    def test_restore_backup_refuses_symlinks_and_non_root_or_writable_dirs(self):
        # 1. Symlinked backup root
        real_dir = self.root / "outside"
        (real_dir / "20260201-120000.abc/Canon").mkdir(parents=True)
        self.backup.symlink_to(real_dir)
        r = self.run_uninstall("--restore-backup")
        self.assertEqual(r.returncode, 0)
        self.assertIn("refusing to restore from unsafe backup directory", r.stderr)
        self.assertFalse((self.printers_dir / "Canon").exists())
        self.backup.unlink()

        # 2. Non-root-owned backup root
        sub = self.backup / "20260201-120000.abc"
        (sub / "Canon").mkdir(parents=True)
        r = self.run_uninstall("--restore-backup", extra_env={"TEST_NONROOT_PATH": str(self.backup)})
        self.assertEqual(r.returncode, 0)
        self.assertIn("refusing to restore from unsafe backup directory", r.stderr)
        self.assertFalse((self.printers_dir / "Canon").exists())

        # 3. Group-writable backup subdirectory
        r = self.run_uninstall("--restore-backup", extra_env={"TEST_WRITABLE_PATH": str(sub)})
        self.assertEqual(r.returncode, 0)
        self.assertIn("refusing to restore from unsafe backup subdirectory", r.stderr)
        self.assertFalse((self.printers_dir / "Canon").exists())

        # 4. Symlinked item inside safe subdirectory
        (sub / "Canon").rmdir()
        evil_target = self.root / "evil-canon"
        evil_target.mkdir()
        (sub / "Canon").symlink_to(evil_target)
        r = self.run_uninstall("--restore-backup")
        self.assertEqual(r.returncode, 0)
        self.assertIn("refusing to restore unsafe item", r.stderr)
        self.assertFalse((self.printers_dir / "Canon").exists())


class PackagingAndAppUninstallTest(unittest.TestCase):
    def test_make_pkg_bundles_uninstall_script_before_pkgbuild(self):
        text = MAKE_PKG_SRC.read_text()
        copy_pos = text.find('install -m 755 "$ROOT/uninstall.sh" "$ROOT/pkgroot/Library/Printers/Gutenprint/bin/uninstall"')
        pkgbuild_pos = text.find("pkgbuild --root")
        self.assertNotEqual(copy_pos, -1, "make-pkg.sh must install uninstall.sh into pkgroot with 755 permissions")
        self.assertLess(copy_pos, pkgbuild_pos, "uninstall.sh must be copied before pkgbuild runs")

    def test_airprint_app_exposes_localized_guided_uninstall_and_safe_elevation(self):
        swift = MAIN_SWIFT_SRC.read_text()
        self.assertIn('"/Library/Printers/Gutenprint/bin/uninstall"', swift)
        self.assertIn("Uninstall Mac Printer Drivers…", swift)
        self.assertIn("Mac Printer Drivers deinstallieren…", swift)
        self.assertIn("Restore backed-up vendor driver files", swift)
        self.assertIn("--restore-backup", swift)
        self.assertIn("--user", swift)
        self.assertIn("validatedUsername", swift)
        self.assertIn("/usr/bin/osascript", swift)
        self.assertIn("do shell script (item 1 of argv) with administrator privileges", swift)
        self.assertIn("/usr/bin/nohup /bin/sh -c", swift)
        self.assertIn("Uninstall canceled. Nothing was removed.", swift)
        self.assertIn("CommandGroup(before: .appTermination)", swift)

    def test_conclusion_html_and_troubleshooting_pages_document_uninstall(self):
        conclusion = CONCLUSION_HTML.read_text()
        self.assertIn("Mac Printer Drivers AirPrint", conclusion)
        self.assertIn("Uninstall Mac Printer Drivers", conclusion)

        for lang in LANGS:
            path = DOCS / "troubleshooting/index.html" if lang == "en" else DOCS / lang / "troubleshooting/index.html"
            html = path.read_text()
            self.assertIn("Mac Printer Drivers AirPrint", html, msg=lang)
            self.assertIn("/Library/Printers/printer-driver-backup", html, msg=lang)


if __name__ == "__main__":
    unittest.main()
