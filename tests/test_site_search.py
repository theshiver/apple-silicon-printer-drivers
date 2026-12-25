"""Runs the site's printer search (site/search.js) in Node against the published model list."""
import json
import pathlib
import re
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
RUNNER = """
const fs=require('fs');const [js,models,aliases]=process.argv.slice(1).map(f=>fs.readFileSync(f,'utf8'));
const queries=JSON.parse(fs.readFileSync(0,'utf8'));
const run=new Function('models','aliases','queries',js+';prepare(models,aliases);return queries.map(q=>findModels(q,models).map(m=>[m.name,alias(m,q)]))');
console.log(JSON.stringify(run(JSON.parse(models),JSON.parse(aliases),queries)));
"""


def search(queries):
    out = subprocess.run(["node", "-e", RUNNER, str(ROOT / "site/search.js"), str(DOCS / "models.json"), str(DOCS / "search-aliases.json")],
                         input=json.dumps(queries), capture_output=True, text=True, check=True).stdout
    return dict(zip(queries, json.loads(out)))


@unittest.skipUnless(shutil.which("node"), "needs Node")
class SearchTest(unittest.TestCase):
    def test_supported_printers_are_found(self):
        want = {
            "Canon MP250": "Canon MP250 series",
            # printers an HP series entry covers
            "hp psc 1350": "HP PSC 1300 Series",
            "HP Deskjet F4280": "HP Deskjet f4200 Series",
            "HP Deskjet D1560": "HP Deskjet d1500 Series",
            "deskjet 1515": "HP Deskjet 1510 Series",
            "HP DeskJet Ink Advantage 1216": "HP Deskjet 1200 Series",  # added by hand in EXTRA_HP_ALIASES
            # model number stuck to the letters or the brand
            "HL1110": "Brother HL-1110 series",
            "brother dcp7065": "Brother DCP-7065DN",
            "Samsung ML1660": "Samsung ML-1660",
            "CanonMP495": "Canon PIXMA MP495",
            "HPDESKJET 2510": "HP Deskjet 2510 Series",
            "HP laser jet1022": "HP LaserJet 1022",
            # typos and extra words, as people typed them
            "Epsom Stylus DX3800 driver for Mac": "Epson Stylus DX3800",
            "Sumsung SCX-3200": "Samsung SCX-3200",
            "Cannon PIXMA MP495": "Canon PIXMA MP495",
            "Bother HL-2130": "Brother HL-2130 series",
            "Brother MFC-7440N driver": "Brother MFC-7440N",
            "pixma E400 series": "Canon PIXMA E400",
            "Samsung ML1660 printer": "Samsung ML-1660",
            "HP LaserJet 1022 printer": "HP LaserJet 1022",
        }
        got = search(list(want))
        for query, name in want.items():
            self.assertIn(name, [n for n, _ in got[query]], query)

    def test_unsupported_printers_are_not_promised(self):
        queries = ["Canon SELPHY CP900", "CP900", "CP740", "Canon LBP2900", "Canon MF4780w", "Brother DCP-T420W", "Brother QL-570",
                   "Brother MFC-J6920DW", "Epson L355", "HP LaserJet Pro M1217nfw", "Smart Tank 581", "3180cdw", "HP Envy 4500", "PRO100-S", "canon 2900b", "p 2900b", "zzzz", "driver"]
        for query, hits in search(queries).items():
            self.assertEqual(hits, [], query)

    def test_series_result_names_the_printer_searched_for(self):
        got = search(["F4280", "psc 1350", "Canon MP250"])
        self.assertIn(["HP Deskjet f4200 Series", "F4280"], got["F4280"])
        self.assertIn(["HP PSC 1300 Series", "1350"], got["psc 1350"])
        self.assertTrue(all(a == "" for _, a in got["Canon MP250"]))

    def test_every_model_finds_itself(self):
        models = json.loads((DOCS / "models.json").read_text())
        for query, hits in search([m["name"] for m in models]).items():
            self.assertTrue(hits, query)

    def test_pages_carry_the_search_and_the_empty_card(self):
        js = (ROOT / "site/search.js").read_text().strip()
        for page in ("index.html", "tr/index.html", "apple/index.html"):
            text = (DOCS / page).read_text()
            self.assertIn(js, text, page)
            self.assertEqual(len(re.findall(r'id="empty"', text)), 1, page)


if __name__ == "__main__":
    unittest.main()
