"""Unit tests for the guided printer setup wizard backend, postinstall handoff, and UI contract."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / "pkgroot/Library/Printers/Gutenprint"


class PrinterSetupWizardTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.gp = self.root / "driver"
        self.bin = self.root / "commands"
        self.cups = self.root / "cups"
        self.filters = self.root / "cups-filters"
        self.backup = self.root / "backup"
        self.ppds = self.root / "ppds"
        for d in (self.gp / "bin", self.gp / "libexec", self.bin, self.cups / "ppd", self.filters, self.ppds):
            d.mkdir(parents=True)

        for family in ("brlaser", "splix", "foo2zjs", "hbpl1"):
            shutil.copytree(PAYLOAD / "share" / family / "ppd", self.gp / "share" / family / "ppd")
        shutil.copy(PAYLOAD / "share/dyesub-backend-only.txt", self.gp / "share")

        self.gutenprint_add = self.gp / "bin/gutenprint-add"
        self.gutenprint_add.write_text(
            (PAYLOAD / "bin/gutenprint-add").read_text()
            .replace("GP=/Library/Printers/Gutenprint", f'GP="{self.gp}"')
            .replace("PPDDIR=/Library/Printers/PPDs/Contents/Resources", f'PPDDIR="{self.ppds}"')
        )
        self.gutenprint_add.chmod(0o755)

        self.setup = self.gp / "bin/printer-setup"
        self.setup.write_text(
            (PAYLOAD / "bin/printer-setup").read_text()
            .replace("GP=/Library/Printers/Gutenprint", f'GP="{self.gp}"')
            .replace("CUPS_PPDS=/etc/cups/ppd", f'CUPS_PPDS="{self.cups}/ppd"')
            .replace("CUPS_CONF=/etc/cups/printers.conf", f'CUPS_CONF="{self.cups}/printers.conf"')
            .replace("CUPS_FILTER_DIR=/usr/libexec/cups/filter", f'CUPS_FILTER_DIR="{self.filters}"')
            .replace("BACKUP_ROOT=/Library/Printers/printer-driver-backup", f'BACKUP_ROOT="{self.backup}"')
        )
        self.setup.chmod(0o755)

        self.script(self.gp / "libexec/cups-genppd.5.3", '''
if [ "$1" = -M ] && [ "${2:-}" = -v ]; then
  printf '%-20s%s\\n' bjc-MP250-series 'Canon MP250 series' \
    escp2-r300 'Epson Stylus Photo R300' \
    hp-lj_p2015 'HP LaserJet P2015' \
    hp-lj_pro_m201dw 'HP LaserJet Pro M201dw' \
    brother-hl-5040 'Brother HL-5040'
elif [ "$1" = -M ]; then
  printf '%s\\n' bjc-MP250-series escp2-r300 hp-lj_p2015 hp-lj_pro_m201dw brother-hl-5040
elif [ "$3" = bjc-MP250-series ] || [ "$3" = hp-lj_p2015 ] || [ "$3" = escp2-r300 ]; then
  printf '*PPD-Adobe: "4.3"\\n*Manufacturer: "Canon"\\n*ShortNickName: "%s"\\n*cupsFilter: "application/vnd.cups-raster 100 rastertogutenprint.5.3"\\n' "$3" > "$2/stp.ppd"
else
  exit 1
fi
''')
        for f in ("rastertobrlaser", "rastertoqpdl", "rastertohbpl1", "rastertogutenprint.5.3"):
            self.script(self.gp / "libexec" / f, "exit 0")

        self.script(self.bin / "id", 'echo "${TEST_UID:-0}"')
        self.script(self.bin / "lpinfo", 'printf "%s\\n" "$TEST_LPINFO_OUT"')
        self.script(self.bin / "lpadmin", 'printf "%s\\n" "$@" >> "$TEST_LPADMIN_LOG"')
        self.script(self.bin / "lpstat", 'printf "%s\\n" "$TEST_LPSTAT_OUT"')
        self.script(self.bin / "lp", 'printf "%s\\n" "$@" > "$TEST_LP_LOG"')
        self.script(self.bin / "cupsenable", "exit 0")
        self.script(self.bin / "cupsaccept", "exit 0")
        self.script(self.bin / "sysctl", 'printf "{ sec = %s, usec = 0 }\\n" "${TEST_BOOT_TIME:-1000}"')
        self.script(self.bin / "lipo", '''
if [ "$1" = -archs ]; then
  case "$2" in
    *x86_64*|*Intel*) echo "x86_64"; exit 0 ;;
    *arm64*|*rastertobrlaser*|*rastertogutenprint*) echo "arm64"; exit 0 ;;
    *universal*) echo "x86_64 arm64"; exit 0 ;;
  esac
fi
exit 1
''')
        self.env = dict(
            os.environ,
            PATH=f"{self.bin}:/usr/bin:/bin:/usr/sbin:/sbin",
            TEST_LPINFO_OUT="",
            TEST_LPSTAT_OUT="",
            TEST_LPADMIN_LOG=str(self.root / "lpadmin.log"),
            TEST_LP_LOG=str(self.root / "lp.log"),
            TEST_BOOT_TIME="1000",
        )

    def script(self, path, body):
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o755)

    def run_cmd(self, script_path, *args, ok=True, env=None):
        r = subprocess.run([str(script_path), *args], env=env or self.env, capture_output=True, text=True)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        else:
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_match_device_handles_usb_bonjour_and_descriptions(self):
        cases = [
            ("usb://Brother/DCP-1610W%20series?serial=123", "brlaser-dcp-1610w"),
            ("dnssd://Brother%20DCP-1610W%20series._ipp._tcp.local./?uuid=abc", "brlaser-dcp-1610w"),
            ("dnssd://HP%20LaserJet%20P2015%20%5B1A2B3C%5D._pdl-datastream._tcp.local./", "hp-lj_p2015"),
            ("dnssd://Canon%20MP250%20series%20%40%20Office%20Mac._ipps._tcp.local./", "bjc-MP250-series"),
            ("dnssd://Samsung%20ML-1640%20Series%20(A1B2C3)._printer._tcp.local./", "splix-samsung-ml-1640"),
            ("Epson Stylus Photo R300", "escp2-r300"),
            ("socket://192.168.1.50", ""),
        ]
        for target, expected in cases:
            with self.subTest(target=target):
                self.assertEqual(self.run_cmd(self.gutenprint_add, "--match-device", target).strip(), expected)

        # Network URI with fallback description argument
        out = self.run_cmd(self.gutenprint_add, "--match-device", "socket://192.168.1.50", "Brother HL-1210W series")
        self.assertEqual(out.strip(), "brlaser-hl-1210w")

    def test_discover_parses_usb_bonjour_and_ip_devices(self):
        self.env["TEST_LPINFO_OUT"] = "\n".join([
            "network socket",
            "network lpd",
            "network ipp",
            "direct usb://Brother/HL-1210W%20series?serial=123",
            "network dnssd://Brother%20DCP-1610W%20series._ipp._tcp.local./?uuid=xyz",
            "network ipp://192.168.1.77:631/ipp/print",
            "network socket://192.168.1.88",
        ])
        lines = self.run_cmd(self.setup, "discover").splitlines()
        self.assertEqual(len(lines), 4)
        rows = [line.split("\t") for line in lines]
        self.assertEqual(rows[0][0], "usb")
        self.assertEqual(rows[0][1], "Brother HL-1210W series")
        self.assertEqual(rows[0][3], "brlaser-hl-1210w")
        self.assertEqual(rows[1][0], "bonjour")
        self.assertEqual(rows[1][1], "Brother DCP-1610W series")
        self.assertEqual(rows[1][3], "brlaser-dcp-1610w")
        self.assertEqual(rows[2][0], "ipp")
        self.assertEqual(rows[2][2], "ipp://192.168.1.77:631/ipp/print")
        self.assertEqual(rows[3][0], "socket")
        self.assertEqual(rows[3][2], "socket://192.168.1.88")

    def test_audit_detects_x86_64_and_missing_filters_across_vendors(self):
        intel_hp = self.filters / "hp_x86_64_filter"
        intel_brother = self.filters / "brother_Intel_filter"
        intel_epson = self.filters / "epson_x86_64_filter"
        intel_samsung = self.filters / "samsung_x86_64_filter"
        native_filter = self.filters / "native_arm64_filter"
        for p in (intel_hp, intel_brother, intel_epson, intel_samsung, native_filter):
            p.write_text("stub")
            p.chmod(0o755)

        (self.cups / "printers.conf").write_text("\n".join([
            "<Printer Canon_Old>\nDeviceURI usb://Canon/MP250%20series\n</Printer>",
            "<Printer HP_Old>\nDeviceURI socket://192.168.1.10\n</Printer>",
            "<Printer Brother_Old>\nDeviceURI dnssd://Brother%20DCP-1610W%20series._ipp._tcp.local./\n</Printer>",
            "<Printer Epson_Old>\nDeviceURI usb://EPSON/Stylus%20Photo%20R300\n</Printer>",
            "<Printer Samsung_Old>\nDeviceURI usb://Samsung/ML-1640%20Series\n</Printer>",
            "<Printer Good_Native>\nDeviceURI usb://Brother/HL-1210W%20series\n</Printer>",
        ]) + "\n")

        (self.cups / "ppd/Canon_Old.ppd").write_text(
            '*Manufacturer: "Canon"\n*ModelName: "Canon MP250 series"\n'
            '*cupsFilter: "application/vnd.cups-raster 100 /Library/Printers/Canon/BJPrinter/Filters/Raster2CanonIJ/Raster2CanonIJ"\n'
        )
        (self.cups / "ppd/HP_Old.ppd").write_text(
            f'*Manufacturer: "HP"\n*ModelName: "HP LaserJet P2015"\n*cupsFilter: "application/vnd.cups-raster 0 {intel_hp}"\n'
        )
        (self.cups / "ppd/Brother_Old.ppd").write_text(
            f'*Manufacturer: "Brother"\n*ShortNickName: "Brother DCP-1610W series"\n*cupsFilter: "application/vnd.cups-raster 0 {intel_brother}"\n'
        )
        (self.cups / "ppd/Epson_Old.ppd").write_text(
            f'*Manufacturer: "Epson"\n*ModelName: "Epson Stylus Photo R300"\n*cupsFilter: "application/vnd.cups-raster 0 /nonexistent/epson_filter"\n'
        )
        (self.cups / "ppd/Samsung_Old.ppd").write_text(
            f'*Manufacturer: "Samsung"\n*ModelName: "Samsung ML-1640 Series"\n*cupsFilter: "application/vnd.cups-raster 0 {intel_samsung}"\n'
        )
        (self.cups / "ppd/Good_Native.ppd").write_text(
            f'*Manufacturer: "Brother"\n*ModelName: "Brother HL-1210W series"\n*cupsFilter: "application/vnd.cups-raster 0 {native_filter}"\n'
        )

        lines = self.run_cmd(self.setup, "audit").splitlines()
        by_queue = {line.split("\t")[0]: line.split("\t") for line in lines}
        self.assertEqual(set(by_queue.keys()), {"Canon_Old", "HP_Old", "Brother_Old", "Epson_Old", "Samsung_Old"})
        self.assertEqual(by_queue["Canon_Old"][2], "Canon")
        self.assertEqual(by_queue["Canon_Old"][4], "x86_64_only")
        self.assertEqual(by_queue["Canon_Old"][6], "bjc-MP250-series")
        self.assertEqual(by_queue["HP_Old"][2], "HP")
        self.assertEqual(by_queue["HP_Old"][4], "x86_64_only")
        self.assertEqual(by_queue["HP_Old"][6], "hp-lj_p2015")
        self.assertEqual(by_queue["Brother_Old"][2], "Brother")
        self.assertEqual(by_queue["Brother_Old"][6], "brlaser-dcp-1610w")
        self.assertEqual(by_queue["Epson_Old"][2], "Epson")
        self.assertEqual(by_queue["Epson_Old"][4], "missing")
        self.assertEqual(by_queue["Epson_Old"][6], "escp2-r300")
        self.assertEqual(by_queue["Samsung_Old"][2], "Samsung")
        self.assertEqual(by_queue["Samsung_Old"][6], "splix-samsung-ml-1640")

    def test_status_clears_reboot_banner_after_boot_time_advances(self):
        status_file = self.gp / "install-status"
        status_file.write_text(
            "NEED_REBOOT=1\nBOOT_TIME=1000\nCREATED_QUEUES=Brother_HL\nUNMATCHED_USB=Unknown Printer\nLEGACY_QUEUES=HP_Old\n"
        )
        # Same boot: reboot banner stays active
        out = dict(line.split("=", 1) for line in self.run_cmd(self.setup, "status").splitlines())
        self.assertEqual(out["need_reboot"], "1")
        self.assertEqual(out["created_queues"], "Brother_HL")
        self.assertEqual(out["unmatched_usb"], "Unknown Printer")
        self.assertEqual(out["legacy_queues"], "HP_Old")

        # After reboot (higher kern.boottime): reboot banner clears automatically
        env_rebooted = {**self.env, "TEST_BOOT_TIME": "2500"}
        out2 = dict(line.split("=", 1) for line in self.run_cmd(self.setup, "status", env=env_rebooted).splitlines())
        self.assertEqual(out2["need_reboot"], "0")

    def test_add_replace_remove_and_test_page(self):
        # Add manual IP printer
        self.run_cmd(self.setup, "add", "brlaser-dcp-1610w", "Office Brother!", "socket://192.168.1.50")
        lpadmin_args = (self.root / "lpadmin.log").read_text().splitlines()
        self.assertIn("Office_Brother", lpadmin_args)
        self.assertIn("socket://192.168.1.50", lpadmin_args)

        # Replace existing legacy queue in place (preserves URI, backs up old PPD)
        (self.cups / "printers.conf").write_text("<Printer HP_Old>\nDeviceURI lpd://192.168.1.20/PASSTHRU\n</Printer>\n")
        (self.cups / "ppd/HP_Old.ppd").write_text('*ModelName: "HP LaserJet P2015"\n')
        (self.root / "lpadmin.log").unlink()
        self.run_cmd(self.setup, "replace", "HP_Old", "hp-lj_p2015")
        lpadmin_args = (self.root / "lpadmin.log").read_text().splitlines()
        self.assertEqual(lpadmin_args[lpadmin_args.index("-p") + 1], "HP_Old")
        self.assertEqual(lpadmin_args[lpadmin_args.index("-v") + 1], "lpd://192.168.1.20/PASSTHRU")
        backups = list(self.backup.glob("queue-backup-*/HP_Old.ppd"))
        self.assertEqual(len(backups), 1)

        # Remove queue
        (self.root / "lpadmin.log").unlink()
        self.run_cmd(self.setup, "remove", "HP_Old")
        self.assertEqual((self.root / "lpadmin.log").read_text().splitlines(), ["-x", "HP_Old"])

        # Print test page (does not require root)
        env_user = {**self.env, "TEST_UID": "501"}
        self.run_cmd(self.setup, "test-page", "Office_Brother", env=env_user)
        lp_args = (self.root / "lp.log").read_text().splitlines()
        self.assertIn("-d", lp_args)
        self.assertIn("Office_Brother", lp_args)

    def test_postinstall_writes_status_and_respects_headless_vs_gui(self):
        def run_postinstall(console_user, cli_install="", has_kext=True):
            fs = self.root / f"fs-{console_user or 'none'}-{cli_install or 'gui'}"
            (fs / "Library/Printers/Gutenprint/bin").mkdir(parents=True)
            (fs / "Library/Printers/Gutenprint/libexec").mkdir(parents=True)
            (fs / "Applications/Mac Printer Drivers AirPrint.app").mkdir(parents=True)
            (fs / "etc/cups/ppd").mkdir(parents=True)
            (fs / "usr/local/bin").mkdir(parents=True)
            if has_kext:
                (fs / "Library/Extensions/BJUSBLoad.kext/Contents").mkdir(parents=True)
                (fs / "Library/Extensions/BJUSBLoad.kext/Contents/Info.plist").write_text("kext")
            self.script(fs / "Library/Printers/Gutenprint/bin/gutenprint-add", "exit 0")
            self.script(fs / "Library/Printers/Gutenprint/bin/printer-setup", 'if [ "$1" = audit ]; then printf "HP_Old\\tHP\\tHP\\tsocket://1.2.3.4\\tx86_64_only\\t/f\\thp-lj_p2015\\tHP\\n"; fi')
            self.script(fs / "Library/Printers/Gutenprint/libexec/cups-genppd.5.3", "exit 0")

            src = (ROOT / "scripts/postinstall").read_text()
            for prefix in ("/Library/", "/Users/", "/usr/local/bin", "/Applications/", "/etc/cups"):
                src = src.replace(prefix, f"{fs}{prefix}")
            patched = fs / "postinstall"
            patched.write_text(src)
            patched.chmod(0o755)

            stub = fs / "stub"
            stub.mkdir()
            launch_log = fs / "launchctl.log"
            for cmd in ("chown", "chmod", "kmutil", "pkgutil", "lpinfo", "lpadmin"):
                self.script(stub / cmd, "exit 0")
            self.script(stub / "launchctl", f'printf "%s\\n" "$*" >> "{launch_log}"')
            self.script(stub / "install", 'for arg in "$@"; do last="$arg"; done\nmkdir -p "$last"')
            self.script(stub / "id", 'if [ "$1" = -u ] && [ "$2" = "alice" ]; then echo 501; else echo 0; fi')
            self.script(stub / "sysctl", 'echo "{ sec = 4242, usec = 0 }"')
            self.script(stub / "stat", f'''
case "$2" in
  %u) echo 0 ;;
  %Lp|%a) echo 755 ;;
  %Su) printf '%s\\n' "{console_user}" ;;
  *) exit 1 ;;
esac
''')
            env = dict(os.environ, PATH=f"{stub}:/usr/bin:/bin:/usr/sbin:/sbin")
            if cli_install:
                env["COMMAND_LINE_INSTALL"] = cli_install
            else:
                env.pop("COMMAND_LINE_INSTALL", None)
            r = subprocess.run(["/bin/sh", str(patched)], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            status = dict(
                line.split("=", 1)
                for line in (fs / "Library/Printers/Gutenprint/install-status").read_text().splitlines()
            )
            calls = launch_log.read_text() if launch_log.exists() else ""
            return status, calls

        # Interactive GUI install: launches companion app with --setup and records NEED_REBOOT=1
        st_gui, calls_gui = run_postinstall("alice", cli_install="")
        self.assertEqual(st_gui["NEED_REBOOT"], "1")
        self.assertEqual(st_gui["BOOT_TIME"], "4242")
        self.assertEqual(st_gui["LEGACY_QUEUES"], "HP_Old")
        self.assertIn("asuser 501 open -g", calls_gui)
        self.assertIn("--args --setup", calls_gui)

        # CLI / SSH / MDM install: must NOT launch GUI app
        st_cli, calls_cli = run_postinstall("alice", cli_install="1")
        self.assertEqual(st_cli["NEED_REBOOT"], "1")
        self.assertNotIn("open -g", calls_cli)

        # Login window / no GUI user: must NOT launch GUI app
        _, calls_lw = run_postinstall("loginwindow", cli_install="")
        self.assertNotIn("open -g", calls_lw)

    def test_conclusion_html_documents_usb_wifi_setup_and_restart(self):
        html = (ROOT / "build/installer/conclusion.html").read_text()
        self.assertIn("USB", html)
        self.assertIn("Wi-Fi", html)
        self.assertIn("Setup", html)
        self.assertIn("restart", html.lower())
        self.assertIn("AirPrint", html)
        self.assertIn("buymeacoffee.com/cancetin", html)

    def test_swift_app_is_macos12_compatible_and_bilingual(self):
        swift = (ROOT / "build/airprint-app/main.swift").read_text()
        # Two-tab structure & bilingual helper
        self.assertIn('t("Setup", "Einrichten")', swift)
        self.assertIn('t("AirPrint", "AirPrint")', swift)
        self.assertIn("with administrator privileges", swift)
        self.assertIn("BJUSBLoad.kext", swift)
        self.assertIn("Print Test Page", swift)
        # Ensure no macOS 13+ / 14+ only SwiftUI symbols creep in
        for forbidden in ("NavigationStack", "ContentUnavailableView", "LabeledContent", "scrollContentBackground", "SettingsLink"):
            self.assertNotIn(forbidden, swift)
        # Balanced braces sanity check
        self.assertEqual(swift.count("{"), swift.count("}"))
        self.assertEqual(swift.count("("), swift.count(")"))


if __name__ == "__main__":
    unittest.main()
