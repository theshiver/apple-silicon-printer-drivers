#!/bin/sh
# Print a page through macOS's own PostScript filters with every Brother BR-Script3 PPD.
set -eu
GP="$(cd "$(dirname "$0")/.." && pwd)/pkgroot/Library/Printers/Gutenprint"
T=$(mktemp -d /tmp/brotherps-test.XXXXXX)
trap 'rm -rf "$T"' EXIT
printf 'Brother PostScript smoke test\n' | \
  /usr/libexec/cups/filter/cgtexttopdf 1 user test 1 "" > "$T/test.pdf" 2>/dev/null
N=0
for P in "$GP"/share/brotherps/ppd/*.ppd; do
  cupstestppd -q "$P"
  if grep -q '^\*cupsFilter' "$P"; then echo "unexpected filter: $P"; exit 1; fi
  /usr/sbin/cupsfilter -p "$P" -m printer/foo -e "$T/test.pdf" > "$T/out.ps" 2>"$T/log" || { tail "$T/log"; exit 1; }
  grep -aq '^%!PS-Adobe-3' "$T/out.ps" && grep -aq '^%%EOF' "$T/out.ps" || { echo "no PostScript: $P"; exit 1; }
  if grep -q 'JCLToPSInterpreter' "$P"; then
    grep -aqi '@PJL ENTER LANGUAGE *= *POSTSCRIPT' "$T/out.ps" || { echo "no PJL: $P"; exit 1; }
  fi
  N=$((N + 1))
done
echo "OK: $N Brother PostScript PPDs"
