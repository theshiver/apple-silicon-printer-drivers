#!/usr/bin/env python3
"""Turn HPLIP's hpcups PPDs into the shipped ones: gen-hplip-ppds.py <unpacked hplip source>

Only USB inkjets with no network interface: networked HP printers have AirPrint or PCL, and must
keep getting the driver they get today. Models another bundled driver covers are left to it.
"""
import gzip
from pathlib import Path
import re
import sys

from ppd_catalog import OUT, known_models, norm, words

SRC = Path(sys.argv[1])
FILTER = "/Library/Printers/Gutenprint/libexec/hpcups"
LANGUAGES = {"pcl3", "pcl3gui", "pcl3gui2", "lidil"}
USB, PARALLEL = 2, 1  # io-support bits in models.dat; the others are network interfaces

info, section = {}, None
for line in (SRC / "data/models/models.dat").read_text("latin-1").splitlines():
    if line.startswith("["):
        section = info.setdefault(line.strip("[] "), {})
    elif "=" in line and section is not None:
        key, value = line.split("=", 1)
        section[key.strip()] = value.strip()


def get(text, key):
    m = re.search(rf'^\*{key}: *"([^"]*)"', text, re.M)
    return m.group(1) if m else ""


def fix(text, model):
    text, n = re.subn(r'^(\*cupsFilter: "application/vnd\.cups-raster 0 )hpcups"', rf'\g<1>{FILTER}"', text, flags=re.M)
    assert n == 1, model
    text = re.sub(r'^\*ShortNickName: .*$', f'*ShortNickName: "{model[:31].rstrip()}"', text, flags=re.M)
    text = re.sub(r'^\*NickName: "([^"]*)"', r'*NickName: "\1 - macprinterdrivers.com"', text, flags=re.M)
    # RGBW sends pure black in a separate plane, which HPLIP's pcl3gui2 code drops since 3.21, so
    # black text would vanish in color mode. RGB keeps it. (Found by hp-legacy-printers-macos.)
    text = re.sub(r"^(\*ColorModel RGB/Color: \"<</cupsColorSpace )17/", r"\g<1>1/", text, flags=re.M)
    assert "cupsColorSpace 17/" not in text, model
    # hpcups refuses the resolution these quality modes ask for, so the job would vanish.
    # build/test-hplip.sh tries every mode and finds them.
    broken = {"dj630": "Best|Photo", "dj2600": "DraftRGB|DraftGray", "dj4100": "DraftRGB|DraftGray"}
    if modes := broken.get(get(text, "hpPrinterPlatform")):
        text, n = re.subn(rf"^\*OutputMode (?:{modes})/.*\n", "", text, flags=re.M)
        assert n == 2, model
    # Some PPDs default to "Letter" but call the size US_LETTER.
    if re.search(r"^\*PageSize US_LETTER[/:]", text, re.M) and not re.search(r"^\*PageSize Letter[/:]", text, re.M):
        text = re.sub(r"^(\*Default(?:PageSize|PageRegion|ImageableArea|PaperDimension): )Letter\s*$",
                      r"\g<1>US_LETTER", text, flags=re.M)
    # Some Smart Tank PPDs list the same page size twice.
    seen, lines = set(), []
    for line in text.split("\n"):
        m = re.match(r"\*(PageSize|PageRegion|ImageableArea|PaperDimension) ([^/:\s]+)[/:]", line)
        if m and m.groups() in seen:
            continue
        if m:
            seen.add(m.groups())
        lines.append(line)
    text = "\n".join(lines)
    # Some constraints name choices the PPD never defines.
    choices = set(re.findall(r"^\*(\w+) ([^/:\s]+)[/:]", text, re.M))
    return re.sub(r"^\*(?:UI|NonUI)Constraints: (.*)\n", lambda m: m.group(0) if all(
        not c or (k, c) in choices for k, c in re.findall(r"\*(\w+)(?:\s+([^\s*]+))?", m.group(1))) else "", text, flags=re.M)


known, known_words = known_models(skip={"hplip"})
# "Officejet 6100" is an old USB all-in-one and a newer network printer; USB can't tell them apart
networked = {norm(n.replace("_", " ")) for key, m in info.items() if int(m.get("io-support") or 0) & ~(USB | PARALLEL)
             for n in [key] + [v for k, v in m.items() if re.fullmatch(r"model\d+", k)]}
dest = OUT / "share/hplip/ppd"
count = 0
for src in sorted((SRC / "ppd/hpcups").glob("*.ppd.gz")):
    text = gzip.open(src).read().decode("latin-1")
    key = src.name.removesuffix(".ppd.gz")
    model = info.get(key) or info.get(key.removeprefix("hp-"))
    name = get(text, "ModelName")
    if not model or get(text, "hpPrinterLanguage") not in LANGUAGES:
        continue
    io = int(model.get("io-support", 0))
    if not io & USB or io & ~(USB | PARALLEL) or model.get("plugin") != "0" or norm(name) in known | networked:
        continue
    if any(words(name) <= w for w in known_words):  # "HP cp1160" is Gutenprint's "HP Color Inkjet cp1160"
        continue
    ident = "hplip-" + re.sub(r"[^a-z0-9]+", "-", re.sub(r"^HP | Series$", "", name).lower()).strip("-")
    out = dest / f"{ident}.ppd"
    assert not out.exists(), out
    out.write_text(fix(text, name), "latin-1")
    count += 1
assert count > 150, f"only {count} models; did HPLIP's data change?"
