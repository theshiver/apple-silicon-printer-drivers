"""Names of the models the other bundled drivers already cover, so a new driver never competes with them."""
import os
from pathlib import Path
import re
import subprocess

OUT = Path(__file__).resolve().parents[1] / "pkgroot/Library/Printers/Gutenprint"


def norm(name):
    name = re.sub(r"\b(hp|hewlett-packard|brother|series|printer|all-in-one|br-script\w*)\b", " ", name.lower())
    return re.sub(r"[^a-z0-9]", "", name)


def words(name):
    return set(re.sub(r"[^a-z0-9]+", " ", name.lower()).split()) - {"series", "printer"}


def known_models(skip):
    """Names (normalized, and as word sets) from Gutenprint and every bundled PPD family except `skip`."""
    env = dict(os.environ, STP_DATA_PATH=str(OUT / "share/gutenprint/5.3/xml"))
    # ids are padded to 20 columns, and longer ids run into the name: cut them off with -M's list
    ids = subprocess.run([OUT / "libexec/cups-genppd.5.3", "-M"], env=env, capture_output=True, text=True, check=True).stdout.split("\n")
    rows = subprocess.run([OUT / "libexec/cups-genppd.5.3", "-M", "-v"], env=env, capture_output=True, text=True, check=True).stdout.split("\n")
    names = [r[len(i):].strip() for i, r in zip(ids, rows) if i]
    if len(names) < 3000:
        raise SystemExit("Gutenprint catalog looks incomplete; run build-gutenprint.sh first")
    for ppd in OUT.glob("share/*/ppd/*.ppd"):
        if ppd.parts[-3] not in skip:
            names.append(re.search(r'^\*ModelName: *"([^"]*)"', ppd.read_text("latin-1"), re.M).group(1))
    return {norm(n) for n in names}, [words(n) for n in names]
