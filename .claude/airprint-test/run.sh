#!/bin/sh
# Starts the test bridge and stops it by itself after $1 minutes (default 15)
cd "$(dirname "$0")"
ippeveprinter -c "$PWD/forward.sh" -d "$PWD/spool" -f application/pdf,image/jpeg,image/urf -k \
  -l "Test" -m "MP250" -M Canon -p 8631 -r _universal -s 10,5 -v "Canon MP250 Mac Test" > ipp.log 2>&1 &
pid=$!; echo $pid > pid; sleep $((${1:-15}*60)); kill $pid 2>/dev/null
