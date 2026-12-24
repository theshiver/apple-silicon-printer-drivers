"""Verify single-row mobile header and native menu drawer markup across locales and page types."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"
LANGS = ["en", "de", "fr", "es", "it", "pl", "ru", "tr"]


class MobileHeaderTest(unittest.TestCase):
    def test_all_locales_define_nav_menu(self):
        for lang in LANGS:
            data = json.loads((SITE / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
            self.assertIn("nav_menu", data, msg=f"{lang}.json missing nav_menu")
            self.assertTrue(data["nav_menu"].strip(), msg=f"{lang}.json nav_menu is empty")

    def test_localized_pages_render_mobile_drawer_with_language_links(self):
        cases = [
            (DOCS / "index.html", "en"),
            (DOCS / "de" / "index.html", "de"),
            (DOCS / "fr" / "index.html", "fr"),
            (DOCS / "canon" / "index.html", "en"),
            (DOCS / "print-from-iphone" / "index.html", "en"),
        ]
        for page_path, lang in cases:
            with self.subTest(page=str(page_path.relative_to(ROOT))):
                html_text = page_path.read_text(encoding="utf-8")
                t = json.loads((SITE / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))

                header_m = re.search(r'<header class="site-nav">(.*?)</header>', html_text, re.S)
                self.assertIsNotNone(header_m, "Missing header.site-nav")
                header = header_m.group(1)

                self.assertIn('<nav class="nav-desktop">', header)
                self.assertIn('<div class="nav-mobile">', header)
                self.assertIn('<details class="nav-menu">', header)
                self.assertIn(f'<summary class="nav-menu-btn" aria-label="{t["nav_menu"]}">', header)
                self.assertIn(f'<nav class="nav-drawer" aria-label="{t["nav_menu"]}">', header)

                # Both desktop and mobile Download CTAs and Buy me a coffee links preserve data-loc="header"
                self.assertEqual(len(re.findall(r'class="nav-cta"[^>]*data-loc="header"', header)), 2)
                self.assertEqual(len(re.findall(r'class="nav-coffee"[^>]*data-loc="header"', header)), 2)

                # Drawer contains all secondary links and language options
                drawer_m = re.search(r'<nav class="nav-drawer"[^>]*>(.*?)</nav>', header, re.S)
                self.assertIsNotNone(drawer_m)
                drawer = drawer_m.group(1)
                self.assertIn(t["nav_check"], drawer)
                self.assertIn(t["nav_iphone"], drawer)
                self.assertIn(t["nav_help"], drawer)
                self.assertIn("GitHub", drawer)
                self.assertIn(t["nav_coffee"], drawer)
                self.assertIn('<div class="nav-langs">', drawer)
                self.assertIn(f'<span class="nav-langs-cur">{t["lang_name"]}</span>', drawer)

    def test_unlocalized_pages_render_mobile_drawer_without_language_links(self):
        cases = [
            DOCS / "hp" / "laserjet-1020" / "index.html",
            DOCS / "fix" / "macos-28-printer-drivers" / "index.html",
            DOCS / "404.html",
        ]
        for page_path in cases:
            with self.subTest(page=str(page_path.relative_to(ROOT))):
                html_text = page_path.read_text(encoding="utf-8")
                header_m = re.search(r'<header class="site-nav">(.*?)</header>', html_text, re.S)
                self.assertIsNotNone(header_m)
                header = header_m.group(1)

                self.assertIn('<details class="nav-menu">', header)
                self.assertNotIn('<details class="langs">', header)
                self.assertNotIn('<div class="nav-langs">', header)

    def test_menu_closes_and_anchor_clears_the_sticky_header(self):
        html_text = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn("d.querySelector('.nav-menu[open]')", html_text)
        self.assertIn("html{scroll-padding-top:", html_text)

    def test_faq_open_analytics_stays_scoped_to_main(self):
        html_text = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn("e.target.closest('main')", html_text)


if __name__ == "__main__":
    unittest.main()
