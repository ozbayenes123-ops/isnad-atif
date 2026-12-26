"""Platformdan bağımsız yol ve ayar keşfi.

Tüm değerler ortam değişkeniyle geçilebilir; varsayılanlar işletim sistemine
göre makul konumlardan bulunur.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

DEFAULT_API = "http://127.0.0.1:23119"


def _env(ad: str) -> str | None:
    deger = os.environ.get(ad)
    if deger is None:
        return None
    deger = deger.strip()
    return deger or None


def wordcraft_cli_bul() -> str | None:
    """WordCraft CLI yolunu ortam değişkeni, PATH ve bilinen konumlardan bulur."""
    ortam = _env("WORDCRAFT_CLI")
    if ortam:
        return str(Path(os.path.expandvars(os.path.expanduser(ortam))))

    for ad in ("wordcraft-cli", "wordcraft-cli.exe"):
        bulunan = shutil.which(ad)
        if bulunan:
            return bulunan

    adaylar: list[Path] = []
    if os.name == "nt":
        for kok in (
            os.environ.get("ProgramFiles"),
            os.environ.get("ProgramFiles(x86)"),
            os.environ.get("LOCALAPPDATA"),
        ):
            if not kok:
                continue
            adaylar += [
                Path(kok) / "ArtCraft" / "WordCraft" / "wordcraft-cli.exe",
                Path(kok) / "Programs" / "ArtCraft" / "WordCraft" / "wordcraft-cli.exe",
                Path(kok) / "WordCraft" / "wordcraft-cli.exe",
            ]
        adaylar += [
            Path.home() / "AppData" / "Local" / "Programs" / "ArtCraft" / "WordCraft"
            / "wordcraft-cli.exe",
            Path.home() / "AppData" / "Local" / "Programs" / "WordCraft"
            / "wordcraft-cli.exe",
        ]
    elif sys.platform == "darwin":
        adaylar += [
            Path("/Applications/WordCraft.app/Contents/MacOS/wordcraft-cli"),
            Path("/usr/local/bin/wordcraft-cli"),
            Path("/opt/homebrew/bin/wordcraft-cli"),
            Path.home() / ".local" / "bin" / "wordcraft-cli",
        ]
    else:
        adaylar += [
            Path("/usr/bin/wordcraft-cli"),
            Path("/usr/local/bin/wordcraft-cli"),
            Path.home() / ".local" / "bin" / "wordcraft-cli",
        ]

    for aday in adaylar:
        if aday.is_file():
            return str(aday)
    return None


def komut_mevcut_mu(yol: str | None) -> bool:
    """Yolun dosya olarak var olduğunu ya da PATH'te bulunduğunu doğrular."""
    if not yol:
        return False
    genisletilmis = os.path.expandvars(os.path.expanduser(yol))
    return Path(genisletilmis).is_file() or shutil.which(genisletilmis) is not None


def zotero_veri_dizini() -> Path:
    ortam = _env("ZOTERO_DATA_DIR")
    if ortam:
        return Path(os.path.expandvars(os.path.expanduser(ortam)))
    return Path.home() / "Zotero"


def zotero_api_adresi() -> str:
    return (_env("ZOTERO_LOCAL_API") or DEFAULT_API).rstrip("/")


def stil_dosyasi(zotero_dizin: Path | None = None) -> Path:
    return (zotero_dizin or zotero_veri_dizini()) / "styles" / "isnad-dipnotlu.csl"


def fontlar() -> tuple[str, str]:
    return (
        _env("WORDCRAFT_FONT_BODY") or "Times New Roman",
        _env("WORDCRAFT_FONT_HEAD") or "Cambria",
    )
