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

BRAND_CONTENT = {
    "Brother": {
        "title": "Brother Printer Drivers for Mac: Free Fix for macOS 27",
        "desc": "macOS 27 stopped your Brother printer? Get it printing again with a free Apple Silicon driver for {n} HL, DCP and MFC models. One installer, no Rosetta.",
        "h1": "Brother printer drivers for Mac: print again on macOS 27",
        "lead": "Your Brother isn't broken, and you don't need to buy a new one. One free installer gets {n} HL, DCP and MFC printers working again on Apple Silicon Macs. No Rosetta, no account.",
        "sections": """
<h2>Keep the Brother you already have</h2>
<div class="cards">
<div><strong>Made for Apple Silicon</strong>Native drivers for every M-series Mac. No Rosetta means your printer is ready for macOS 28 too.</div>
<div><strong>One installer, {n} printers</strong>No hunting for the right download. Install it once, and your model is in the list.</div>
<div><strong>Print from your iPhone</strong>Even an old USB Brother can show up on your iPhone and iPad, shared by your Mac. <a href="{base}/print-from-iphone/">See how</a></div>
<div><strong>Free, and safe to install</strong>Open source, and signed and notarized by Apple. No trial, no sign-up.</div>
</div>

<h2>Brother owners are printing again</h2>
<div class="cards">
<div><strong>Brother HL-L2340DW</strong>“It worked on my HL-L2340DW after the os27 update rendered my printer obsolete. [...] Thank you, thank you, thank you!” <a href="https://www.reddit.com/r/MacOS/comments/1wkofbi/old_printer_says_software_is_not_compatible_with/">Reddit</a></div>
<div><strong>Brother DCP-8080DN</strong>“Looks like it works. Thank you so very much! Worth a coffee for sure” <a href="https://www.reddit.com/r/MacOS/comments/1xpa11l/update_on_the_free_fix_for_software_is_not/">Reddit</a></div>
<div><strong>Brother DCP-1610W</strong>“Both scanning and printing worked fine.” <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/74">GitHub</a></div>
<div><strong>Brother MFC-7360N</strong>“The new version worked. Thanks.” <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/28">GitHub</a></div>
</div>

<h2>Find your Brother</h2>
<p>From the little HL-2030 on your desk to the color MFC in the office, your printer is probably here. These are the ones Mac owners download most:</p>
<ul>
<li><strong>HL laser printers:</strong> <a href="{base}/brother/hl-2130-series/">HL-2130</a>, <a href="{base}/brother/hl-2030-series/">HL-2030</a>, <a href="{base}/brother/hl-2240-series/">HL-2240</a>, <a href="{base}/brother/hl-2140-series/">HL-2140</a>, <a href="{base}/brother/hl-1210w-series/">HL-1210W</a>, <a href="{base}/brother/hl-l2300d-series/">HL-L2300D</a></li>
<li><strong>DCP all-in-ones:</strong> <a href="{base}/brother/dcp-7055w/">DCP-7055W</a>, <a href="{base}/brother/dcp-7030/">DCP-7030</a>, <a href="{base}/brother/dcp-7040/">DCP-7040</a>, <a href="{base}/brother/dcp-1610w-series/">DCP-1610W</a></li>
<li><strong>MFC all-in-ones:</strong> <a href="{base}/brother/mfc-7360n/">MFC-7360N</a>, <a href="{base}/brother/mfc-9120cn/">MFC-9120CN</a></li>
</ul>

<h2>Quick fixes if you get stuck</h2>

<h3>Your Mac sees the Brother but doesn't pick a driver</h3>
<p>In Add Printer, select your Brother and choose Select Software… under Use. Type the number, for example <strong>1610</strong>, pick your model and click Add. Done.</p>

<h3>Text prints, but a PDF doesn't</h3>
<p>You have an early version of the driver. Install the latest one over it and print again.</p>

<h3>You see two printers, and one ends in "(Mac)"</h3>
<p>Print to the one without "(Mac)". The other one is for your iPhone and iPad.</p>
""",
        "models_h2": "All {n} supported Brother printers",
        "faq": [
            ("How do I get my Brother printer working on macOS 27?",
             "Download the free installer, open it and restart your Mac once. Then connect your Brother and print. The drivers run natively on Apple Silicon, so you don't need Rosetta."),
            ("Can I print from my iPhone to an older Brother?",
             'Yes. Your Mac can share the printer with your iPhone and iPad, even if it only has USB. Keep the Mac awake on the same Wi-Fi and you\'re set. <a href="{base}/print-from-iphone/">See how</a>'),
            ("Does scanning work too?",
             "This package takes care of printing. For scanning, open Image Capture, which is already on your Mac, and look for your Brother there."),
            ("My Brother has AirPrint. Do I still need this?",
             "If it's on your Wi-Fi and prints with AirPrint, you're already set. This driver is for USB, and for the models AirPrint left behind."),
            ("Which Brother printers aren't covered?",
             "DCP-T and MFC-T ink tank printers, QL label printers, and the MFC-L3750CDW and MFC-L3770CDW, which print with AirPrint. Search the list above to check yours before you download."),
        ],
    },
}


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
