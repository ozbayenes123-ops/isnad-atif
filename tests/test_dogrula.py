import html
import tempfile
import unittest
import zipfile
from pathlib import Path

from isnad_atif import dogrula


def _docx_yaz(yol: Path, *, stil: str = "http://www.zotero.org/styles/isnad-dipnotlu",
              kaynakca: bool = True, atif_sayisi: int = 1, parca_boyu: int = 20,
              locale: str = "tr-TR"):
    tercih = (
        '<data data-version="3" zotero-version="10.0.10"><session id="ABCDEFGH"/>'
        '<style id="%s" locale="%s" hasBibliography="1" '
        'bibliographyStyleHasBeenSet="1"/><prefs><pref name="noteType" value="1"/>'
        '</prefs></data>' % (stil, locale)
    )
    parcali = [tercih[i:i + parca_boyu] for i in range(0, len(tercih), parca_boyu)]
    props = "".join(
        '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="%d" '
        'name="ZOTERO_PREF_%d"><vt:lpwstr>%s</vt:lpwstr></property>'
        % (i + 2, i + 1, html.escape(p, quote=True))
        for i, p in enumerate(parcali)
    )
    custom = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        + props + "</Properties>"
    )
    refs = "".join('<w:footnoteReference w:id="%d"/>' % i for i in range(1, atif_sayisi + 1))
    doc = "<w:document><w:body><w:p>%s</w:p>%s</w:body></w:document>" % (
        refs,
        "ZOTERO_BIBL" if kaynakca else "",
    )
    alan = "ADDIN ZOTERO_ITEM CSL_CITATION {}"
    foot = "<w:footnotes>%s</w:footnotes>" % (alan * atif_sayisi)
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr("word/document.xml", doc)
        z.writestr("word/footnotes.xml", foot)
        z.writestr("docProps/custom.xml", custom)


class DogrulaTest(unittest.TestCase):
    def test_ozet_parcali_tercih_birlesir(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _docx_yaz(yol, atif_sayisi=2, parca_boyu=13)
            ozet = dogrula.ozetle(yol)
            self.assertEqual(ozet["stil_id"], "http://www.zotero.org/styles/isnad-dipnotlu")
            self.assertEqual(ozet["locale"], "tr-TR")
            self.assertEqual(ozet["atif_alani"], 2)
            self.assertEqual(ozet["dipnot_ref"], 2)
            self.assertEqual(ozet["kaynakca_alani"], 1)
            self.assertTrue(ozet["tercih_sirali"])

    def test_gecerli_belge(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _docx_yaz(yol)
            ozet = dogrula.belge_dogrula(yol, beklenen_dipnot=1, kaynakca_bekleniyor=True)
            self.assertEqual(ozet["atif_alani"], 1)

    def test_yanlis_stil_hata(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _docx_yaz(yol, stil="http://www.zotero.org/styles/baska")
            with self.assertRaises(dogrula.DogrulamaHata):
                dogrula.belge_dogrula(yol, beklenen_dipnot=1)

    def test_yanlis_locale_hata(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _docx_yaz(yol, locale="en-US")
            with self.assertRaises(dogrula.DogrulamaHata) as ctx:
                dogrula.belge_dogrula(yol, beklenen_dipnot=1)
            self.assertIn("locale", str(ctx.exception))

    def test_kaynakca_beklenmedi_halde_var(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _docx_yaz(yol, kaynakca=True)
            with self.assertRaises(dogrula.DogrulamaHata):
                dogrula.belge_dogrula(yol, beklenen_dipnot=1, kaynakca_bekleniyor=False)

    def test_eksik_dipnot_sayisi_hata(self):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "a.docx"
            _docx_yaz(yol, atif_sayisi=1)
            with self.assertRaises(dogrula.DogrulamaHata):
                dogrula.belge_dogrula(yol, beklenen_dipnot=2)


if __name__ == "__main__":
    unittest.main()
