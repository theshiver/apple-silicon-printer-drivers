#!/usr/bin/env python3
"""Verifies indexation alignment across docs/, sitemaps, robots.txt, and site/indexnow.py.

Fails with a non-zero exit code if:
  1. Any HTML file in docs/ emits a <meta name="googlebot"> tag.
  2. Indexable content pages (index.html without robots noindex) diverge from
     the union of URLs in sitemap-pages.xml and sitemap-models.xml.
  3. Any non-indexed content page omits "follow" in its robots noindex directive.
  4. docs/404.html lacks a robots noindex directive.
  5. docs/robots.txt blocks crawling with a Disallow rule.
  6. site/indexnow.py's collect_urls() includes any noindexed HTML URL or any
     HTML URL absent from the sitemaps.
"""
import argparse
import html.parser
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_DOCS = ROOT / "docs"
BASE = "https://macprinterdrivers.com"
ALLOWED_NON_HTML_INDEXNOW = {
    f"{BASE}/llms.txt",
    f"{BASE}/supported-printers.txt",
}

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import indexnow


class _MetaHeadParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.metas = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "meta":
            d = {k.lower(): (v or "") for k, v in attrs}
            name = d.get("name", "").strip().lower()
            if name in ("robots", "googlebot"):
                self.metas.append((name, d.get("content", "").strip().lower()))


def parse_robot_metas(html_text):
    head = html_text.split("</head>", 1)[0]
    parser = _MetaHeadParser()
    parser.feed(head)
    return parser.metas


def html_path_to_url(docs_dir, html_file):
    rel = html_file.relative_to(docs_dir).as_posix()
    if rel == "index.html":
        return f"{BASE}/"
    if rel.endswith("/index.html"):
        return f"{BASE}/{rel[:-len('index.html')]}"
    return f"{BASE}/{rel}"


def verify(docs_dir=DEFAULT_DOCS, collect_urls_fn=None):
    docs_dir = pathlib.Path(docs_dir)
    if collect_urls_fn is None:
        collect_urls_fn = lambda: indexnow.collect_urls(docs_dir)

    errors = []

    # 1. Scan every HTML file in docs/ for googlebot meta tags.
    all_html = sorted(docs_dir.rglob("*.html"))
    if not all_html:
        errors.append(f"No HTML files found under {docs_dir}")
        return errors, {}

    googlebot_files = []
    indexable_urls = set()
    noindexed_urls = set()
    bad_noindex_directive = []

    for html_file in all_html:
        metas = parse_robot_metas(html_file.read_text(errors="replace"))
        rel = html_file.relative_to(docs_dir).as_posix()

        if any(name == "googlebot" for name, _ in metas):
            googlebot_files.append(rel)

        robots_contents = [content for name, content in metas if name == "robots"]
        has_noindex = any("noindex" in c for c in robots_contents)

        if html_file.name == "404.html":
            if not has_noindex:
                errors.append(f"{rel} is missing a robots noindex meta tag")
            continue

        # Only index.html files are content pages (root-level verification files
        # like google*.html and yandex_*.html are excluded from sitemap checks).
        if html_file.name != "index.html":
            continue

        url = html_path_to_url(docs_dir, html_file)
        if has_noindex:
            noindexed_urls.add(url)
            if not any("noindex" in c and "follow" in c for c in robots_contents):
                bad_noindex_directive.append((rel, robots_contents))
        else:
            indexable_urls.add(url)

    if googlebot_files:
        sample = ", ".join(googlebot_files[:5])
        errors.append(
            f"Found {len(googlebot_files)} HTML file(s) with a googlebot meta tag (e.g. {sample})"
        )

    if bad_noindex_directive:
        sample = ", ".join(f"{r} ({c})" for r, c in bad_noindex_directive[:5])
        errors.append(
            f"Found {len(bad_noindex_directive)} noindexed content page(s) without 'follow' (e.g. {sample})"
        )

    # 2. Load sitemap URLs from sitemap-pages.xml and sitemap-models.xml.
    sitemap_urls = set()
    sitemap_list = []
    for sm_name in ("sitemap-pages.xml", "sitemap-models.xml"):
        sm_path = docs_dir / sm_name
        if not sm_path.exists():
            errors.append(f"Missing required sitemap: {sm_name}")
            continue
        locs = re.findall(r"<loc>(.*?)</loc>", sm_path.read_text())
        sitemap_list.extend(locs)
        sitemap_urls.update(locs)

    if len(sitemap_list) != len(sitemap_urls):
        errors.append(
            f"Duplicate URLs found across sitemaps ({len(sitemap_list)} entries, {len(sitemap_urls)} unique)"
        )

    missing_from_sitemap = sorted(indexable_urls - sitemap_urls)
    if missing_from_sitemap:
        sample = ", ".join(missing_from_sitemap[:5])
        errors.append(
            f"{len(missing_from_sitemap)} indexable HTML page(s) missing from sitemaps (e.g. {sample})"
        )

    extra_in_sitemap = sorted(sitemap_urls - indexable_urls)
    if extra_in_sitemap:
        sample = ", ".join(extra_in_sitemap[:5])
        errors.append(
            f"{len(extra_in_sitemap)} sitemap URL(s) are noindexed or missing on disk (e.g. {sample})"
        )

    # 3. Verify robots.txt does not block crawling of noindexed pages.
    robots_txt = docs_dir / "robots.txt"
    if not robots_txt.exists():
        errors.append("Missing docs/robots.txt")
    else:
        for line in robots_txt.read_text().splitlines():
            stripped = line.strip()
            if stripped.lower().startswith("disallow:") and stripped.split(":", 1)[1].strip():
                errors.append(f"docs/robots.txt contains a Disallow rule: {stripped}")

    # 4. Verify site/indexnow.py collect_urls() alignment.
    indexnow_urls = collect_urls_fn()
    indexnow_set = set(indexnow_urls)
    if len(indexnow_urls) != len(indexnow_set):
        errors.append("site/indexnow.py collect_urls() returned duplicate URLs")

    noindexed_in_indexnow = sorted(indexnow_set & noindexed_urls)
    if noindexed_in_indexnow:
        sample = ", ".join(noindexed_in_indexnow[:5])
        errors.append(
            f"site/indexnow.py collects {len(noindexed_in_indexnow)} noindexed HTML URL(s) (e.g. {sample})"
        )

    unexpected_in_indexnow = sorted(indexnow_set - sitemap_urls - ALLOWED_NON_HTML_INDEXNOW)
    if unexpected_in_indexnow:
        sample = ", ".join(unexpected_in_indexnow[:5])
        errors.append(
            f"site/indexnow.py collects {len(unexpected_in_indexnow)} URL(s) not in sitemaps or allowlist (e.g. {sample})"
        )

    missing_from_indexnow = sorted((sitemap_urls | ALLOWED_NON_HTML_INDEXNOW) - indexnow_set)
    if missing_from_indexnow:
        sample = ", ".join(missing_from_indexnow[:5])
        errors.append(
            f"site/indexnow.py is missing {len(missing_from_indexnow)} expected URL(s) (e.g. {sample})"
        )

    stats = {
        "total_html": len(all_html),
        "indexable_pages": len(indexable_urls),
        "noindexed_pages": len(noindexed_urls),
        "sitemap_urls": len(sitemap_urls),
        "indexnow_urls": len(indexnow_urls),
    }
    return errors, stats


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify site robots noindex, sitemap, and IndexNow alignment.")
    parser.add_argument("--docs-dir", type=pathlib.Path, default=DEFAULT_DOCS)
    args = parser.parse_args(argv)
    errors, stats = verify(args.docs_dir)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        sys.exit(1)
    print(
        f"OK: {stats['indexable_pages']} indexable pages match {stats['sitemap_urls']} sitemap URLs; "
        f"{stats['noindexed_pages']} pages carry universal robots noindex, follow; "
        f"0 googlebot meta tags across {stats['total_html']} HTML files; "
        f"IndexNow collects {stats['indexnow_urls']} URLs."
    )


if __name__ == "__main__":
    main()
