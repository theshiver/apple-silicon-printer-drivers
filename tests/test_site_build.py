"""Regression tests for hashed external CSS/JS asset extraction in site/build-site.py."""
import hashlib
import importlib.util
from pathlib import Path
import re
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
VERIFICATION_FILES = {
    "google736affb2ff2fcf9b.html",
    "yandex_b05108f9ba564ae4.html",
}

STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.DOTALL | re.IGNORECASE)
SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.DOTALL | re.IGNORECASE)


def _load_build_site():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "site" / "build-site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BUILD = _load_build_site()


class SiteBuildAssetsTest(unittest.TestCase):
    def test_hashes_are_deterministic_sha256_prefixes(self):
        expected_css = hashlib.sha256(BUILD.CSS.encode("utf-8")).hexdigest()[:8]
        expected_js = hashlib.sha256((BUILD.TRACK_JS + BUILD.UI_JS).encode("utf-8")).hexdigest()[:8]
        self.assertEqual(BUILD.CSS_HASH, expected_css)
        self.assertEqual(BUILD.JS_HASH, expected_js)
        self.assertEqual(BUILD.CSS_URL, f"/assets/site.{expected_css}.css")
        self.assertEqual(BUILD.JS_URL, f"/assets/site.{expected_js}.js")

    def test_page_emits_external_hashed_asset_tags_without_inline_shared_blocks(self):
        rendered = BUILD.page(
            "Test Title",
            "Test description",
            f"{BUILD.BASE}/test/",
            "<h1>Hello</h1>",
        )
        self.assertIn(f'<link rel="stylesheet" href="{BUILD.CSS_URL}">', rendered)
        self.assertIn(f'<script src="{BUILD.JS_URL}" defer></script>', rendered)
        self.assertNotIn("<style>", rendered)
        self.assertNotIn(BUILD.CSS.strip()[:40], rendered)
        self.assertNotIn("window.track=function", rendered)
        self.assertNotIn(".js-air-toggle", rendered)

    def test_write_assets_writes_files_and_cleans_stale_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_docs = Path(tmp)
            assets = tmp_docs / "assets"
            assets.mkdir()
            stale_css = assets / "site.00000000.css"
            stale_js = assets / "site.deadbeef.js"
            unrelated = assets / "keep-me.txt"
            stale_css.write_text("old css", encoding="utf-8")
            stale_js.write_text("old js", encoding="utf-8")
            unrelated.write_text("keep", encoding="utf-8")

            css_file, js_file = BUILD.write_assets(tmp_docs)

            self.assertFalse(stale_css.exists())
            self.assertFalse(stale_js.exists())
            self.assertTrue(unrelated.exists())
            self.assertEqual(css_file.name, BUILD.CSS_FILENAME)
            self.assertEqual(js_file.name, BUILD.JS_FILENAME)
            self.assertEqual(css_file.read_text(encoding="utf-8"), BUILD.CSS)
            self.assertEqual(js_file.read_text(encoding="utf-8"), BUILD.SITE_JS)

    def test_docs_assets_exist_with_no_stale_files(self):
        assets_dir = DOCS / "assets"
        self.assertTrue(assets_dir.is_dir(), "docs/assets/ directory missing")
        css_files = sorted(p.name for p in assets_dir.glob("site.*.css"))
        js_files = sorted(p.name for p in assets_dir.glob("site.*.js"))
        self.assertEqual(css_files, [BUILD.CSS_FILENAME])
        self.assertEqual(js_files, [BUILD.JS_FILENAME])
        self.assertEqual((assets_dir / BUILD.CSS_FILENAME).read_text(encoding="utf-8"), BUILD.CSS)
        self.assertEqual((assets_dir / BUILD.JS_FILENAME).read_text(encoding="utf-8"), BUILD.SITE_JS)

    def test_all_generated_pages_use_external_assets_and_respect_inline_budgets(self):
        css_tag = f'<link rel="stylesheet" href="{BUILD.CSS_URL}">'
        js_tag = f'<script src="{BUILD.JS_URL}" defer></script>'

        generated_pages = [
            p for p in DOCS.rglob("*.html")
            if p.name not in VERIFICATION_FILES
        ]
        self.assertGreaterEqual(len(generated_pages), 4099)

        max_inline_style = 0
        max_inline_script = 0
        for html_file in generated_pages:
            text = html_file.read_text(encoding="utf-8")
            self.assertIn(css_tag, text, f"missing stylesheet link in {html_file}")
            self.assertIn(js_tag, text, f"missing deferred script tag in {html_file}")
            self.assertNotIn(":root{color-scheme:light dark", text, f"shared CSS still inlined in {html_file}")
            self.assertNotIn("window.track=function", text, f"TRACK_JS still inlined in {html_file}")
            self.assertNotIn(".js-air-toggle", text, f"UI_JS still inlined in {html_file}")

            inline_style_bytes = sum(len(m.group(1).encode("utf-8")) for m in STYLE_RE.finditer(text))
            inline_script_bytes = 0
            for m in SCRIPT_RE.finditer(text):
                attrs, body = m.group(1), m.group(2)
                if "application/ld+json" in attrs or "src=" in attrs:
                    continue
                inline_script_bytes += len(body.encode("utf-8"))

            max_inline_style = max(max_inline_style, inline_style_bytes)
            max_inline_script = max(max_inline_script, inline_script_bytes)

            self.assertLessEqual(
                inline_style_bytes,
                500,
                f"inline <style> budget exceeded ({inline_style_bytes} B) in {html_file}",
            )
            script_budget = 4000 if "fetch('/models.json')" in text else 0
            self.assertLessEqual(
                inline_script_bytes,
                script_budget,
                f"inline <script> budget exceeded ({inline_script_bytes} B > {script_budget} B) in {html_file}",
            )

        self.assertLessEqual(max_inline_style, 500)
        self.assertLessEqual(max_inline_script, 4000)

    def test_page_specific_inline_blocks_and_special_files_preserved(self):
        home_html = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn("table.stack", home_html)
        self.assertIn("fetch('/models.json')", home_html)

        fix_html = (DOCS / "fix" / "filter-failed-mac-printer" / "index.html").read_text(encoding="utf-8")
        self.assertIn(".plain-table tbody tr:first-child", fix_html)

        model_html = (DOCS / "canon" / "pixma-mp250" / "index.html").read_text(encoding="utf-8")
        self.assertEqual(len(STYLE_RE.findall(model_html)), 0)
        exec_scripts = [
            m for m in SCRIPT_RE.finditer(model_html)
            if "application/ld+json" not in m.group(1) and "src=" not in m.group(1)
        ]
        self.assertEqual(len(exec_scripts), 0)

        self.assertEqual((DOCS / "CNAME").read_text(encoding="utf-8"), "macprinterdrivers.com\n")
        self.assertTrue((DOCS / ".nojekyll").exists())
        for vf in VERIFICATION_FILES:
            self.assertTrue((DOCS / vf).exists(), f"verification file {vf} missing")


if __name__ == "__main__":
    unittest.main()
