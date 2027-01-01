"""Test AirPrint sharing with fake commands and a temporary home; never starts a real printer."""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import unittest
import xml.dom.minidom

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "pkgroot/Library/Printers/Gutenprint/bin"


class AirPrintTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.ppds = self.root / "ppd"
        fake = self.root / "commands"
        for d in (self.home, self.ppds, fake):
            d.mkdir()
        (self.ppds / "Canon_MP250.ppd").write_text("*ColorDevice: True\n")
        (self.ppds / "Brother_HL.ppd").write_text("*ColorDevice: False\n*OpenUI *Duplex/2-Sided: PickOne\n")
        lpstat = fake / "lpstat"
        lpstat.write_text("""#!/bin/sh
if [ "$1" = -v ]; then echo "device for $2: socket://127.0.0.1:9/"; exit; fi
if [ "$1" = -l ]; then echo "printer $3 is idle."; [ "$3" = Office ] && printf '\\tDescription: Office & Co\\n'; exit; fi
echo "Canon_MP250 accepting requests since Wed Nov  4 20:18:50 2026"
echo "Brother_HL not accepting requests since Wed Nov  4 20:18:50 2026"
echo "Office accepting requests since Fri Sep 19 14:43:48 2025"
echo "Canon_MP250__Mac_ accepting requests since Fri Sep 19 14:43:48 2025"
""")
        lpstat.chmod(0o755)
        lpoptions = fake / "lpoptions"
        lpoptions.write_text("#!/bin/sh\nexit 0\n")
        lpoptions.chmod(0o755)
        self.calls = self.root / "calls"
        launchctl = fake / "launchctl"
        launchctl.write_text(f'#!/bin/sh\necho "$@" >> "{self.calls}"\n')
        launchctl.chmod(0o755)
        self.share = self.root / "airprint-share"
        self.share.write_text((BIN / "airprint-share").read_text().replace("PPDS=/etc/cups/ppd", f'PPDS="{self.ppds}"'))
        self.share.chmod(0o755)
        self.env = {**os.environ, "HOME": str(self.home), "PATH": f"{fake}:{os.environ['PATH']}"}
        self.agents = self.home / "Library/LaunchAgents"

    def run_share(self, *args, ok=True):
        r = subprocess.run([str(self.share), *args], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stderr)
        return r.stdout.split()

    def agent(self, queue):
        with open(self.agents / f"com.macprinterdrivers.airprint.{queue}.plist", "rb") as f:
            return plistlib.load(f)

    def test_lists_every_printer_except_our_own_announcement(self):
        self.assertEqual(sorted(self.run_share("list")), ["Brother_HL", "Canon_MP250", "Office"])

    def test_off_by_default(self):
        self.assertEqual(self.run_share("shared"), [])

    def test_refuses_an_unknown_printer_and_its_own_announcement(self):
        self.run_share("set", "Nope", ok=False)
        self.run_share("set", "Canon_MP250__Mac_", ok=False)
        self.assertFalse(self.agents.exists())

    def test_uses_the_printer_name_and_escapes_it(self):
        self.run_share("set", "Office")
        self.assertEqual(self.agent("Office")["ProgramArguments"][-1], "Office & Co (Mac)")

    def test_info_reports_name_state_and_reach(self):
        self.run_share("set", "Office")
        r = subprocess.run([str(self.share), "info"], env=self.env, capture_output=True, text=True)
        self.assertIn("Office\tOffice & Co\t1\t0", r.stdout.splitlines())
        self.assertIn("Canon_MP250\tCanon MP250\t0\t0", r.stdout.splitlines())

    def test_a_queue_without_a_ppd_counts_as_color(self):
        self.run_share("set", "Office")
        args = self.agent("Office")["ProgramArguments"]
        self.assertEqual(args[args.index("-s") + 1], "10,5")

    def test_set_starts_agents_with_the_right_settings(self):
        self.run_share("set", "Canon_MP250", "Brother_HL")
        canon, brother = self.agent("Canon_MP250"), self.agent("Brother_HL")
        self.assertEqual(canon["AssociatedBundleIdentifiers"], ["com.macprinterdrivers.airprint"])
        self.assertEqual(canon["EnvironmentVariables"]["AIRPRINT_QUEUE"], "Canon_MP250")
        args = canon["ProgramArguments"]
        self.assertEqual(args[-1], "Canon MP250 (Mac)")
        self.assertEqual(args[args.index("-s") + 1], "10,5")
        self.assertNotIn("-2", args)
        self.assertIn("-2", brother["ProgramArguments"])
        self.assertEqual(brother["ProgramArguments"][brother["ProgramArguments"].index("-s") + 1], "10")
        ports = {a["ProgramArguments"][a["ProgramArguments"].index("-p") + 1] for a in (canon, brother)}
        self.assertEqual(len(ports), 2)
        self.assertEqual(self.calls.read_text().count("bootstrap"), 2)

    def test_set_replaces_the_shared_printers(self):
        self.run_share("set", "Canon_MP250", "Brother_HL")
        self.run_share("set", "Brother_HL")
        self.assertEqual(self.run_share("shared"), ["Brother_HL"])
        self.assertEqual(self.calls.read_text().count("bootstrap"), 2)
        self.assertEqual(self.calls.read_text().count("bootout"), 1)
        self.run_share("set")
        self.assertEqual(self.run_share("shared"), [])

    def test_escapes_xml_metacharacters_in_queue_name(self):
        lpstat = self.root / "commands" / "lpstat"
        lpstat.write_text("""#!/bin/sh
if [ "$1" = -v ]; then echo "device for $2: socket://127.0.0.1:9/"; exit; fi
if [ "$1" = -l ]; then printf 'printer %s is idle.\\n' "$3"; exit; fi
printf '%s\\n' 'A&B accepting requests since Fri Sep 19 14:43:48 2025'
printf '%s\\n' 'X&Y<Z>\\n&W accepting requests since Fri Sep 19 14:43:48 2025'
""")
        lpstat.chmod(0o755)
        self.run_share("set", "A&B", r"X&Y<Z>\n&W")
        ab = self.agent("A&B")
        self.assertEqual(ab["Label"], "com.macprinterdrivers.airprint.A&B")
        self.assertEqual(ab["EnvironmentVariables"]["AIRPRINT_QUEUE"], "A&B")
        ab_args = ab["ProgramArguments"]
        self.assertTrue(ab_args[ab_args.index("-d") + 1].endswith("/A&B"))
        self.assertEqual(ab_args[-1], "A&B (Mac)")

        special = self.agent(r"X&Y<Z>\n&W")
        self.assertEqual(special["Label"], r"com.macprinterdrivers.airprint.X&Y<Z>\n&W")
        self.assertEqual(special["EnvironmentVariables"]["AIRPRINT_QUEUE"], r"X&Y<Z>\n&W")
        sp_args = special["ProgramArguments"]
        self.assertTrue(sp_args[sp_args.index("-d") + 1].endswith(r"/X&Y<Z>\n&W"))
        self.assertEqual(sp_args[-1], r"X&Y<Z>\n&W (Mac)")

    def test_wildcard_queue_name_does_not_glob_in_info_or_set(self):
        lpstat = self.root / "commands" / "lpstat"
        lpstat.write_text("""#!/bin/sh
if [ "$1" = -v ]; then echo "device for $2: socket://127.0.0.1:9/"; exit; fi
if [ "$1" = -l ]; then printf 'printer %s is idle.\\n' "$3"; exit; fi
printf '%s\\n' 'HP* accepting requests since Fri Sep 19 14:43:48 2025'
""")
        lpstat.chmod(0o755)
        workdir = self.root / "cwd"
        workdir.mkdir()
        (workdir / "HP_CANARY_1").write_text("")
        (workdir / "HP_CANARY_2").write_text("")

        r = subprocess.run([str(self.share), "info"], env=self.env, cwd=workdir, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertEqual(lines, ["HP*\tHP*\t0\t0"])

        r = subprocess.run([str(self.share), "set", "HP*"], env=self.env, cwd=workdir, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        plist_path = self.agents / "com.macprinterdrivers.airprint.HP*.plist"
        self.assertTrue(plist_path.exists())
        self.assertEqual(self.agent("HP*")["EnvironmentVariables"]["AIRPRINT_QUEUE"], "HP*")

        r = subprocess.run([str(self.share), "info"], env=self.env, cwd=workdir, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["HP*\tHP*\t1\t0"])

        r = subprocess.run([str(self.share), "set"], env=self.env, cwd=workdir, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(plist_path.exists())
        self.assertEqual(self.run_share("shared"), [])

    def test_handles_localized_macos_lpstat_output(self):
        lpstat = self.root / "commands" / "lpstat"
        lpstat.write_text("""#!/bin/sh
if [ "$1" = -a ]; then
  echo "EPSON_L3210_Series acepta peticiones desde Fri Jan  1 09:40:10 2027"
  echo "USB_Offline acepta peticiones desde Fri Jan  1 09:40:10 2027"
  echo "Net_French accepte les requetes depuis Fri Jan  1 09:40:10 2027"
  exit
fi
if [ "$1" = -v ]; then
  case "$2" in
    EPSON_L3210_Series) echo "dispositivo para $2: usb://EPSON/L3210%20Series?serial=12345" ;;
    USB_Offline) echo "dispositivo para $2: usb://EPSON/Offline" ;;
    Net_French) echo "matériel pour $2 : socket://127.0.0.1:9/" ;;
  esac
  exit
fi
if [ "$1" = -l ]; then
  printf 'la impresora %s está inactiva.\\n\\tDescripción: %s\\n' "$3" "$3"
  exit
fi
""")
        lpstat.chmod(0o755)
        lpoptions = self.root / "commands" / "lpoptions"
        lpoptions.write_text("""#!/bin/sh
case "$2" in
  EPSON_L3210_Series)
    echo "device-uri=usb://EPSON/L3210%20Series?serial=12345 printer-info='EPSON L3210 Series' printer-state-reasons=none"
    ;;
  USB_Offline)
    echo "device-uri=usb://EPSON/Offline printer-info=Office printer-state-reasons=offline-report"
    ;;
  Net_French)
    echo "printer-state-reasons=none"
    ;;
esac
""")
        lpoptions.chmod(0o755)
        r = subprocess.run([str(self.share), "info"], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            r.stdout.splitlines(),
            [
                "EPSON_L3210_Series\tEPSON L3210 Series\t0\t1",
                "USB_Offline\tOffice\t0\t0",
                "Net_French\tNet French\t0\t0",
            ],
        )

    def forward(self, content_type, **ipp):
        lp = self.root / "lp"
        out = self.root / "lp.out"
        lp.write_text(f'#!/bin/sh\necho "$@" > "{out}"\n')
        lp.chmod(0o755)
        script = self.root / "airprint-forward"
        script.write_text((BIN / "airprint-forward").read_text().replace("LP=/usr/bin/lp", f'LP="{lp}"'))
        script.chmod(0o755)
        env = {**os.environ, "AIRPRINT_QUEUE": "Canon_MP250", "CONTENT_TYPE": content_type, **ipp}
        r = subprocess.run([str(script), "/spool/job.pdf"], env=env, capture_output=True, text=True)
        return r.returncode, out.read_text().split() if out.exists() else None

    def test_forward_passes_job_options_to_the_queue(self):
        code, args = self.forward("application/pdf", IPP_COPIES="2", IPP_MEDIA="iso_a4_210x297mm",
                                  IPP_SIDES="two-sided-long-edge", IPP_PRINT_COLOR_MODE="monochrome")
        self.assertEqual(code, 0)
        joined = " ".join(args)
        for part in ("-d Canon_MP250", "-n 2", "-o media=iso_a4_210x297mm", "-o sides=two-sided-long-edge", "-o ColorModel=Gray"):
            self.assertIn(part, joined)
        self.assertEqual(args[-1], "/spool/job.pdf")

    def test_forward_reads_the_paper_size_an_iphone_sends(self):
        col = "{media-size={x-dimension=10160 y-dimension=15240} media-right-margin=0}"
        code, args = self.forward("application/pdf", IPP_MEDIA_COL=col)
        self.assertEqual(code, 0)
        self.assertIn("media=Custom.101.6x152.4mm", args)

    def test_forward_refuses_urf_it_cannot_convert(self):
        code, args = self.forward("image/urf")
        self.assertEqual(code, 1)
        self.assertIsNone(args)

    def test_forward_blocks_invalid_media_and_allows_valid_pwg_names(self):
        for media in ("na_letter_8.5x11in", "iso_a4_210x297mm", "na_govt-letter_8x10in"):
            code, args = self.forward("application/pdf", IPP_MEDIA=media)
            self.assertEqual(code, 0)
            self.assertIn(f"media={media}", args)

        for bad in (
            "na_letter_8.5x11in marker-opt=canary",
            "na_letter_8.5x11in\traw",
            "iso_a4=raw",
            'iso_a4"raw',
            "iso_a4;raw",
        ):
            code, args = self.forward("application/pdf", IPP_MEDIA=bad)
            self.assertEqual(code, 0)
            self.assertFalse(any(a.startswith("media=") for a in args), args)
            self.assertNotIn("marker-opt=canary", args)
            self.assertNotIn("raw", args)

        col = "{media-size={x-dimension=10160 y-dimension=15240}}"
        code, args = self.forward("application/pdf", IPP_MEDIA="na_letter_8.5x11in marker-opt=canary", IPP_MEDIA_COL=col)
        self.assertEqual(code, 0)
        self.assertIn("media=Custom.101.6x152.4mm", args)
        self.assertNotIn("marker-opt=canary", args)

    def test_forward_restricts_sides_to_valid_ipp_keywords(self):
        for sides in ("one-sided", "two-sided-long-edge", "two-sided-short-edge"):
            code, args = self.forward("application/pdf", IPP_SIDES=sides)
            self.assertEqual(code, 0)
            self.assertIn(f"sides={sides}", args)

        for bad in ("one-sided marker-side=canary", "two-sided-long-edge raw", "invalid-sides"):
            code, args = self.forward("application/pdf", IPP_SIDES=bad)
            self.assertEqual(code, 0)
            self.assertFalse(any(a.startswith("sides=") for a in args), args)
            self.assertNotIn("marker-side=canary", args)
            self.assertNotIn("raw", args)


class InstallerTest(unittest.TestCase):
    def test_distribution_is_arm64_and_shows_the_closing_screen(self):
        text = (ROOT / "build/installer/distribution.xml").read_text()
        xml.dom.minidom.parseString(text)
        self.assertIn('hostArchitectures="arm64"', text)
        self.assertIn('<conclusion file="conclusion.html"', text)
        self.assertIn("buymeacoffee.com/cancetin", (ROOT / "build/installer/conclusion.html").read_text())

    @unittest.skipUnless(shutil.which("swiftc"), "macOS only")
    def test_app_builds(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([str(ROOT / "build/build-airprint-app.sh"), f"{d}/a.app"], check=True)
            self.assertTrue(Path(f"{d}/a.app/Contents/MacOS/SharePrinters").exists())


if __name__ == "__main__":
    unittest.main()
