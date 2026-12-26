import json
import unittest
from pathlib import Path

from isnad_atif import spec as spec_mod


class SpecTest(unittest.TestCase):
    def _gecerli(self):
        return {
            "baslik": "Deneme",
            "ogeler": [
                {"tip": "h1", "metin": "1. Giriş"},
                {
                    "tip": "p",
                    "parcalar": [
                        {"t": "İlk cümle. "},
                        {"c": ["ABCD1234", {"key": "EFGH5678", "sayfa": "197-198"}]},
                    ],
                },
            ],
        }

    def test_gecerli_spec_ve_anahtarlar(self):
        spec = self._gecerli()
        self.assertEqual(
            spec_mod.anahtarlari_cikar(spec), ["ABCD1234", "EFGH5678"]
        )

    def test_stil_varsayilan_isnad(self):
        spec_mod.dogrula(self._gecerli())

    def test_baska_stil_reddedilir(self):
        spec = self._gecerli()
        spec["stil"] = "isnad-dipnotlu-tam"
        with self.assertRaises(spec_mod.SpecHata):
            spec_mod.dogrula(spec)

    def test_gecersiz_anahtar(self):
        spec = self._gecerli()
        spec["ogeler"][1]["parcalar"][1]["c"] = ["KISA"]
        with self.assertRaises(spec_mod.SpecHata):
            spec_mod.dogrula(spec)

    def test_bos_sayfa_reddedilir(self):
        spec = self._gecerli()
        spec["ogeler"][1]["parcalar"][1]["c"] = [{"key": "ABCD1234", "sayfa": " "}]
        with self.assertRaises(spec_mod.SpecHata):
            spec_mod.dogrula(spec)

    def test_bilinmeyen_alan_reddedilir(self):
        spec = self._gecerli()
        spec["ogeler"][1]["parcalar"][1]["c"] = [
            {"key": "ABCD1234", "sayfa": "12", "locator": "x"}
        ]
        with self.assertRaises(spec_mod.SpecHata):
            spec_mod.dogrula(spec)

    def test_atifsiz_spec_reddedilir(self):
        spec = {
            "baslik": "Deneme",
            "ogeler": [{"tip": "p", "parcalar": [{"t": "Sadece metin."}]}],
        }
        with self.assertRaises(spec_mod.SpecHata):
            spec_mod.dogrula(spec)

    def test_ornek_dosya_gecerli(self):
        kok = Path(__file__).resolve().parents[1]
        spec = json.loads((kok / "examples" / "spec.ornek.json").read_text(encoding="utf-8"))
        spec_mod.dogrula(spec)


if __name__ == "__main__":
    unittest.main()
