"""Test AirPrint sharing with fake commands and a temporary home; never starts a real printer."""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import time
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
if [ "$1" = -v ]; then
  if [ $# -ge 2 ]; then
    echo "device for $2: socket://127.0.0.1:9/"
  else
    for q in Canon_MP250 Brother_HL Office Canon_MP250__Mac_; do
      echo "device for $q: socket://127.0.0.1:9/"
    done
  fi
  exit
fi
if [ "$1" = -l ]; then
  if [ $# -ge 3 ]; then
    echo "printer $3 is idle."
    [ "$3" = Office ] && printf '\\tDescription: Office & Co\\n'
  else
    echo "printer Canon_MP250 is idle.  enabled since Wed Nov  4 20:18:50 2026"
    echo "printer Brother_HL disabled since Wed Nov  4 20:18:50 2026 -"
    echo "	reason unknown"
    echo "printer Office is idle.  enabled since Fri Sep 19 14:43:48 2025"
    printf '\\tDescription: Office & Co\\n'
    echo "printer Canon_MP250__Mac_ is idle.  enabled since Fri Sep 19 14:43:48 2025"
  fi
  exit
fi
echo "printer Canon_MP250 is idle.  enabled since Wed Nov  4 20:18:50 2026"
echo "printer Brother_HL disabled since Wed Nov  4 20:18:50 2026 -"
echo "	reason unknown"
echo "printer Office is idle.  enabled since Fri Sep 19 14:43:48 2025"
echo "printer Canon_MP250__Mac_ is idle.  enabled since Fri Sep 19 14:43:48 2025"
""")
        lpstat.chmod(0o755)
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

    def test_info_batches_cups_queries_and_parallelizes_offline_probes(self):
        fake = self.root / "commands"
        lpstat_log = self.root / "lpstat.log"
        queues = [f"Offline_Net_{i}" for i in range(1, 6)]
        (fake / "lpstat").write_text(f"""#!/bin/sh
echo "$@" >> "{lpstat_log}"
if [ "$1" = -v ]; then
  if [ $# -ge 2 ]; then
    echo "device for $2: socket://192.0.2.10:9100"
  else
    for q in {' '.join(queues)}; do
      echo "device for $q: socket://192.0.2.10:9100"
    done
  fi
  exit 0
fi
if [ "$1" = -l ]; then
  if [ $# -ge 3 ]; then
    echo "printer $3 is idle."
    printf '\\tDescription: %s - Apple Silicon\\n' "$3"
  else
    for q in {' '.join(queues)}; do
      echo "printer $q is idle."
      printf '\\tDescription: %s - Apple Silicon\\n' "$q"
    done
  fi
  exit 0
fi
for q in {' '.join(queues)}; do echo "printer $q is idle."; done
""")
        (fake / "lpstat").chmod(0o755)
        nc = fake / "nc"
        nc.write_text("#!/bin/sh\nsleep 1\nexit 1\n")
        nc.chmod(0o755)

        t0 = time.monotonic()
        r = subprocess.run([str(self.share), "info"], env=self.env, capture_output=True, text=True)
        elapsed = time.monotonic() - t0

        self.assertEqual(r.returncode, 0, r.stderr)
        lpstat_calls = lpstat_log.read_text().splitlines()
        self.assertLessEqual(len(lpstat_calls), 2, lpstat_calls)
        self.assertLess(elapsed, 3.5, f"expected parallel probes < 3.5s (vs >=5s sequential), took {elapsed:.3f}s")
        self.assertEqual(
            r.stdout.splitlines(),
            [f"{q}\t{q}\t0\t0" for q in queues],
        )

    def test_info_preserves_domain_rules_and_queue_order(self):
        fake = self.root / "commands"
        (self.agents).mkdir(parents=True, exist_ok=True)
        (self.agents / "com.macprinterdrivers.airprint.Office_IPP.plist").write_text("<plist/>")
        (self.agents / "com.github.apple-silicon-printer-drivers.airprint.USB_Online.plist").write_text("<plist/>")

        (fake / "lpstat").write_text("""#!/bin/sh
if [ "$1" = -v ]; then
  cat <<'EOF'
device for Office_IPP: ipp://192.0.2.1/ipp/print
device for Offline_Socket: socket://192.0.2.2/
device for Legacy_LPD: lpd://192.0.2.3/queue
device for Custom_HTTPS: https://192.0.2.4:8443/ipp
device for USB_Online: usb://Canon/MP250?serial=1
device for USB_Offline: usb://Brother/HL?serial=2
device for Unknown_Scheme: dnssd://Printer._ipp._tcp.local.
device for Office_IPP__Mac_: dnssd://Mac._ipp._tcp.local.
EOF
  exit 0
fi
if [ "$1" = -l ]; then
  printf 'printer Office_IPP is idle.\\n\\tDescription: Office & Co - Apple Silicon\\n'
  printf 'printer Offline_Socket is idle.\\n\\tDescription: Hallway Laser - macprinterdrivers.com\\n'
  printf 'printer Legacy_LPD disabled since Wed Nov  4 20:18:50 2026 -\\n\\treason unknown\\n'
  printf 'printer Custom_HTTPS is idle.\\n\\tDescription: \\n'
  printf 'printer USB_Online is idle.\\n\\tDescription: Canon MP250\\n'
  printf 'printer USB_Offline is idle.\\n'
  printf 'printer Unknown_Scheme is idle.\\n\\tDescription: AirPrint Bonjour\\n'
  printf 'printer Missing_URI is idle.\\n'
  printf 'printer Office_IPP__Mac_ is idle.\\n\\tDescription: Office & Co (Mac)\\n'
  exit 0
fi
""")
        (fake / "lpstat").chmod(0o755)

        # Deliberately finish earlier queues slower than later queues to verify order preservation
        (fake / "nc").write_text("""#!/bin/sh
host="$4"; port="$5"
case "$host:$port" in
  192.0.2.1:631) sleep 0.3; exit 0 ;;
  192.0.2.2:9100) sleep 0.2; exit 1 ;;
  192.0.2.3:515) sleep 0.1; exit 0 ;;
  192.0.2.4:8443) exit 0 ;;
  *) exit 1 ;;
esac
""")
        (fake / "nc").chmod(0o755)

        (fake / "lpoptions").write_text("""#!/bin/sh
if [ "$2" = USB_Offline ]; then
  echo "printer-state-reasons=offline-report"
else
  echo "printer-state-reasons=none"
fi
""")
        (fake / "lpoptions").chmod(0o755)

        r = subprocess.run([str(self.share), "info"], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            r.stdout.splitlines(),
            [
                "Office_IPP\tOffice & Co\t1\t1",
                "Offline_Socket\tHallway Laser\t0\t0",
                "Legacy_LPD\tLegacy LPD\t0\t1",
                "Custom_HTTPS\tCustom HTTPS\t0\t1",
                "USB_Online\tCanon MP250\t1\t1",
                "USB_Offline\tUSB Offline\t0\t0",
                "Unknown_Scheme\tAirPrint Bonjour\t0\t1",
                "Missing_URI\tMissing URI\t0\t1",
            ],
        )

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
