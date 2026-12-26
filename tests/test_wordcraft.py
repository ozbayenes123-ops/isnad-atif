import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from isnad_atif import dogrula
from isnad_atif.wordcraft import (
    WordcraftHata,
    atif_alani,
    belge_tercihleri_yaz,
    belge_uret,
    font_duzelt,
    komutlari_uret,
)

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

    def test_kayit_uri_tabani_varsa_onu_kullanir(self):
        csl = dict(CSL)
        csl["AAA11111"] = dict(
            CSL["AAA11111"], id="http://zotero.org/groups/42/items/AAA11111"
        )
        kod = atif_alani(
            [("AAA11111", None)],
            "Aydın, 12.",
            1,
            {"AAA11111": 7},
            csl,
            "http://zotero.org/users/local/TEST",
        )
        payload = json.loads(kod.replace(" ADDIN ZOTERO_ITEM CSL_CITATION ", "").strip())
        self.assertEqual(
            payload["citationItems"][0]["uris"],
            ["http://zotero.org/groups/42/items/AAA11111"],
        )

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

    def test_sadece_atif_olan_paragraf(self):
        spec = {
            "baslik": "Başlık",
            "kaynakca": False,
            "ogeler": [{"tip": "p", "parcalar": [{"c": ["AAA11111"]}]}],
        }
        cmds, _, dipnot = komutlari_uret(
            spec, {"AAA11111": 7}, CSL, {1: "Aydın, 12."}, "",
            "http://zotero.org/users/local/TEST",
        )
        self.assertEqual(dipnot, 1)
        textler = [c["params"]["text"] for c in cmds if c["command"] == "text.insert"]
        self.assertEqual(textler, ["Başlık"])
        caret = [c for c in cmds if c["command"] == "caret.set"][0]
        self.assertEqual(caret["params"]["pos"]["off"], 0)

    def test_cikti_varsa_force_olmadan_hata(self):
        spec = {
            "baslik": "Başlık",
            "ogeler": [{"tip": "p", "parcalar": [{"c": ["AAA11111"]}]}],
        }
        with tempfile.TemporaryDirectory() as d:
            cikti = Path(d) / "var.docx"
            cikti.write_bytes(b"x")
            with self.assertRaises(WordcraftHata):
                belge_uret(
                    spec,
                    cikti,
                    wc=sys.executable,
                    zotero_dizin=Path(d),
                    api_url="http://127.0.0.1:1",
                )


def _bos_docx(yol: Path, ek_prop: str = "", custom: bool = True) -> None:
    ct = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/footnotes.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
        + (
            '<Override PartName="/docProps/custom.xml" ContentType="application/vnd.'
            'openxmlformats-officedocument.custom-properties+xml"/>'
            if custom
            else ""
        )
        + "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/'
        '2006/relationships/officeDocument" Target="word/document.xml"/>'
        + (
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/'
            'officeDocument/2006/relationships/custom-properties" '
            'Target="docProps/custom.xml"/>'
            if custom
            else ""
        )
        + "</Relationships>"
    )
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", "<w:document/>")
        z.writestr("word/footnotes.xml", "<w:footnotes/>")
        if custom:
            z.writestr(
                "docProps/custom.xml",
                '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/'
                '2006/custom-properties" xmlns:vt="http://schemas.openxmlformats.org/'
                'officeDocument/2006/docPropsVTypes">' + ek_prop + "</Properties>",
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

    def test_eksik_custom_xml_olusturulur(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _bos_docx(yol, custom=False)
            belge_tercihleri_yaz(yol, "isnad-dipnotlu", "10.0.10")
            ozet = dogrula.ozetle(yol)
            self.assertEqual(
                ozet["stil_id"], "http://www.zotero.org/styles/isnad-dipnotlu"
            )
            self.assertEqual(ozet["locale"], "tr-TR")
            self.assertTrue(ozet["tercih_sirali"])
            with zipfile.ZipFile(yol) as z:
                self.assertIn("docProps/custom.xml", z.namelist())
                self.assertIn(
                    "custom-properties", z.read("[Content_Types].xml").decode("utf-8")
                )
                self.assertIn(
                    "custom-properties", z.read("_rels/.rels").decode("utf-8")
                )

    def test_font_duzelt_sadece_font_ozniteliklerini_degistirir(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            with zipfile.ZipFile(yol, "w") as z:
                z.writestr(
                    "word/document.xml",
                    '<w:document><w:p><w:r><w:rPr><w:rFonts w:ascii="Aptos Display" '
                    'w:hAnsi="Aptos"/></w:rPr><w:t>Aptos metni</w:t></w:r></w:p></w:document>',
                )
                z.writestr("word/styles.xml", '<w:styles w:ascii="Aptos"/>')
                z.writestr("word/footnotes.xml", "<w:footnotes/>")
            degisen = font_duzelt(yol)
            self.assertEqual(sorted(degisen), ["word/document.xml", "word/styles.xml"])
            with zipfile.ZipFile(yol) as z:
                doc = z.read("word/document.xml").decode("utf-8")
                styles = z.read("word/styles.xml").decode("utf-8")
            self.assertIn(">Aptos metni<", doc)
            self.assertIn('w:ascii="Cambria"', doc)
            self.assertIn('w:hAnsi="Times New Roman"', doc)
            self.assertIn('w:ascii="Times New Roman"', styles)

    def test_mevcut_pid_ile_cakismaz(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _bos_docx(
                yol,
                '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" '
                'pid="2" name="MEVCUT"><vt:lpwstr>x</vt:lpwstr></property>',
            )
            belge_tercihleri_yaz(yol, "isnad-dipnotlu", "10.0.10")
            custom = zipfile.ZipFile(yol).read("docProps/custom.xml").decode("utf-8")
            pidler = [int(p) for p in re.findall(r'pid="(\d+)"', custom)]
            self.assertEqual(len(pidler), len(set(pidler)))
            self.assertIn(2, pidler)


if __name__ == "__main__":
    unittest.main()
