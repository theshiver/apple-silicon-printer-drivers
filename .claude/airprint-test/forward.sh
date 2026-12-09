#!/bin/sh
# ippeveprinter calls this once per job with the spooled file as $1
LOG="$(dirname "$0")/jobs.log"
{ echo "--- $(date '+%H:%M:%S') type=$CONTENT_TYPE size=$(wc -c < "$1") file=$1"; env | grep '^IPP_' | sort; } >> "$LOG"
cp "$1" "$(dirname "$0")/out/" 2>/dev/null
[ -f "$(dirname "$0")/LIVE" ] || { echo "dry run, not printed" >> "$LOG"; exit 0; }
case "$CONTENT_TYPE" in application/pdf|image/jpeg) ;; *) echo "cannot forward $CONTENT_TYPE" >> "$LOG"; exit 1;; esac
copies=${IPP_COPIES:-1}
lp -d Canon_MP250_series -n "$copies" -o media="${IPP_MEDIA:-A4}" "$1" >> "$LOG" 2>&1
