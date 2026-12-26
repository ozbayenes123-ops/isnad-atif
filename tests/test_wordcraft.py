import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from isnad_atif import dogrula
from isnad_atif.wordcraft import atif_alani, belge_tercihleri_yaz, komutlari_uret

CSL = {
    "AAA11111": {
        "type": "book",
        "author": [{"family": "Aydın", "given": "M. Âkif"}],
        "title": "Osmanlı Hukuku",
        "publisher": "İSAM",
        "issued": {"date-parts": [[2020]]},
        "abstract": "x" * 500,
        "language": "tr",
    },
    "BBB22222": {
        "type": "book",
        "author": [{"family": "Atar", "given": "Fahrettin"}],
        "title": "Fetva",
        "publisher": "TDV",
        "issued": {"date-parts": [[1995]]},
    },
}


def _instr_coz(cmds):
    alanlar = [c for c in cmds if c["command"] == "insert.field"]
    return [json.loads(a["params"]["instr"].replace(" ADDIN ZOTERO_ITEM CSL_CITATION ", "").strip())
            if "ADDIN ZOTERO_ITEM" in a["params"]["instr"] else a["params"]["instr"]
            for a in alanlar]


class WordcraftKomutTest(unittest.TestCase):
    def test_atif_alani_locator_ve_alan_cekim(self):
        metin = "Aydın, Osmanlı Hukuku, 12; Atar, Fetva, 39/91-96."
        kod = atif_alani(
            [("AAA11111", None), ("BBB22222", "39/91-96")],
            metin,
            1,
            {"AAA11111": 7, "BBB22222": 9},
            CSL,
            "http://zotero.org/users/local/TEST",
        )
        payload = json.loads(kod.replace(" ADDIN ZOTERO_ITEM CSL_CITATION ", "").strip())
        self.assertEqual(payload["properties"]["noteIndex"], 1)
        self.assertEqual(len(payload["citationItems"]), 2)
        a, b = payload["citationItems"]
        self.assertEqual(a["id"], 7)
        self.assertEqual(a["uris"], ["http://zotero.org/users/local/TEST/items/AAA11111"])
        self.assertNotIn("locator", a)
        self.assertNotIn("abstract", a["itemData"])
        self.assertNotIn("language", a["itemData"])
        self.assertEqual(b["id"], 9)
        self.assertEqual(b["locator"], "39/91-96")
        self.assertEqual(b["label"], "page")

    def test_komutlar_iki_fazli_ve_locatorlu(self):
        spec = {
            "baslik": "Başlık",
            "ogeler": [
                {"tip": "h1", "metin": "1. Giriş"},
                {
                    "tip": "p",
                    "parcalar": [
                        {"t": "İlk cümle. "},
                        {"c": ["AAA11111", {"key": "BBB22222", "sayfa": "12-13"}]},
                    ],
                },
            ],
        }
        cmds, blok, dipnot = komutlari_uret(
            spec,
            {"AAA11111": 7, "BBB22222": 9},
            CSL,
            {1: "Aydın, 12; Atar, 13."},
            "Aydın, Osmanlı Hukuku; Atar, Fetva.",
            "http://zotero.org/users/local/TEST",
        )
        self.assertEqual(dipnot, 1)
        self.assertGreaterEqual(blok, 2)

        # Kaynakça alanı dipnot alanından önce gelmeli (iki faz)
        alanlar = _instr_coz(cmds)
        self.assertIsInstance(alanlar[0], str)
        self.assertIn("ZOTERO_BIBL", alanlar[0])
        self.assertEqual(len(alanlar), 2)
        payload = alanlar[1]
        self.assertEqual(len(payload["citationItems"]), 2)
        self.assertEqual(payload["citationItems"][1]["locator"], "12-13")
        self.assertEqual(payload["citationItems"][1]["label"], "page")

        # Son komutlar dipnot yerleştirme sırası olmalı
        self.assertEqual(cmds[-3]["command"], "caret.set")
        self.assertEqual(cmds[-2]["command"], "references.footnote")
        self.assertEqual(cmds[-1]["command"], "insert.field")

    def test_kaynakca_kapali(self):
        spec = {
            "baslik": "Başlık",
            "kaynakca": False,
            "ogeler": [{"tip": "p", "parcalar": [{"t": "Metin. "}, {"c": ["AAA11111"]}]}],
        }
        cmds, _, _ = komutlari_uret(
            spec, {"AAA11111": 7}, CSL, {1: "Aydın, 12."}, "",
            "http://zotero.org/users/local/TEST",
        )
        alanlar = [c for c in cmds if c["command"] == "insert.field"]
        self.assertEqual(len(alanlar), 1)
        self.assertIn("ZOTERO_ITEM", alanlar[0]["params"]["instr"])


def _bos_docx(yol: Path) -> None:
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr("word/document.xml", "<w:document/>")
        z.writestr("word/footnotes.xml", "<w:footnotes/>")
        z.writestr(
            "docProps/custom.xml",
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/'
            '2006/custom-properties" xmlns:vt="http://schemas.openxmlformats.org/'
            'officeDocument/2006/docPropsVTypes"></Properties>',
        )


class BelgeTercihleriTest(unittest.TestCase):
    def test_tercihler_parcalanir_ve_tekrar_yazilabilir(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _bos_docx(yol)
            belge_tercihleri_yaz(yol, "isnad-dipnotlu", "10.0.10")
            ozet = dogrula.ozetle(yol)
            self.assertEqual(
                ozet["stil_id"], "http://www.zotero.org/styles/isnad-dipnotlu"
            )
            self.assertEqual(ozet["locale"], "tr-TR")
            ilk = ozet["tercih_sayisi"]
            self.assertGreater(ilk, 1)

            # İkinci yazım eski ZOTERO_PREF_* parçalarını çoğaltmamalı.
            belge_tercihleri_yaz(yol, "isnad-dipnotlu", "10.0.10")
            self.assertEqual(dogrula.ozetle(yol)["tercih_sayisi"], ilk)


if __name__ == "__main__":
    unittest.main()
