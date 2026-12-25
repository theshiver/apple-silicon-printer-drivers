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
        "title": 'Brother Printer Drivers for macOS 27: Tested Models & Fixes',
        "desc": 'Free Apple Silicon drivers for {n} Brother printers. See which driver your model uses, what owners have printed with, known fixes, and when AirPrint is enough.',
        "h1": 'Brother printer drivers for Mac (Apple Silicon, macOS 27)',
        "lead": 'One free package brings {n} Brother printers back to Apple Silicon Macs without Rosetta. It is mostly for older lasers whose Brother driver was built for Intel Macs. Newer network models may not need it, so check AirPrint first.',
        "sections": """
<h2>Do you need this driver?</h2>
<p><strong>Try AirPrint first if your printer is on your network and supports it.</strong> Go to System Settings → Printers &amp; Scanners → Add Printer, Scanner or Fax…, select the printer, and look for AirPrint under Use. The HL-L2340DW, HL-L2350DW and MFC-L2700DW are among the models Brother lists with AirPrint.</p>
<p><strong>Use this package if</strong> AirPrint isn't offered, you print over USB, or macOS says "The printer software is not compatible with this device".</p>
<p>The package handles printing. It doesn't add scanning or fax.</p>

<h2>Which driver your Brother uses</h2>
<p>Brother printers don't all speak the same language, so the package includes three routes. The installer has the right one for each supported model.</p>
<div class="table-wrap"><table>
<thead><tr><th>Your printer</th><th>Driver</th><th>Models</th><th>Examples</th></tr></thead>
<tbody>
<tr><td>Most compact mono lasers</td><td>brlaser</td><td>97</td><td>HL-2030, HL-2130, HL-2240, HL-L2300D, DCP-7055, DCP-1610W, MFC-7360N</td></tr>
<tr><td>Mostly older or office lasers</td><td>Gutenprint</td><td>51</td><td>HL-1250, HL-2070N, HL-5340D, DCP-8080DN</td></tr>
<tr><td>Models with Brother's PostScript mode (BR-Script3)</td><td>Brother's own printer description file</td><td>45</td><td>HL-4070CDW, MFC-7840W, MFC-8890DW, MFC-9120CN</td></tr>
</tbody></table></div>
<p>Similar names can use different drivers. The HL-2140 uses brlaser, while the HL-2170W uses Gutenprint. Pick your exact model, not the closest number.</p>

<h2>What owners have printed with</h2>
<p>I don't own these printers. These results come from people who tried the driver and reported back.</p>
<div class="table-wrap"><table>
<thead><tr><th>Printer</th><th>Setup</th><th>Result</th></tr></thead>
<tbody>
<tr><td>DCP-1610W</td><td>Wi-Fi, added through Bonjour, version 2.1.2</td><td>Printing worked. The owner could also scan. <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/74">Report</a></td></tr>
<tr><td>MFC-7360N</td><td>macOS 27.0.1, M4 Pro, Ethernet, version 2.0.7</td><td>Printed after the driver was chosen by hand. <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/28">Report</a></td></tr>
<tr><td>MFC-9120CN</td><td>Version 2.1.4</td><td>Prints in color, but light background shading is paler than with the driver Apple provided. <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/76">Report</a></td></tr>
<tr><td>HL-L2340DW</td><td>macOS 27</td><td>Worked after the macOS update had stopped the old driver. <a href="https://www.reddit.com/r/MacOS/comments/1wkofbi/old_printer_says_software_is_not_compatible_with/">Reddit</a></td></tr>
<tr><td>DCP-8080DN</td><td>Setup not given</td><td>Reported as working. <a href="https://www.reddit.com/r/MacOS/comments/1xpa11l/update_on_the_free_fix_for_software_is_not/">Reddit</a></td></tr>
</tbody></table></div>
<p>Not listed here? It may still be supported, but I haven't seen a report for it yet. If you try one, <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues">tell me whether it printed</a>, even if it didn't.</p>

<h2>Brother problems we've seen, and what fixed them</h2>

<h3>Your Mac sees the printer but can't find a driver</h3>
<p>This happened with a DCP-1610W on Wi-Fi. Since version 2.0.7, you can choose the driver without using Terminal:</p>
<ol>
<li>Install the latest package and restart the Mac once.</li>
<li>Open System Settings → Printers &amp; Scanners and click Add Printer, Scanner or Fax….</li>
<li>Select your Brother. Under Use, choose Select Software….</li>
<li>Search for the number, for example <strong>1610</strong>. Pick your model with "macprinterdrivers.com" or "CUPS+Gutenprint" in its name, then click Add.</li>
</ol>
<p>If a Wi-Fi printer keeps disappearing, add it from the IP tab instead. Enter its address and choose HP Jetdirect - Socket. A fixed IP address in your router stops that address from changing.</p>

<h3>Text prints, but a PDF or detailed page doesn't</h3>
<p>The printer clicks, nothing comes out, and the Mac says the job is done. An older brlaser version caused this on the DCP-1610W, and the HL-1110 and HL-1210W share the same print engine. Version 1.3.8 replaced it, and a detailed page that had failed then printed on a DCP-1610W. If you see this, install the latest package over your current one. <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/4">Technical details</a></p>

<h3>There are two printers, and one ends in "(Mac)"</h3>
<p>Print to the one <strong>without</strong> "(Mac)". The other is the copy your Mac shares with iPhones and iPads. An MFC-7360N owner had added that copy to the Mac itself, so jobs seemed to finish but no page came out. Removing it and adding the real printer fixed it.</p>

<h3>The printer shows as Idle when it's switched off</h3>
<p>That status comes from macOS, not from this driver, which only runs while a page is printing.</p>

<h2>Brother printers this package doesn't support</h2>
<ul>
<li><strong>DCP-T and MFC-T ink tank printers,</strong> such as the DCP-T420W and DCP-T536DW. No open source driver covers them. Check Brother's support page for a current Mac driver, or use AirPrint if your model has it.</li>
<li><strong>QL label printers,</strong> such as the QL-1100 and QL-500. They use a different system from page printers.</li>
<li><strong>MFC-L3750CDW and MFC-L3770CDW.</strong> Brother lists both with AirPrint, so connect them to your network and use that.</li>
</ul>

<h2>Most downloaded Brother models</h2>
<p><a href="{base}/brother/hl-2130-series/">HL-2130 series</a> ·
<a href="{base}/brother/hl-2030-series/">HL-2030 series</a> ·
<a href="{base}/brother/dcp-7055w/">DCP-7055W</a> ·
<a href="{base}/brother/dcp-7030/">DCP-7030</a> ·
<a href="{base}/brother/hl-2240-series/">HL-2240 series</a> ·
<a href="{base}/brother/hl-2140-series/">HL-2140 series</a> ·
<a href="{base}/brother/dcp-7040/">DCP-7040</a> ·
<a href="{base}/brother/hl-2240d-series/">HL-2240D series</a> ·
<a href="{base}/brother/hl-1210w-series/">HL-1210W series</a> ·
<a href="{base}/brother/hl-l2300d-series/">HL-L2300D series</a></p>
""",
        "models_h2": 'All {n} supported Brother printers',
        "faq": [
            ('Can I print from an iPhone to a Brother without AirPrint?',
             'Yes, through your Mac. Open the Print from iPhone &amp; iPad app installed with the driver and switch your printer on. Your Mac has to stay awake on the same network. <a href="{base}/print-from-iphone/">See how</a>'),
            ("Should I remove Brother's old driver first?",
             "You don't have to. You can keep the old printer entry until the new one prints, then delete it."),
            ('Is the "Brother 4.5.2" package the same as this one?',
             "No. One owner found that version on their Mac, and it was Brother's own older package. This one is called Mac Printer Drivers."),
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
