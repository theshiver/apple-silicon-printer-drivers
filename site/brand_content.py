"""Brand-specific text for the English brand pages (/canon/, /hp/, ...).

A brand without an entry keeps the generic template from site/i18n/en.json. Translated pages always do.
Every field is optional, and a missing one falls back to the generic text:

    "Canon": {
        "title": "...",         # plain text, at most 65 characters
        "desc": "...",          # plain text, meta description
        "h1": "...",            # plain text
        "lead": "...",          # HTML, the paragraph under the h1
        "sections": "...",      # HTML, starts with an <h2>; replaces the iPhone section above the model list
        "models_h2": "...",     # plain text
        "models_intro": "...",  # HTML
        "faq": [("Question?", "Answer")],  # replaces the generic FAQ; the answer may hold links, no block tags
    },

{n} (number of models), {b} (brand) and {base} (site address) are filled in, so counts can't go stale.
Write &amp; and &lt; in the HTML fields.
"""
import html
import re

PLAIN = {"title", "desc", "h1", "models_h2"}
HTML_FIELDS = {"lead", "sections", "models_intro"}
TITLE_MAX = 65

BRAND_CONTENT = {}


def plain(markup):
    """HTML to the text a reader sees, for the FAQ structured data."""
    return html.unescape(re.sub(r"<[^>]+>", "", markup))


def brand_content(brand, n, base, content=None):
    """The brand's entry with placeholders filled in, or {}. Stops the build on a mistake in the entry."""
    entry = (BRAND_CONTENT if content is None else content).get(brand)
    if not entry:
        return {}
    unknown = set(entry) - PLAIN - HTML_FIELDS - {"faq"}
    if unknown:
        raise ValueError(f"brand_content {brand}: unknown fields {sorted(unknown)}")

    def fill(text):
        for k, v in {"n": n, "b": brand, "base": base}.items():
            text = text.replace("{" + k + "}", str(v))
        left = re.search(r"\{\w+\}", text)
        if left:
            raise ValueError(f"brand_content {brand}: unknown placeholder {left[0]}")
        return text

    out = {k: [(fill(q), fill(a)) for q, a in v] if k == "faq" else fill(v) for k, v in entry.items()}
    if len(out.get("title", "")) > TITLE_MAX:
        raise ValueError(f"brand_content {brand}: title is over {TITLE_MAX} characters")
    if "sections" in out and not out["sections"].lstrip().startswith("<h2>"):
        raise ValueError(f"brand_content {brand}: sections must start with an <h2>")
    return out
