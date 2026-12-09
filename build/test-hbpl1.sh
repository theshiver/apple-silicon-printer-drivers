#!/bin/sh
# Exercise macOS PDF -> CUPS raster -> HBPL v1 output for every model without installing a queue.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GP="$ROOT/pkgroot/Library/Printers/Gutenprint"
FILTER="$GP/libexec/rastertohbpl1"
T=$(mktemp -d /tmp/hbpl1-test.XXXXXX)
cleanup() {
  result=$?
  if [ "$result" -ne 0 ]; then cat "$T/"*.log 2>/dev/null || true; fi
  rm -rf "$T"
  exit "$result"
}
trap cleanup EXIT
lipo "$FILTER" -verify_arch arm64
codesign --verify "$FILTER"
printf 'HBPL v1 native arm64 smoke test\n' | \
  /usr/libexec/cups/filter/cgtexttopdf 1 user test 1 "" > "$T/test.pdf" 2>"$T/pdf.log"
N=0
for P in "$GP"/share/hbpl1/ppd/*.ppd; do
  # Validate with the staged filter path, since nothing is installed system-wide.
  sed "s#/Library/Printers/Gutenprint/libexec/#$GP/libexec/#" "$P" > "$T/m.ppd"
  # A checkout is user-owned; postinstall sets root ownership for CUPS.
  cupstestppd -q -I filters "$T/m.ppd"
  for PAPER in Letter A4 Env10; do
    for MODE in RGB Gray; do
      OPTS="PageSize=$PAPER ColorModel=$MODE"
      PPD="$T/m.ppd" /usr/libexec/cups/filter/cgpdftoraster 1 user test 1 "$OPTS" "$T/test.pdf" > "$T/test.ras" 2>"$T/raster.log"
      PPD="$T/m.ppd" "$FILTER" 1 user test 1 "$OPTS" "$T/test.ras" > "$T/test.prn" 2>"$T/filter.log"
      if grep -E '^ERROR' "$T/filter.log"; then echo "failed: $P $PAPER $MODE"; exit 1; fi
      grep -q '^PAGE: 1' "$T/filter.log"
      [ "$(wc -c < "$T/test.prn")" -gt 2000 ] || { echo "no output: $P $PAPER $MODE"; exit 1; }
      # a whole job: PJL header that switches to HBPL in the chosen color mode, then PJL end of job
      grep -aq '@PJL ENTER LANGUAGE=HBPL' "$T/test.prn"
      if [ "$MODE" = RGB ]; then R=COLOR; else R=GRAYSCALE; fi
      grep -aq "@PJL SET RENDERMODE=$R" "$T/test.prn" || { echo "wrong color mode: $P $PAPER $MODE"; exit 1; }
      tail -c 20 "$T/test.prn" | grep -aq '@PJL EOJ' || { echo "unterminated job: $P $PAPER $MODE"; exit 1; }
    done
  done
  N=$((N + 1))
done
echo "OK: $N HBPL v1 PPDs"
