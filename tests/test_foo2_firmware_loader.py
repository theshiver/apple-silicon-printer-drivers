"""Tests for build/foo2-firmware-loader.c against a fake CUPS usb backend."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

# No arguments: list the printer. With arguments: "upload" file $6.
BACKEND = """\
#!/bin/sh
if [ $# -eq 0 ]; then
  [ -f "$FAKE/fw" ] && V="FWVER:1;"
  echo "direct usb://HP/x \\"HP\\" \\"HP\\" \\"MFG:HP;MDL:HP LaserJet 1020;$V\\" \\"\\""
  exit 0
fi
echo $$ > "$FAKE/pid"
echo "INFO: Waiting for printer to become available." >&2
[ -f "$FAKE/busy" ] && exec sleep 60
echo "INFO: Sending data to printer." >&2
[ -f "$FAKE/stuck" ] && exec sleep 60
cat "$6" > "$FAKE/sent"
touch "$FAKE/fw"
"""


@unittest.skipUnless(sys.platform == "darwin", "needs launchd's XPC API")
class FirmwareLoaderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmpdir.cleanup)
        cls.tmp = Path(cls._tmpdir.name)
        cls.binary = cls.tmp / "loader"
        subprocess.run(
            ["cc", "-Wall", "-Wextra", "-Werror", str(ROOT / "build/foo2-firmware-loader.c"),
             "-o", str(cls.binary), "-lcups"], check=True)
        cls.backend = cls.tmp / "usb"
        cls.backend.write_text(BACKEND)
        cls.backend.chmod(0o755)
        (cls.tmp / "sihp1020.dl").write_bytes(b"firmware")

    def run_loader(self, *state):
        fake = Path(tempfile.mkdtemp(dir=self.tmp))
        for name in state:
            (fake / name).touch()
        env = {**os.environ, "FAKE": str(fake), "FOO2_USB_BACKEND": str(self.backend),
               "FOO2_FIRMWARE_DIR": f"{self.tmp}/", "FOO2_CHECK_SECONDS": "0",
               "FOO2_OPEN_SECONDS": "1", "FOO2_UPLOAD_TIMEOUT": "2"}
        res = subprocess.run([str(self.binary), "--once"], env=env, capture_output=True,
                             text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        return fake, res.stderr

    def assert_backend_gone(self, fake):
        with self.assertRaises(ProcessLookupError):
            os.kill(int((fake / "pid").read_text()), 0)

    def test_sends_firmware_once(self):
        fake, log = self.run_loader()
        self.assertEqual((fake / "sent").read_bytes(), b"firmware")
        self.assertEqual(log.count("sending sihp1020.dl"), 1)
        self.assertIn("firmware is running", log)

    def test_leaves_running_firmware_alone(self):
        fake, _ = self.run_loader("fw")
        self.assertFalse((fake / "sent").exists())

    def test_upload_that_cannot_start_is_stopped(self):
        fake, log = self.run_loader("busy")
        self.assertIn("couldn't open the printer, nothing sent", log)
        self.assertFalse((fake / "sent").exists())
        self.assert_backend_gone(fake)

    def test_stuck_upload_is_stopped(self):
        fake, log = self.run_loader("stuck")
        self.assertIn("upload timed out", log)
        self.assert_backend_gone(fake)


if __name__ == "__main__":
    unittest.main()
