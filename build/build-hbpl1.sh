#!/bin/sh
# Native HBPL v1 filter and PPDs for the Dell C1660w and C1760nw (macOS, Xcode CLT).
# The encoder and color tables in build/hbpl1/ come unchanged from
# warpgatelabs/dell-c1660w-universal-mac-driver (Apache-2.0); see build/hbpl1/README.md.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$HERE/.."
OUT="$ROOT/pkgroot/Library/Printers/Gutenprint"
LIBEXEC=/Library/Printers/Gutenprint/libexec

FLAGS="-arch arm64 -mmacosx-version-min=12.0 -O2 -Wall -Wno-deprecated-declarations"
rm -rf "$OUT/share/hbpl1"
mkdir -p "$OUT/libexec" "$OUT/share/hbpl1/ppd"
cc $FLAGS -o "$OUT/libexec/rastertohbpl1" \
  "$HERE/rastertohbpl1.c" "$HERE/hbpl1/hbpl.c" "$HERE/hbpl1/color.c" -lcups
codesign -s - -f "$OUT/libexec/rastertohbpl1"

# One PPD per model. The 11.62 pt imageable-area margins are the ones the printer expects
# (rastertohbpl1 crops each sheet to them); paper sizes are the ones it has paper codes for.
ppd() { # <id> <manufacturer> <model name> <1284 MDL>
  F="$OUT/share/hbpl1/ppd/$1.ppd"
  {
    cat <<EOF
*PPD-Adobe: "4.3"
*FormatVersion: "4.3"
*FileVersion: "1.0"
*LanguageVersion: English
*LanguageEncoding: ISOLatin1
*PCFileName: "HBPL1.PPD"
*Manufacturer: "$2"
*Product: "($3)"
*ModelName: "$3"
*ShortNickName: "$3"
*NickName: "$3 - macprinterdrivers.com"
*PSVersion: "(3010.000) 0"
*LanguageLevel: "3"
*ColorDevice: True
*DefaultColorSpace: RGB
*FileSystem: False
*Throughput: "12"
*LandscapeOrientation: Plus90
*TTRasterizer: Type42
*cupsVersion: 1.4
*cupsModelNumber: 0
*cupsManualCopies: True
*cupsFilter: "application/vnd.cups-raster 0 $LIBEXEC/rastertohbpl1"
*1284DeviceID: "MFG:$2;CMD:PJL,RASTER,DOWNLOAD,HBPL;MDL:$4;CLS:PRINTER;"
EOF
    for K in PageSize PageRegion; do
      echo "*OpenUI *$K/Media Size: PickOne"
      echo "*OrderDependency: 10 AnySetup *$K"
      echo "*Default$K: Letter"
      sizes | while read -r N L W H; do
        echo "*$K $N/$L: \"<</PageSize[$W $H]/ImagingBBox null>>setpagedevice\""
      done
      echo "*CloseUI: *$K"
    done
    echo "*DefaultImageableArea: Letter"
    sizes | while read -r N L W H; do
      echo "*ImageableArea $N: \"11.62 11.62 $(echo "$W - 11.62" | bc) $(echo "$H - 11.62" | bc)\""
    done
    echo "*DefaultPaperDimension: Letter"
    sizes | while read -r N L W H; do echo "*PaperDimension $N: \"$W $H\""; done
    cat <<'EOF'
*OpenUI *Resolution/Resolution: PickOne
*OrderDependency: 20 AnySetup *Resolution
*DefaultResolution: 600dpi
*Resolution 600dpi/600 dpi: "<</HWResolution[600 600]>>setpagedevice"
*CloseUI: *Resolution
*OpenUI *ColorModel/Color Mode: PickOne
*OrderDependency: 10 AnySetup *ColorModel
*DefaultColorModel: RGB
*ColorModel RGB/Color: "<</cupsColorSpace 19/cupsColorOrder 0/cupsBitsPerColor 8>>setpagedevice"
*ColorModel Gray/Grayscale (black toner only): "<</cupsColorSpace 18/cupsColorOrder 0/cupsBitsPerColor 8>>setpagedevice"
*CloseUI: *ColorModel
*OpenUI *MediaType/Paper Type: PickOne
*OrderDependency: 10 AnySetup *MediaType
*DefaultMediaType: Plain
*MediaType Plain/Plain Paper: ""
*MediaType Heavyweight/Heavyweight: ""
*MediaType Cardstock/Cardstock: ""
*MediaType Coated/Coated: ""
*MediaType Labels/Labels: ""
*MediaType Envelope/Envelope: ""
*CloseUI: *MediaType
*OpenUI *TonerSave/Toner Saver: Boolean
*OrderDependency: 10 AnySetup *TonerSave
*DefaultTonerSave: False
*TonerSave False/Off: ""
*TonerSave True/On: ""
*CloseUI: *TonerSave
EOF
  } > "$F"
}
sizes() { # PPD name, label, width and height in points
  cat <<'EOF'
Letter Letter 612 792
Legal Legal 612 1008
A4 A4 595 842
Executive Executive 522 756
A5 A5 420 595
B5 B5_(JIS) 516 729
FanFoldGermanLegal Folio_(8.5_x_13_in) 612 936
Env10 Envelope_#10 297 684
EnvMonarch Envelope_Monarch 279 540
EnvC5 Envelope_C5 459 649
EnvDL Envelope_DL 312 624
EOF
}
ppd hbpl1-dell-c1660w Dell "Dell C1660w Color Printer" "C1660w Color Printer"
ppd hbpl1-dell-c1760nw Dell "Dell C1760nw Color Printer" "C1760nw Color Printer"
# PPD option labels can't hold spaces in the shell table above
perl -pi -e 's#^(\*Page(?:Size|Region) [^/]+/)([^:]+)#my ($a, $b) = ($1, $2); $b =~ tr/_/ /; "$a$b"#e' "$OUT"/share/hbpl1/ppd/*.ppd

# Apache-2.0 asks for the license and notice with the binary; the source stays in build/.
cp "$HERE/hbpl1/LICENSE" "$HERE/hbpl1/NOTICE" "$OUT/share/hbpl1/"
echo "done -> $OUT (hbpl1, $(ls "$OUT/share/hbpl1/ppd" | wc -l | tr -d ' ') models)"
