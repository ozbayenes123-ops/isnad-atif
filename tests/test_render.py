import sys
import unittest
from unittest.mock import patch

from isnad_atif.render import RenderHata, metinleri_uret

CSL = {
    "TESTKEY1": {
        "type": "chapter",
        "author": [{"family": "Kaya", "given": "Süleyman"}],
        "title": "Osmanlı Hukukunda Şeyhülislam Fetvasının Yeri",
        "title-short": "Osmanlı Hukukunda Şeyhülislam Fetvasının Yeri",
        "container-title": "Osmanlı’da İlm-i Fıkıh: Alimler, Eserler, Meseleler",
        "editor": [
            {"family": "Bedir", "given": "Mürteza"},
            {"family": "Özcoşar", "given": "İbrahim"},
        ],
        "publisher": "İSAR Yayınları",
        "publisher-place": "İstanbul",
        "issued": {"date-parts": [[2017]]},
        "page": "367-384",
    }
}

SPEC = {
    "baslik": "Deneme",
    "stil": "isnad-dipnotlu",
    "ogeler": [
        {"tip": "p", "parcalar": [{"t": "Bir. "}, {"c": ["TESTKEY1"]}]},
        {
            "tip": "p",
            "parcalar": [
                {"t": "İki. "},
                {"c": [{"key": "TESTKEY1", "sayfa": "379"}]},
            ],
        },
    ],
}


class RenderTest(unittest.TestCase):
    def test_ilk_tam_sonraki_kisa_ve_locator(self):
        cite, bib = metinleri_uret(["TESTKEY1"], CSL, SPEC)
        self.assertEqual(sorted(cite), [1, 2])

        # İlk atıf: tam künye (yayınevi/yer ve sayfa aralığı dahil)
        self.assertIn("Süleyman Kaya", cite[1])
        self.assertIn("İSAR Yayınları", cite[1])
        self.assertIn("367-384", cite[1])

        # Sonraki atıf: kısa künye + locator; a.g.e. yok
        self.assertIn("Kaya", cite[2])
        self.assertIn("379", cite[2])
        self.assertNotIn("İSAR Yayınları", cite[2])
        self.assertNotIn("a.g.e", cite[2])
        self.assertNotEqual(cite[1], cite[2])

        # Kaynakça tam künye (soyad önce)
        self.assertIn("Kaya, Süleyman", bib)
        self.assertIn("İSAR Yayınları", bib)

    def test_citeproc_yoksa_anlasilir_hata(self):
        with patch.dict(sys.modules, {"citeproc": None}):
            with self.assertRaises(RenderHata) as ctx:
                metinleri_uret(["TESTKEY1"], CSL, SPEC)
        self.assertIn("citeproc", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
