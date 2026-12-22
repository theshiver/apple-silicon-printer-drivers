#!/usr/bin/env python3
"""PPDs for Brother lasers with BR-Script3 (PostScript 3), from the originals in build/brother-ps/.

macOS sends PostScript to these printers itself, so there is no filter to build.
Run after the other build-*.sh scripts: models another bundled driver covers are left to it.
"""
from pathlib import Path
import re
import shutil

from ppd_catalog import OUT, known_models, norm

SRC = Path(__file__).resolve().parent / "brother-ps"
DEST = OUT / "share/brotherps"

# hplip runs after this script and has no Brother models
known, _ = known_models(skip={"brotherps", "hplip"})
shutil.rmtree(DEST, ignore_errors=True)
(DEST / "ppd").mkdir(parents=True)
count = 0
for src in sorted(SRC.glob("*.ppd")):
    text = src.read_text("latin-1")
    original = re.search(r'^\*ModelName: *"([^"]*)"', text, re.M).group(1)
    model = re.sub(r" BR-Script\w*$", "", original)
    # "HL-1650/70N" is two printers: skip it once the first is covered
    if norm(model) in known or norm(model.split("/")[0]) in known:
        continue
    for key, value in (("ModelName", model), ("ShortNickName", f"{model} BR-Script3"),
                       ("NickName", f"{model}, BR-Script3 - macprinterdrivers.com")):
        text, n = re.subn(rf'^\*{key}: *"[^"]*"', f'*{key}: "{value}"', text, flags=re.M)
        assert n == 1, f"{src.name}: {key}"
    ident = "brps-" + re.sub(r"[^a-z0-9]+", "-", model.removeprefix("Brother ").lower()).strip("-")
    (DEST / "ppd" / f"{ident}.ppd").write_text(text, "latin-1")
    count += 1
shutil.copy(OUT / "share/brlaser/COPYING", DEST / "COPYING")
shutil.copy(SRC / "README.md", DEST / "README.md")
print(f"done -> {DEST} ({count} models)")
