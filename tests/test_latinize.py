import unittest

from isnad_atif import latinize


class LatinizeTest(unittest.TestCase):
    def test_bilinen_baslik_sozlukten_doner(self):
        self.assertEqual(
            latinize.latinize_arapca(
                "مدى تأثر القانون المدني الكويتي بالقانون المصري"
            ),
            "el-Kânûnu'l-Medenî el-Mısrî ve Medâ Te'essüri'l-Kânûni'l-Medenî "
            "el-Kuveytî Bihî",
        )

    def test_arapca_olmayan_metin_degismez(self):
        self.assertEqual(latinize.latinize_arapca("Kuveyt Medeni Kanunu"), "Kuveyt Medeni Kanunu")

    def test_arapca_mi(self):
        self.assertTrue(latinize.arapca_mi("مدى تأثر"))
        self.assertFalse(latinize.arapca_mi("Kuveyt"))
        self.assertFalse(latinize.arapca_mi(None))

    def test_bilinmeyen_metin_harf_eslemesi(self):
        sonuc = latinize.latinize_arapca("قانون مدني جديد")
        self.assertEqual(sonuc, "Kânûn Medenî Cedîd")
        self.assertFalse(latinize.arapca_mi(sonuc))

    def test_uyar_arapca_basliklar(self):
        csl = {
            "AAA11111": {"title": "مدى تأثر القانون المدني"},
            "BBB22222": {"title": "Kuveyt Medeni Kanunu"},
        }
        self.assertEqual(latinize.uyar_arapca_basliklar(csl), ["AAA11111"])


if __name__ == "__main__":
    unittest.main()
