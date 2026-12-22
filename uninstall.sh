#!/bin/sh
# Removes the Gutenprint and bundled brlaser, SpliX, foo2zjs, HBPL, hpcups and Brother PostScript drivers, its PPDs, queues and the gutenprint-add helper.
# Vendor files moved aside by the installer stay in /Library/Printers/printer-driver-backup.
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
[ -n "${SUDO_USER:-}" ] && sudo -H -u "$SUDO_USER" /Library/Printers/Gutenprint/bin/airprint-share set 2>/dev/null
for f in /etc/cups/ppd/*.ppd; do
  [ -f "$f" ] || continue; q=$(basename "$f" .ppd)
  grep -qsE 'rastertogutenprint|/Library/Printers/Gutenprint/libexec/rastertobrlaser|/Library/Printers/Gutenprint/libexec/rastertoqpdl|/Library/Printers/Gutenprint/libexec/rastertofoo-|/Library/Printers/Gutenprint/libexec/rastertohbpl1|/Library/Printers/Gutenprint/libexec/hpcups|BR-Script3 - macprinterdrivers\.com' "$f" && lpadmin -x "$q" && echo "removed queue $q"
done
for FW_PLIST in /Library/LaunchDaemons/com.macprinterdrivers.foo2-firmware.plist /Library/LaunchDaemons/com.github.apple-silicon-printer-drivers.foo2-firmware.plist; do
  launchctl bootout system "$FW_PLIST" >/dev/null 2>&1 || true
  rm -f "$FW_PLIST"
done
rm -f /Library/Logs/foo2-firmware-loader.log
rm -f /usr/local/bin/gutenprint-add
rm -rf "/Applications/Mac Printer Drivers AirPrint.app" "/Applications/Print from iPhone & iPad.app"
rm -rf /Library/Printers/Gutenprint /Library/Printers/PPDs/Contents/Resources/Gutenprint-*.ppd /Library/Printers/PPDs/Contents/Resources/Gutenprint-*.ppd.gz
pkgutil --forget com.macprinterdrivers >/dev/null 2>&1
pkgutil --forget com.github.apple-silicon-printer-drivers >/dev/null 2>&1
echo "removed"
