"""The shipped foo2zjs PPDs: only the firmware printers use the 8-bit gray that rastertofoo screens."""
from pathlib import Path
import unittest

PPDS = Path(__file__).resolve().parents[1] / "pkgroot/Library/Printers/Gutenprint/share/foo2zjs/ppd"


class Foo2PpdTest(unittest.TestCase):
    def test_gray_depth(self):
        ppds = sorted(PPDS.glob("*.ppd"))
        self.assertTrue(ppds)
        for path in ppds:
            text = path.read_text()
            gray = next(line for line in text.splitlines() if line.startswith("*ColorModel Gray"))
            bits = 8 if "*foo2Firmware:" in text else 1
            with self.subTest(ppd=path.name):
                self.assertIn(f"cupsBitsPerColor {bits}>>", gray)


if __name__ == "__main__":
    unittest.main()
