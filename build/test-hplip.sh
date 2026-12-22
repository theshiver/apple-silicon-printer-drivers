#!/bin/sh
# Exercise macOS PDF -> CUPS raster -> hpcups for every HP inkjet without installing a queue.
# Every model prints in its default mode; one model for each distinct set of quality modes goes through all of them.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GP="$ROOT/pkgroot/Library/Printers/Gutenprint"
FILTER="$GP/libexec/hpcups"
T=$(mktemp -d /tmp/hplip-test.XXXXXX)
cleanup() {
  result=$?
  if [ "$result" -ne 0 ]; then tail -n 5 "$T/"*.log 2>/dev/null || true; fi
  rm -rf "$T"
  exit "$result"
}
trap cleanup EXIT
lipo "$FILTER" -verify_arch arm64
codesign --verify "$FILTER"
if otool -L "$FILTER" | tail -n +2 | grep -v '^[[:space:]]*/usr/lib/'; then echo "links a non-system library"; exit 1; fi
page() { python3 - "$1" "$2" <<'PY'
import sys
s = sys.argv[2].encode()
o = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R 3 0 R]/Count 2>>",
     b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R>>", b"<</Length %d>>stream\n%s\nendstream" % (len(s), s)]
d, x = b"%PDF-1.4\n", []
for i, b in enumerate(o, 1):
    x.append(len(d)); d += b"%d 0 obj" % i + b + b"endobj\n"
t = len(d)
d += b"xref\n0 5\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in x)
open(sys.argv[1], "wb").write(d + b"trailer<</Size 5/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % t)
PY
}
page "$T/blank.pdf" ""
# diagonal black shapes, so every row differs and compression can't hide them
page "$T/black.pdf" "0 g 100 100 m 500 300 l 120 650 l f 0 G 3 w 80 700 m 520 420 l S"
bad() { echo "FAILED $(basename "$P") [$O] $1"; FAILED=$((FAILED + 1)); }
run() { # <pdf> <options> -> bytes in $SIZE
  PPD="$T/m.ppd" /usr/libexec/cups/filter/cgpdftoraster 1 user test 1 "$2" "$T/$1.pdf" > "$T/test.ras" 2>"$T/raster.log"
  PPD="$T/m.ppd" TMPDIR="$T" "$FILTER" 1 user test 1 "$2" "$T/test.ras" > "$T/test.prn" 2>"$T/filter.log" ||
    { bad "hpcups refused it: $(tail -n 1 "$T/filter.log")"; return 1; }
  if grep -E '^ERROR' "$T/filter.log"; then bad "error"; return 1; fi
  [ "$(grep -c '^PAGE: ' "$T/filter.log")" = 2 ] || { bad "lost a page"; return 1; }
  SIZE=$(wc -c < "$T/test.prn")
}
N=0; FAILED=0; SEEN=" "
for P in ${1:-"$GP"/share/hplip/ppd/*.ppd}; do
  sed "s#/Library/Printers/Gutenprint/libexec/#$GP/libexec/#" "$P" > "$T/m.ppd"
  # A checkout is user-owned; postinstall sets root ownership for CUPS.
  cupstestppd -q -I filters "$T/m.ppd"
  set -- ""
  ENGINE=$(grep -E '^\*(hpPrinterLanguage|hpPrinterPlatform|OutputMode|ColorModel|Duplex) ?' "$P" | cksum | tr ' ' -)
  case "$SEEN" in *" $ENGINE "*) MODES=0;; *) MODES=1; SEEN="$SEEN$ENGINE ";; esac
  [ "$MODES" = 0 ] || for O in $(sed -n 's#^\*\(ColorModel\) \([^/:]*\)[/:].*#\1=\2#p' "$P") $(sed -n 's#^\*\(OutputMode\) \([^/:]*\)[/:].*#\1=\2#p' "$P"); do
    set -- "$@" "$O"
  done
  [ "$MODES" = 1 ] && grep -q '^\*Duplex DuplexNoTumble' "$P" && set -- "$@" "Duplex=DuplexNoTumble"
  for O in "$@"; do
    run blank "$O" || continue
    BLANK=$SIZE
    run black "$O" || continue
    # an all-black "blank" page (issue #75) or black dropped in color mode both close this gap
    [ "$SIZE" -gt $((BLANK + 2000)) ] || bad "black is missing ($BLANK -> $SIZE)"
    [ "$BLANK" -lt 20000 ] || bad "blank page isn't blank ($BLANK)"
  done
  N=$((N + 1))
done
[ "$FAILED" = 0 ] || { echo "$FAILED failures"; exit 1; }
echo "OK: $N hpcups PPDs"
