"""Test queue setup with isolated files and fake CUPS commands; never change macOS queues."""
import gzip
import json
import os
import re
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / "pkgroot/Library/Printers/Gutenprint"
MODEL = "brlaser-hl-1210w"


class PrinterSetupTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.gp = self.root / "driver"
        self.bin = self.root / "commands"
        self.bin.mkdir()
        (self.gp / "bin").mkdir(parents=True)
        (self.gp / "libexec").mkdir()
        shutil.copytree(PAYLOAD / "share/brlaser/ppd", self.gp / "share/brlaser/ppd")
        shutil.copytree(PAYLOAD / "share/splix/ppd", self.gp / "share/splix/ppd")
        shutil.copytree(PAYLOAD / "share/foo2zjs/ppd", self.gp / "share/foo2zjs/ppd")
        shutil.copytree(PAYLOAD / "share/hbpl1/ppd", self.gp / "share/hbpl1/ppd")
        shutil.copytree(PAYLOAD / "share/brotherps/ppd", self.gp / "share/brotherps/ppd")
        shutil.copytree(PAYLOAD / "share/hplip/ppd", self.gp / "share/hplip/ppd")
        shutil.copy(PAYLOAD / "share/dyesub-backend-only.txt", self.gp / "share")
        self.helper = self.gp / "bin/gutenprint-add"
        self.helper.write_text((PAYLOAD / "bin/gutenprint-add").read_text().replace(
            "GP=/Library/Printers/Gutenprint", f'GP="{self.gp}"').replace(
            "PPDDIR=/Library/Printers/PPDs/Contents/Resources", f'PPDDIR="{self.root}/ppds"'))
        self.helper.chmod(0o755)
        self.script(self.gp / "libexec/cups-genppd.5.3", '''
if [ "$1" = -M ] && [ "${2:-}" = -v ]; then
  printf '%-20s%s\n' brother-hl-5040 'Brother HL-5040' brother-hl-5030 'Brother HL-5030' \
    bjc-MP250-series 'Canon MP250 series' escp2-r300 'Epson Stylus Photo R300' \
    bjc-Pro9000mk2-series 'Canon Pro9000 Mk.II series' brother-hl-2170w 'Brother HL-2170W' \
    hp-lj_p2015 'HP LaserJet P2015' hp-lj_pro_m201dw 'HP LaserJet Pro M201dw' \
    hp-lj_pro_m225dw 'HP LaserJet Pro MFP M225dw' mitsubishi-d70dw 'Mitsubishi CP-D70DW'
elif [ "$1" = -M ]; then
  printf '%s\n' brother-hl-5040 brother-hl-5030 bjc-MP250-series escp2-r300 bjc-Pro9000mk2-series \
    brother-hl-2170w hp-lj_p2015 hp-lj_pro_m201dw hp-lj_pro_m225dw mitsubishi-d70dw
elif [ "$1" = -Z ] && [ "$2" = -p ] && [ $# = 3 ]; then
  # every model, uncompressed, named like the real genppd
  for id in bjc-MP250-series hp-lj_p2015 mitsubishi-d70dw; do
    printf '*PPD-Adobe: "4.3"\n*NickName: "%s - CUPS+Gutenprint v5.3.5"\n*cupsFilter: "application/vnd.cups-raster 100 rastertogutenprint.5.3"\n*cupsFilter: "application/vnd.cups-command 33 commandtocanon"\n*CustomStpX True: "pop"\n*ParamCustomStpX Value/Value: 1 points -15 15\n' "$id" > "$3/stp-$id.5.3.ppd"
  done
elif [ "$3" = bjc-MP250-series ]; then
  printf '*PPD-Adobe: "4.3"\n*Manufacturer: "Canon"\n*ShortNickName: "Canon MP250 series"\n*cupsFilter: "application/vnd.cups-raster 100 rastertogutenprint.5.3"\n*OpenUI *StpCDXAdjustment/CD Adjustment: PickOne\n*StpCDXAdjustment 0/0 mm: ""\n*CloseUI: *StpCDXAdjustment\n*CustomStpCDXAdjustment True: "pop"\n*ParamCustomStpCDXAdjustment Value/Value: 1 points -15 15\n' > "$2/stp.ppd"
  # like the real genppd, a comma-decimal locale changes the number format
  if [ "${LC_ALL:-}" = C ]; then n=612.000; else n=612,000; fi
  printf '*StpDriverName: "bjc-MP250-series"\n*PageSize Letter/Letter: "<</PageSize[%s 792.000]>>setpagedevice"\n' "$n" >> "$2/stp.ppd"
else
  exit 1
fi
''')
        self.script(self.gp / "libexec/rastertobrlaser", "exit 0")
        self.script(self.gp / "libexec/rastertoqpdl", "exit 0")
        self.script(self.gp / "libexec/rastertohbpl1", "exit 0")
        self.script(self.gp / "libexec/hpcups", "exit 0")
        self.script(self.bin / "id", "echo 0")
        self.script(self.bin / "lpinfo", 'printf "%s\\n" "$*" >> "$TEST_LPINFO_LOG"\nprintf "%s\\n" "$TEST_DEVICES"')
        self.script(self.bin / "lpadmin", 'printf "%s\\n" "$@" > "$TEST_LOG"; exit "${TEST_FAIL:-0}"')
        self.script(self.bin / "cupsenable", "exit 0")
        self.script(self.bin / "cupsaccept", "exit 0")
        self.env = dict(os.environ, PATH=f"{self.bin}:/usr/bin:/bin:/usr/sbin:/sbin",
                        TEST_DEVICES="", TEST_LOG=str(self.root / "lpadmin.log"),
                        TEST_LPINFO_LOG=str(self.root / "lpinfo.log"))

    def script(self, path, body):
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o755)

    def run_helper(self, *args, success=True):
        result = subprocess.run([str(self.helper), *args], env=self.env,
                                capture_output=True, text=True)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_list_combines_both_drivers(self):
        result = self.run_helper("--list")
        self.assertIn(f"{MODEL} Brother HL-1210W series", result)
        self.assertIn("brother-hl-5040 Brother HL-5040", result)
        # ids of 20+ characters run into the name in cups-genppd -M -v
        self.assertIn("bjc-Pro9000mk2-series Canon Pro9000 Mk.II series", result)
        self.assertEqual(self.run_helper("--list", "1210w").strip(), f"{MODEL} Brother HL-1210W series")

    def test_list_includes_all_bundled_ppds(self):
        expected = []
        for family, key in (
            ("brlaser", "ShortNickName"),
            ("splix", "ShortNickName"),
            ("foo2zjs", "ModelName"),
            ("hbpl1", "ModelName"),
            ("brotherps", "ModelName"),
            ("hplip", "ModelName"),
        ):
            ppds = sorted((self.gp / "share" / family / "ppd").glob("*.ppd"))
            self.assertTrue(ppds, family)
            for ppd in ppds:
                m = re.search(rf'^\*{key}: "(.*)"\s*$', ppd.read_text("latin-1"), re.M)
                self.assertIsNotNone(m, ppd.name)
                expected.append(f"{ppd.stem} {m.group(1)}")
        lines = self.run_helper("--list").splitlines()
        # Fake cups-genppd outputs 10 models, minus 1 dye-sub filtered by NOBACKEND
        self.assertEqual(lines[9:], expected)

    def test_list_handles_empty_or_missing_ppd_dirs(self):
        shutil.rmtree(self.gp / "share/foo2zjs/ppd")
        for ppd in (self.gp / "share/splix/ppd").glob("*.ppd"):
            ppd.unlink()
        result = self.run_helper("--list")
        self.assertIn(f"{MODEL} Brother HL-1210W series", result)
        self.assertIn("hbpl1-dell-c1660w Dell C1660w Color Printer", result)
        self.assertIn("brother-hl-5040 Brother HL-5040", result)
        self.assertNotIn("splix-", result)
        self.assertNotIn("foo2-", result)
        self.assertNotIn("*.ppd", result)

        shutil.rmtree(self.gp / "share/brlaser/ppd")
        shutil.rmtree(self.gp / "share/hbpl1/ppd")
        result_none = self.run_helper("--list")
        self.assertIn("brother-hl-5040 Brother HL-5040", result_none)
        self.assertNotIn("brlaser-", result_none)
        self.assertNotIn("hbpl1-", result_none)
        self.assertNotIn("*.ppd", result_none)

    def test_list_does_not_spawn_per_file_basename_or_sed(self):
        counts = {}
        for cmd in ("basename", "sed"):
            real = shutil.which(cmd, path="/usr/bin:/bin")
            self.assertIsNotNone(real, cmd)
            log = self.root / f"{cmd}.calls"
            counts[cmd] = log
            self.script(self.bin / cmd, f'echo x >> "{log}"\nexec "{real}" "$@"')
        result = self.run_helper("--list")
        self.assertIn(f"{MODEL} Brother HL-1210W series", result)
        self.assertIn("foo2-hp-laserjet-p1006 HP LaserJet P1006", result)
        for cmd, log in counts.items():
            calls = len(log.read_text().splitlines()) if log.exists() else 0
            self.assertEqual(calls, 0, f"expected 0 {cmd} calls during --list, got {calls}")

    def test_usb_names_and_existing_models(self):
        for uri, model in [
            ("usb://Brother/HL-1210W%20series?serial=123", MODEL),
            ("usb://Brother/HL-1210w?serial=123", MODEL),
            ("usb://Brother/HL-1200%20series?serial=123", "brlaser-hl-1200"),
            ("usb://Brother/HL-2270DW%20series?serial=123", "brlaser-hl-2270dw"),
            ("usb://Brother/HL-5030%20series?serial=123", "brlaser-hl-5030"),
            ("usb://Brother/HL-5040?serial=123", "brother-hl-5040"),
            ("usb://Brother/DCP-1610W%20series?serial=123", "brlaser-dcp-1610w"),
            ("usb://Brother/MFC-7320?serial=123", "brlaser-mfc-7320"),
            ("usb://Canon/MP250%20series?serial=123", "bjc-MP250-series"),
            ("usb://Canon/Pro9000%20Mk.II%20series?serial=123", "bjc-Pro9000mk2-series"),
            ("usb://EPSON/Stylus%20Photo%20R300?serial=123", "escp2-r300"),
            ("usb://Brother/HL-2170W%20series?serial=123", "brother-hl-2170w"),
            ("usb://HP/LaserJet%20Pro%20M201dw?serial=123", "hp-lj_pro_m201dw"),
            ("usb://HP/LaserJet%20Pro%20MFP%20M225dw?serial=123", "hp-lj_pro_m225dw"),
            ("usb://Hewlett-Packard/HP%20LaserJet%20P2015%20Series?serial=123", "hp-lj_p2015"),
            ("usb://Samsung/ML-1640%20Series?serial=123", "splix-samsung-ml-1640"),
            ("usb://Samsung/M2020%20Series?serial=123", "splix-samsung-m2020"),
            ("usb://Xerox/Phaser%203117?serial=123", "splix-xerox-phaser-3117"),
            ("usb://Dell/Dell%201100?serial=123", "splix-dell-1100"),
            ("usb://Hewlett-Packard/HP%20LaserJet%20P1006?serial=123", "foo2-hp-laserjet-p1006"),
            ("usb://Hewlett-Packard/HP%20LaserJet%201018?serial=123", "foo2-hp-laserjet-1018"),
            ("usb://Dell/Dell%201355?serial=123", "foo2-dell-1355"),
            ("usb://Dell/C1660w%20Color%20Printer?serial=123", "hbpl1-dell-c1660w"),
            ("usb://Dell/C1760nw%20Color%20Printer?serial=123", "hbpl1-dell-c1760nw"),
            ("usb://Brother/MFC-9120CN?serial=123", "brps-mfc-9120cn"),
            ("usb://HP/DeskJet%201200%20series?serial=123", "hplip-deskjet-1200"),
            ("usb://HP/PSC%201300%20series?serial=123", "hplip-psc-1300"),
            # networked HP: AirPrint covers it, so hpcups must not claim it
            ("usb://HP/OfficeJet%20Pro%208120%20series?serial=123", ""),
            ("usb://Brother/HL-1212W?serial=123", ""),
            ("usb://Other/HL-1210W?serial=123", ""),
        ]:
            with self.subTest(uri=uri):
                self.assertEqual(self.run_helper("--match-usb", uri).strip(), model)

    def test_network_queue_uses_brlaser_ppd(self):
        uri = "socket://192.168.1.50"
        self.run_helper(MODEL, "Brother_WiFi", uri)
        args = (self.root / "lpadmin.log").read_text().splitlines()
        self.assertEqual(args[args.index("-v") + 1], uri)
        self.assertEqual(args[args.index("-p") + 1], "Brother_WiFi")
        ppd = Path(args[args.index("-P") + 1]).read_text()
        self.assertIn('/Library/Printers/Gutenprint/libexec/rastertobrlaser"', ppd)
        self.assertNotIn("rastertogutenprint", ppd)
        self.assertIn('*DefaultResolution: 600dpi', ppd)
        self.assertNotIn('*InputSlot Tray2', ppd)
        self.assertNotIn('*MediaType TRANS', ppd)
        self.assertNotIn('*PageSize A6', ppd)

    def test_usb_selects_correct_brother(self):
        uri = "usb://Brother/HL-1210W%20series?serial=target"
        self.env["TEST_DEVICES"] = f"direct usb://Brother/HL-5040?serial=other\ndirect {uri}"
        self.run_helper(MODEL)
        self.assertIn(uri, (self.root / "lpadmin.log").read_text().splitlines())
        self.assertEqual((self.root / "lpinfo.log").read_text().splitlines(), ["--include-schemes usb -v"])

    def test_gutenprint_usb_automatch_scopes_lpinfo(self):
        uri = "usb://Canon/MP250%20series?serial=canon1"
        self.env["TEST_DEVICES"] = f"direct usb://Brother/HL-5040?serial=other\ndirect {uri}"
        self.run_helper("bjc-MP250-series")
        self.assertIn(uri, (self.root / "lpadmin.log").read_text().splitlines())
        self.assertEqual((self.root / "lpinfo.log").read_text().splitlines(), ["--include-schemes usb -v"])

    def test_other_brother_does_not_get_hl1210w_driver(self):
        self.env["TEST_DEVICES"] = "direct usb://Brother/HL-5040?serial=other"
        output = self.run_helper(MODEL)
        self.assertIn("no USB device auto-matched", output)
        self.assertFalse((self.root / "lpadmin.log").exists())
        self.assertTrue((self.root / f"ppds/Gutenprint-{MODEL}.ppd").exists())

    def test_splix_queue_uses_absolute_filter(self):
        self.env["TEST_DEVICES"] = ("direct usb://Samsung/ML-1650?serial=other\n"
                                    "direct usb://Samsung/ML-1640%20Series?serial=target")
        self.run_helper("splix-samsung-ml-1640")
        args = (self.root / "lpadmin.log").read_text().splitlines()
        self.assertEqual(args[args.index("-v") + 1], "usb://Samsung/ML-1640%20Series?serial=target")
        self.assertEqual(args[args.index("-D") + 1], "Samsung ML-1640 - macprinterdrivers.com")
        ppd = Path(args[args.index("-P") + 1]).read_text()
        self.assertIn('"application/vnd.cups-raster 0 /Library/Printers/Gutenprint/libexec/rastertoqpdl"', ppd)
        for p in (PAYLOAD / "share/splix/ppd").glob("*.ppd"):
            text = p.read_text()
            self.assertNotIn("pstoqpdl", text, p.name)
            self.assertIn('"application/vnd.cups-raster 0 /Library/Printers/Gutenprint/libexec/rastertoqpdl"', text, p.name)

    def test_hbpl1_network_queue_uses_absolute_filter(self):
        uri = "socket://192.168.1.60"
        self.run_helper("hbpl1-dell-c1660w", "Dell_C1660w", uri)
        args = (self.root / "lpadmin.log").read_text().splitlines()
        self.assertEqual(args[args.index("-v") + 1], uri)
        self.assertEqual(args[args.index("-D") + 1], "Dell C1660w Color Printer - macprinterdrivers.com")
        ppd = Path(args[args.index("-P") + 1]).read_text()
        self.assertIn('"application/vnd.cups-raster 0 /Library/Printers/Gutenprint/libexec/rastertohbpl1"', ppd)

    def test_missing_hbpl1_filter_fails_before_queue_creation(self):
        (self.gp / "libexec/rastertohbpl1").unlink()
        self.run_helper("hbpl1-dell-c1660w", "Dell", "socket://192.168.1.60", success=False)
        self.assertFalse((self.root / "lpadmin.log").exists())

    def test_brother_postscript_queue_needs_no_filter(self):
        self.run_helper("brps-mfc-9120cn", "Brother", "socket://192.168.1.70")
        args = (self.root / "lpadmin.log").read_text().splitlines()
        self.assertEqual(args[args.index("-D") + 1], "Brother MFC-9120CN, BR-Script3 - macprinterdrivers.com")
        for p in (PAYLOAD / "share/brotherps/ppd").glob("*.ppd"):
            self.assertNotIn("*cupsFilter", p.read_text("latin-1"), p.name)

    def test_hplip_queue_uses_absolute_filter(self):
        uri = "usb://HP/DeskJet%201200%20series?serial=target"
        self.env["TEST_DEVICES"] = f"direct usb://HP/DeskJet%201000?serial=other\ndirect {uri}"
        self.run_helper("hplip-deskjet-1200")
        args = (self.root / "lpadmin.log").read_text().splitlines()
        self.assertEqual(args[args.index("-v") + 1], uri)
        for p in (PAYLOAD / "share/hplip/ppd").glob("*.ppd"):
            text = p.read_text("latin-1")
            self.assertIn('"application/vnd.cups-raster 0 /Library/Printers/Gutenprint/libexec/hpcups"', text, p.name)
            # RGBW loses pure black in color mode
            self.assertNotIn("cupsColorSpace 17/", text, p.name)

    def test_missing_hpcups_filter_fails_before_queue_creation(self):
        (self.gp / "libexec/hpcups").unlink()
        self.run_helper("hplip-deskjet-1200", "HP", "usb://HP/DeskJet%201200%20series", success=False)
        self.assertFalse((self.root / "lpadmin.log").exists())

    def test_new_families_never_take_a_device_from_an_existing_driver(self):
        for family, ident in (("brotherps", "brps-hl-5040"), ("hplip", "hplip-lj-p2015")):
            name = {"brotherps": "Brother HL-5040", "hplip": "HP LaserJet P2015"}[family]
            (self.gp / f"share/{family}/ppd/{ident}.ppd").write_text(f'*ModelName: "{name}"\n')
        self.assertEqual(self.run_helper("--match-usb", "usb://Brother/HL-5040?serial=1").strip(), "brother-hl-5040")
        self.assertEqual(self.run_helper("--match-usb", "usb://HP/LaserJet%20P2015?serial=1").strip(), "hp-lj_p2015")

    def test_missing_splix_filter_fails_before_queue_creation(self):
        (self.gp / "libexec/rastertoqpdl").unlink()
        self.run_helper("splix-samsung-ml-1640", "Samsung", "socket://192.168.1.50", success=False)
        self.assertFalse((self.root / "lpadmin.log").exists())

    def test_gutenprint_ppd_drops_custom_options(self):
        self.run_helper("bjc-MP250-series", "Canon", "usb://Canon/MP250")
        args = (self.root / "lpadmin.log").read_text().splitlines()
        ppd = Path(args[args.index("-P") + 1]).read_text()
        self.assertIn("*StpCDXAdjustment 0/0 mm", ppd)
        self.assertNotIn("CustomStp", ppd)  # macOS 27 Printer Features OK breaks on these (#1)

    def test_ppd_numbers_ignore_comma_decimal_locale(self):
        self.env["LC_ALL"] = "de_DE.UTF-8"
        self.run_helper("bjc-MP250-series", "Canon", "usb://Canon/MP250")
        args = (self.root / "lpadmin.log").read_text().splitlines()
        ppd = Path(args[args.index("-P") + 1]).read_text()
        self.assertIn("PageSize[612.000 792.000]", ppd)

    def test_postinstall_refreshes_comma_decimal_queues(self):
        src = (ROOT / "scripts/postinstall").read_text()
        step2 = src[src.index("# ---- 2)"):src.index("# ---- 3)")]
        cups = self.root / "cups"
        (cups / "ppd").mkdir(parents=True)
        step2 = step2.replace("/etc/cups", str(cups))
        (cups / "printers.conf").write_text("".join(
            f"<Printer {q}>\nDeviceURI usb://Canon/{q}\n</Printer>\n" for q in ("Bad", "Good")))
        for q, n in (("Bad", "612,000"), ("Good", "612.000")):
            (cups / f"ppd/{q}.ppd").write_text(
                f'*StpDriverName: "bjc-MP250-series"\n*cupsFilter: "application/vnd.cups-raster 100 {self.gp}/libexec/rastertogutenprint.5.3"\n'
                f'*PageSize Letter/Letter: "<</PageSize[{n} 792.000]>>setpagedevice"\n')
        subprocess.run(["/bin/sh", "-c", f'GP="{self.gp}"; log() {{ echo "$*"; }}\n{step2}'],
                       env=self.env, check=True, capture_output=True)
        args = (self.root / "lpadmin.log").read_text().splitlines()
        self.assertEqual(args[args.index("-p") + 1], "Bad")  # Good is left alone

    def run_relocated_postinstall(self, fs, *, owner="0", mode="755"):
        (fs / "Library/Printers/Gutenprint/bin").mkdir(parents=True, exist_ok=True)
        (fs / "Library/Printers/Gutenprint/libexec").mkdir(parents=True, exist_ok=True)
        self.script(fs / "Library/Printers/Gutenprint/bin/gutenprint-add", "exit 0")
        self.script(fs / "Library/Printers/Gutenprint/libexec/cups-genppd.5.3", "exit 0")
        (fs / "Library/Extensions/BJUSBLoad.kext/Contents").mkdir(parents=True, exist_ok=True)
        (fs / "Library/Extensions/BJUSBLoad.kext/Contents/Info.plist").write_text("kext")
        (fs / "Library/Printers/Canon/BJPrinter").mkdir(parents=True, exist_ok=True)
        (fs / "Library/Printers/Canon/BJPrinter/driver").write_text("canon")
        (fs / "Library/Printers/PPDs/Contents/Resources").mkdir(parents=True, exist_ok=True)
        (fs / "Library/Printers/PPDs/Contents/Resources/CanonIJTest.ppd.gz").write_text("ppd")
        (fs / "Users/Shared").mkdir(parents=True, exist_ok=True)
        (fs / "etc/cups/ppd").mkdir(parents=True, exist_ok=True)
        (fs / "usr/local/bin").mkdir(parents=True, exist_ok=True)

        src = (ROOT / "scripts/postinstall").read_text()
        for prefix in ("/Library/", "/Users/", "/usr/local/bin", "/Applications/", "/etc/cups"):
            src = src.replace(prefix, f"{fs}{prefix}")
        patched = fs / "postinstall"
        patched.write_text(src)
        patched.chmod(0o755)

        stub_bin = fs / "stub-bin"
        stub_bin.mkdir(exist_ok=True)
        for cmd in ("chown", "chmod", "kmutil", "launchctl", "pkgutil", "lpinfo", "lpadmin"):
            self.script(stub_bin / cmd, "exit 0")
        self.script(stub_bin / "install", 'for arg in "$@"; do last="$arg"; done\nmkdir -p "$last"')
        self.script(stub_bin / "stat", '''
case "$2" in
  %u) printf '%s\\n' "$TEST_STAT_OWNER" ;;
  %Lp|%a) printf '%s\\n' "$TEST_STAT_MODE" ;;
  *) exit 1 ;;
esac
''')
        env = dict(os.environ,
                   PATH=f"{stub_bin}:/usr/bin:/bin:/usr/sbin:/sbin",
                   TEST_STAT_OWNER=owner,
                   TEST_STAT_MODE=mode)
        return subprocess.run(["/bin/sh", str(patched)], env=env, capture_output=True, text=True)

    def test_postinstall_ignores_shared_backup_symlink(self):
        fs = self.root / "fs-shared-symlink"
        canary = self.root / "canary-shared"
        canary.mkdir()
        (fs / "Users/Shared").mkdir(parents=True)
        (fs / "Users/Shared/printer-driver-backup").symlink_to(canary)

        result = self.run_relocated_postinstall(fs)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in ("BJUSBLoad.kext", "Canon", "CanonIJTest.ppd.gz"):
            self.assertFalse((canary / name).exists(), f"{name} leaked into symlink target")

        backup_root = fs / "Library/Printers/printer-driver-backup"
        self.assertTrue(backup_root.is_dir())
        subdirs = [p for p in backup_root.iterdir() if p.is_dir()]
        self.assertEqual(len(subdirs), 1)
        for name in ("BJUSBLoad.kext", "Canon", "CanonIJTest.ppd.gz"):
            self.assertTrue((subdirs[0] / name).exists(), f"{name} missing from backup subdir")

    def test_postinstall_refuses_symlink_at_backup_path(self):
        fs = self.root / "fs-backup-symlink"
        canary = self.root / "canary-backup"
        canary.mkdir()
        (fs / "Library/Printers").mkdir(parents=True)
        (fs / "Library/Printers/printer-driver-backup").symlink_to(canary)

        result = self.run_relocated_postinstall(fs)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(list(canary.iterdir()), [])
        self.assertTrue((fs / "Library/Extensions/BJUSBLoad.kext").exists())
        self.assertTrue((fs / "Library/Printers/Canon/BJPrinter").exists())
        self.assertTrue((fs / "Library/Printers/PPDs/Contents/Resources/CanonIJTest.ppd.gz").exists())

    def test_postinstall_refuses_non_root_or_world_writable_backup_dir(self):
        for label, owner, mode in (("non-root", "501", "755"), ("world-writable", "0", "777")):
            with self.subTest(case=label):
                fs = self.root / f"fs-{label}"
                backup_root = fs / "Library/Printers/printer-driver-backup"
                backup_root.mkdir(parents=True)

                result = self.run_relocated_postinstall(fs, owner=owner, mode=mode)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(list(backup_root.iterdir()), [])
                self.assertTrue((fs / "Library/Extensions/BJUSBLoad.kext").exists())
                self.assertTrue((fs / "Library/Printers/Canon/BJPrinter").exists())
                self.assertTrue((fs / "Library/Printers/PPDs/Contents/Resources/CanonIJTest.ppd.gz").exists())

    def test_postinstall_preserves_existing_backups_on_upgrade(self):
        fs = self.root / "fs-upgrade"
        backup_root = fs / "Library/Printers/printer-driver-backup"
        prior = backup_root / "Canon/prior.txt"
        prior.parent.mkdir(parents=True)
        prior.write_text("previous backup")

        result = self.run_relocated_postinstall(fs)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(prior.read_text(), "previous backup")
        subdirs = [p for p in backup_root.iterdir() if p.is_dir() and p.name != "Canon"]
        self.assertEqual(len(subdirs), 1)
        for name in ("BJUSBLoad.kext", "Canon", "CanonIJTest.ppd.gz"):
            self.assertTrue((subdirs[0] / name).exists(), f"{name} missing from upgrade backup subdir")

    def test_postinstall_step3_scopes_and_caches_lpinfo(self):
        src = (ROOT / "scripts/postinstall").read_text()
        step3 = src[src.index("# ---- 3)"):src.index('[ "$NEED_REBOOT"')]
        lpinfo_log = self.root / "lpinfo.log"

        self.env["TEST_DEVICES"] = (
            "direct usb://Brother/HL-1210W%20series?serial=one\n"
            "direct usb://Canon/MP250%20series?serial=two"
        )
        res = subprocess.run(
            ["/bin/sh", "-c", f'set -u; GP="{self.gp}"; log() {{ echo "$*"; }}\n{step3}\nexit 0'],
            env=self.env, check=True, capture_output=True, text=True,
        )
        self.assertEqual(lpinfo_log.read_text().splitlines(), ["--include-schemes usb -v"])
        self.assertIn("queue 'Brother_HL_1210W_series' created", res.stdout)
        self.assertIn("queue 'Canon_MP250_series' created", res.stdout)
        self.assertNotIn("no USB printer connected", res.stdout)

        lpinfo_log.unlink()
        self.env["TEST_DEVICES"] = ""
        res = subprocess.run(
            ["/bin/sh", "-c", f'set -u; GP="{self.gp}"; log() {{ echo "$*"; }}\n{step3}\nexit 0'],
            env=self.env, check=True, capture_output=True, text=True,
        )
        self.assertEqual(lpinfo_log.read_text().splitlines(), ["--include-schemes usb -v"])
        self.assertIn("no USB printer connected", res.stdout)

    def install_all(self):
        ppds = self.root / "ppds"
        ppds.mkdir(exist_ok=True)
        output = self.run_helper("--install-all-ppds")
        return ppds, output

    def test_install_all_ppds_lists_every_model_for_add_printer(self):
        ppds = self.root / "ppds"
        ppds.mkdir()
        (ppds / "Gutenprint-retired-model.ppd").write_text("old")  # from an older version: can't print
        (ppds / "Gutenprint-retired-model2.ppd.gz").write_text("old")
        (ppds / "HP LaserJet.gz").write_text("vendor")  # not ours
        ppds, output = self.install_all()
        names = {p.name for p in ppds.iterdir()}
        shipped = {f"Gutenprint-{p.stem}.ppd.gz" for d in ("brlaser", "splix", "foo2zjs", "hbpl1", "brotherps", "hplip")
                   for p in (self.gp / "share" / d / "ppd").glob("*.ppd")}
        expected = shipped | {"Gutenprint-bjc-MP250-series.ppd.gz", "Gutenprint-hp-lj_p2015.ppd.gz", "HP LaserJet.gz"}
        self.assertEqual(names, expected)  # no dye-sub that can't print, no stale files
        self.assertIn(f"{len(expected) - 1} PPDs installed", output)
        ppd = gzip.decompress((ppds / "Gutenprint-bjc-MP250-series.ppd.gz").read_bytes()).decode()
        self.assertNotIn("CustomStp", ppd)
        self.assertIn(f"{self.gp}/libexec/rastertogutenprint.5.3", ppd)
        self.assertIn(f"{self.gp}/libexec/commandtocanon", ppd)
        self.assertIn('"bjc-MP250-series - CUPS+Gutenprint v5.3.5"', ppd)  # the filter checks this name
        brl = gzip.decompress((ppds / f"Gutenprint-{MODEL}.ppd.gz").read_bytes()).decode()
        self.assertEqual(brl, (self.gp / f"share/brlaser/ppd/{MODEL}.ppd").read_text())

    def test_install_all_ppds_scopes_fix_to_gutenprint_only(self):
        bundled = self.gp / f"share/brlaser/ppd/{MODEL}.ppd"
        sentinel = '*CustomStpSentinel True: "pop"\n'
        bundled.write_text(bundled.read_text() + sentinel)
        ppds, _ = self.install_all()
        gp_ppd = gzip.decompress((ppds / "Gutenprint-bjc-MP250-series.ppd.gz").read_bytes()).decode()
        self.assertNotIn("CustomStp", gp_ppd)
        brl_ppd = gzip.decompress((ppds / f"Gutenprint-{MODEL}.ppd.gz").read_bytes()).decode()
        self.assertIn(sentinel, brl_ppd)

    def test_install_all_ppds_uses_parallel_xargs_and_fallback_jobs(self):
        real_xargs = shutil.which("xargs")
        xargs_log = self.root / "xargs.log"
        self.script(self.bin / "xargs", f'printf "%s\\n" "$*" >> "{xargs_log}"\nexec "{real_xargs}" "$@"')
        for label, sysctl_body, nproc_body, expected_p in [
            ("sysctl", "echo 8", "exit 1", "8"),
            ("nproc", "exit 1", "echo 6", "6"),
            ("both-fail", "exit 1", "exit 1", "4"),
            ("invalid-zero", "echo 0", "echo 6", "4"),
            ("invalid-text", "echo nope", "echo 6", "4"),
            ("empty", "printf ''", "echo 6", "4"),
        ]:
            with self.subTest(case=label):
                xargs_log.unlink(missing_ok=True)
                self.script(self.bin / "sysctl", sysctl_body)
                self.script(self.bin / "nproc", nproc_body)
                self.install_all()
                lines = xargs_log.read_text().splitlines()
                gzip_calls = [line for line in lines if "gzip -n" in line]
                self.assertEqual(gzip_calls, [f"-0 -P {expected_p} -n 32 gzip -n"])

    def test_install_all_ppds_sets_0644_and_deterministic_gzip_headers(self):
        ppds, _ = self.install_all()
        installed = list(ppds.glob("Gutenprint-*.ppd.gz"))
        self.assertGreater(len(installed), 0)
        for p in installed:
            self.assertEqual(p.stat().st_mode & 0o777, 0o644, p.name)
            raw = p.read_bytes()
            self.assertEqual(raw[:2], b"\x1f\x8b", p.name)
            self.assertEqual(raw[3] & 0x08, 0, f"{p.name} should omit FNAME header")
            self.assertEqual(raw[4:8], b"\x00\x00\x00\x00", f"{p.name} should zero MTIME header")

    def test_install_all_ppds_preserves_existing_ppds_on_failure(self):
        ppds = self.root / "ppds"
        ppds.mkdir()
        existing = ppds / "Gutenprint-existing.ppd.gz"
        existing.write_bytes(b"keep-me")

        with self.subTest(failure="gzip"):
            self.script(self.bin / "gzip", "exit 1")
            output = self.run_helper("--install-all-ppds", success=False)
            self.assertIn("PPD preparation failed", output)
            self.assertEqual(existing.read_bytes(), b"keep-me")
            (self.bin / "gzip").unlink()

        with self.subTest(failure="perl-fix"):
            self.script(self.bin / "perl", "exit 1")
            output = self.run_helper("--install-all-ppds", success=False)
            self.assertIn("PPD preparation failed", output)
            self.assertEqual(existing.read_bytes(), b"keep-me")
            (self.bin / "perl").unlink()

        with self.subTest(failure="empty-staging"):
            self.script(self.gp / "libexec/cups-genppd.5.3", "exit 0")
            for d in ("brlaser", "splix", "foo2zjs", "hbpl1", "brotherps", "hplip"):
                for p in (self.gp / "share" / d / "ppd").glob("*.ppd"):
                    p.unlink()
            output = self.run_helper("--install-all-ppds", success=False)
            self.assertIn("no PPDs generated", output)
            self.assertEqual(existing.read_bytes(), b"keep-me")

    def test_install_all_ppds_handles_spaces_in_paths(self):
        spaced_tmp = self.root / "tmp with spaces"
        spaced_tmp.mkdir()
        self.env["TMPDIR"] = str(spaced_tmp)
        ppds, output = self.install_all()
        self.assertTrue((ppds / "Gutenprint-bjc-MP250-series.ppd.gz").exists())
        self.assertTrue((ppds / f"Gutenprint-{MODEL}.ppd.gz").exists())
        self.assertIn("PPDs installed", output)

    def test_single_install_replaces_the_bulk_copy(self):
        ppds, _ = self.install_all()
        self.run_helper(MODEL, "Brother", "socket://192.168.1.50")
        self.assertTrue((ppds / f"Gutenprint-{MODEL}.ppd").exists())
        self.assertFalse((ppds / f"Gutenprint-{MODEL}.ppd.gz").exists())  # one entry in Select Software

    def test_install_all_ppds_needs_root(self):
        self.script(self.bin / "id", "echo 501")
        self.run_helper("--install-all-ppds", success=False)
        self.assertFalse((self.root / "ppds").exists())

    def test_queue_failure_is_reported(self):
        self.env["TEST_FAIL"] = "1"
        output = self.run_helper(MODEL, "Brother", "socket://192.168.1.50", success=False)
        self.assertNotIn("queue created", output)

    def test_missing_filter_fails_before_queue_creation(self):
        (self.gp / "libexec/rastertobrlaser").unlink()
        self.run_helper(MODEL, "Brother", "socket://192.168.1.50", success=False)
        self.assertFalse((self.root / "lpadmin.log").exists())

    def test_unknown_and_invalid_ids_do_not_install(self):
        for model in ("brlaser-unknown", "splix-unknown", "../../bad", "brlaser-../../bad", "splix-../../bad"):
            with self.subTest(model=model):
                self.run_helper(model, success=False)
        self.assertFalse((self.root / "ppds").exists())

    def test_backend_only_dyesubs_are_hidden_and_refused(self):
        self.assertNotIn("mitsubishi-d70dw", self.run_helper("--list"))
        self.assertEqual(self.run_helper("--match-usb", "usb://Mitsubishi/CP-D70DW?serial=1"), "")
        self.assertIn("not supported yet", self.run_helper("mitsubishi-d70dw", "Q", "usb://Mitsubishi/CP-D70DW", success=False))
        self.assertFalse((self.root / "lpadmin.log").exists())
        catalog = {m["id"] for m in json.loads((ROOT / "docs/models.json").read_text())}
        self.assertFalse(catalog & set((PAYLOAD / "share/dyesub-backend-only.txt").read_text().split()))

    def test_website_catalog_and_ppd_agree(self):
        models = json.loads((ROOT / "docs/models.json").read_text())
        self.assertEqual([m["name"] for m in models if m["id"] == MODEL], ["Brother HL-1210W series"])
        self.assertIn(MODEL, (ROOT / "docs/brother/hl-1210w-series/index.html").read_text())
        ppds = sorted(p.stem for p in (PAYLOAD / "share/brlaser/ppd").glob("*.ppd"))
        self.assertEqual(sorted(m["id"] for m in models if m["id"].startswith("brlaser-")), ppds)
        splix = {p.stem: re.search(r'\*ShortNickName: "(.*)"', p.read_text()).group(1)
                 for p in (PAYLOAD / "share/splix/ppd").glob("*.ppd")}
        self.assertEqual({m["id"]: m["name"] for m in models if m["id"].startswith("splix-")}, splix)
        self.assertIn("splix-samsung-ml-1640", (ROOT / "docs/samsung/ml-1640/index.html").read_text())
        foo2 = {p.stem: re.search(r'\*ModelName: "(.*)"', p.read_text()).group(1)
                for p in (PAYLOAD / "share/foo2zjs/ppd").glob("*.ppd")}
        self.assertEqual({m["id"]: m["name"] for m in models if m["id"].startswith("foo2-")}, foo2)
        self.assertIn("foo2-hp-laserjet-p1006", (ROOT / "docs/hp/laserjet-p1006/index.html").read_text())
        hbpl1 = {p.stem: re.search(r'\*ModelName: "(.*)"', p.read_text()).group(1)
                 for p in (PAYLOAD / "share/hbpl1/ppd").glob("*.ppd")}
        self.assertEqual({m["id"]: m["name"] for m in models if m["id"].startswith("hbpl1-")}, hbpl1)
        for family, prefix in (("brotherps", "brps-"), ("hplip", "hplip-")):
            shipped = {p.stem: re.search(r'\*ModelName: "(.*)"', p.read_text("latin-1")).group(1)
                       for p in (PAYLOAD / f"share/{family}/ppd").glob("*.ppd")}
            self.assertEqual({m["id"]: m["name"] for m in models if m["id"].startswith(prefix)}, shipped)
        self.assertIn("brps-mfc-9120cn", (ROOT / "docs/brother/mfc-9120cn/index.html").read_text())
        self.assertIn("hplip-deskjet-1200", (ROOT / "docs/hp/deskjet-1200-series/index.html").read_text())
        # brand aliases must not move pages that are already published
        listed = (ROOT / "docs/supported-printers.txt").read_text()
        for rel in ("minolta/pagepro-6", "konica-minolta/magicolor-1600w"):
            self.assertIn(f"/{rel}/\n", listed)
            self.assertTrue((ROOT / "docs" / rel / "index.html").is_file())
        self.assertFalse(any("unreleased" in m for m in models))

    def test_foo2_firmware_models_name_a_shipped_file(self):
        named = {}
        for p in (PAYLOAD / "share/foo2zjs/ppd").glob("*.ppd"):
            m = re.search(r'^\*foo2Firmware: "(.*)"', p.read_text(), re.M)
            if m:
                named[p.stem] = m.group(1)
                self.assertTrue((PAYLOAD / "share/foo2zjs/firmware" / m.group(1)).stat().st_size > 100000)
        self.assertEqual(named["foo2-hp-laserjet-p1007"], "sihpP1005.dl")
        self.assertEqual(named["foo2-hp-laserjet-p1008"], "sihpP1006.dl")
        self.assertEqual(len(named), 10)

    def run_filter_against_backend(self, device_ids, loader_wait=None):
        """Run the P1006 filter with a fake USB backend on the CUPS side channel (fd 4).
        device_ids: what GET_DEVICE_ID answers, in order; the last one repeats."""
        ppd = PAYLOAD / "share/foo2zjs/ppd/foo2-hp-laserjet-p1006.ppd"
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            pdf = subprocess.run(["/usr/libexec/cups/filter/cgtexttopdf", "1", "u", "t", "1", ""], input=b"x\n",
                                 capture_output=True).stdout
            (d / "t.pdf").write_bytes(pdf)
            env = {**os.environ, "PPD": str(ppd), "FOO2_FIRMWARE_DIR": str(PAYLOAD / "share/foo2zjs/firmware") + "/"}
            if loader_wait is not None:
                env["FOO2_LOADER_WAIT"] = str(loader_wait)
            ras = subprocess.run(["/usr/libexec/cups/filter/cgpdftoraster", "1", "u", "t", "1", "PageSize=A4", str(d / "t.pdf")],
                                 env=env, capture_output=True).stdout
            (d / "t.ras").write_bytes(ras)
            ours, theirs = socket.socketpair()
            requests, answers = [], list(device_ids)

            def backend():
                while True:
                    try:
                        head = ours.recv(4)
                    except OSError:
                        return
                    if len(head) < 4:
                        return
                    requests.append(head[0])
                    if head[0] == 4:  # CUPS_SC_CMD_GET_DEVICE_ID
                        reply = (answers.pop(0) if len(answers) > 1 else answers[0]).encode()
                    else:
                        reply = b""
                    ours.send(bytes([head[0], 1, len(reply) >> 8, len(reply) & 255]) + reply)  # 1 = status OK

            threading.Thread(target=backend, daemon=True).start()
            # the side channel is fd 4; a shell puts it there after subprocess has set up its own pipes
            run = subprocess.run(["sh", "-c", f'exec "$0" "$@" 4<&{theirs.fileno()}', str(PAYLOAD / "libexec/rastertofoo-foo2xqx"),
                                  "1", "u", "t", "1", "", str(d / "t.ras")],
                                 env=env, capture_output=True, pass_fds=(theirs.fileno(),), timeout=60)
            ours.close()
            theirs.close()
            return run, requests

    def test_foo2_sends_no_firmware_when_the_printer_has_it(self):
        run, requests = self.run_filter_against_backend(["MFG:HP;MDL:P1006;FWVER:20071220;"])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(requests, [4])
        self.assertTrue(run.stdout.startswith(b"\033%-12345X@PJL JOB"))

    def test_foo2_sends_firmware_before_the_job_after_power_on(self):
        firmware = (PAYLOAD / "share/foo2zjs/firmware/sihpP1006.dl").read_bytes()
        run, requests = self.run_filter_against_backend(["MFG:HP;MDL:P1006;", "MFG:HP;MDL:P1006;FWVER:20071220;"], loader_wait=0)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(requests, [4, 4])  # ask, confirm
        self.assertTrue(run.stdout.startswith(firmware))
        self.assertTrue(run.stdout[len(firmware):].startswith(b"\033%-12345X@PJL JOB"))

    def test_foo2_waits_for_the_loader_instead_of_sending_firmware_twice(self):
        run, requests = self.run_filter_against_backend(
            ["MFG:HP;MDL:P1006;", "MFG:HP;MDL:P1006;", "MFG:HP;MDL:P1006;FWVER:20071220;"])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(requests, [4, 4, 4])
        self.assertTrue(run.stdout.startswith(b"\033%-12345X@PJL JOB"))

    def test_foo2_firmware_loader_uploads_only_when_fwver_missing(self):
        import plistlib
        plist = plistlib.loads((ROOT / "pkgroot/Library/LaunchDaemons/com.macprinterdrivers.foo2-firmware.plist").read_bytes())
        self.assertEqual(plist["Label"], "com.macprinterdrivers.foo2-firmware")
        self.assertEqual(plist["AssociatedBundleIdentifiers"], ["com.macprinterdrivers.airprint"])
        matches = plist["LaunchEvents"]["com.apple.iokit.matching"]
        self.assertEqual(len(matches), 10)
        # with any other key launchd starts the loader but never hands it the event, so nothing is sent
        for name, match in matches.items():
            self.assertIs(match.get("IOMatchLaunchStream"), True, name)
            self.assertNotIn("IOMatchStream", match, name)
        self.assertEqual(matches["HP_LaserJet_1020"]["idVendor"], 0x03f0)
        self.assertEqual(matches["HP_LaserJet_1020"]["idProduct"], 0x2b17)

        uploads = self.root / "uploads.log"
        fake_usb = self.bin / "fake-usb"
        self.script(fake_usb, f'''
if [ "$#" -eq 0 ]; then
  fw=; [ -f "{uploads}" ] && fw='FWVER:20050309;'
  printf 'direct usb://Hewlett-Packard/HP%%20LaserJet%%201020?serial=ABC "HP LaserJet 1020" "HP LaserJet 1020" "MFG:Hewlett-Packard;MDL:HP LaserJet 1020;CMD:ACL;CLS:PRINTER;DES:HP LaserJet 1020;%s" ""\\n' "$fw"
  printf 'direct usb://Hewlett-Packard/HP%%20LaserJet%%20P1006?serial=DEF "HP LaserJet P1006" "HP LaserJet P1006" "MFG:Hewlett-Packard;MDL:HP LaserJet P1006;FWVER:20071220;" ""\\n'
  printf 'direct usb://Brother/HL-1210W?serial=GHI "Brother HL-1210W" "Brother HL-1210W" "MFG:Brother;MDL:HL-1210W;" ""\\n'
else
  printf '%s|%s\\n' "$DEVICE_URI" "$6" >> "{uploads}"
fi
''')
        env = {**os.environ, "FOO2_USB_BACKEND": str(fake_usb),
               "FOO2_FIRMWARE_DIR": str(PAYLOAD / "share/foo2zjs/firmware") + "/", "FOO2_CHECK_SECONDS": "0"}
        run = subprocess.run([str(PAYLOAD / "libexec/foo2-firmware-loader"), "--once"],
                             env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("firmware is running", run.stderr)
        lines = uploads.read_text().splitlines()
        self.assertEqual(lines, [f'usb://Hewlett-Packard/HP%20LaserJet%201020?serial=ABC|{PAYLOAD / "share/foo2zjs/firmware/sihp1020.dl"}'])

    def run_loader_against_silent_printer(self, upload):
        """A 1018 that never reports FWVER; upload is what the backend does when sent the file."""
        uploads = self.root / "uploads.log"
        fake_usb = self.bin / "fake-usb"
        self.script(fake_usb, f'''
if [ "$#" -eq 0 ]; then
  printf 'direct usb://Hewlett-Packard/HP%%20LaserJet%%201018?serial=ABC "HP LaserJet 1018" "HP LaserJet 1018" "MFG:Hewlett-Packard;MDL:HP LaserJet 1018;" ""\\n'
else
  echo sent >> "{uploads}"
  {upload}
fi
''')
        env = {**os.environ, "FOO2_USB_BACKEND": str(fake_usb), "FOO2_CHECK_SECONDS": "0", "FOO2_UPLOAD_TIMEOUT": "1",
               "FOO2_FIRMWARE_DIR": str(PAYLOAD / "share/foo2zjs/firmware") + "/"}
        run = subprocess.run([str(PAYLOAD / "libexec/foo2-firmware-loader"), "--once"],
                             env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stderr, uploads.read_text().splitlines()

    def test_foo2_firmware_loader_retries_once_when_fwver_stays_missing(self):
        log, uploads = self.run_loader_against_silent_printer("exit 0")
        self.assertEqual(len(uploads), 2, log)
        self.assertIn("giving up", log)

    def test_foo2_firmware_loader_stops_a_stuck_upload(self):
        log, uploads = self.run_loader_against_silent_printer("exec sleep 30")
        self.assertEqual(len(uploads), 1, log)
        self.assertIn("timed out", log)

    def test_extra_pcl_models_are_shipped_and_listed(self):
        xml = (PAYLOAD / "share/gutenprint/5.3/xml/printers/pcl.xml").read_text()
        extra = (ROOT / "build/pcl-extra-printers.xml").read_text()
        self.assertIn(extra, xml)
        ids = re.findall(r'driver="([^"]+)"', extra)
        self.assertIn("brother-hl-2170w", ids)
        self.assertIn("hp-lj_pro_m201dw", ids)
        # each id once in the whole pcl family: no clash with an upstream entry
        for i in ids:
            self.assertEqual(xml.count(f'driver="{i}"'), 1, i)
        catalog = {m["id"]: m["name"] for m in json.loads((ROOT / "docs/models.json").read_text())}
        for name, i in re.findall(r'name="([^"]+)" driver="([^"]+)"', extra):
            self.assertEqual(catalog.get(i), name)


if __name__ == "__main__":
    unittest.main()
