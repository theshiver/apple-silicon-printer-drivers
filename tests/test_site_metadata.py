"""Automated SEO metadata, heading hierarchy, and count interpolation tests for docs/."""
import collections
import html
from html.parser import HTMLParser
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BASE = "https://macprinterdrivers.com"
LANGS = ["en", "de", "fr", "es", "it", "pl", "ru", "tr"]
ALIAS = {
    "Dai": "DNP",
    "PIXMA": "Canon",
    "imageRunner": "Canon",
    "Phaser": "Xerox",
    "e-Studio": "Toshiba",
    "MP": "Ricoh",
    "Datamax-ONeil": "Datamax",
    "TASKalfa": "Kyocera",
    "Konica": "Konica Minolta",
    "Fuji": "Fuji Xerox",
}


class HeadingParser(HTMLParser):
    """Collects heading levels (1-6) in document order, ignoring script/style content."""

    def __init__(self):
        super().__init__()
        self.headings = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip_depth += 1
        elif self._skip_depth == 0 and re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1


def url_to_path(url: str) -> pathlib.Path:
    rel = url.removeprefix(BASE).lstrip("/")
    if not rel:
        return DOCS / "index.html"
    return DOCS / rel / "index.html"


def sitemap_urls(filename: str) -> list[str]:
    text = (DOCS / filename).read_text()
    return re.findall(r"<loc>([^<]+)</loc>", text)


def load_live_counts() -> dict[str, int]:
    models = json.loads((DOCS / "models.json").read_text())
    by_brand = collections.defaultdict(list)
    for m in models:
        w = m["name"].split()[0]
        by_brand[ALIAS.get(w, w)].append(m)
    return {
        "total": len(models),
        "Canon": len(by_brand["Canon"]),
        "HP": len(by_brand["HP"]),
        "Epson": len(by_brand["Epson"]),
    }


class SiteMetadataTest(unittest.TestCase):
    def test_404_omits_canonical_and_og_url(self):
        html_404 = (DOCS / "404.html").read_text()
        self.assertIn('<meta name="robots" content="noindex">', html_404)
        self.assertNotIn('rel="canonical"', html_404)
        self.assertNotIn('property="og:url"', html_404)

    def test_fix_guides_emit_article_og_type_and_live_counts(self):
        counts = load_live_counts()
        n_str = f"{counts['total']:,}"
        canon_str = f"{counts['Canon']:,}"
        hp_str = f"{counts['HP']:,}"
        epson_str = f"{counts['Epson']:,}"

        fix_pages = sorted((DOCS / "fix").glob("*/index.html"))
        self.assertEqual(len(fix_pages), 7)

        combined = ""
        for p in fix_pages:
            text = p.read_text()
            combined += text
            slug = p.parent.name
            expected_url = f"{BASE}/fix/{slug}/"

            self.assertIn('<meta property="og:type" content="article">', text, msg=slug)
            self.assertIn(f'<link rel="canonical" href="{expected_url}">', text, msg=slug)
            self.assertIn(f'<meta property="og:url" content="{expected_url}">', text, msg=slug)

            # No stale counts or uninterpolated placeholders
            for bad in ("3,777", "1,500+ Canon", "{n}", "{canon_n}", "{hp_n}", "{epson_n}", "{engine_count}"):
                self.assertNotIn(bad, text, msg=f"{slug} still contains {bad!r}")

            # Title and meta description length sanity
            title_m = re.search(r"<title>([^<]+)</title>", text)
            self.assertIsNotNone(title_m, msg=slug)
            self.assertLessEqual(len(html.unescape(title_m.group(1))), 70, msg=slug)

            desc_m = re.search(r'<meta name="description" content="([^"]+)">', text)
            self.assertIsNotNone(desc_m, msg=slug)
            desc_val = html.unescape(desc_m.group(1))
            self.assertGreater(len(desc_val), 20, msg=slug)
            self.assertLessEqual(len(desc_val), 200, msg=slug)

        # Verify live interpolated counts appear across fix guides
        self.assertIn(f"Yes ({n_str} models)", combined)
        self.assertIn(f"{canon_str} Canon models", combined)
        self.assertIn(f"{hp_str} HP models", combined)
        self.assertIn(f"{epson_str} Epson models", combined)

        # Verify literal {} in shell command is preserved intact
        self.assertIn("find /Library/Printers -type f -perm +111 -exec file {} +", combined)

    def test_indexed_non_fix_pages_keep_canonical_og_url_and_website_og_type(self):
        all_indexed = sitemap_urls("sitemap-pages.xml") + sitemap_urls("sitemap-models.xml")
        non_fix = [u for u in all_indexed if "/fix/" not in u]
        self.assertGreater(len(non_fix), 100)

        for url in non_fix:
            p = url_to_path(url)
            self.assertTrue(p.exists(), msg=f"Missing {p} for {url}")
            text = p.read_text()
            self.assertIn(f'<link rel="canonical" href="{url}">', text, msg=url)
            self.assertIn(f'<meta property="og:url" content="{url}">', text, msg=url)
            self.assertIn('<meta property="og:type" content="website">', text, msg=url)

    def test_zero_indexed_pages_skip_heading_levels(self):
        all_indexed = sitemap_urls("sitemap-pages.xml") + sitemap_urls("sitemap-models.xml")
        self.assertGreater(len(all_indexed), 100)

        skips = []
        for url in all_indexed:
            p = url_to_path(url)
            parser = HeadingParser()
            parser.feed(p.read_text())
            hs = parser.headings
            self.assertTrue(hs and hs[0] == 1, msg=f"{url} does not start with h1: {hs}")
            for prev, curr in zip(hs, hs[1:]):
                if curr - prev > 1:
                    skips.append((url, prev, curr))
        self.assertEqual(skips, [], msg=f"Heading level skips found: {skips}")

    def test_mac_window_uses_styled_div_not_h4(self):
        pages = [DOCS / "index.html", DOCS / "apple" / "index.html"] + [
            DOCS / l / "index.html" for l in LANGS if l != "en"
        ]
        for p in pages:
            text = p.read_text()
            self.assertIn('<div class="js-ba-name">Canon MP250 series</div>', text, msg=str(p))
            self.assertNotIn('<h4 class="js-ba-name">', text, msg=str(p))
            self.assertIn(".printer-row .js-ba-name{margin:0;font-size:15px;font-weight:700}", text, msg=str(p))

    def test_five_engines_and_hbpl_v1_copy_across_locales(self):
        stale_four_engine_phrases = [
            "four native arm64",
            "vier nativen arm64",
            "cuatro motores",
            "quatre moteurs",
            "quattro motori",
            "czterema natywnymi",
            "четырёх нативных",
            "Dört yerel",
        ]
        for l in LANGS:
            prefix = DOCS if l == "en" else DOCS / l
            for page_path in (prefix / "index.html", prefix / "apple" / "index.html", prefix / "brands" / "index.html"):
                text = page_path.read_text()
                for phrase in stale_four_engine_phrases:
                    self.assertNotIn(phrase, text, msg=f"{page_path} contains stale {phrase!r}")
                self.assertIn("HBPL v1", text, msg=f"{page_path} missing HBPL v1")
                self.assertNotIn("{engine_count}", text, msg=f"{page_path} has uninterpolated {{engine_count}}")

        en_home = (DOCS / "index.html").read_text()
        self.assertIn("Powered by 5 native arm64 open-source engines: Gutenprint, brlaser, SpliX, foo2zjs and HBPL v1.", en_home)
        self.assertIn("Built from 5 unmodified upstream open-source drivers (Gutenprint, brlaser, SpliX, foo2zjs, HBPL v1)", en_home)

        en_brands = (DOCS / "brands" / "index.html").read_text()
        self.assertIn("supported by 5 native arm64 drivers: Gutenprint, brlaser, SpliX, foo2zjs and HBPL v1 for macOS.", en_brands)


if __name__ == "__main__":
    unittest.main()
