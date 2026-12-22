"""Verify generated llms.txt, llms-full.txt, HTML discovery links, and noscript fallbacks."""
import ast
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SITE = ROOT / "site"
sys.path.insert(0, str(SITE))
from fix_guides import FIX_GUIDES


class SiteLlmsTest(unittest.TestCase):
    def test_popular_has_no_dead_entries(self):
        src = (SITE / "build-site.py").read_text()
        tree = ast.parse(src)
        popular = None
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "POPULAR":
                        popular = ast.literal_eval(node.value)
        self.assertIsNotNone(popular)
        self.assertNotIn("Mitsubishi", popular)
        self.assertNotIn("DNP", popular)

    def _site_version(self):
        src = (SITE / "build-site.py").read_text()
        m = re.search(r'PKG\s*=\s*"Mac-Printer-Drivers-([^"]+)\.pkg"', src)
        self.assertIsNotNone(m)
        return m.group(1)

    def test_llms_txt_spec_and_contents(self):
        text = (DOCS / "llms.txt").read_text()
        lines = text.splitlines()
        self.assertTrue(lines[0].startswith("# "), "llms.txt must start with an H1 title")
        self.assertTrue(any(l.startswith("> ") for l in lines[:5]), "llms.txt must have a blockquote summary")
        self.assertIn("## Optional", text)
        self.assertIn(f"v{self._site_version()}", text)
        self.assertIn("https://macprinterdrivers.com/troubleshooting/", text)
        self.assertIn("https://macprinterdrivers.com/apple/", text)
        self.assertIn("https://macprinterdrivers.com/llms-full.txt", text)
        self.assertIn("sudo gutenprint-add <model id> [queue name] [device uri]", text)
        self.assertIn("Select Software", text)
        self.assertIn("kernel extension", text.lower())
        self.assertIn("restart", text.lower())
        self.assertIn("firmware", text.lower())
        self.assertIn("30 seconds", text.lower())
        self.assertIn("supported-printers.txt", text)
        self.assertIn("models.json", text)
        self.assertIn("SECURITY.md", text)

        # Verify all 20 INDEXED_BRANDS_EN appear under ## Supported printers sorted by model count
        supported_section = text.split("## Supported printers", 1)[1].split("## Details", 1)[0]
        brand_matches = re.findall(r"^- \[(.+?) \((\d+) models\)\]\(https://macprinterdrivers\.com/[^)]+/\)$", supported_section, re.M)
        brands = [b for b, _ in brand_matches]
        counts = [int(c) for _, c in brand_matches]
        expected_brands = {
            "Canon", "Epson", "HP", "Brother", "Samsung", "Xerox", "Kyocera",
            "Ricoh", "Oki", "Konica Minolta", "Lexmark", "Dell", "Sharp", "Apple",
            "Toshiba", "Fuji Xerox", "Panasonic", "Kodak", "Sony", "Generic",
        }
        self.assertEqual(set(brands), expected_brands)
        self.assertEqual(len(brands), 20)
        self.assertEqual(counts, sorted(counts, reverse=True), "Indexed brands must be sorted by model count")

    def test_llms_full_txt_contents_and_clean_text(self):
        text = (DOCS / "llms-full.txt").read_text()
        self.assertTrue(text.startswith("# "))
        self.assertIn(f"v{self._site_version()}", text)
        for placeholder in ("{n}", "{canon_n}", "{hp_n}", "{epson_n}", "{engine_count}"):
            self.assertNotIn(placeholder, text)
        self.assertIn("sudo gutenprint-add <model id> [queue name] [device uri]", text)
        self.assertIn("Select Software", text)
        self.assertIn("AirPrint", text)
        self.assertIn("Mac Printer Drivers AirPrint", text)
        for engine in ("Gutenprint 5.3.5", "brlaser 6.2.8", "SpliX 2.0.2", "foo2zjs 20200505", "HBPL v1 0.1.0", "hpcups 3.26.6", "Brother PostScript"):
            self.assertIn(engine, text)
        for g in FIX_GUIDES:
            self.assertIn(g["h1"], text)
            self.assertIn(f"https://macprinterdrivers.com/fix/{g['slug']}/", text)
        en = json.loads((SITE / "i18n/en.json").read_text())
        for q, _ in en["trouble"]:
            self.assertIn(q, text)
        for q, _ in en["faq"]:
            self.assertIn(q, text)
        for step in en["iphone_steps"]:
            self.assertIn(step, text)

        # Ensure no raw HTML tags or broken entities remain
        html_tag_re = re.compile(r"</?(?:p|div|span|a|ul|ol|li|table|thead|tbody|tr|th|td|strong|em|code|pre|button|h[1-6]|br)\b[^>]*>", re.I)
        self.assertIsNone(html_tag_re.search(text), f"Raw HTML tag found in llms-full.txt: {html_tag_re.search(text)}")
        entity_re = re.compile(r"&(?:amp|lt|gt|quot|nbsp|#\d+);")
        self.assertIsNone(entity_re.search(text), f"Raw HTML entity found in llms-full.txt: {entity_re.search(text)}")

    def test_html_discovery_link_on_pages(self):
        expected_tag = '<link rel="alternate" type="text/plain" href="/llms.txt" title="LLMs.txt">'
        sample_pages = [
            DOCS / "index.html",
            DOCS / "apple/index.html",
            DOCS / "troubleshooting/index.html",
            DOCS / "brands/index.html",
            DOCS / "print-from-iphone/index.html",
            DOCS / "canon/index.html",
            DOCS / "canon/pixma-mp250/index.html",
            DOCS / "fix/printer-not-working-after-macos-update/index.html",
            DOCS / "404.html",
        ]
        for page_path in sample_pages:
            with self.subTest(page=str(page_path.relative_to(ROOT))):
                self.assertIn(expected_tag, page_path.read_text())

    def test_noscript_fallback_inside_search_containers(self):
        search_pages = [
            DOCS / "index.html",
            DOCS / "apple/index.html",
            DOCS / "fix/printer-not-working-after-macos-update/index.html",
            DOCS / "fix/macos-28-printer-drivers/index.html",
        ]
        for page_path in search_pages:
            with self.subTest(page=str(page_path.relative_to(ROOT))):
                content = page_path.read_text()
                m = re.search(r'<div id="search"[^>]*>(.*?)</div>\s*(?:<div class="cta-row">|<div class="dl">)', content, re.S)
                self.assertIsNotNone(m, f"#search block not found in {page_path}")
                block = m.group(1)
                self.assertIn("<noscript>", block)
                self.assertIn("/brands/", block)
                self.assertIn("/supported-printers.txt", block)

    def test_models_json_schema_unchanged(self):
        models = json.loads((DOCS / "models.json").read_text())
        self.assertEqual(len(models), 4001)
        for m in models:
            self.assertEqual(set(m.keys()), {"id", "name"})


if __name__ == "__main__":
    unittest.main()
