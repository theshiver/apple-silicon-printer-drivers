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
    "HP": {
        "title": "HP Printer Drivers for Mac: LaserJet & DeskJet on macOS 27",
        "desc": "Your old LaserJet or DeskJet works on macOS 27 again. Free Apple Silicon drivers for {n} HP printers, with no Rosetta, no HP Smart and no account.",
        "h1": "HP printer drivers for Mac: bring your LaserJet or DeskJet back",
        "lead": "HP built that LaserJet to last. A macOS update shouldn't be what ends it. Get {n} HP printers running on Apple Silicon with one free download.",
        "sections": """
<h2>Good news for old HPs</h2>
<div class="cards">
<div><strong>The classic LaserJets are back</strong>LaserJet 1018, 1020, P1005 and P1006 included. They need firmware at every start, and the driver loads it for you.</div>
<div><strong>Now with 177 USB inkjets</strong>DeskJet, Photosmart, PSC and Smart Tank models joined in version 2.1.4.</div>
<div><strong>No HP Smart, no HP account</strong>Just a driver. Install it, plug in your printer and press Print.</div>
<div><strong>Your LaserJet, on your iPhone</strong>Your Mac can share it with every iPhone and iPad at home. <a href="{base}/print-from-iphone/">Set it up</a></div>
</div>

<h2>What HP owners say</h2>
<div class="cards">
<div><strong>HP LaserJet P1006</strong>“It works flawlessly! [...] Print quality is excellent, and the whole process is actually noticeably faster than with my old driver.” <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/26">GitHub</a></div>
<div><strong>HP LaserJet Pro M201dw</strong>“Works perfectly! [...] Now, I'm back to using it via USB thanks to you! :)” <a href="https://www.reddit.com/r/MacOS/comments/1wkofbi/old_printer_says_software_is_not_compatible_with/">Reddit</a></div>
<div><strong>HP LaserJet 1022</strong>“I just used this with an HP LaserJet 1022. It worked great. Thanks!” <a href="https://www.reddit.com/r/MacOS/comments/1wkofbi/old_printer_says_software_is_not_compatible_with/">Reddit</a></div>
<div><strong>HP LaserJet 1020</strong>“awesome! it is now working. Thank you very much!” <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/14">GitHub</a></div>
</div>

<h2>Is your HP here?</h2>
<p>Very likely. Start with the favorites, or search the full list below:</p>
<ul>
<li><strong>Small LaserJets:</strong> <a href="{base}/hp/laserjet-1018/">1018</a>, <a href="{base}/hp/laserjet-1020/">1020</a>, <a href="{base}/hp/laserjet-1022/">1022</a>, <a href="{base}/hp/laserjet-p1005/">P1005</a>, <a href="{base}/hp/laserjet-p1006/">P1006</a>, <a href="{base}/hp/laserjet-p1007/">P1007</a></li>
<li><strong>LaserJet Pro and MFP:</strong> <a href="{base}/hp/laserjet-pro-m12w/">M12w</a>, <a href="{base}/hp/laserjet-pro-m12a/">M12a</a>, <a href="{base}/hp/laserjet-pro-p1102w/">P1102w</a>, <a href="{base}/hp/laserjet-pro-m201dw/">M201dw</a>, <a href="{base}/hp/laserjet-m1005-mfp/">M1005</a>, <a href="{base}/hp/laserjet-professional-m1212nf-mfp/">M1212nf</a></li>
<li><strong>Inkjets:</strong> <a href="{base}/hp/deskjet-1200-series/">DeskJet 1200</a>, <a href="{base}/hp/deskjet-2130-series/">DeskJet 2130</a>, <a href="{base}/hp/deskjet-2300-series/">DeskJet 2300</a>, <a href="{base}/hp/psc-1300-series/">PSC 1300</a>, <a href="{base}/hp/smart-tank-500-series/">Smart Tank 500</a></li>
</ul>

<h2>If your HP needs a nudge</h2>

<h3>The job finishes, but no page comes out</h3>
<p>Check that you picked your exact model, since a 1022 driver won't wake up a 1020. Then switch the printer off and on, give it half a minute and print again.</p>

<h3>Your Mac keeps offering the old HP driver</h3>
<p>Choose the new one yourself: Add Printer → your HP → Use → Select Software…. Search for the number, for example <strong>2055</strong>, and click Add.</p>

<h3>Looking for HP Printer Drivers 5.1?</h3>
<p>That was Apple's old package. Here's <a href="{base}/fix/apple-hp-printer-drivers-mac/">what happened to it and what to use now</a>.</p>
""",
        "models_h2": "All {n} supported HP printers",
        "faq": [
            ("Will my old LaserJet work on macOS 27?",
             "If it's one of the {n} HP models on this page, there's a native Apple Silicon driver for it. Install the package, plug the printer in and print."),
            ("Do I need HP Smart or an HP account?",
             "No. There's no app to sign in to. You print from any Mac app, the way you always have."),
            ("My HP has AirPrint. Is this still useful?",
             "Yes, if you like USB. AirPrint only works over the network, so a printer on a cable needs a driver. If AirPrint over Wi-Fi already does the job, keep using it."),
            ("Can I scan with my HP all-in-one?",
             "The package is made for printing. Try Image Capture on your Mac for scanning."),
            ("How do I print from an iPhone to an old LaserJet?",
             'Let your Mac do the sharing. Switch the printer on in the Print from iPhone &amp; iPad app that comes with the driver, and keep the Mac awake. <a href="{base}/print-from-iphone/">See the steps</a>'),
        ],
    },
    "Canon": {
        "title": "Canon Printer Drivers for Mac: Free PIXMA Fix for macOS 27",
        "desc": "Get your Canon PIXMA printing on macOS 27 again. A free Apple Silicon driver for {n} PIXMA, MAXIFY and older Canon printers. No Rosetta needed.",
        "h1": "Canon printer drivers for Mac: your PIXMA prints again",
        "lead": "Your PIXMA still has plenty of prints left in it. This free driver brings {n} Canon models to Apple Silicon Macs, from the MP250 to the Pro9000, and takes minutes to install.",
        "sections": """
<h2>Everything your PIXMA was missing</h2>
<div class="cards">
<div><strong>PIXMA, MAXIFY and the classics</strong>One download covers MG, MX, MP, iP, TS and G series, and goes all the way back to the BJC.</div>
<div><strong>Canon's old driver, out of the way</strong>It can block USB on a new Mac. The installer spots it, moves it to a backup and clears the path.</div>
<div><strong>Real print settings</strong>Paper, quality and color are right there in the Mac print window.</div>
<div><strong>Hello, iPhone</strong>Share a USB PIXMA from your Mac and it appears on your iPhone and iPad. <a href="{base}/print-from-iphone/">Here's how</a></div>
</div>

<h2>Loved by Canon owners</h2>
<div class="cards">
<div><strong>Canon PIXMA MP240</strong>“I just printed a page with my old Canon MP240 and it worked. Thanks” <a href="https://www.reddit.com/r/MacOS/comments/1wkofbi/old_printer_says_software_is_not_compatible_with/">Reddit</a></div>
<div><strong>Canon PIXMA G3010</strong>“After installing the app, i see it as an airprint printer in my iPhone! Yay!” <a href="https://www.reddit.com/r/MacOS/comments/1xpa11l/update_on_the_free_fix_for_software_is_not/">Reddit</a></div>
<div><strong>Canon PIXMA MX885</strong>“[...] after updating to macOS 27 the original printer driver of my Canon MX885 didn't work anymore. And with Gutenprint I was able to get it work again :-)” <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/19">GitHub</a></div>
<div><strong>Canon PIXMA MG7120</strong>“This now appears to be working in 1.3.7 Thank you for the fix!” <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/1">GitHub</a></div>
</div>

<h2>Popular Canon printers</h2>
<ul>
<li><strong>PIXMA all-in-ones:</strong> <a href="{base}/canon/pixma-g3010/">G3010</a>, <a href="{base}/canon/pixma-mp495/">MP495</a>, <a href="{base}/canon/pixma-mp250/">MP250</a>, <a href="{base}/canon/pixma-mp560/">MP560</a>, <a href="{base}/canon/pixma-mg5150/">MG5150</a>, <a href="{base}/canon/pixma-mg5250/">MG5250</a></li>
<li><strong>With fax, for the home office:</strong> <a href="{base}/canon/mx340-series/">MX340</a>, <a href="{base}/canon/mx410-series/">MX410</a>, <a href="{base}/canon/mx870-series/">MX870</a>, <a href="{base}/canon/pixma-mx885/">MX885</a></li>
<li><strong>Photo and compact:</strong> <a href="{base}/canon/pro9000-mk-ii-series/">Pro9000 Mark II</a>, <a href="{base}/canon/pixma-ip4700/">iP4700</a>, <a href="{base}/canon/ip2800-series/">iP2800</a></li>
</ul>
<p>Your Mac may use the family name, so an MX885 can show up as "Canon MX880 series". Same printer, same driver.</p>

<h2>Quick answers for common hiccups</h2>

<h3>Your Canon doesn't show up after installing</h3>
<p>Restart the Mac once, then unplug the printer and plug it back in. That clears the last of Canon's old driver.</p>

<h3>The printer says "Processing", then stops</h3>
<p>Set Color Model to color and Resolution to Automatic, then print again. Some models, like the MX885, don't accept Grayscale.</p>

<h3>LibreOffice hides the print settings</h3>
<p>Open the file in Preview and press <strong>Command + P</strong>. All the settings are under Printer Options.</p>
""",
        "models_h2": "All {n} supported Canon printers",
        "faq": [
            ("Is there a Canon PIXMA driver for Apple Silicon?",
             "Yes, right here. It runs natively on every M-series Mac, so your PIXMA doesn't depend on Rosetta or on macOS 28 keeping it."),
            ("Will I lose Canon's original files?",
             "No. If the installer finds Canon's old driver, it moves the files to a backup folder on your Mac."),
            ("Can I see my ink levels?",
             "Print a nozzle check from the printer. It shows you at a glance which color is running low."),
            ("Can I still scan with my PIXMA?",
             "This driver is all about printing. For scans, give Image Capture a try. It's already on your Mac."),
            ("Which Canon printers aren't covered?",
             "Small lasers such as the LBP2900 and LBP6030, imageCLASS MF lasers, and SELPHY CP photo printers. Everything we support is in the list above."),
        ],
    },
    "Samsung": {
        "title": "Samsung Printer Drivers for Mac: Free Fix for macOS 27",
        "desc": "Samsung laser stopped by macOS 27? Free Apple Silicon drivers for {n} ML, SCX, CLP and Xpress printers. Install once and print, without Rosetta.",
        "h1": "Samsung printer drivers for Mac: laser printing is back",
        "lead": "Samsung stopped making printers, but yours still works. Give it a modern Mac driver: {n} Samsung lasers, ready for Apple Silicon, free.",
        "sections": """
<h2>A new driver for a printer worth keeping</h2>
<div class="cards">
<div><strong>It speaks Samsung</strong>Most of these lasers only understand Samsung's own language, SPL. This driver is fluent in it, natively on Apple Silicon.</div>
<div><strong>Black and white or color</strong>From the tiny ML-1640 to color CLP and CLX models, all in the same installer.</div>
<div><strong>Wireless, even without Wi-Fi</strong>Plug your Samsung into the Mac and print to it from your iPhone or iPad. <a href="{base}/print-from-iphone/">Learn how</a></div>
<div><strong>Costs less than a toner</strong>It's free. Open source, notarized by Apple, and nothing to sign up for.</div>
</div>

<h2>Samsung owners like it</h2>
<div class="cards">
<div><strong>Samsung ML-1865W</strong>“Samsung ML-1865W worked right away! The printer worked perfectly until a few months ago and nothing would fix it until this.” <a href="https://www.reddit.com/r/MacOS/comments/1wkofbi/old_printer_says_software_is_not_compatible_with/">Reddit</a></div>
<div><strong>Samsung ML-1865</strong>“Thank you for the quick support! ML-1865 (ML-1860 Series) is now detected with driver 2.0.0 on macOS 27.” <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues/20">GitHub</a></div>
</div>

<h2>Pick your Samsung</h2>
<ul>
<li><strong>Xpress:</strong> <a href="{base}/samsung/m2020-series/">M2020</a>, <a href="{base}/samsung/m2070-series/">M2070</a>, <a href="{base}/samsung/m267x-287x-series/">M267x and M287x</a></li>
<li><strong>SCX all-in-ones:</strong> <a href="{base}/samsung/scx-3400/">SCX-3400</a>, <a href="{base}/samsung/scx-3200/">SCX-3200</a>, <a href="{base}/samsung/scx-4200/">SCX-4200</a>, <a href="{base}/samsung/scx-4521f/">SCX-4521F</a>, <a href="{base}/samsung/scx-4623f/">SCX-4623F</a></li>
<li><strong>ML lasers:</strong> <a href="{base}/samsung/ml-1640/">ML-1640</a>, <a href="{base}/samsung/ml-1670/">ML-1670</a>, <a href="{base}/samsung/ml-1865/">ML-1865</a></li>
<li><strong>Color:</strong> <a href="{base}/samsung/clp-315/">CLP-315</a>, <a href="{base}/samsung/clp-325/">CLP-325</a>, <a href="{base}/samsung/clp-365/">CLP-365</a></li>
</ul>
<p>Extra letters like W or F usually just mean Wi-Fi or fax. For an M2020W, pick M2020 Series. For an SCX-3405W, pick SCX-3400.</p>

<h2>Small fixes that get you printing</h2>

<h3>"Filter failed", or the old printer won't print</h3>
<p>That entry still uses Samsung's old driver. Remove it in Printers &amp; Scanners and add the printer again. <a href="{base}/fix/filter-failed-mac-printer/">More on Filter failed</a></p>

<h3>"The software for the printer was installed incorrectly"</h3>
<p>Update to the latest version, then remove your Samsung and add it again. This one was fixed in 2.0.4.</p>

<h3>Your Wi-Fi Samsung needs a driver</h3>
<p>Select it in Add Printer, choose Select Software… under Use and search for the number, for example <strong>2070</strong>.</p>
""",
        "models_h2": "All {n} supported Samsung printers",
        "faq": [
            ("Where can I get a Samsung printer driver for macOS 27?",
             "You're in the right place. Download the free package above and it adds native drivers for {n} Samsung models."),
            ("Does it work with Samsung color lasers?",
             "Yes. CLP models such as the CLP-315, CLP-325 and CLP-365 are included, and so are several CLX all-in-ones."),
            ("Can I scan with my SCX or M2070?",
             "Printing is what this driver does. To scan, see if Image Capture on your Mac finds your Samsung."),
            ("Can my iPhone print to a USB Samsung?",
             'Yes, with your Mac in the middle. Turn the printer on in the Print from iPhone &amp; iPad app and leave the Mac awake. <a href="{base}/print-from-iphone/">Take a look</a>'),
            ("My Samsung isn't in the list. What now?",
             'Search for the number without the last letters first. If it still isn\'t there, like the ML-2850D, <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues">ask for it on GitHub</a>. Several models here were added that way.'),
        ],
    },
    "Epson": {
        "title": "Epson Printer Drivers for Mac: Stylus & Photo on macOS 27",
        "desc": "Old Epson, new Mac? Free Apple Silicon drivers for {n} Epson printers, from Stylus and WorkForce to Stylus Photo and SureColor. No Rosetta needed.",
        "h1": "Epson printer drivers for Mac: keep your Stylus printing",
        "lead": "Some Epsons are too good to retire. Give yours a native Apple Silicon driver, free, and keep the photos and documents coming. {n} models are ready.",
        "sections": """
<h2>Made for photos, happy with homework</h2>
<div class="cards">
<div><strong>Treat your photos right</strong>Tell the driver what you've loaded, from plain to glossy, luster or matte paper. Nearly every Epson inkjet here has the options.</div>
<div><strong>Right to the edge</strong>Borderless printing on more than 450 Epson inkjets, straight from the Mac print window.</div>
<div><strong>From desk to studio</strong>One download runs a little Stylus C88, a WorkForce 610 and a SureColor P800.</div>
<div><strong>Snap it, print it</strong>Send photos from your iPhone to an older Epson through your Mac. <a href="{base}/print-from-iphone/">See how it works</a></div>
</div>

<h2>What Mac users say about this project</h2>
<div class="cards">
<div><strong>A classic Mac driver developer</strong>“As a developer in the 1990s of classic Mac printer drivers for otherwise unsupported devices, I say: kudos.” <a href="https://www.reddit.com/r/MacOS/comments/1wkofbi/old_printer_says_software_is_not_compatible_with/">Reddit</a></div>
<div><strong>u/SoulfulDeer on r/MacOS</strong>“Apple breaks the printer, random guy fixes 3670 of them. Classic”</div>
</div>
<p>Printing on an Epson again? <a href="https://github.com/theshiver/apple-silicon-printer-drivers/issues">Tell us which one</a>, and your words could be here.</p>

<h2>Which Epson do you have?</h2>
<ul>
<li><strong>Everyday Stylus:</strong> <a href="{base}/epson/stylus-tx650/">TX650</a>, <a href="{base}/epson/stylus-nx420/">NX420</a>, <a href="{base}/epson/stylus-nx515/">NX515</a>, <a href="{base}/epson/stylus-sx115/">SX115</a>, <a href="{base}/epson/stylus-cx8300/">CX8300</a>, <a href="{base}/epson/stylus-dx4400/">DX4400</a>, <a href="{base}/epson/stylus-c88/">C88</a></li>
<li><strong>Photo and pro:</strong> <a href="{base}/epson/stylus-photo-p50/">Stylus Photo P50</a>, <a href="{base}/epson/stylus-photo-r2880/">R2880</a>, <a href="{base}/epson/stylus-photo-r3000/">R3000</a>, <a href="{base}/epson/stylus-pro-3880/">Stylus Pro 3880</a>, <a href="{base}/epson/surecolor-p400/">SureColor P400</a>, <a href="{base}/epson/surecolor-p800/">P800</a></li>
<li><strong>Ink tank:</strong> <a href="{base}/epson/l120/">L120</a>, <a href="{base}/epson/l310/">L310</a>, <a href="{base}/epson/l1800/">L1800</a>, <a href="{base}/epson/expression-et-2550-ecotank/">EcoTank ET-2550</a>, <a href="{base}/epson/expression-et-2750-ecotank/">ET-2750</a></li>
<li><strong>Office:</strong> <a href="{base}/epson/workforce-610/">WorkForce 610</a>, <a href="{base}/epson/stylus-office-bx625fwd/">Stylus Office BX625FWD</a></li>
</ul>

<h2>Get the best out of your Epson</h2>

<h3>Black looks faint or missing</h3>
<p>Epsons that have been resting often have a dry nozzle. Print a nozzle check from the printer, clean the head if there are gaps, and try again.</p>

<h3>Photos come out dull</h3>
<p>Match Media Type to the paper in the tray and raise Print Quality. Both are in the print window, under Printer Options.</p>

<h3>You found Epson Printer Drivers v3.3</h3>
<p>That Apple download <a href="https://support.apple.com/en-us/106433">stops at macOS 11</a>. On a newer Mac, use the driver on this page instead.</p>
""",
        "models_h2": "All {n} supported Epson printers",
        "faq": [
            ("Is there an Epson Stylus driver for Apple Silicon Macs?",
             "Yes. This free package has native drivers for Stylus, Stylus Photo, Stylus Office and Stylus Pro models, with no Rosetta involved."),
            ("Should I use Epson's own driver or this one?",
             "If Epson offers a current macOS driver for your model, start there, since it comes with extras like ink levels. If your Epson has been left out, this one is for you."),
            ("Can I print borderless photos?",
             "Yes, on more than 450 Epson inkjets. Pick your photo paper under Media Type and turn on Borderless in the print window."),
            ("Does the scanner on my Stylus or WorkForce still work?",
             "This package handles the printing side. Open Image Capture on your Mac to see if it finds the scanner."),
            ("Can I print from my iPhone to an old Epson?",
             'Absolutely. Your Mac passes the job along, so the printer doesn\'t need AirPrint. Keep the Mac awake while you print. <a href="{base}/print-from-iphone/">Set it up</a>'),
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
