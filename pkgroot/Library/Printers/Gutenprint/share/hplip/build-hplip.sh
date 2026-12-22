#!/bin/sh
# Native hpcups filter and PPDs for USB-only HP inkjets, from HP's open source HPLIP (macOS, Xcode CLT).
#   build/build-hplip.sh [hplip.tar.gz]   (local archive: same verified build offline)
# Run after the other build scripts: models another bundled driver covers are left to it.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$HERE/.."
OUT="$ROOT/pkgroot/Library/Printers/Gutenprint"
W=$(mktemp -d /tmp/hplip-build.XXXXXX)
trap 'rm -rf "$W"' EXIT
VER=3.26.6
SHA256=5fb2235a9cb6ec07cb4786c4066b151359c301324d54aaabf69ae7eef35606b3

if [ "$#" -gt 0 ]; then
  cp "$1" "$W/hplip.tar.gz"
else
  curl -fL --retry 3 "https://downloads.sourceforge.net/project/hplip/hplip/$VER/hplip-$VER.tar.gz" -o "$W/hplip.tar.gz"
fi
printf '%s  %s\n' "$SHA256" "$W/hplip.tar.gz" | shasum -a 256 -c -
tar -xzf "$W/hplip.tar.gz" -C "$W"
S="$W/hplip-$VER"

# The exact source of what is built below, without the rest of HPLIP's 31 MB (no closed blobs either).
mkdir -p "$W/hplip-$VER-hpcups/prnt" "$W/hplip-$VER-hpcups/io/hpmud" "$W/hplip-$VER-hpcups/data/models"
SUB="$W/hplip-$VER-hpcups"
cp -R "$S/prnt/hpcups" "$SUB/prnt/"
cp "$S"/prnt/*.h "$SUB/prnt/" 2>/dev/null || true
cp -R "$S/common" "$SUB/"
cp "$S"/io/hpmud/*.h "$SUB/io/hpmud/"
cp "$S/data/models/models.dat" "$SUB/data/models/"
cp "$S/COPYING" "$SUB/"
find "$SUB" \( -name '*.so' -o -name '*.a' -o -name '*.o' \) -delete
tar -czf "$W/hplip-$VER-hpcups.tar.gz" -C "$W" "hplip-$VER-hpcups"

# Leaves out the formats that need libjpeg, and tells common/utils.h from hpcups/Utils.h on a
# case-insensitive disk. Both from Nibble-Smart-Home-d-o-o/hp-legacy-printers-macos (GPL-2.0).
for p in "$HERE"/hplip/*.patch; do patch -s -d "$SUB" -p1 < "$p"; done

# APDK_LITTLE_ENDIAN comes from HPLIP's configure. Without it every page prints black (issue #75).
# Swapped pages go to the job's $TMPDIR, since Apple's cupsd sandbox blocks /tmp.
FLAGS="-arch arm64 -mmacosx-version-min=12.0 -O2 -w"
SRCS="HPCupsFilter dbuscomm Compressor Mode2 Mode3 Mode9 Mode10 ModeDeltaPlus ModeJbig ErnieFilter
  EncapsulatorFactory Encapsulator Pcl3 Pcl3Gui Pcl3Gui2 LJMono LJColor LJFastRaster LJZjStream LJZxStream
  Job Pipeline Processor RasterSender ColorMatcher Halftoner Scaler dj400ColorMaps dj600ColorMaps
  dj970ColorMaps dj8xxColorMaps dj4100ColorMaps BreakTables Utils SystemServices Lidil LidilCompress
  dj3320ColorMaps dj3600ColorMaps RunLenEncoding"
build() { # <compiler> <source> <object>
  # shellcheck disable=SC2086
  "$1" $FLAGS "-ffile-prefix-map=$W/=" -I"$SUB/prnt/hpcups" -I"$SUB/prnt" -I"$SUB/common" -I"$SUB/io/hpmud" \
    -DAPDK_LITTLE_ENDIAN -DDISABLE_IMAGEPROCESSOR -DHPCUPS_NO_JPEG -DNDEBUG \
    '-DCUPS_TMP_DIR=(getenv("TMPDIR")?getenv("TMPDIR"):"/private/tmp")' \
    '-DCONFDIR="/Library/Printers/Gutenprint/share/hplip"' -c "$2" -o "$3"
}
mkdir -p "$W/obj"
for f in $SRCS; do build c++ "$SUB/prnt/hpcups/$f.cpp" "$W/obj/$f.o"; done
build cc "$SUB/common/utils.c" "$W/obj/common-utils.o"
# shellcheck disable=SC2086
c++ $FLAGS -o "$W/hpcups" "$W"/obj/*.o -lcups -lz

rm -rf "$OUT/share/hplip"
mkdir -p "$OUT/libexec" "$OUT/share/hplip/ppd"
cp "$W/hpcups" "$OUT/libexec/hpcups"
codesign -s - -f "$OUT/libexec/hpcups"
python3 "$HERE/gen-hplip-ppds.py" "$S"
cp "$W/hplip-$VER-hpcups.tar.gz" "$S/COPYING" "$HERE/build-hplip.sh" "$HERE/gen-hplip-ppds.py" \
  "$HERE/ppd_catalog.py" "$HERE"/hplip/*.patch "$OUT/share/hplip/"
echo "done -> $OUT (hplip, $(ls "$OUT/share/hplip/ppd" | wc -l | tr -d ' ') models)"
