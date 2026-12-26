import os
import unittest
from pathlib import Path
from unittest.mock import patch

from isnad_atif import cli, paths


class PathsTest(unittest.TestCase):
    def test_zotero_veri_dizini_ortam(self):
        with patch.dict(os.environ, {"ZOTERO_DATA_DIR": "~/ozel-zotero"}, clear=False):
            self.assertEqual(paths.zotero_veri_dizini(), Path.home() / "ozel-zotero")

    def test_zotero_api_adresi_ortam(self):
        with patch.dict(os.environ, {"ZOTERO_LOCAL_API": "http://127.0.0.1:9999/"}, clear=False):
            self.assertEqual(paths.zotero_api_adresi(), "http://127.0.0.1:9999")

    def test_fontlar_ortam(self):
        with patch.dict(
            os.environ,
            {"WORDCRAFT_FONT_BODY": "Arial", "WORDCRAFT_FONT_HEAD": "Georgia"},
            clear=False,
        ):
            self.assertEqual(paths.fontlar(), ("Arial", "Georgia"))

    def test_wordcraft_cli_ortam(self):
        with patch.dict(os.environ, {"WORDCRAFT_CLI": "/tmp/sahte-wc"}, clear=False):
            self.assertEqual(paths.wordcraft_cli_bul(), "/tmp/sahte-wc")

    def test_stil_dosyasi(self):
        self.assertEqual(
            paths.stil_dosyasi(Path("/tmp/z")),
            Path("/tmp/z/styles/isnad-dipnotlu.csl"),
        )

    def test_argv_duzelt(self):
        self.assertEqual(
            cli._argv_duzelt(["spec.json", "cikti.docx"]),
            ["build", "spec.json", "cikti.docx"],
        )
        self.assertEqual(cli._argv_duzelt(["doctor"]), ["doctor"])
        self.assertEqual(cli._argv_duzelt(["--version"]), ["--version"])


if __name__ == "__main__":
    unittest.main()
