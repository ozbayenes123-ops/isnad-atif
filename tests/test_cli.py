import argparse
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from importlib.resources import files
from pathlib import Path
from unittest.mock import patch

from isnad_atif import cli, paths
from isnad_atif.spec import SpecHata
from isnad_atif.wordcraft import WordcraftHata


class StilKurTest(unittest.TestCase):
    def test_zotero_dizini_yoksa_hata(self):
        with tempfile.TemporaryDirectory() as d:
            yok = str(Path(d) / "olmayan-zotero")
            with patch.dict(os.environ, {"ZOTERO_DATA_DIR": yok}, clear=False):
                with self.assertRaises(WordcraftHata):
                    cli.cmd_stil_kur(argparse.Namespace(force=False))

    def test_kurulum_ve_farkli_stil_davranisi(self):
        gomulu = (files("isnad_atif") / "data" / "isnad-dipnotlu.csl").read_bytes()
        with tempfile.TemporaryDirectory() as d:
            with patch.dict(os.environ, {"ZOTERO_DATA_DIR": d}, clear=False):
                hedef = paths.stil_dosyasi()
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(
                        cli.cmd_stil_kur(argparse.Namespace(force=False)), 0
                    )
                self.assertEqual(hedef.read_bytes(), gomulu)
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(
                        cli.cmd_stil_kur(argparse.Namespace(force=False)), 0
                    )

                hedef.write_bytes(b"farkli")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(
                        cli.cmd_stil_kur(argparse.Namespace(force=False)), 1
                    )
                self.assertEqual(hedef.read_bytes(), b"farkli")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(
                        cli.cmd_stil_kur(argparse.Namespace(force=True)), 0
                    )
                self.assertEqual(hedef.read_bytes(), gomulu)


class BuildHataTest(unittest.TestCase):
    def test_utf8_olmayan_spec_anlasilir_hata(self):
        with tempfile.TemporaryDirectory() as d:
            spec = Path(d) / "bozuk.json"
            spec.write_bytes(b"\xff\xfe\x00")
            with patch.dict(os.environ, {"WORDCRAFT_CLI": sys.executable}, clear=False):
                args = argparse.Namespace(
                    spec=str(spec),
                    cikti=str(Path(d) / "cikti.docx"),
                    font_duzelt=False,
                    force=False,
                    atla_dogrulama=True,
                )
                with self.assertRaises(SpecHata):
                    cli.cmd_build(args)


if __name__ == "__main__":
    unittest.main()
