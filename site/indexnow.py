#!/usr/bin/env python3
"""Submits live URLs to IndexNow (Bing, Yandex, Seznam, Naver).
Run after the site is deployed, so the key file is live:

  python3 site/indexnow.py

One-time post-deploy step after adding universal robots noindex to stub pages,
to nudge Bingbot to recrawl and drop previously indexed stubs faster without
repeating on future releases:

  python3 site/indexnow.py --notify-noindexed
"""
import argparse, json, re, pathlib, urllib.request

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs"
BASE = "https://macprinterdrivers.com"
KEY = re.search(r'INDEXNOW_KEY = "([0-9a-f]+)"', (DOCS.parent / "site" / "build-site.py").read_text()).group(1)
BATCH_SIZE = 10000
ROBOTS_NOINDEX_RE = re.compile(
    r'<meta\b[^>]*\bname=["\']robots["\'][^>]*\bcontent=["\'][^"\']*\bnoindex\b[^"\']*["\']'
    r'|<meta\b[^>]*\bcontent=["\'][^"\']*\bnoindex\b[^"\']*["\'][^>]*\bname=["\']robots["\']',
    re.IGNORECASE,
)


def collect_urls(docs_dir=DOCS):
    docs_dir = pathlib.Path(docs_dir)
    seen = set()
    urls = []

    def add(u):
        if u and u not in seen:
            seen.add(u)
            urls.append(u)

    for f in sorted(docs_dir.glob("sitemap-*.xml")):
        for u in re.findall(r"<loc>(.*?)</loc>", f.read_text()):
            add(u)
    add(f"{BASE}/llms.txt")
    add(f"{BASE}/supported-printers.txt")
    return urls


def collect_noindexed_urls(docs_dir=DOCS):
    """Collect canonical URLs for all content pages carrying a robots noindex directive."""
    docs_dir = pathlib.Path(docs_dir)
    urls = []
    for html_file in sorted(docs_dir.rglob("index.html")):
        head = html_file.read_text(errors="replace").split("</head>", 1)[0]
        if ROBOTS_NOINDEX_RE.search(head):
            rel = html_file.relative_to(docs_dir).as_posix()
            url = f"{BASE}/" if rel == "index.html" else f"{BASE}/{rel[:-len('index.html')]}"
            urls.append(url)
    return urls


def submit_urls(urls):
    for i in range(0, len(urls), BATCH_SIZE):
        batch = urls[i:i + BATCH_SIZE]
        body = json.dumps({
            "host": "macprinterdrivers.com",
            "key": KEY,
            "keyLocation": f"{BASE}/{KEY}.txt",
            "urlList": batch,
        }).encode()
        req = urllib.request.Request(
            "https://api.indexnow.org/indexnow",
            body,
            {"Content-Type": "application/json; charset=utf-8", "User-Agent": "apple-silicon-printer-drivers-indexnow/1.0"},
        )
        with urllib.request.urlopen(req) as r:
            print(f"submitted {len(batch)} urls: HTTP {r.status}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Submit site URLs to IndexNow.")
    parser.add_argument(
        "--notify-noindexed",
        action="store_true",
        help="One-time manual run: submit noindexed HTML pages so Bingbot recrawls and drops them faster.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the number of URLs that would be submitted without calling the IndexNow API.",
    )
    args = parser.parse_args(argv)
    urls = collect_noindexed_urls() if args.notify_noindexed else collect_urls()
    if args.dry_run:
        mode = "noindexed" if args.notify_noindexed else "indexed"
        print(f"dry-run ({mode}): {len(urls)} urls")
        return
    submit_urls(urls)


if __name__ == "__main__":
    main()
