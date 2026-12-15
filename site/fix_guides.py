"""Error guide pages and Tier-1 model hardware notes for site/build-site.py."""

FIX_GUIDES = [
    {
        "slug": "rosetta-printer-driver-macos-27",
        "published": "2026-11-24",
        "updated": "2026-12-11",
        "title": "Reinstall Rosetta for Printer on macOS 27? Better Native Fix",
        "desc": "Should you reinstall Rosetta 2 on macOS 27 Golden Gate to fix “The printer software is not compatible with this device”, or switch to a native Apple Silicon driver?",
        "keywords": "reinstall rosetta printer macos 27, softwareupdate install-rosetta printer, bad cpu type in executable printer mac, macos 27 golden gate rosetta printer, the printer software is not compatible with this device rosetta",
        "h1": "Should you reinstall Rosetta for your printer on macOS 27?",
        "lead": "macOS 27 Golden Gate drops Rosetta 2 by default during the upgrade, breaking Intel-only printer drivers. Here is when reinstalling Rosetta works, why it stops again in macOS 28, and how to fix your printer natively instead.",
        "sections": [
            (
                "Why macOS 27 Golden Gate broke your printer",
                "<p>Older Canon, Brother, Epson, HP and Samsung drivers ship Intel-only CUPS filters inside <code>/Library/Printers/</code>. "
                "When macOS 27 upgrades without Rosetta 2, CUPS cannot execute those binaries. System Settings shows "
                "<em>“The printer software is not compatible with this device”</em>, or the print queue logs <code>Bad CPU type in executable</code>.</p>"
                "<p>Unlike regular Mac apps, background printer filters do not trigger a macOS popup asking to install Rosetta.</p>",
            ),
            (
                "Option A: Reinstall Rosetta 2 (temporary bridge)",
                "<p>If you only want your vendor driver back for now, Apple still lets you install Rosetta 2 manually in macOS 27:</p>"
                "<pre><button class=\"copy\">Copy</button><code>softwareupdate --install-rosetta --agree-to-license</code></pre>"
                "<ol class=\"steps\">"
                "<li>Run the command above in Terminal and wait for it to finish.</li>"
                "<li>Open <strong>System Settings → Printers &amp; Scanners</strong> and remove the broken printer queue.</li>"
                "<li>Restart your Mac, then add the printer again.</li>"
                "</ol>"
                "<p><strong>Where Rosetta falls short:</strong> some vendor drivers still fail signature or filter checks on macOS 27 even after Rosetta is installed, "
                "and Apple ends general Rosetta support for apps in <strong>macOS 28</strong>. See our <a href=\"/fix/macos-28-printer-drivers/\">macOS 28 printer drivers &amp; Rosetta removal guide</a> for how to check your drivers now.</p>",
            ),
            (
                "Option B: Native Apple Silicon drivers (permanent, no Rosetta)",
                "<p>Instead of translating old Intel filters, you can install native <code>arm64</code> open-source drivers compiled specifically for Apple Silicon Macs "
                "(Gutenprint, brlaser, SpliX and foo2zjs). They run directly on M1–M4+ Macs with no Rosetta dependency and keep working across macOS updates.</p>"
                "<table><thead><tr><th>Approach</th><th>Survives macOS 28?</th><th>Works for older USB printers?</th><th>Setup</th></tr></thead>"
                "<tbody><tr><td><strong>Native Apple Silicon driver</strong></td><td>Yes (native arm64)</td><td>Yes (3,777 models)</td><td>Signed .pkg installer</td></tr>"
                "<tr><td>Reinstall Rosetta 2</td><td>No (Rosetta ends in macOS 28)</td><td>Only if vendor kexts/filters still load</td><td>Terminal command + re-add queue</td></tr>"
                "<tr><td>AirPrint</td><td>Yes (built into macOS)</td><td>Wi-Fi/Ethernet AirPrint printers only</td><td>System Settings → Use: AirPrint</td></tr></tbody></table>",
            ),
        ],
        "faq": [
            (
                "What if reinstalling Rosetta didn't fix my printer?",
                "Remove the old printer entry in System Settings → Printers & Scanners, install the native Apple Silicon driver package above, restart once, and add the printer again, picking the entry for your model with “macprinterdrivers.com” or “CUPS+Gutenprint” in its name.",
            ),
            (
                "Does this driver work alongside Rosetta?",
                "Yes. Native arm64 filters do not conflict with Rosetta 2, and if you had Canon's older Intel USB driver installed, the installer safely moves the blocking kernel extension aside without deleting it.",
            ),
            (
                "Will Apple remove Rosetta completely?",
                "Apple announced that macOS 27 is the final release with general Rosetta 2 support for Intel apps, ending in macOS 28. Native arm64 drivers do not use Rosetta at all.",
            ),
        ],
        "related": [
            ("Printer stopped working on macOS 27 & 28", "/fix/printer-not-working-after-macos-update/"),
            ("macOS 28 printer drivers & Rosetta 2 removal", "/fix/macos-28-printer-drivers/"),
            ("Fix “Stopped - 'Filter' failed” on Mac", "/fix/filter-failed-mac-printer/"),
            ("Fix “Software for this printer isn't available”", "/fix/software-for-this-printer-isnt-available/"),
        ],
        "brands": ["Brother", "Canon", "HP", "Epson", "Samsung"],
    },
    {
        "slug": "software-for-this-printer-isnt-available",
        "published": "2026-11-24",
        "updated": "2026-11-24",
        "title": "Fix “Software for This Printer Isn't Available” on Mac",
        "desc": "macOS says “Software for this printer isn't available from Apple”? Check AirPrint first, then install native Apple Silicon drivers for 3,777 Canon, Brother, HP, Epson & Samsung printers.",
        "keywords": "software for this printer isn't available from apple, software for this printer is not available mac, apple silicon printer driver missing, macos 27 golden gate printer software unavailable",
        "h1": "Fix “Software for this printer isn't available from Apple”",
        "lead": "macOS shows this error when neither Apple's built-in catalog nor Software Update has a driver for your printer. Check AirPrint first; if your printer is older or USB-only, install the native Apple Silicon driver package.",
        "sections": [
            (
                "1. Check if your printer supports AirPrint first",
                "<p>Most network printers built after ~2015 do not need any downloadable driver on Mac:</p>"
                "<ol class=\"steps\">"
                "<li>Connect the printer to the same Wi-Fi or Ethernet network as your Mac (AirPrint does not work over USB on most printers).</li>"
                "<li>Open <strong>System Settings → Printers &amp; Scanners</strong> and click <strong>Add Printer, Scanner, or Fax…</strong>.</li>"
                "<li>Select your printer and check the <strong>Use:</strong> dropdown at the bottom. If <strong>AirPrint</strong> or <strong>Secure AirPrint</strong> appears, choose it and click <strong>Add</strong>.</li>"
                "</ol>",
            ),
            (
                "2. Why Apple stopped hosting older vendor drivers",
                "<p>Apple no longer downloads legacy manufacturer driver packages through Software Update for discontinued printers, and many vendor installers on manufacturer websites are Intel-only or fail on macOS 26 Tahoe and macOS 27 Golden Gate.</p>"
                "<p>When you install this package, 3,777 native Apple Silicon PPD profiles become available immediately under <strong>Select Software…</strong> in Printers &amp; Scanners.</p>",
            ),
            (
                "3. How to add the printer after installing",
                "<ol class=\"steps\">"
                "<li>Download and run the signed <code>.pkg</code> installer above.</li>"
                "<li>If connected over <strong>USB</strong>, the installer sets up supported models automatically. If nothing appears, unplug and re-plug the USB cable (directly into the Mac, avoiding unpowered hubs).</li>"
                "<li>For <strong>Wi-Fi / network</strong> printers or manual setup: click <strong>Add Printer…</strong>, select your printer, set <strong>Use: Select Software…</strong>, type your model number and pick the entry with <strong>“macprinterdrivers.com”</strong> or <strong>“CUPS+Gutenprint”</strong> in its name, then click <strong>Add</strong>.</li>"
                "</ol>",
            ),
        ],
        "faq": [
            (
                "Why is my printer still missing from Select Software?",
                "Check the home page search box first. Scanners, Brother DCP-T/MFC-T ink-tank models, and newer printers without open-source drivers are not included. If your model uses AirPrint, connect it over Wi-Fi instead of USB.",
            ),
            (
                "Does Reset Printing System help?",
                "Resetting the printing system clears corrupted CUPS queues, which helps if a previous driver left broken files behind, but it will not create a missing driver. Install the driver package first, then add the printer.",
            ),
        ],
        "related": [
            ("Apple HP printer drivers on Mac", "/fix/apple-hp-printer-drivers-mac/"),
            ("Mac printing blank pages or Generic PostScript", "/fix/generic-postscript-printer-blank-pages/"),
            ("Printer not working after macOS 27 update", "/fix/printer-not-working-after-macos-update/"),
            ("Reinstall Rosetta vs. native driver", "/fix/rosetta-printer-driver-macos-27/"),
        ],
        "brands": ["Canon", "Brother", "HP", "Epson", "Samsung"],
    },
    {
        "slug": "filter-failed-mac-printer",
        "published": "2026-11-24",
        "updated": "2026-11-24",
        "title": "Fix “Stopped - 'Filter' Failed” Printer Error on Mac",
        "desc": "Seeing Stopped - 'Filter' failed in the Mac print queue on macOS 27 Golden Gate or Apple Silicon? Fix crashed CUPS filters, reset the queue, or switch to native arm64 drivers.",
        "keywords": "stopped filter failed mac, filter failed macos printer, cups filter failed apple silicon, macos 27 filter failed printer, samsung brother canon filter failed mac, data failed mac printer",
        "h1": "Fix “Stopped - 'Filter' failed” on Mac",
        "lead": "“Stopped - 'Filter' failed” (or “Stopped - 'Data' failed” on some Brother queues) means the macOS CUPS filter crashed before data reached your printer. On Apple Silicon and macOS 27 Golden Gate, the most common trigger is an outdated Intel vendor filter or a broken PPD reference.",
        "sections": [
            (
                "1. Try the quick built-in macOS checks first",
                "<ol class=\"steps\">"
                "<li><strong>Test AirPrint (Wi-Fi printers):</strong> remove the queue in <strong>System Settings → Printers &amp; Scanners</strong>, click <strong>Add</strong>, and choose <strong>Use: AirPrint</strong> if available. AirPrint bypasses third-party filters completely.</li>"
                "<li><strong>Test from Apple Preview:</strong> if the error happens only in Chrome or Acrobat, export to PDF and print from Preview to rule out an app-specific PDF rendering bug.</li>"
                "<li><strong>Reset the printing system:</strong> right-click (or Control-click) the printer list in <strong>Printers &amp; Scanners</strong> and choose <strong>Reset printing system…</strong> to clear corrupt queues.</li>"
                "</ol>",
            ),
            (
                "2. Check why the filter failed in Console / CUPS log",
                "<p>If resetting the queue didn't solve it, the vendor's filter binary inside <code>/Library/Printers/</code> is failing to run on Apple Silicon or macOS 27:</p>"
                "<pre><button class=\"copy\">Copy</button><code>grep -iE \"filter|Bad CPU|gutenprint|brlaser|qpdl\" /var/log/cups/error_log | tail -n 20</code></pre>"
                "<p>If you see <code>Bad CPU type in executable</code>, <code>Library not loaded</code>, or a missing filter inside <code>/Library/Printers/</code>, your old Intel driver is broken and needs a native Apple Silicon replacement.</p>",
            ),
            (
                "3. Replace the crashed vendor filter with native arm64 drivers",
                "<ol class=\"steps\">"
                "<li>Delete the failing printer queue in <strong>System Settings → Printers &amp; Scanners</strong>.</li>"
                "<li>Install the native Apple Silicon driver package above (every filter—<code>rastertogutenprint.5.3</code>, <code>rastertobrlaser</code>, <code>rastertoqpdl</code> and <code>rastertofoo-*</code>—is compiled natively for <code>arm64</code> and signed).</li>"
                "<li>Re-add the printer and make sure you pick the entry with <strong>“macprinterdrivers.com”</strong> or <strong>“CUPS+Gutenprint”</strong> in its name, not the old manufacturer entry.</li>"
                "</ol>",
            ),
        ],
        "faq": [
            (
                "Why did Samsung or Xerox laser printing fail with 'Filter' failed?",
                "Older Samsung and Xerox SPL drivers relied on Intel binaries or missing PostScript filters. Native arm64 SpliX (rastertoqpdl) replaces that filter chain without Rosetta.",
            ),
            (
                "I installed the package but the queue still says Filter failed.",
                "Your queue is almost certainly still bound to the old manufacturer PPD. Remove that queue completely in Printers & Scanners and add it again, picking the entry for your model with “macprinterdrivers.com” or “CUPS+Gutenprint” in its name.",
            ),
        ],
        "related": [
            ("Reinstall Rosetta vs. native driver", "/fix/rosetta-printer-driver-macos-27/"),
            ("Mac printing blank pages or Generic PostScript", "/fix/generic-postscript-printer-blank-pages/"),
            ("Printer not working after macOS 27 update", "/fix/printer-not-working-after-macos-update/"),
        ],
        "brands": ["Samsung", "Brother", "Canon", "Xerox", "HP"],
    },
    {
        "slug": "generic-postscript-printer-blank-pages",
        "published": "2026-11-24",
        "updated": "2026-11-24",
        "title": "Mac Printing Blank Pages or Generic PostScript Printer Fix",
        "desc": "macOS added your printer as a Generic PostScript Printer or prints blank pages and garbage text? Switch to the exact native Apple Silicon model driver.",
        "keywords": "generic postscript printer mac blank pages, mac printing blank pages, generic pcl printer macos, missing printer features mac, select software apple silicon printer",
        "h1": "Fix “Generic PostScript Printer” and blank pages on Mac",
        "lead": "When macOS cannot find an exact driver for an older printer, it often falls back to “Generic PostScript Printer” or “Generic PCL Printer”—causing blank pages, raw text gibberish, or missing paper and duplex options.",
        "sections": [
            (
                "1. Why Generic PostScript prints blank pages or garbage",
                "<p>Inkjets (Canon PIXMA, Epson Stylus/WorkForce) and host-based or SPL lasers (Brother HL-1110/1210W, Samsung ML/SCX/M2020, HP LaserJet 1018/1020/P1005) do <strong>not</strong> speak PostScript. "
                "Sending PostScript data to a non-PostScript printer causes it to eject blank sheets, print pages of raw code, or silently drop the job.</p>",
            ),
            (
                "2. Switch from Generic PostScript to your exact Apple Silicon model",
                "<ol class=\"steps\">"
                "<li>Install the free native Apple Silicon driver package above.</li>"
                "<li>Open <strong>System Settings → Printers &amp; Scanners</strong> and remove the <em>Generic PostScript</em> queue.</li>"
                "<li>Click <strong>Add Printer…</strong>, select your printer, open the <strong>Use:</strong> dropdown and choose <strong>Select Software…</strong>.</li>"
                "<li>Type your model number and pick the entry with <strong>“macprinterdrivers.com”</strong> or <strong>“CUPS+Gutenprint”</strong> in its name (for example, <code>Canon MP250 series - CUPS+Gutenprint v5.3.5</code>).</li>"
                "</ol>",
            ),
            (
                "3. Printing blank pages even with the right model?",
                "<p><strong>Inkjet (Canon / Epson):</strong> run a physical nozzle check from the printer's own buttons first—a dried or empty black cartridge often leaves pages blank while color tests appear fine. Also check <strong>Printer Features → Color Model</strong> in the print dialog.</p>"
                "<p><strong>HP LaserJet 1018 / 1020 / P1005 / P1006:</strong> these models lose their firmware when powered off. Version 2.0.1+ uploads firmware automatically on USB plug-in and before the first print job; wait about 30 seconds after powering the printer on before printing.</p>",
            ),
        ],
        "faq": [
            (
                "Where are duplex, resolution and black-and-white options?",
                "In the Mac print dialog, expand Printer Features (called Printer Options on macOS 27). Quality is under Resolution, and grayscale printing is under Color Model.",
            ),
            (
                "Can I use Generic PCL if my exact office laser isn't listed?",
                "Yes—if your laser printer supports PCL 5e or PCL 6/XL, try our Generic PCL 6/PCL XL or Generic PCL Color Laser profile after checking the search box.",
            ),
        ],
        "related": [
            ("Fix “Stopped - 'Filter' failed” on Mac", "/fix/filter-failed-mac-printer/"),
            ("Fix “Software for this printer isn't available”", "/fix/software-for-this-printer-isnt-available/"),
            ("Printer not working after macOS 27 update", "/fix/printer-not-working-after-macos-update/"),
        ],
        "brands": ["Canon", "Epson", "Samsung", "Brother", "Generic"],
    },
    {
        "slug": "printer-not-working-after-macos-update",
        "published": "2026-11-24",
        "updated": "2026-12-11",
        "show_search": True,
        "title": "macOS 27 & 28 Printer Stopped Working? Free Native Fix",
        "desc": "Printer stopped working on macOS 27 Golden Gate or macOS 28? Step-by-step fix: AirPrint, CUPS reset, Rosetta 2 limits, and free native arm64 drivers.",
        "keywords": "macos 27 printer stopped working, macos 28 printer stopped working, printer not working after macos 27 update, printer not working after macos 28 update, macos 27 golden gate printer stopped working, macos 28 printer not working, printer stopped working after mac update, macos tahoe printer stopped working",
        "h1": "macOS 27 & 28 printer stopped working? How to fix it",
        "lead": "Nothing is wrong with your printer hardware. macOS 27 Golden Gate removed default Rosetta 2 translation (breaking Intel-only printer drivers) and macOS 28 ends general Rosetta 2 support completely. Follow this diagnostic order to get printing again in under two minutes.",
        "sections": [
            (
                "1. Why printers stopped working on macOS 27 (and why macOS 28 breaks more)",
                "<p>Older Canon, Brother, Epson, HP, Samsung, and Xerox drivers install Intel-only CUPS filters inside <code>/Library/Printers/</code>. "
                "When macOS 27 Golden Gate upgrades without Rosetta 2, CUPS cannot execute those binaries, showing <em>“The printer software is not compatible with this device”</em> or logging <code>Bad CPU type in executable</code>.</p>"
                "<p>Even if you reinstall Rosetta 2 manually on macOS 27, Apple has announced that general Rosetta 2 support ends in <strong>macOS 28</strong> (leaving only a narrow exception for unmaintained games). Any printer still relying on Intel-only filters or vendor utilities will stop permanently when macOS 28 arrives unless you switch to AirPrint or native <code>arm64</code> drivers.</p>"
                "<div class=\"table-wrap\"><table class=\"plain-table\"><thead><tr><th>macOS release</th><th>Intel Mac support</th><th>Rosetta 2 status</th><th>Impact on legacy printer drivers</th><th>Best action</th></tr></thead>"
                "<tbody><tr><td><strong>macOS 26 Tahoe</strong></td><td>Final release for Intel Macs</td><td>Installed when needed</td><td>Early compatibility warnings for Intel-only plugins</td><td>Check driver architecture and plan native switch</td></tr>"
                "<tr><td><strong>macOS 27 Golden Gate</strong></td><td>Apple Silicon only</td><td>Removed by default; manual reinstall still possible</td><td>Vendor drivers fail with “not compatible” or Filter failed</td><td>Use AirPrint or install native arm64 drivers</td></tr>"
                "<tr><td><strong>macOS 28</strong></td><td>Apple Silicon only</td><td>General Rosetta 2 support ends</td><td>All remaining Intel CUPS filters stop permanently</td><td>Switch to native arm64 drivers or AirPrint now</td></tr></tbody></table></div>",
            ),
            (
                "2. Four fixes in order (AirPrint, native drivers, CUPS reset, Rosetta)",
                "<ol class=\"steps\">"
                "<li><strong>Fix 1: Switch to AirPrint (Wi-Fi / Ethernet printers ~2015+):</strong> Open <strong>System Settings → Printers &amp; Scanners</strong>, remove the failing queue, click <strong>Add Printer, Scanner, or Fax…</strong>, select your printer, and pick <strong>Use: AirPrint</strong> (or <strong>Secure AirPrint</strong>). AirPrint is built into macOS and requires zero third-party drivers.</li>"
                "<li><strong>Fix 2: Install native Apple Silicon (arm64) drivers (permanent fix for older &amp; USB printers):</strong> If AirPrint is not offered or your printer connects over USB, search your model above and install the free signed <code>.pkg</code> installer. It provides native <code>arm64</code> Gutenprint, brlaser, SpliX, and foo2zjs drivers for 3,777 models that work on macOS 27 and survive macOS 28 without Rosetta. <strong>Important:</strong> after installing, delete your old incompatible queue in <strong>Printers &amp; Scanners</strong> and print to the new entry ending in <strong>“macprinterdrivers.com”</strong> or <strong>“CUPS+Gutenprint”</strong>.</li>"
                "<li><strong>Fix 3: Reset the printing system (for frozen queues or corrupt upgrades):</strong> In <strong>System Settings → Printers &amp; Scanners</strong>, Control-click (or right-click) inside the printer list and select <strong>Reset printing system…</strong> (this clears all queues), restart your Mac, then re-add your printer using AirPrint or the native driver.</li>"
                "<li><strong>Fix 4: Reinstall Rosetta 2 (macOS 27 temporary bridge only):</strong> If an unmaintained vendor utility only runs on macOS 27 for now, you can temporarily restore Rosetta via Terminal with <code>softwareupdate --install-rosetta --agree-to-license</code>. Because general Rosetta 2 support ends in macOS 28, treat this as a short-term bridge only. See <a href=\"/fix/rosetta-printer-driver-macos-27/\">Rosetta vs. native drivers on macOS 27</a> and our <a href=\"/fix/macos-28-printer-drivers/\">macOS 28 printer drivers guide</a>.</li>"
                "</ol>",
            ),
            (
                "3. Match your error message to the exact fix",
                "<div class=\"table-wrap\"><table class=\"plain-table\"><thead><tr><th>Error message in macOS</th><th>What caused it</th><th>Exact fix</th></tr></thead>"
                "<tbody><tr><td><strong>“The printer software is not compatible with this device”</strong></td><td>macOS 27 blocked an Intel-only vendor driver after removing default Rosetta 2</td><td>Install native arm64 driver, delete old queue, print to “macprinterdrivers.com” entry</td></tr>"
                "<tr><td><strong><code>Bad CPU type in executable</code></strong> (CUPS log)</td><td>CUPS tried to run an Intel filter without Rosetta 2</td><td><a href=\"/fix/rosetta-printer-driver-macos-27/\">Switch from Rosetta to native arm64 filters</a></td></tr>"
                "<tr><td><strong>“Stopped - 'Filter' failed”</strong> or <strong>“'Data' failed”</strong></td><td>Vendor CUPS filter crashed on Apple Silicon or corrupt PPD reference</td><td><a href=\"/fix/filter-failed-mac-printer/\">Fix “Stopped - 'Filter' failed” on Mac</a></td></tr>"
                "<tr><td><strong>“Software for this printer isn't available from Apple”</strong></td><td>Apple retired legacy vendor downloads from Software Update</td><td><a href=\"/fix/software-for-this-printer-isnt-available/\">AirPrint check + native arm64 PPD package</a></td></tr>"
                "<tr><td><strong>“Generic PostScript Printer”</strong> or blank pages</td><td>macOS fell back to PostScript on a non-PostScript inkjet or SPL/host-based laser</td><td><a href=\"/fix/generic-postscript-printer-blank-pages/\">Pick exact model under Select Software…</a></td></tr></tbody></table></div>",
            ),
            (
                "4. Brand-specific fixes after a macOS 27 or 28 update",
                "<ul>"
                "<li><strong>Canon USB printers (<a href=\"/canon/\">1,500+ Canon models</a>):</strong> Canon's legacy installer leaves behind a USB kernel extension that blocks macOS USB printing. Our installer moves it aside automatically without deleting it, but you must <strong>restart your Mac once</strong>, then unplug and re-plug the USB cable.</li>"
                "<li><strong>HP LaserJet &amp; DeskJet (<a href=\"/hp/\">415 HP models</a>):</strong> Apple retired HP Printer Drivers v5.1, and HP Smart drops many older USB lasers. Models like the HP LaserJet 1018, 1020, P1005, and P1006 lose RAM firmware when switched off; our bundled launchd hotplug helper uploads firmware automatically. See our <a href=\"/fix/apple-hp-printer-drivers-mac/\">Apple HP printer drivers guide</a>.</li>"
                "<li><strong>Brother mono lasers (<a href=\"/brother/\">Brother models</a>):</strong> Host-based Brother lasers like the HL-1110, HL-1210W, HL-2130, HL-2240D, HL-2270DW, HL-L2310D, and DCP-L2510D lack AirPrint and rely on Intel vendor packages; native <code>arm64</code> brlaser restores USB, Ethernet, and Wi-Fi printing without Rosetta.</li>"
                "<li><strong>Samsung &amp; Xerox SPL lasers (<a href=\"/samsung/\">Samsung</a> · <a href=\"/xerox/\">Xerox</a>):</strong> Models such as Samsung M2020, M2070, ML-1865, SCX-3400, and Xerox Phaser 3020 use SPL rather than PostScript and often hit Filter failed after macOS updates; native <code>arm64</code> SpliX replaces the broken Intel filter chain.</li>"
                "<li><strong>Epson inkjets (<a href=\"/epson/\">Epson models</a>):</strong> If black ink is missing or faint after switching drivers, run a physical nozzle check from the printer first and verify Color Model in Printer Features.</li>"
                "<li><strong>USB hubs and docks:</strong> If macOS does not detect the printer at all after an update, plug the USB cable directly into the Mac (or a simple USB-C adapter) instead of an unpowered hub.</li>"
                "</ul>",
            ),
            (
                "5. Check if your current printer will survive macOS 28",
                "<p>Even if your printer works on macOS 27 today (especially if you reinstalled Rosetta), check whether any installed filter binary in <code>/Library/Printers/</code> is still Intel-only (<code>x86_64</code>):</p>"
                "<pre><button class=\"copy\">Copy</button><code>find /Library/Printers -type f -perm +111 -exec file {} + 2&gt;/dev/null | grep \"Mach-O\"</code></pre>"
                "<p>If the output shows <code>arm64</code> or <code>universal binary</code>, your filter runs natively on Apple Silicon and is ready for macOS 28. If it shows only <code>x86_64</code>, that driver depends on Rosetta and will stop permanently when Apple removes general Rosetta 2 support in macOS 28. Follow our <a href=\"/fix/macos-28-printer-drivers/\">macOS 28 printer readiness guide</a> to switch early.</p>",
            ),
        ],
        "faq": [
            (
                "Why did my printer stop working after updating to macOS 27?",
                "macOS 27 Golden Gate removed default Rosetta 2 installation during upgrades. Because many Canon, Brother, HP, Epson, and Samsung drivers still ship Intel-only CUPS filters, macOS marks them incompatible until you switch to AirPrint, install native arm64 drivers, or temporarily reinstall Rosetta.",
            ),
            (
                "Will my printer stop working again on macOS 28?",
                "Yes, if your printer relies on an Intel-only vendor driver and the macOS 27 Rosetta workaround. Apple ends general Rosetta 2 support for apps in macOS 28. Switching to AirPrint or native arm64 open-source drivers removes the Rosetta dependency permanently.",
            ),
            (
                "Why didn't reinstalling Rosetta fix my printer?",
                "Some vendor drivers also fail stricter macOS 27 signature checks, kernel extension rules (especially Canon USB), or use broken CUPS PPDs that still cause Filter failed errors. Removing the old queue and installing native arm64 drivers avoids those legacy vendor failures.",
            ),
            (
                "Will I lose scanning on an all-in-one printer?",
                "This package provides printing drivers only. For scanning on older all-in-ones, check macOS Image Capture (ICA), VueScan (paid), or SANE (free).",
            ),
            (
                "Can I also print from my iPhone or iPad to a USB printer?",
                "Yes. The installer includes the Mac Printer Drivers AirPrint app, which shares any printer set up on your Mac over AirPrint while the Mac stays awake.",
            ),
        ],
        "related": [
            ("macOS 28 printer drivers & Rosetta 2 removal guide", "/fix/macos-28-printer-drivers/"),
            ("Reinstall Rosetta vs. native driver on macOS 27", "/fix/rosetta-printer-driver-macos-27/"),
            ("Fix “Stopped - 'Filter' failed” on Mac", "/fix/filter-failed-mac-printer/"),
            ("Fix “Software for this printer isn't available”", "/fix/software-for-this-printer-isnt-available/"),
        ],
        "brands": ["Brother", "Canon", "HP", "Epson", "Samsung", "Xerox"],
    },
    {
        "slug": "macos-28-printer-drivers",
        "published": "2026-12-11",
        "updated": "2026-12-11",
        "show_search": True,
        "title": "macOS 28 Printer Drivers & Rosetta 2 Removal: Ready Check",
        "desc": "Apple ends general Rosetta 2 support in macOS 28, breaking Intel-only printer drivers. Test your driver now and switch to free native arm64 drivers early.",
        "keywords": "macos 28 printer drivers, macos 28 printer stopped working, rosetta 2 macos 28 printer, macos 28 rosetta end printer, will my printer work on macos 28, apple silicon printer driver macos 28, native arm64 printer driver mac",
        "h1": "macOS 28 printer drivers: how to prepare before Rosetta 2 ends",
        "lead": "Apple announced that macOS 27 Golden Gate is the final release with general Rosetta 2 support, and macOS 28 removes general Rosetta translation. Any printer still using Intel-only vendor drivers or the macOS 27 Rosetta workaround will stop printing on macOS 28. Here is how to check your setup now and switch to native arm64 drivers.",
        "sections": [
            (
                "1. What changes for printers in macOS 28",
                "<p>Printing on macOS relies on a chain of CUPS filters, PPD definitions, and sometimes vendor background helpers inside <code>/Library/Printers/</code>. For years, manufacturers shipped Intel-only (<code>x86_64</code>) binaries that ran quietly through Rosetta 2 on Apple Silicon Macs.</p>"
                "<ul>"
                "<li><strong>In macOS 27 Golden Gate:</strong> Rosetta 2 is removed by default on upgrade, breaking Intel printer drivers until users manually run <code>softwareupdate --install-rosetta</code> or switch drivers.</li>"
                "<li><strong>In macOS 28:</strong> General-purpose Rosetta 2 support ends completely (Apple keeps only a narrow exception for older, unmaintained games). That means the manual Rosetta workaround disappears, and any Intel-only CUPS filter or printer utility will fail permanently.</li>"
                "</ul>"
                "<p>If your printer stopped on macOS 27 and you restored it by reinstalling Rosetta, see our <a href=\"/fix/printer-not-working-after-macos-update/\">macOS 27 &amp; 28 printer stopped working guide</a> for why switching before macOS 28 prevents a second outage.</p>",
            ),
            (
                "2. Check in 10 seconds if your printer driver is Intel-only",
                "<p>You do not need to wait for macOS 28 to find out whether your current driver will break. Run this command in Terminal to inspect the CPU architecture of every executable inside <code>/Library/Printers/</code>:</p>"
                "<pre><button class=\"copy\">Copy</button><code>find /Library/Printers -type f -perm +111 -exec file {} + 2&gt;/dev/null | grep \"Mach-O\"</code></pre>"
                "<ul>"
                "<li><strong><code>arm64</code> or <code>universal binary</code>:</strong> Your printer filter runs natively on Apple Silicon and does not depend on Rosetta 2.</li>"
                "<li><strong><code>x86_64</code> only (no <code>arm64</code>):</strong> Your printer is still running through Intel translation and will stop working on macOS 28.</li>"
                "</ul>"
                "<p>You can also check vendor printer utilities in <strong>Activity Monitor</strong> by opening the app and looking at the <strong>Kind</strong> column (<code>Apple</code> = native, <code>Intel</code> = requires Rosetta).</p>",
            ),
            (
                "3. Your 3 permanent options for macOS 28",
                "<table><thead><tr><th>Option</th><th>Works on macOS 28?</th><th>Works for older USB printers?</th><th>Cost &amp; Rosetta</th></tr></thead>"
                "<tbody><tr><td><strong>Native arm64 open-source driver package</strong></td><td>Yes (native arm64 filters)</td><td>Yes (3,777 models)</td><td>Free, no Rosetta needed</td></tr>"
                "<tr><td>Built-in AirPrint</td><td>Yes (native to macOS)</td><td>Wi-Fi/Ethernet AirPrint models (~2015+) only</td><td>Free, no driver needed</td></tr>"
                "<tr><td>Manufacturer driver update</td><td>Only if vendor compiled arm64/Universal</td><td>Legacy/discontinued models rarely updated</td><td>Free, often dropped by makers</td></tr></tbody></table>"
                "<p>Note: Our native <code>arm64</code> package is built from unmodified upstream open-source engines (Gutenprint, brlaser, SpliX, and foo2zjs) and has no Rosetta dependency, so it is built to keep working across macOS updates into macOS 28.</p>",
            ),
            (
                "4. Printers hit hardest when Rosetta 2 ends",
                "<p>High-volume home and office printers whose manufacturers stopped at Intel macOS drivers include:</p>"
                "<ul>"
                "<li><strong><a href=\"/brother/\">Brother monochrome lasers</a>:</strong> Popular non-AirPrint models such as the <a href=\"/brother/hl-1210w-series/\">Brother HL-1210W</a>, <a href=\"/brother/hl-2240d-series/\">HL-2240D</a>, <a href=\"/brother/hl-2270dw-series/\">HL-2270DW</a>, and <a href=\"/brother/hl-l2310d-series/\">HL-L2310D</a> run natively via arm64 <code>brlaser</code>.</li>"
                "<li><strong><a href=\"/canon/\">Canon PIXMA inkjets</a>:</strong> Classic USB and early wireless models like the <a href=\"/canon/pixma-mp250/\">Canon PIXMA MP250</a>, <a href=\"/canon/mg2500-series/\">MG2500 series</a>, <a href=\"/canon/pixma-ip4300/\">iP4300</a>, and <a href=\"/canon/pixma-g3010/\">G3010</a> run natively via arm64 Gutenprint.</li>"
                "<li><strong><a href=\"/hp/\">HP LaserJet &amp; legacy USB printers</a>:</strong> Apple retired its HP 5.1 package and HP Smart drops legacy USB models including the <a href=\"/hp/laserjet-1018/\">HP LaserJet 1018</a>, <a href=\"/hp/laserjet-1020/\">1020</a>, <a href=\"/hp/laserjet-p1005/\">P1005</a>, <a href=\"/hp/laserjet-p1006/\">P1006</a>, <a href=\"/hp/laserjet-pro-p1102/\">Pro P1102</a>, and <a href=\"/hp/laserjet-m1120-mfp/\">M1120 MFP</a> (see our <a href=\"/fix/apple-hp-printer-drivers-mac/\">Apple HP printer drivers guide</a>).</li>"
                "<li><strong><a href=\"/samsung/\">Samsung</a> &amp; <a href=\"/xerox/\">Xerox</a> SPL lasers:</strong> Models like the <a href=\"/samsung/m2020-series/\">Samsung M2020</a>, <a href=\"/samsung/m2070-series/\">M2070</a>, <a href=\"/samsung/ml-1865/\">ML-1865</a>, <a href=\"/samsung/scx-3400/\">SCX-3400</a>, and <a href=\"/xerox/phaser-3020/\">Xerox Phaser 3020</a> use native arm64 SpliX instead of crashing Intel SPL filters.</li>"
                "<li><strong><a href=\"/epson/\">Epson</a> legacy Stylus &amp; WorkForce printers:</strong> Supported natively via arm64 Gutenprint across 500+ Epson models.</li>"
                "</ul>",
            ),
            (
                "5. How to switch now on macOS 26 or 27",
                "<ol class=\"steps\">"
                "<li><strong>Check your model above</strong> (or try <strong>Use: AirPrint</strong> in Printers &amp; Scanners if your printer is on Wi-Fi and built after ~2015).</li>"
                "<li><strong>Run the signed <code>.pkg</code> installer</strong> (or <code>brew install --cask theshiver/tap/mac-printer-drivers</code>). USB printers are configured automatically; for Wi-Fi printers, choose <strong>Use: Select Software…</strong> and pick the entry ending in <strong>“macprinterdrivers.com”</strong> or <strong>“CUPS+Gutenprint”</strong>.</li>"
                "<li><strong>Delete the old Intel printer queue</strong> in <strong>System Settings → Printers &amp; Scanners</strong> (and restart once if you previously had Canon's Intel USB driver installed) so macOS stops invoking old x86_64 filters.</li>"
                "</ol>",
            ),
        ],
        "faq": [
            (
                "When does Apple end Rosetta 2 support for printer drivers?",
                "Apple announced that macOS 27 Golden Gate is the final release with general Rosetta 2 support for apps, and macOS 28 ends general Rosetta 2 support (keeping only a narrow exception for unmaintained games). Intel-only printer drivers stop working once general Rosetta support is removed.",
            ),
            (
                "I reinstalled Rosetta on macOS 27 and my printer works. Will it keep working on macOS 28?",
                "No, if your print queue still uses an Intel-only vendor filter. Reinstalling Rosetta on macOS 27 is a temporary bridge; once macOS 28 drops general Rosetta 2 support, that vendor filter stops executing. Switching to AirPrint or native arm64 drivers now avoids losing printing again.",
            ),
            (
                "Can I install native Apple Silicon drivers before updating to macOS 28?",
                "Yes. The native arm64 package works on macOS 12 and later on Apple Silicon Macs, including macOS 26 Tahoe and macOS 27 Golden Gate, so you can replace Intel queues today and keep printing after updating.",
            ),
            (
                "Will scanners on all-in-one printers keep working on macOS 28?",
                "This package covers printing drivers only, not scanning. For scanning on older all-in-ones, check Apple Image Capture (ICA/AirPrint scanning), VueScan (paid), or SANE (free).",
            ),
        ],
        "related": [
            ("macOS 27 & 28 printer stopped working? Complete fix", "/fix/printer-not-working-after-macos-update/"),
            ("Reinstall Rosetta vs. native driver on macOS 27", "/fix/rosetta-printer-driver-macos-27/"),
            ("Fix “Stopped - 'Filter' failed” on Mac", "/fix/filter-failed-mac-printer/"),
            ("Apple HP printer drivers on Mac", "/fix/apple-hp-printer-drivers-mac/"),
        ],
        "brands": ["Brother", "Canon", "HP", "Epson", "Samsung", "Xerox"],
    },
    {
        "slug": "apple-hp-printer-drivers-mac",
        "published": "2026-11-30",
        "updated": "2026-11-30",
        "title": "Apple HP Printer Drivers for Mac (macOS 27 & Apple Silicon)",
        "desc": "Apple removed HP Printer Drivers 5.1, HP Printer Assistant is Windows-only, and HP Easy Start drops older USB lasers. Install native arm64 drivers for 415 HP printers.",
        "keywords": "apple hp printers, apple hp printer, apple printer drivers hp, download hp printer assistant for mac, hp printer drivers 5.1 macos, hp easy start macos 27, hp laserjet apple silicon",
        "h1": "Apple HP printer drivers on Mac: native fix for older HP printers",
        "lead": "Apple retired its standalone HP Printer Drivers 5.1 package, HP Printer Assistant is Windows-only, and HP Smart or HP Easy Start skip older USB LaserJet and DeskJet printers on macOS 27 Golden Gate. Here is how to get 415 HP models printing natively on Apple Silicon.",
        "sections": [
            (
                "1. Why Apple's HP package and HP Printer Assistant fail on modern Macs",
                "<p>Older macOS guides point to Apple's <strong>HP Printer Drivers v5.1</strong> download or <strong>HP Printer Assistant</strong>. "
                "Apple no longer serves the 5.1 package through Software Update, and its Intel-only CUPS filters trigger "
                "<em>“The printer software is not compatible with this device”</em> on macOS 27 Golden Gate.</p>"
                "<p><strong>HP Printer Assistant</strong> is Windows-only. On macOS, HP moved to HP Easy Start and HP Smart, which require an HP account and drop many older USB-only LaserJet, DeskJet, and OfficeJet printers.</p>",
            ),
            (
                "2. Check AirPrint first for Wi-Fi or Ethernet HP printers",
                "<p>Most network-capable HP printers built after ~2012 work without any driver download:</p>"
                "<ol class=\"steps\">"
                "<li>Connect the HP printer to the same Wi-Fi or Ethernet network as your Mac.</li>"
                "<li>Open <strong>System Settings → Printers &amp; Scanners</strong>, remove any broken HP queue, and click <strong>Add Printer…</strong>.</li>"
                "<li>Select your HP printer and check <strong>Use: AirPrint</strong> or <strong>Secure AirPrint</strong>.</li>"
                "</ol>"
                "<p>If your printer is USB-only or predates AirPrint (such as the HP LaserJet 1010, 1018, 1020, 1022, 1320, P1005, P1006, Pro P1102, M1120 MFP, or older DeskJet/PhotoSmart models), use the native Apple Silicon driver package above.</p>",
            ),
            (
                "3. Native arm64 HP drivers vs. HP Smart and AirPrint",
                "<table><thead><tr><th>Option</th><th>Works for old USB HP lasers?</th><th>HP account required?</th><th>Native arm64 (no Rosetta)?</th></tr></thead>"
                "<tbody><tr><td><strong>Native Apple Silicon package</strong></td><td>Yes (415 HP models)</td><td>No</td><td>Yes (Gutenprint + foo2zjs)</td></tr>"
                "<tr><td>Built-in AirPrint</td><td>No (network AirPrint models only)</td><td>No</td><td>Yes</td></tr>"
                "<tr><td>HP Smart / HP Easy Start</td><td>Many legacy models dropped</td><td>Yes (HP Smart)</td><td>Varies by model</td></tr></tbody></table>"
                "<p>After running the signed <code>.pkg</code> installer, USB printers set up automatically. "
                "For network HP printers or manual setup, choose <strong>Use: Select Software…</strong> and pick the entry for your model with <strong>“macprinterdrivers.com”</strong> or <strong>“CUPS+Gutenprint”</strong> in its name.</p>",
            ),
        ],
        "faq": [
            (
                "Can I download HP Printer Assistant for Mac?",
                "No. HP Printer Assistant is a Windows application. On Mac, HP replaced it with HP Smart and HP Easy Start, which drop many older USB printers. Use AirPrint for newer network models or this native arm64 driver package for legacy HP models.",
            ),
            (
                "Where can I download Apple's HP Printer Drivers 5.1 for macOS?",
                "Apple retired the legacy 5.1 package, and its Intel binaries are blocked on macOS 27 Golden Gate anyway. This open-source signed installer provides native Apple Silicon drivers for 415 HP models without Rosetta.",
            ),
            (
                "Does this support HP LaserJet 1018, 1020, P1005, P1006 and Pro P1102?",
                "Yes. Those host-based LaserJets run on our native arm64 foo2zjs and foo2xqx filters. Models that lose firmware on power-off (1018, 1020, P1005, P1006) get automatic USB firmware upload from the bundled launchd hotplug helper.",
            ),
        ],
        "related": [
            ("Fix “Software for this printer isn't available”", "/fix/software-for-this-printer-isnt-available/"),
            ("Mac printing blank pages or Generic PostScript", "/fix/generic-postscript-printer-blank-pages/"),
            ("Printer not working after macOS 27 update", "/fix/printer-not-working-after-macos-update/"),
        ],
        "brands": ["HP", "Canon", "Brother", "Samsung", "Epson"],
    },
]

TIER1_SPECIFIC_NOTES = {
    "samsung/m2020-series": (
        "Samsung Xpress M2020 / M2020W / M2022 monochrome lasers use Samsung's SPL printer language rather than PostScript or PCL. "
        "Over Wi-Fi on the M2020W, add the printer via System Settings → Printers & Scanners → Select Software… and pick the “macprinterdrivers.com” entry; USB sets up automatically. "
        "If an older Samsung package left a broken queue with “Filter” failed, delete the old queue first."
    ),
    "samsung/m2070-series": (
        "Samsung Xpress M2070 / M2070W / M2070FW multifunction monochrome lasers speak Samsung's SPL protocol and print natively via arm64 SpliX (rastertoqpdl) on Apple Silicon. "
        "USB sets up automatically; over Wi-Fi on the M2070W/M2070FW, add it via System Settings → Printers & Scanners → Select Software… → “Samsung M2070 Series - macprinterdrivers.com”. "
        "Printing only; for scanning use macOS Image Capture, VueScan, or SANE."
    ),
    "samsung/scx-3400": (
        "The Samsung SCX-3400 / SCX-3405 multifunction laser prints natively via arm64 SpliX (rastertoqpdl) on Apple Silicon. "
        "Note that this package covers printing only; flatbed/ADF scanning requires Apple Image Capture, VueScan, or SANE."
    ),
    "samsung/scx-4200": (
        "The Samsung SCX-4200 is a compact USB monochrome multifunction SPL laser without AirPrint. "
        "Native arm64 SpliX (rastertoqpdl) restores printing on macOS 27 Golden Gate without Rosetta; delete any leftover Samsung Intel queue first. "
        "Printing only (scanning requires macOS Image Capture, VueScan, or SANE)."
    ),
    "samsung/scx-4300": (
        "The Samsung SCX-4300 is a USB monochrome multifunction SPL laser without AirPrint. "
        "Native arm64 SpliX (rastertoqpdl) restores printing on macOS 27 Golden Gate without Rosetta; delete any leftover Samsung Intel queue showing “Filter” failed first. "
        "Printing only (scanning requires macOS Image Capture, VueScan, or SANE)."
    ),
    "samsung/scx-4521f": (
        "The Samsung SCX-4521F is a monochrome multifunction SPL laser printer that prints natively via arm64 SpliX (rastertoqpdl) on Apple Silicon without Rosetta. "
        "Delete any leftover Samsung Intel queue showing “Filter” failed first. "
        "Printing only (for flatbed/ADF scanning use macOS Image Capture, VueScan, or SANE)."
    ),
    "samsung/ml-1640": (
        "The Samsung ML-1640 is a USB-only monochrome SPL laser without AirPrint. "
        "Once installed, connect it directly to your Mac (avoiding unpowered hubs) and select the new “macprinterdrivers.com” queue instead of any leftover Samsung Intel queue."
    ),
    "samsung/ml-2160": (
        "The Samsung ML-2160 / ML-2165 series speaks SPL and was left behind when Samsung's macOS support shifted to HP. "
        "Use the native arm64 SpliX entry; duplex and toner save options are in Printer Features."
    ),
    "samsung/ml-2165": (
        "The Samsung ML-2165 / ML-2165W uses the SPL protocol rather than PostScript. "
        "For the wireless ML-2165W, connect it to your Wi-Fi first, then add it manually with Use: Select Software… → Samsung ML-2165 - macprinterdrivers.com."
    ),
    "samsung/clp-310": (
        "The Samsung CLP-310 is a color SPL laser printer. Unlike monochrome Samsung models, color jobs use the updated native rastertoqpdl filter chain "
        "(without the broken pstoqpdl wrapper that triggers “Filter” failed errors)."
    ),
    "samsung/scx-4623f": (
        "The Samsung SCX-4623F / SCX-4623FN multifunction monochrome laser speaks Samsung's SPL language and prints natively via arm64 SpliX (rastertoqpdl) on Apple Silicon. "
        "Delete any leftover legacy Samsung queue that triggers “Filter” failed first. Printing only; for scanning use macOS Image Capture, VueScan, or SANE."
    ),
    "samsung/scx-3200": (
        "The Samsung SCX-3200 / SCX-3205 compact multifunction SPL laser works over USB with native arm64 SpliX (rastertoqpdl), avoiding broken Intel Samsung/HP installers on macOS 27 Golden Gate. "
        "Toner save and print density are under Printer Features; scanning is not included."
    ),
    "brother/hl-1210w-series": (
        "The Brother HL-1210W / HL-1212W compact mono laser does not support AirPrint and relies on Brother's host-based protocol. "
        "Because Brother's legacy macOS driver needs Rosetta on macOS 27 Golden Gate, our native arm64 brlaser driver runs directly on Apple Silicon without Rosetta. "
        "Over Wi-Fi, add it manually under Select Software… and pick “Brother HL-1210W series - macprinterdrivers.com”."
    ),
    "brother/hl-2130-series": (
        "The Brother HL-2130 is a USB-only monochrome laser that lacks AirPrint and PostScript. "
        "The installer configures it automatically over USB using the native arm64 brlaser filter; remove any old Brother queue that still shows “Software not compatible”."
    ),
    "brother/hl-2270dw-series": (
        "The Brother HL-2270DW supports automatic duplex printing over USB, Ethernet, or Wi-Fi, but predates AirPrint on most firmware revisions. "
        "Two-sided printing, toner save, and 600/1200 dpi options work natively via brlaser."
    ),
    "brother/hl-2240d-series": (
        "The Brother HL-2240D is a USB-only automatic duplex monochrome laser without AirPrint. "
        "Our native arm64 brlaser driver supports two-sided printing, toner save, and 600/1200 dpi on macOS 27 Golden Gate without Rosetta; delete any old Brother Intel queue showing “Software not compatible”."
    ),
    "brother/hl-l2310d-series": (
        "The Brother HL-L2310D is a USB duplex mono laser without AirPrint. "
        "Automatic two-sided printing is enabled in the PPD; check Printer Features in the macOS print dialog for toner save and resolution."
    ),
    "brother/dcp-7055w": (
        "The Brother DCP-7055W multifunction laser prints over USB or Wi-Fi using native arm64 brlaser. "
        "Printing is fully supported; scanning is not included in this driver package."
    ),
    "brother/dcp-7030": (
        "The Brother DCP-7030 is a USB multifunction monochrome laser. This package restores printing natively on Apple Silicon without Rosetta; "
        "for scanning, use macOS Image Capture or VueScan."
    ),
    "brother/dcp-1510-series": (
        "The Brother DCP-1510 series is a USB monochrome multifunction laser without AirPrint. "
        "Native arm64 brlaser restores printing on macOS 27 Golden Gate without Rosetta; delete any leftover Brother Intel queue first. "
        "Printing only (for scanning use macOS Image Capture or VueScan)."
    ),
    "brother/dcp-7040": (
        "The Brother DCP-7040 is a USB multifunction monochrome laser with an automatic document feeder (ADF) that lacks AirPrint and PostScript. "
        "Native arm64 brlaser restores printing on macOS 27 Golden Gate without Rosetta; delete any leftover Brother Intel queue first. "
        "Printing only (for flatbed/ADF scanning use macOS Image Capture or VueScan)."
    ),
    "brother/mfc-7460dn": (
        "The Brother MFC-7460DN supports USB and wired Ethernet with hardware duplex printing. "
        "For Ethernet queues, add the printer via System Settings → Printers & Scanners → Select Software… → “Brother MFC-7460DN - macprinterdrivers.com”."
    ),
    "brother/mfc-7360n": (
        "The Brother MFC-7360N multifunction monochrome laser supports USB and wired Ethernet but has no AirPrint. "
        "USB sets up automatically; for Ethernet, add it under System Settings → Printers & Scanners → Select Software… → “Brother MFC-7360N - macprinterdrivers.com”. Printing only (no scanner driver)."
    ),
    "brother/dcp-l2510d-series": (
        "The Brother DCP-L2510D is a USB duplex laser MFP. Native arm64 brlaser handles printing and two-sided jobs on macOS 27 Golden Gate without Rosetta; "
        "scanning is handled separately by ICA/VueScan."
    ),
    "canon/pixma-g3010": (
        "The Canon PIXMA G3010 MegaTank inkjet prints over USB or Wi-Fi via native arm64 Gutenprint. "
        "If you previously installed Canon's Intel driver, restart your Mac once after installing so the blocking Canon USB kernel extension is cleared. "
        "Note: this package covers printing only, not scanning."
    ),
    "canon/pixma-mp250": (
        "The Canon PIXMA MP250 is a classic USB all-in-one inkjet whose official Canon driver stopped at Intel Macs. "
        "Restart once after installing if Canon's old driver was ever installed on this Mac, then print to the new “macprinterdrivers.com” queue. Printing only (no scanner driver)."
    ),
    "canon/pixma-mp495": (
        "The Canon PIXMA MP495 wireless all-in-one inkjet predates AirPrint and prints over USB or Wi-Fi via native arm64 Gutenprint. "
        "USB sets up automatically (restart once if Canon's older Intel USB driver was ever installed); for Wi-Fi, add it via System Settings → Printers & Scanners → Select Software… → “Canon PIXMA MP495 - CUPS+Gutenprint”. "
        "Printing only; use macOS Image Capture or VueScan for scanning."
    ),
    "canon/pixma-mg5150": (
        "The Canon PIXMA MG5150 5-ink photo all-in-one supports automatic duplex and photo printing over USB via native arm64 Gutenprint without Rosetta. "
        "If Canon's legacy Intel driver was previously installed, restart your Mac once after installing so the blocking USB kernel extension is moved aside. "
        "Printing only (scanning is handled separately by macOS Image Capture or VueScan)."
    ),
    "canon/mg2500-series": (
        "The Canon PIXMA MG2500 series (MG2510, MG2520, MG2522, MG2540, MG2550) is USB-only and has no AirPrint. "
        "Gutenprint drives it natively on Apple Silicon; if black ink looks missing, run a nozzle check on the printer first and verify Color Model in Printer Features."
    ),
    "canon/pixma-ip4300": (
        "The Canon PIXMA iP4300 photo inkjet supports duplex and high-resolution photo modes natively through arm64 Gutenprint. "
        "If macOS added it as a Generic driver or refused the old Canon package, delete the old queue and pick “Canon PIXMA iP4300 - CUPS+Gutenprint”."
    ),
    "canon/pixma-ip4700": (
        "The Canon PIXMA iP4700 works natively over USB on macOS 27 Golden Gate via Gutenprint. "
        "Restart once after installing if Canon's Intel USB driver was previously present."
    ),
    "canon/mx410-series": (
        "The Canon MX410 series multifunction inkjet prints over USB or Wi-Fi via native arm64 Gutenprint without Rosetta. "
        "Restart once after installing if Canon's older Intel USB driver was ever installed; for Wi-Fi, add it under System Settings → Printers & Scanners → Select Software… → “Canon MX410 series - CUPS+Gutenprint”. "
        "Printing only (use macOS Image Capture or VueScan for scanning)."
    ),
    "canon/mx490-series": (
        "The Canon PIXMA MX490 / MX492 / MX495 all-in-one inkjet prints over USB or Wi-Fi via native arm64 Gutenprint. "
        "If Canon's older Intel USB driver was ever installed on this Mac, restart once after installing so the blocking kernel extension is cleared. Printing only; use macOS Image Capture or VueScan for scanning."
    ),
    "canon/pro9000-mk-ii-series": (
        "The Canon Pro9000 Mk.II series photo inkjet prints natively over USB on Apple Silicon via arm64 Gutenprint without Rosetta. "
        "If Canon's legacy Intel USB driver was previously installed on your Mac, restart once after installing so the blocking USB kernel extension is cleared, then select “Canon Pro9000 Mk.II series - CUPS+Gutenprint”."
    ),
    "hp/laserjet-1010": (
        "Unlike the 1018 and 1020, the HP LaserJet 1010 uses Gutenprint's PCL driver directly and does not require RAM firmware upload. "
        "Connect over USB directly to the Mac; if macOS picked Generic PostScript, switch to “HP LaserJet 1010 - CUPS+Gutenprint”."
    ),
    "hp/laserjet-1018": (
        "The HP LaserJet 1018 is a host-based Zenographics laser that loses its firmware whenever switched off. "
        "Our installer includes both the native arm64 foo2zjs filter and a launchd USB hotplug loader that automatically uploads sihp1018.dl when plugged in or before the first job."
    ),
    "hp/laserjet-1020": (
        "The HP LaserJet 1020 (and 1020 Plus) stores its firmware in volatile RAM. "
        "After installing, our launchd hotplug helper detects the printer over USB and uploads sihp1020.dl automatically—no third-party Windows VM or manual terminal script needed. "
        "Wait 5–10 seconds after powering the printer on before sending the first page."
    ),
    "hp/laserjet-p1005": (
        "The HP LaserJet P1005 is a host-based printer that requires sihpP1005.dl firmware after each power cycle. "
        "The native arm64 foo2xqx filter and USB hotplug loader handle firmware upload automatically on macOS 27 Golden Gate."
    ),
    "hp/laserjet-p1006": (
        "The HP LaserJet P1006 requires sihpP1006.dl firmware on power-on and does not support AirPrint or PCL. "
        "Our native arm64 foo2xqx driver checks device firmware status and uploads it automatically on the first job."
    ),
    "hp/laserjet-p1007": (
        "The HP LaserJet P1007 is a host-based USB monochrome laser (regional variant of the P1005) that loses its firmware whenever powered off and does not support AirPrint or PostScript. "
        "Our installer includes both the native arm64 foo2xqx filter and a launchd USB hotplug loader that uploads sihpP1005.dl firmware automatically—wait a few seconds after power-on before printing."
    ),
    "hp/laserjet-pro-p1102": (
        "The HP LaserJet Pro P1102 is a host-based printer whose official HP Easy Start driver often fails on macOS 27 Golden Gate. "
        "Our native arm64 foo2zjs driver sets it up over USB without Rosetta or HP Smart."
    ),
    "hp/laserjet-pro-m12w": (
        "The HP LaserJet Pro M12w works over USB (auto-configured) or Wi-Fi (via Add Printer → Select Software… → “HP LaserJet Pro M12w - macprinterdrivers.com”) "
        "using the native arm64 foo2zjs filter."
    ),
    "hp/laserjet-m1005-mfp": (
        "The HP LaserJet M1005 MFP is a host-based monochrome multifunction laser driven natively by the arm64 foo2xqx filter without needing RAM firmware upload or HP Smart. "
        "Remove any Generic PostScript queue (which prints blank pages) and pick “HP LaserJet M1005 MFP - macprinterdrivers.com”. Printing only (no scanner driver)."
    ),
    "hp/laserjet-m1120-mfp": (
        "The HP LaserJet M1120 MFP is a host-based monochrome multifunction laser driven natively by the arm64 foo2xqx filter without needing RAM firmware upload or HP Easy Start. "
        "Remove any Generic PostScript queue (which prints blank pages) and pick “HP LaserJet M1120 MFP - macprinterdrivers.com”. Printing only (no scanner driver)."
    ),
    "xerox/phaser-3020": (
        "The Xerox Phaser 3020 uses Samsung-derived SPL rather than PostScript, which is why Xerox's old Intel driver triggers “Software not compatible” or “Filter” failed on macOS 27. "
        "Native arm64 SpliX (rastertoqpdl) restores both USB and Wi-Fi printing."
    ),
    "xerox/workcentre-3025": (
        "The Xerox WorkCentre 3025 all-in-one prints natively via arm64 SpliX over USB or Wi-Fi. "
        "Printing works without Rosetta; scanning is not covered by this driver package."
    ),
    "generic/pcl-6-pcl-xl-printer": (
        "Use the Generic PCL 6/PCL XL profile when your exact laser printer model isn't listed but supports PCL 6 / PCL XL. "
        "Select it under System Settings → Printers & Scanners → Add → Use: Select Software… → “Generic PCL 6/PCL XL Printer - CUPS+Gutenprint”."
    ),
    "generic/pcl-4-lf-printer": (
        "Designed for vintage monochrome lasers (such as early LaserJet II, IIP, and III-era hardware) that speak basic 300 dpi PCL 4 with LF line endings. "
        "Pair it with USB-to-parallel adapters or JetDirect bridges by picking “Generic PCL 4 LF Printer - CUPS+Gutenprint” under Select Software…. "
        "Stick to standard Letter or A4 paper trays and 300 dpi resolution for the most predictable output on 1990s-era PCL 4 engines."
    ),
    "generic/pcl-color-laser": (
        "Universal color PCL 5c/6 fallback for unlisted office color lasers over USB, Ethernet, or raw socket://9100 queues. "
        "Open Printer Features to switch between Color and Grayscale output or adjust tray selection when vendor PPDs are unavailable. "
        "If colors appear washed out or pages hang on an unfamiliar copier, try 600 dpi standard quality before enabling higher-density photo modes."
    ),
    "brother/dcp-1610w-series": (
        "Compact 20 ppm wireless monochrome all-in-one (DCP-1610W / DCP-1612W) using TN-1050/TN-1030 toner and DR-1050 drum without AirPrint or PostScript. "
        "USB configures automatically, while Wi-Fi setups pair manually under Select Software… using “Brother DCP-1610W series - macprinterdrivers.com”. "
        "Paper feeds from a 150-sheet cassette with manual two-sided printing; flatbed scanning remains separate in Image Capture or VueScan."
    ),
    "brother/dcp-7065dn": (
        "Desktop 27 ppm monochrome laser MFP with built-in automatic duplexer, 35-sheet document feeder, 250-sheet tray, and wired Ethernet (TN-450/TN-2220 toner). "
        "Two-sided printing works over both USB and LAN queues via arm64 brlaser without needing Brother's retired Intel drivers. "
        "For Ethernet printing, add the printer's IP via LPD or Socket and pick the “macprinterdrivers.com” profile; flatbed and ADF scanning stay in Image Capture or VueScan."
    ),
    "brother/dcp-l2520dw-series": (
        "Duplex 27 ppm monochrome laser all-in-one featuring a 250-sheet cassette, single-sheet manual slot, USB, and 802.11b/g/n Wi-Fi (TN-660/TN-2320 toner). "
        "Especially useful when printing directly over USB or when older Brother Intel queues break after a macOS upgrade. "
        "Automatic duplex, toner save, and 600/1200 dpi controls live in Printer Features, while flatbed scanning stays in Image Capture or VueScan."
    ),
    "brother/hl-1110-series": (
        "Ultra-compact 20 ppm USB-only monochrome laser (HL-1110 / HL-1112, TN-1050/TN-1030 cartridge) with a 150-sheet input tray and no network card or duplexer. "
        "Plug straight into the Mac after installing so native arm64 brlaser replaces Brother's retired Intel filter. "
        "Its 1 MB memory buffer expects host-rendered raster data at 600 dpi, which brlaser streams cleanly without stalling."
    ),
    "brother/hl-2030-series": (
        "Classic 17 ppm USB-only personal laser (HL-2030 / HL-2035, TN-350/TN-2000 toner, DR-350 drum) with a 250-sheet tray and single-sheet manual feed slot. "
        "Long discontinued by Brother for modern macOS, it prints reliably on Apple Silicon once old Intel queues are removed. "
        "Envelopes and heavier cardstock feed best through the front manual slot with the rear straight-through exit door open."
    ),
    "brother/hl-2240-series": (
        "Single-sided 24 ppm USB-only monochrome laser (distinct from the automatic-duplex HL-2240D) equipped with a 250-sheet tray and TN-450/TN-2220 toner. "
        "Native arm64 brlaser handles 600 and 1200 dpi output without Rosetta; delete any stale Brother Intel entry first. "
        "Choose manual feed in the print dialog when printing envelopes or labels through the front bypass slot."
    ),
    "brother/hl-l2300d-series": (
        "Popular 27 ppm USB-only monochrome laser equipped with a hardware duplexer, 250-sheet paper drawer, and TN-660/TN-2320 toner, but no Wi-Fi or AirPrint. "
        "Automatic two-sided printing, HQ1200 resolution, and toner save work out of the box through native arm64 brlaser. "
        "If you also want iPhone or iPad printing over USB, toggle it on in the bundled Mac Printer Drivers AirPrint app."
    ),
    "canon/mg3600-series": (
        "PIXMA MG3600 family (MG3620 / MG3650 / MG3670) wireless color all-in-one with automatic duplex, 100-sheet front tray, and 2-cartridge FINE ink tanks (PG-240/CL-241 or PG-540/CL-541). "
        "Supports both USB and Wi-Fi queues via arm64 Gutenprint; restart once if Canon's legacy USB driver was ever installed. "
        "Enable two-sided printing in the standard macOS print sheet and use Image Capture or VueScan for flatbed scanning."
    ),
    "canon/mp490-series": (
        "PIXMA MP490 / MP492 USB photo multifunction featuring a 1.8-inch LCD, memory card slots, rear 100-sheet feed, and 2-cartridge FINE printheads (PG-210/CL-211 or PG-510/CL-511). "
        "Because it predates AirPrint and lost official Intel drivers years ago, native Gutenprint restores direct USB printing on Apple Silicon. "
        "Run a nozzle check from the front LCD if bands appear after sitting idle; scanning requires Image Capture or VueScan."
    ),
    "canon/pixma-e478": (
        "Canon Ink Efficient E478 compact wireless color all-in-one using high-yield PG-47 black and CL-57 color cartridges with a 60-sheet rear feed and manual duplex. "
        "USB sets up automatically after a post-install reboot if old Canon kexts existed; add Wi-Fi queues via “Canon PIXMA E478 - CUPS+Gutenprint”. "
        "Select Plain Paper or Photo Paper Plus Glossy II in Printer Features for accurate color density; scanning is handled separately."
    ),
    "canon/pixma-ip110": (
        "Ultra-portable travel color inkjet (PGI-35 black / CLI-36 color cartridges, optional LK-62 battery pack, 50-sheet rear feed) with USB and 802.11b/g/n Wi-Fi. "
        "Native arm64 Gutenprint drives borderless photos and travel documents on Apple Silicon without Canon's discontinued Intel bundle. "
        "For hotel or hotspot Wi-Fi printing, add the printer's local IP via Select Software… → “Canon PIXMA iP110 - CUPS+Gutenprint”."
    ),
    "canon/pixma-ip2700": (
        "Entry-level USB-only single-function color inkjet (PG-510/CL-511 or PG-210/CL-211 cartridges) with a 100-sheet rear tray and borderless 4×6 photo output. "
        "Connect directly over USB (avoiding unpowered hubs) and pick “Canon PIXMA iP2700 - CUPS+Gutenprint” if macOS tries a generic profile. "
        "Adjust print quality and grayscale mode in Printer Features to conserve color ink on text documents."
    ),
    "canon/pixma-ix6550": (
        "Wide-format A3+ (13×19 inch) single-function 5-ink photo inkjet (PGI-525 pigment black + CLI-526 dye C/M/Y/K) popular for CAD drawings, architectural drafts, and posters. "
        "Runs over USB via native arm64 Gutenprint without Rosetta—choose A3, Tabloid, or Super B media sizes and photo paper profiles inside the macOS print dialog. "
        "If macOS defaults to Letter/A4, create a custom paper size or pick A3+ in Page Setup before printing."
    ),
    "canon/pixma-mg4250": (
        "Wireless photo all-in-one with automatic two-sided printing, a 2.4-inch color screen, 100-sheet front cassette, and SD card reader (PG-540 / CL-541 cartridges). "
        "Prints natively over USB or Wi-Fi through arm64 Gutenprint once any leftover Canon Intel queues are removed. "
        "Choose Photo Paper Glossy under Media Type for borderless prints, and use Image Capture or VueScan for flatbed scanning."
    ),
    "canon/pixma-mp280": (
        "USB-only home all-in-one inkjet using 2-cartridge FINE printheads (PG-510/CL-511 or PG-210/CL-211) and a 100-sheet rear tray with no wireless radio or AirPrint. "
        "Native arm64 Gutenprint restores USB printing after clearing any legacy Canon USB kernel extension with a single reboot. "
        "Use Grayscale in Printer Features for crisp black-only text; flatbed scanning stays in Image Capture or VueScan."
    ),
    "canon/pixma-mx885": (
        "Office-grade 5-ink multifunction inkjet (PGI-525 / CLI-526) offering a 35-sheet duplex ADF, auto two-sided printing, dual paper trays, USB, Ethernet, and Wi-Fi. "
        "For Ethernet or Wi-Fi queues pick “Canon PIXMA MX885 - CUPS+Gutenprint” under Select Software… after removing Canon's legacy Intel driver. "
        "Paper source (cassette vs. rear tray) and duplex controls are exposed in the macOS print dialog; scanning stays in Image Capture or VueScan."
    ),
    "canon/pixma-ts3140": (
        "Compact entry-level wireless color all-in-one (PG-445 / CL-446 cartridges, 60-sheet rear feed, 1.5-inch monochrome LCD) popular across EMEA regions. "
        "Native arm64 Gutenprint enables USB and Wi-Fi printing on Apple Silicon without Canon's Intel installer or cloud account. "
        "Restart once if Canon's older USB driver was previously installed; flatbed scanning is handled separately by Image Capture or VueScan."
    ),
    "canon/pixma-ts3150": (
        "European and UK wireless color inkjet all-in-one in the TS3100 line (PG-545 / CL-546 cartridges, 60-sheet rear tray, borderless photos up to 5×7 inches). "
        "Works over USB or Wi-Fi using “Canon PIXMA TS3150 - CUPS+Gutenprint” without Rosetta on Apple Silicon Macs. "
        "Check Media Type in Printer Features when switching between plain paper and glossy photo stock; use Image Capture or VueScan to scan."
    ),
    "epson/stylus-dx5000": (
        "Legacy 4-ink DURABrite Ultra pigment all-in-one (T0711–T0714 individual cartridges, USB-only, 100-sheet rear feed, memory card slots) built before AirPrint existed. "
        "Driven natively by arm64 Gutenprint ESC/P2 without Epson's abandoned Intel driver package. "
        "Run a hardware nozzle check from the control panel if pigment black looks faint, and use Image Capture or VueScan for flatbed scanning."
    ),
    "epson/stylus-photo-r300": (
        "Classic 6-color dye photo printer (T0481–T0486 C/M/Y/K plus Light Cyan and Light Magenta, USB-only, memory card slots, optical CD/DVD tray). "
        "Native arm64 Gutenprint ESC/P2 exposes photo paper types, borderless sizing, and high-resolution 6-ink modes directly in Printer Features. "
        "Switch Ink Set to 6-Color Photo when printing on glossy or luster photo paper for smooth skin tones and gradients."
    ),
    "epson/workforce-610": (
        "Office 4-ink DURABrite Ultra pigment all-in-one (T069/T068 high-capacity cartridges) with a 30-sheet ADF, fax, USB, Ethernet, and Wi-Fi that predates Apple AirPrint. "
        "Add Ethernet or Wi-Fi queues manually under Select Software… → “Epson WorkForce 610 - CUPS+Gutenprint” after installing. "
        "Fast draft and standard plain-paper resolutions are selectable under Printer Features; this package covers printing only."
    ),
    "hp/laserjet-1022": (
        "Compact 19 ppm USB monochrome laser (Q2612A 12A toner, 250-sheet tray) that speaks native PCL 5e—unlike the host-based 1018 and 1020, it needs no volatile RAM firmware upload. "
        "Native arm64 Gutenprint drives it directly over USB without HP's retired 5.1 Intel package or Rosetta. "
        "If macOS assigned Generic PostScript (which prints blank or garbled pages), switch the queue to “HP LaserJet 1022 - CUPS+Gutenprint”."
    ),
    "hp/laserjet-1320": (
        "Workhorse 22 ppm monochrome laser (Q5949A 49A toner) with built-in automatic duplexing, 250-sheet cassette, and 10-sheet priority slot speaking PCL 5e/6. "
        "Connect over USB or JetDirect Ethernet using “HP LaserJet 1320 - CUPS+Gutenprint” to restore reliable two-sided printing on Apple Silicon. "
        "Avoid HP's retired 5.1 Intel pack; 600 dpi and 1200 dpi FastRes modes work cleanly under Printer Features."
    ),
    "hp/laserjet-pro-m1132s-mfp": (
        "Compact 19 ppm USB monochrome laser multifunction (CE285A 85A toner, 150-sheet fold-out tray) driven by the native arm64 foo2xqx filter—no RAM firmware upload or HP Smart account required. "
        "Delete any Generic PostScript queue (which outputs blank pages) and select “HP LaserJet Pro M1132s MFP - macprinterdrivers.com”. "
        "Ignore HP's built-in Smart Install virtual CD volume if it mounts on desktop; printing works natively while scanning stays separate."
    ),
    "hp/laserjet-pro-p1102w": (
        "Popular 19 ppm compact wireless monochrome laser (CE285A 85A toner, 150-sheet tray, USB and Wi-Fi) that frequently stalls with HP's legacy Smart Install virtual CD on modern macOS. "
        "Native arm64 foo2zjs handles both USB and Wi-Fi printing cleanly without Rosetta or an HP account. "
        "USB configures automatically; for Wi-Fi, add the printer's IP via Select Software… → “HP LaserJet Pro P1102w - macprinterdrivers.com”."
    ),
    "ricoh/aficio-mp-c3000": (
        "A3/Tabloid 30 ppm workgroup color laser multifunction copier over Ethernet or USB using native arm64 Gutenprint PCL. "
        "Also serves as a dependable native Apple Silicon fallback for Ricoh MP C3000 / IM C3000 PS network queues when Ricoh's legacy Intel PPD filters fail on macOS 27. "
        "Add via IP (AppSocket/JetDirect port 9100 or LPD) and pick Color or Grayscale plus A3/Letter trays inside Printer Features."
    ),
    "samsung/m267x-287x-series": (
        "Samsung Xpress M2675 / M2875 / M2876 high-speed (26–29 ppm) monochrome laser MFPs (MLT-D116S/L toner) with 40-sheet ADF and optional duplex/network ports. "
        "Native arm64 SpliX (rastertoqpdl) restores USB and LAN/Wi-Fi printing without Rosetta; delete broken legacy queues first. "
        "Duplex and toner-save toggles live under Printer Features, while flatbed and ADF scanning stay in Image Capture or VueScan."
    ),
    "samsung/ml-1865": (
        "Ultra-compact 19 ppm monochrome SPL laser (ML-1865 USB and ML-1865W Wi-Fi, MLT-D104S cartridge, 150-sheet tray) abandoned after Samsung's printer division moved to HP. "
        "Native arm64 SpliX configures USB automatically without Rosetta or HP's broken legacy installers. "
        "For the wireless ML-1865W, connect it to Wi-Fi first, then add it manually under Select Software… → “Samsung ML-1865 - macprinterdrivers.com”."
    ),
    "samsung/ml-2010": (
        "Classic 20 ppm USB-only monochrome SPL laser (ML-2010 / ML-2010R, ML-2010D3 cartridge) with a 150-sheet tray and no PostScript or AirPrint support. "
        "Plug directly into your Mac after installing so native arm64 SpliX (rastertoqpdl) takes over without Rosetta. "
        "Delete any leftover Samsung Intel queue showing “Filter” failed, and adjust darkness or toner save under Printer Features."
    ),
    "samsung/ml-2240": (
        "Compact 22 ppm USB-only monochrome SPL laser (MLT-D108S toner, 150-sheet cassette) whose official Intel filter triggers “Filter” failed on modern macOS. "
        "Remove any old Samsung queue and print to the new native arm64 SpliX “macprinterdrivers.com” entry. "
        "Supports 600 and 1200 dpi monochrome output over direct USB without needing an HP account or Rosetta."
    ),
    "xerox/phaser-3140": (
        "Compact 19 ppm USB-only monochrome laser built on a Samsung SPL print engine (108R00909 toner cartridge, 250-sheet cassette) with no AirPrint or PostScript. "
        "Native arm64 SpliX (rastertoqpdl) restores printing on Apple Silicon once Xerox's incompatible Intel queue is removed. "
        "Connect directly over USB rather than an unpowered hub, and toggle Toner Save or 1200 dpi resolution under Printer Features."
    ),
    "xerox/workcentre-6015": (
        "Compact 4-color Hi-Q LED multifunction (6015B USB, 6015N Ethernet, 6015NI Wi-Fi; 106R01631–1634 toner) speaking host-based CMYK HBPL v2 rather than PostScript. "
        "Driven natively by the arm64 foo2hbpl2 filter over USB or network with Color and Grayscale controls in the print dialog. "
        "Delete any Generic PostScript queue (which produces blank pages); flatbed and ADF scanning are handled separately."
    ),
}


def tier1_extra_notes(m, b, mid, path, base):
    parts = []
    if path in TIER1_SPECIFIC_NOTES:
        parts.append(f"<p><strong>Model notes:</strong> {TIER1_SPECIFIC_NOTES[path]}</p>")
    if mid.startswith("brlaser-"):
        parts.append(
            f"<p><strong>Why Brother's driver fails on macOS 27 &amp; 28:</strong> Brother's older Intel drivers fail with "
            f"<em>“The printer software is not compatible with this device”</em> or <code>Bad CPU type in executable</code> on macOS 27, "
            f"and Apple ends general Rosetta 2 support in macOS 28. "
            f"See our <a href=\"{base}/fix/rosetta-printer-driver-macos-27/\">Rosetta vs. native driver guide</a> and "
            f"<a href=\"{base}/fix/macos-28-printer-drivers/\">macOS 28 printer readiness guide</a>.</p>"
        )
    elif mid.startswith("splix-"):
        parts.append(
            f"<p><strong>Fixing “Filter” failed on {b}:</strong> Older {b} SPL queues crash when macOS cannot execute 32/64-bit Intel filters. "
            f"Delete the old queue first, then see our <a href=\"{base}/fix/filter-failed-mac-printer/\">Filter Failed fix guide</a> if any job stalls.</p>"
        )
    elif mid.startswith("foo2-"):
        parts.append(
            f"<p><strong>Host-based laser note:</strong> If macOS previously added the {m['name']} as a Generic PostScript Printer, pages will come out blank. "
            f"Remove that queue and follow our <a href=\"{base}/fix/generic-postscript-printer-blank-pages/\">Generic PostScript &amp; blank pages guide</a>.</p>"
        )
    else:
        parts.append(
            f"<p><strong>macOS 27 &amp; 28 troubleshooting:</strong> Still seeing “Software for this printer isn't available” or blank pages? "
            f"Check our <a href=\"{base}/fix/printer-not-working-after-macos-update/\">macOS 27 &amp; 28 printer stopped working checklist</a>.</p>"
        )
    return "".join(parts)
