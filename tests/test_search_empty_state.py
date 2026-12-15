"""Verify unsupported-printer classification copy, dye-sub catalog embedding, and search empty-state markup."""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"
LANGS = ["en", "de", "fr", "es", "it", "pl", "ru", "tr"]
FAMILIES = ["dyesub", "brother_tank", "brother_ql", "canon_laser", "hp_lidil", "unknown"]
REQUIRED_KEYS = {
    "title_unsupported",
    "title_unknown",
    "families",
    "maker_support",
    "tip_airprint_label",
    "tip_airprint",
    "tip_maker_label",
    "tip_maker",
    "tip_generic_label",
    "tip_generic",
    "req_btn",
    "wrong_model",
    "issue_title",
    "issue_body",
}


class SearchEmptyStateTest(unittest.TestCase):
    def test_all_locales_have_complete_search_empty_copy(self):
        for lang in LANGS:
            data = json.loads((SITE / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
            self.assertIn("search_empty", data, msg=f"{lang}.json missing search_empty")
            cfg = data["search_empty"]
            self.assertEqual(set(cfg.keys()), REQUIRED_KEYS, msg=f"{lang}.json search_empty key mismatch")
            self.assertIn("{query}", cfg["title_unsupported"], msg=lang)
            self.assertIn("{family}", cfg["title_unsupported"], msg=lang)
            self.assertIn("{query}", cfg["title_unknown"], msg=lang)
            self.assertIn("{maker}", cfg["tip_maker"], msg=lang)
            self.assertIn("{brand}", cfg["maker_support"], msg=lang)
            self.assertIn("{query}", cfg["req_btn"], msg=lang)
            self.assertIn("{query}", cfg["issue_title"], msg=lang)
            self.assertIn("{query}", cfg["issue_body"], msg=lang)
            for fam in FAMILIES:
                self.assertIn(fam, cfg["families"], msg=f"{lang}.json missing family {fam}")
                fobj = cfg["families"][fam]
                self.assertTrue(fobj["reason"].strip(), msg=f"{lang}.json empty reason for {fam}")
                self.assertTrue(fobj["maker"].strip(), msg=f"{lang}.json empty maker for {fam}")
                if fam != "unknown":
                    self.assertTrue(fobj["label"].strip(), msg=f"{lang}.json empty label for {fam}")

    def test_generated_search_pages_embed_all_171_dyesub_models_and_empty_markup(self):
        dyesub_path = ROOT / "pkgroot/Library/Printers/Gutenprint/share/dyesub-backend-only.txt"
        dyesub_models = [line.strip().lower() for line in dyesub_path.read_text().splitlines() if line.strip()]
        self.assertEqual(len(dyesub_models), 171)

        search_pages = [
            DOCS / "index.html",
            DOCS / "apple" / "index.html",
            DOCS / "fix" / "printer-not-working-after-macos-update" / "index.html",
            DOCS / "fix" / "macos-28-printer-drivers" / "index.html",
        ] + [DOCS / lang / "index.html" for lang in LANGS if lang != "en"]

        for page_path in search_pages:
            with self.subTest(page=str(page_path.relative_to(ROOT))):
                text = page_path.read_text(encoding="utf-8")
                self.assertIn('<div id="empty" class="search-empty hidden" role="status"></div>', text)
                self.assertIn(".search-empty{", text)
                self.assertIn("classifyUnsupported(", text)
                self.assertIn("printer_request", text)
                for mid in ("canon-cp740", "canon-cp220", "dnp-ds620", "kodak-6850", "yashica-yp120"):
                    self.assertIn(f'"{mid}"', text)
                # Confirm full list is embedded
                self.assertIn(json.dumps(dyesub_models, separators=(",", ":")), text)


if __name__ == "__main__":
    unittest.main()
