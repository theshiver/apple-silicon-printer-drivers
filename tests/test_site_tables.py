"""Tests for the shared focusable scrollable table helper and generated HTML tables."""

import pathlib
import sys
import unittest
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "site"))

from table_helper import render_table


class TableInspector(HTMLParser):
    """Parse HTML and inspect all tables, table-wrap regions, captions, th cells, and IDs."""

    def __init__(self):
        super().__init__()
        self.ids = []
        self.tables = []
        self._stack = []
        self._current_wrap = None
        self._current_table = None
        self._in_caption = False
        self._caption_buf = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        if "id" in attr_map:
            self.ids.append(attr_map["id"])

        classes = set(attr_map.get("class", "").split())
        if tag == "div" and "table-wrap" in classes:
            self._current_wrap = attr_map
        elif tag == "table":
            self._current_table = {
                "wrap": self._current_wrap,
                "table_attrs": attr_map,
                "caption": None,
                "ths": [],
            }
            self.tables.append(self._current_table)
        elif tag == "caption" and self._current_table is not None:
            self._in_caption = True
            self._caption_buf = []
            self._current_table["caption"] = {"attrs": attr_map, "text": ""}
        elif tag == "th" and self._current_table is not None:
            self._current_table["ths"].append(attr_map)

        self._stack.append((tag, classes))

    def handle_data(self, data):
        if self._in_caption:
            self._caption_buf.append(data)

    def handle_endtag(self, tag):
        if tag == "caption" and self._in_caption:
            self._in_caption = False
            if self._current_table and self._current_table["caption"] is not None:
                self._current_table["caption"]["text"] = "".join(self._caption_buf).strip()
        elif tag == "table":
            self._current_table = None

        while self._stack:
            popped_tag, classes = self._stack.pop()
            if popped_tag == "div" and "table-wrap" in classes:
                self._current_wrap = None
            if popped_tag == tag:
                break


class RenderTableUnitTest(unittest.TestCase):
    def test_basic_comparison_table(self):
        markup = render_table(
            "Comparison of options",
            ["Option", "Works?"],
            [["<strong>Native</strong>", "Yes"]],
            caption_id="table-opts",
        )
        parser = TableInspector()
        parser.feed(markup)
        self.assertEqual(len(parser.tables), 1)
        tbl = parser.tables[0]
        self.assertIsNotNone(tbl["wrap"])
        self.assertEqual(tbl["wrap"].get("role"), "region")
        self.assertEqual(tbl["wrap"].get("tabindex"), "0")
        self.assertEqual(tbl["wrap"].get("aria-labelledby"), "table-opts")
        self.assertNotIn("plain-table", tbl["table_attrs"].get("class", ""))
        self.assertEqual(tbl["caption"]["attrs"].get("id"), "table-opts")
        self.assertEqual(tbl["caption"]["text"], "Comparison of options")
        self.assertEqual([th.get("scope") for th in tbl["ths"]], ["col", "col"])

    def test_plain_and_hidden_caption_flags(self):
        markup = render_table(
            "Error table & <details>",
            ["Error", "Fix"],
            [["Oops", "Install"]],
            plain=True,
            hide_caption=True,
        )
        parser = TableInspector()
        parser.feed(markup)
        tbl = parser.tables[0]
        self.assertIn("plain-table", tbl["table_attrs"].get("class", "").split())
        self.assertIn("sr-only", tbl["caption"]["attrs"].get("class", "").split())
        self.assertEqual(tbl["caption"]["text"], "Error table & <details>")
        self.assertEqual(tbl["wrap"].get("aria-labelledby"), tbl["caption"]["attrs"].get("id"))

    def test_stack_mode_adds_data_l_attributes(self):
        markup = render_table(
            "Your options",
            ["Option", "Cost"],
            [["This package", "Free"]],
            caption_id="table-options",
            stack=True,
            hide_caption=True,
        )
        self.assertIn('class="stack"', markup)
        self.assertIn('data-l="Option"', markup)
        self.assertIn('data-l="Cost"', markup)


class GeneratedDocsTablesTest(unittest.TestCase):
    def _target_pages(self):
        pages = [DOCS / "index.html"]
        for lang in ("de", "fr", "es", "it", "pl", "ru", "tr"):
            pages.append(DOCS / lang / "index.html")
        pages.extend(sorted((DOCS / "fix").glob("*/index.html")))
        return pages

    def test_all_generated_tables_are_accessible_and_focusable(self):
        total_tables = 0
        for page_path in self._target_pages():
            self.assertTrue(page_path.exists(), f"Missing generated page: {page_path}")
            parser = TableInspector()
            parser.feed(page_path.read_text(encoding="utf-8"))

            # All IDs on a page must be unique
            self.assertEqual(
                len(parser.ids),
                len(set(parser.ids)),
                f"Duplicate IDs found in {page_path}: {parser.ids}",
            )

            for idx, tbl in enumerate(parser.tables):
                total_tables += 1
                ctx = f"{page_path} table #{idx + 1}"
                wrap = tbl["wrap"]
                self.assertIsNotNone(wrap, f"Raw <table> outside .table-wrap in {ctx}")
                self.assertEqual(wrap.get("tabindex"), "0", f"Missing tabindex=0 in {ctx}")
                self.assertEqual(wrap.get("role"), "region", f"Missing role=region in {ctx}")

                caption = tbl["caption"]
                self.assertIsNotNone(caption, f"Missing <caption> in {ctx}")
                cid = caption["attrs"].get("id")
                self.assertTrue(cid, f"Missing caption id in {ctx}")
                self.assertEqual(
                    wrap.get("aria-labelledby"),
                    cid,
                    f"aria-labelledby does not match caption id in {ctx}",
                )
                self.assertTrue(caption["text"], f"Empty caption text in {ctx}")

                self.assertTrue(tbl["ths"], f"No <th> headers found in {ctx}")
                for th in tbl["ths"]:
                    self.assertEqual(th.get("scope"), "col", f"Missing scope='col' on <th> in {ctx}")

        # 8 home pages (1 table each) + 5 tables across fix guides = 13 tables
        self.assertEqual(total_tables, 13)


if __name__ == "__main__":
    unittest.main()
