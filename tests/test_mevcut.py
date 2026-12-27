import json
import unittest

from isnad_atif import mevcut
from isnad_atif.spec import SpecHata


class MevcutSpecTest(unittest.TestCase):
    def _gecerli(self):
        return {
            "atamalar": [
                {"ara": "Birinci cümle.", "c": ["ABCD1234", {"key": "EFGH5678", "sayfa": "12"}]},
                {"ara": "İkinci cümle.", "c": ["ABCD1234"]},
            ]
        }

    def test_gecerli_spec_ve_anahtarlar(self):
        spec = self._gecerli()
        mevcut.spec_dogrula(spec)
        self.assertEqual(mevcut.anahtarlari_cikar(spec), ["ABCD1234", "EFGH5678"])

    def test_bos_atama_reddedilir(self):
        with self.assertRaises(SpecHata):
            mevcut.spec_dogrula({"atamalar": []})

    def test_gecersiz_anahtar_reddedilir(self):
        spec = self._gecerli()
        spec["atamalar"][0]["c"] = ["KISA"]
        with self.assertRaises(SpecHata):
            mevcut.spec_dogrula(spec)

    def test_bos_ara_reddedilir(self):
        spec = self._gecerli()
        spec["atamalar"][0]["ara"] = " "
        with self.assertRaises(SpecHata):
            mevcut.spec_dogrula(spec)

    def test_gecersiz_kacinci_reddedilir(self):
        spec = self._gecerli()
        spec["atamalar"][0]["kacinci"] = 0
        with self.assertRaises(SpecHata):
            mevcut.spec_dogrula(spec)

    def test_konumlar_belge_sirasina_dizilir(self):
        spec = {
            "atamalar": [
                {"ara": "ikinci", "c": ["ABCD1234"]},
                {"ara": "birinci", "c": ["EFGH5678"]},
            ]
        }
        sira = mevcut._konumlari_bul("birinci ... ikinci", spec["atamalar"])
        self.assertEqual([a["ara"] for _k, _s, a in sira], ["birinci", "ikinci"])

    def test_kacinci_ile_ikinci_gecis_bulunur(self):
        spec = {
            "atamalar": [
                {"ara": "tekrar", "kacinci": 2, "c": ["ABCD1234"]},
            ]
        }
        sira = mevcut._konumlari_bul("tekrar ... tekrar", spec["atamalar"])
        self.assertEqual(sira[0][0], 11)

    def test_bulunmayan_ara_hata(self):
        spec = {"atamalar": [{"ara": "yok", "c": ["ABCD1234"]}]}
        with self.assertRaises(SpecHata):
            mevcut._konumlari_bul("sadece metin", spec["atamalar"])

    def test_komutlar_sirasi(self):
        spec = self._gecerli()
        sira = mevcut._konumlari_bul("Birinci cümle. İkinci cümle.", spec["atamalar"])
        csl = {
            "ABCD1234": {"type": "book", "title": "A", "author": [{"family": "A", "given": "B"}]},
            "EFGH5678": {"type": "book", "title": "B", "author": [{"family": "C", "given": "D"}]},
        }
        ids = {"ABCD1234": 1, "EFGH5678": 2}
        cmds = mevcut.komutlari_uret(
            sira, ids, csl, {1: "A, A.", 2: "C, B."}, "http://zotero.org/users/local/TEST"
        )
        adlar = [c["command"] for c in cmds]
        self.assertEqual(adlar.count("edit.find"), 2)
        self.assertEqual(adlar.count("references.footnote"), 2)
        self.assertEqual(adlar.count("insert.field"), 2)
        alanlar = [c for c in cmds if c["command"] == "insert.field"]
        payload = json.loads(
            alanlar[0]["params"]["instr"]
            .replace(" ADDIN ZOTERO_ITEM CSL_CITATION ", "")
            .strip()
        )
        self.assertEqual(payload["properties"]["noteIndex"], 1)
        self.assertEqual(len(payload["citationItems"]), 2)


if __name__ == "__main__":
    unittest.main()
