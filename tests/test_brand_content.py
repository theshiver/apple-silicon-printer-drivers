"""Brand-specific text on the English brand pages: field handling, and that docs/ carries every entry."""
import html
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))
from brand_content import BRAND_CONTENT, brand_content, plain  # noqa: E402

BASE = "https://macprinterdrivers.com"


class BrandContentTest(unittest.TestCase):
    def get(self, **entry):
        return brand_content("Canon", "1,218", BASE, {"Canon": entry})

    def test_missing_brand_uses_generic_page(self):
        self.assertEqual(brand_content("Canon", "1,218", BASE, {}), {})

    def test_placeholders_are_filled(self):
        got = self.get(models_h2="All {n} {b} names", faq=[("{b}?", '<a href="{base}/x/">See</a>')])
        self.assertEqual(got["models_h2"], "All 1,218 Canon names")
        self.assertEqual(got["faq"], [("Canon?", f'<a href="{BASE}/x/">See</a>')])

    def test_mistakes_stop_the_build(self):
        for entry in ({"titel": "x"}, {"lead": "{count} models"}, {"title": "x" * 66}, {"sections": "<p>No heading</p>"}):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                self.get(**entry)

    def test_plain_drops_markup(self):
        self.assertEqual(plain('Use <a href="/x/">Tom &amp; Co</a>.'), "Use Tom & Co.")

    def test_linked_models_exist(self):
        for brand, entry in BRAND_CONTENT.items():
            for path in re.findall(r'href="\{base\}/([^"]+)"', entry.get("sections", "") + str(entry.get("faq", ""))):
                with self.subTest(brand=brand, path=path):
                    self.assertTrue((ROOT / "docs" / path / "index.html").exists())

    def test_docs_carry_every_entry(self):
        for brand, entry in BRAND_CONTENT.items():
            with self.subTest(brand=brand):
                page = (ROOT / "docs" / re.sub(r"[^a-z0-9]+", "-", brand.lower()).strip("-") / "index.html").read_text()
                ld = [x for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
                      for x in json.loads(block)]
                faq = next(x for x in ld if x["@type"] == "FAQPage")["mainEntity"]
                shown = re.findall(r"<details><summary>([^<]*)</summary><p>(.*?)</p></details>", page, re.S)
                self.assertEqual([(q["name"], q["acceptedAnswer"]["text"]) for q in faq],
                                 [(html.unescape(q), plain(a)) for q, a in shown if any(html.unescape(q) == f["name"] for f in faq)])
                if "faq" in entry:
                    self.assertEqual(len(faq), len(entry["faq"]))
                if "sections" in entry:
                    self.assertIn(re.search(r"<h2>.*?</h2>", entry["sections"])[0].split("{")[0], page)


if __name__ == "__main__":
    unittest.main()
