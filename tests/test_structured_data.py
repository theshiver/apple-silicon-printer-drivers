"""Validate unified @graph JSON-LD structured data across generated docs/ pages."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
BASE = "https://macprinterdrivers.com"
REPO = "https://github.com/theshiver/apple-silicon-printer-drivers"
COFFEE = "https://buymeacoffee.com/cancetin"
ALLOWED_SAME_AS = {REPO, "https://cancetin.com/", COFFEE}

LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)


def url_to_html_path(url: str) -> Path:
    assert url.startswith(BASE + "/"), f"Unexpected URL: {url}"
    rel = url[len(BASE) + 1 :]
    if not rel:
        return DOCS / "index.html"
    return DOCS / rel.rstrip("/") / "index.html"


def indexed_urls() -> tuple[list[str], list[str]]:
    pages = re.findall(r"<loc>([^<]+)</loc>", (DOCS / "sitemap-pages.xml").read_text())
    models = re.findall(r"<loc>([^<]+)</loc>", (DOCS / "sitemap-models.xml").read_text())
    return pages, models


def extract_graph(html_path: Path) -> tuple[str, dict]:
    text = html_path.read_text()
    matches = LD_RE.findall(text)
    assert len(matches) == 1, f"Expected 1 JSON-LD script in {html_path}, found {len(matches)}"
    raw = matches[0]
    assert "</" not in raw, f"Unescaped </ sequence found inside JSON-LD in {html_path}"
    data = json.loads(raw)
    assert isinstance(data, dict), f"Top-level JSON-LD must be an object in {html_path}, got {type(data)}"
    assert data.get("@context") == "https://schema.org", f"Unexpected @context in {html_path}"
    assert isinstance(data.get("@graph"), list), f"Missing @graph list in {html_path}"
    return raw, data


def has_nested_context(obj) -> bool:
    if isinstance(obj, dict):
        if "@context" in obj:
            return True
        return any(has_nested_context(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_nested_context(item) for item in obj)
    return False


class StructuredDataTest(unittest.TestCase):
    def test_all_indexed_pages_have_valid_graph_and_shared_entities(self):
        pages, models = indexed_urls()
        all_urls = pages + models
        self.assertEqual(len(pages), 55)
        self.assertEqual(len(models), 78)
        self.assertEqual(len(all_urls), 133)

        software_nodes = []
        tech_articles = []

        for url in all_urls:
            html_path = url_to_html_path(url)
            self.assertTrue(html_path.exists(), f"Missing generated HTML for {url}: {html_path}")
            _raw, data = extract_graph(html_path)
            graph = data["@graph"]

            self.assertFalse(
                has_nested_context(graph),
                f"Repeated @context found inside @graph nodes for {url}",
            )

            by_type = {}
            for node in graph:
                by_type.setdefault(node.get("@type"), []).append(node)

            # Shared Organization, WebSite, Person nodes on 100% of indexed pages
            self.assertEqual(len(by_type.get("Organization", [])), 1, f"Missing Organization on {url}")
            org = by_type["Organization"][0]
            self.assertEqual(org.get("@id"), f"{BASE}/#organization")
            self.assertIn(REPO, org.get("sameAs", []))
            self.assertIn("https://cancetin.com/", org.get("sameAs", []))
            self.assertTrue(set(org.get("sameAs", [])).issubset(ALLOWED_SAME_AS))

            self.assertEqual(len(by_type.get("WebSite", [])), 1, f"Missing WebSite on {url}")
            ws = by_type["WebSite"][0]
            self.assertEqual(ws.get("@id"), f"{BASE}/#website")
            self.assertEqual(ws.get("publisher"), {"@id": f"{BASE}/#organization"})
            action = ws.get("potentialAction")
            self.assertIsInstance(action, dict, f"Missing SearchAction on {url}")
            self.assertEqual(action.get("@type"), "SearchAction")
            target = action.get("target")
            url_template = target.get("urlTemplate") if isinstance(target, dict) else target
            self.assertEqual(url_template, f"{BASE}/?q={{search_term_string}}")

            self.assertEqual(len(by_type.get("Person", [])), 1, f"Missing Person on {url}")
            person = by_type["Person"][0]
            self.assertEqual(person.get("@id"), f"{BASE}/#person")
            self.assertTrue(set(person.get("sameAs", [])).issubset(ALLOWED_SAME_AS))

            for node in by_type.get("SoftwareApplication", []):
                software_nodes.append((url, node))
            for node in by_type.get("TechArticle", []):
                tech_articles.append((url, node))

        # 5 indexed homepages + 1 /apple/ + 78 indexed model pages = 84 SoftwareApplication nodes
        self.assertGreaterEqual(len(software_nodes), 83)
        required_sw_fields = (
            "url",
            "description",
            "image",
            "license",
            "author",
            "publisher",
            "softwareRequirements",
            "downloadUrl",
            "softwareVersion",
            "offers",
            "sameAs",
        )
        for url, node in software_nodes:
            for field in required_sw_fields:
                self.assertIn(field, node, f"SoftwareApplication on {url} missing {field}")
                self.assertTrue(node[field], f"SoftwareApplication on {url} has empty {field}")
            self.assertEqual(node["author"], {"@id": f"{BASE}/#person"})
            self.assertEqual(node["publisher"], {"@id": f"{BASE}/#organization"})
            self.assertTrue(set(node["sameAs"]).issubset(ALLOWED_SAME_AS))

        # All 7 TechArticle nodes on /fix/*
        self.assertEqual(len(tech_articles), 7)
        for url, node in tech_articles:
            for field in ("publisher", "image", "mainEntityOfPage", "author"):
                self.assertIn(field, node, f"TechArticle on {url} missing {field}")
            self.assertEqual(node["author"], {"@id": f"{BASE}/#person"})
            self.assertEqual(node["publisher"], {"@id": f"{BASE}/#organization"})
            self.assertEqual(node["mainEntityOfPage"], {"@type": "WebPage", "@id": url})

    def test_apple_and_brands_pages_have_full_entities(self):
        _raw, apple_data = extract_graph(DOCS / "apple" / "index.html")
        apple_types = {node.get("@type") for node in apple_data["@graph"]}
        for expected in (
            "Organization",
            "WebSite",
            "Person",
            "SoftwareApplication",
            "FAQPage",
            "HowTo",
            "BreadcrumbList",
        ):
            self.assertIn(expected, apple_types, f"/apple/ missing {expected}")

        _raw, brands_data = extract_graph(DOCS / "brands" / "index.html")
        brands_types = {node.get("@type") for node in brands_data["@graph"]}
        for expected in (
            "Organization",
            "WebSite",
            "Person",
            "CollectionPage",
            "ItemList",
            "BreadcrumbList",
        ):
            self.assertIn(expected, brands_types, f"/brands/ missing {expected}")

    def test_no_unrated_review_or_fabricated_rating_nodes(self):
        pages, models = indexed_urls()
        for url in pages + models:
            _raw, data = extract_graph(url_to_html_path(url))
            graph = data["@graph"]
            self.assertFalse(
                any(n.get("@type") == "Review" for n in graph),
                f"Unrated Review node must not be emitted on {url}",
            )
            self.assertFalse(
                any(n.get("@type") == "AggregateRating" for n in graph),
                f"AggregateRating must not be fabricated on {url}",
            )

    def test_no_conflicting_or_duplicate_ids_across_locales(self):
        seen_by_id = {}
        pages_to_check = [
            DOCS / "index.html",
            DOCS / "de" / "index.html",
            DOCS / "fr" / "index.html",
            DOCS / "es" / "index.html",
            DOCS / "pl" / "index.html",
            DOCS / "it" / "index.html",
            DOCS / "ru" / "index.html",
            DOCS / "tr" / "index.html",
            DOCS / "apple" / "index.html",
            DOCS / "de" / "apple" / "index.html",
            DOCS / "canon" / "index.html",
            DOCS / "de" / "canon" / "index.html",
            DOCS / "brands" / "index.html",
            DOCS / "de" / "brands" / "index.html",
        ]
        sw_ids = set()
        for html_path in pages_to_check:
            _raw, data = extract_graph(html_path)
            page_ids = set()
            for node in data["@graph"]:
                node_id = node.get("@id")
                if not node_id:
                    continue
                self.assertNotIn(node_id, page_ids, f"Duplicate @id {node_id} on {html_path}")
                page_ids.add(node_id)
                if node.get("@type") == "SoftwareApplication":
                    self.assertNotIn(node_id, sw_ids, f"Duplicate SoftwareApplication @id {node_id} on {html_path}")
                    sw_ids.add(node_id)
                serialized = json.dumps(node, sort_keys=True)
                if node_id in seen_by_id:
                    self.assertEqual(
                        seen_by_id[node_id],
                        serialized,
                        f"Conflicting node definition for shared @id {node_id} on {html_path}",
                    )
                else:
                    seen_by_id[node_id] = serialized

    def test_brand_pages_have_linked_collection_and_accurate_itemlist_count(self):
        for rel, expected_url in (
            ("canon/index.html", f"{BASE}/canon/"),
            ("epson/index.html", f"{BASE}/epson/"),
            ("hp/index.html", f"{BASE}/hp/"),
            ("brother/index.html", f"{BASE}/brother/"),
            ("de/canon/index.html", f"{BASE}/de/canon/"),
        ):
            _raw, data = extract_graph(DOCS / rel)
            by_type = {n.get("@type"): n for n in data["@graph"]}
            self.assertIn("CollectionPage", by_type, f"Missing CollectionPage on {rel}")
            self.assertIn("ItemList", by_type, f"Missing ItemList on {rel}")
            cp = by_type["CollectionPage"]
            il = by_type["ItemList"]
            self.assertEqual(cp.get("@id"), f"{expected_url}#webpage")
            self.assertEqual(cp.get("isPartOf"), {"@id": f"{BASE}/#website"})
            self.assertEqual(cp.get("mainEntity"), {"@id": f"{expected_url}#model-list"})
            self.assertEqual(il.get("@id"), f"{expected_url}#model-list")
            self.assertEqual(il.get("numberOfItems"), len(il.get("itemListElement", [])))
            self.assertGreater(il.get("numberOfItems", 0), 0)

    def test_non_indexed_pages_keep_noindex_and_have_base_graph(self):
        for rel in ("privacy/index.html", "it/index.html", "de/brands/index.html"):
            html_path = DOCS / rel
            text = html_path.read_text()
            self.assertIn('content="noindex, follow"', text, f"Expected noindex, follow on {rel}")
            _raw, data = extract_graph(html_path)
            types = {n.get("@type") for n in data["@graph"]}
            self.assertIn("Organization", types)
            self.assertIn("WebSite", types)


if __name__ == "__main__":
    unittest.main()
