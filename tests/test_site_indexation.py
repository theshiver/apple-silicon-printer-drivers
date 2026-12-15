import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BASE = "https://macprinterdrivers.com"


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


indexnow = _load_module("indexnow", ROOT / "site" / "indexnow.py")
verify_indexation = _load_module("verify_indexation", ROOT / "site" / "verify-indexation.py")


def _write_minimal_site(tmp_dir, *, page_meta="", stub_meta='<meta name="robots" content="noindex, follow">',
                        sitemap_pages=None, sitemap_models=None):
    docs = pathlib.Path(tmp_dir)
    (docs / "index.html").write_text(
        f"<!DOCTYPE html><html><head><title>Home</title>{page_meta}</head><body>Home</body></html>"
    )
    (docs / "canon" / "bjc-1000").mkdir(parents=True, exist_ok=True)
    (docs / "canon" / "bjc-1000" / "index.html").write_text(
        f"<!DOCTYPE html><html><head><title>Stub</title>{stub_meta}</head><body>Stub</body></html>"
    )
    (docs / "404.html").write_text(
        '<!DOCTYPE html><html><head><meta name="robots" content="noindex"></head><body>404</body></html>'
    )
    (docs / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")

    if sitemap_pages is None:
        sitemap_pages = [f"{BASE}/"]
    if sitemap_models is None:
        sitemap_models = []

    xml_head = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    (docs / "sitemap-pages.xml").write_text(
        xml_head + "".join(f"<url><loc>{u}</loc></url>\n" for u in sitemap_pages) + "</urlset>\n"
    )
    (docs / "sitemap-models.xml").write_text(
        xml_head + "".join(f"<url><loc>{u}</loc></url>\n" for u in sitemap_models) + "</urlset>\n"
    )
    return docs


class SiteIndexationTest(unittest.TestCase):
    def test_rebuilt_docs_passes_verification(self):
        errors, stats = verify_indexation.verify(DOCS)
        self.assertEqual(errors, [], f"Verification failed: {errors}")
        self.assertEqual(stats["indexable_pages"], 133)
        self.assertEqual(stats["noindexed_pages"], 3965)
        self.assertEqual(stats["sitemap_urls"], 133)
        self.assertEqual(stats["indexnow_urls"], 135)

    def test_indexnow_collect_urls_matches_sitemaps_and_text_files(self):
        urls = indexnow.collect_urls()
        self.assertEqual(len(urls), 135)
        self.assertIn(f"{BASE}/llms.txt", urls)
        self.assertIn(f"{BASE}/supported-printers.txt", urls)
        self.assertNotIn(f"{BASE}/canon/bjc-1000/", urls)

        noindexed = indexnow.collect_noindexed_urls()
        self.assertEqual(len(noindexed), 3965)
        self.assertIn(f"{BASE}/canon/bjc-1000/", noindexed)
        self.assertEqual(set(urls) & set(noindexed), set())

    def test_verify_passes_on_valid_minimal_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = _write_minimal_site(tmp)
            errors, _ = verify_indexation.verify(docs)
            self.assertEqual(errors, [])

    def test_verify_fails_on_googlebot_only_noindex(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = _write_minimal_site(tmp, stub_meta='<meta name="googlebot" content="noindex, follow">')
            errors, _ = verify_indexation.verify(docs)
            self.assertTrue(any("googlebot" in e for e in errors), f"Expected googlebot error, got {errors}")

    def test_verify_fails_on_sitemap_mismatch_missing_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Stub has no noindex tag, so it is indexable but absent from sitemaps.
            docs = _write_minimal_site(tmp, stub_meta="")
            errors, _ = verify_indexation.verify(docs)
            self.assertTrue(
                any("missing from sitemaps" in e for e in errors),
                f"Expected missing-from-sitemaps error, got {errors}",
            )

    def test_verify_fails_on_sitemap_mismatch_noindexed_page_in_sitemap(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = _write_minimal_site(tmp, sitemap_models=[f"{BASE}/canon/bjc-1000/"])
            errors, _ = verify_indexation.verify(docs)
            self.assertTrue(
                any("noindexed or missing on disk" in e for e in errors),
                f"Expected noindexed-in-sitemap error, got {errors}",
            )

    def test_verify_fails_when_indexnow_collects_noindexed_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = _write_minimal_site(tmp)
            bad_collect = lambda: indexnow.collect_urls(docs) + [f"{BASE}/canon/bjc-1000/"]
            errors, _ = verify_indexation.verify(docs, collect_urls_fn=bad_collect)
            self.assertTrue(
                any("noindexed HTML URL" in e for e in errors),
                f"Expected indexnow noindexed error, got {errors}",
            )


if __name__ == "__main__":
    unittest.main()
