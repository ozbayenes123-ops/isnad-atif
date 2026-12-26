"""citeproc-py ile atıf ve kaynakça ön metinlerini üretir.

Nihai biçimlendirmeyi Zotero'nun kendi motoru (`wordcraft-cli zotero refresh`)
yapar; buradaki metinler alan kodunun önbellek sonucudur.
"""
from __future__ import annotations

import shutil
import tempfile
import warnings
from importlib.resources import as_file, files
from pathlib import Path
from typing import Any

from . import LOCALE, STIL
from .spec import atif_ogeleri


class RenderHata(RuntimeError):
    """Atıf metni üretilemedi."""


# citeproc-py paket dizini yazılamıyorsa kullanılan geçici locale dizinleri
# süreç boyunca yaşar; yorumlayıcı kapanınca TemporaryDirectory temizler.
_GECICI_DIZINLER: list[tempfile.TemporaryDirectory] = []


def _veri_yolu(ad: str):
    return files("isnad_atif") / "data" / ad


def locale_kur() -> Path:
    """tr-TR locale dosyasını citeproc-py'nin aradığı yere kurar.

    Paket dizini yazılamıyorsa mevcut locale'lerin bağlandığı geçici bir dizin
    kullanılır; her iki durumda da çağıran tarafın ayrıca ayar yapması gerekmez.
    """
    import citeproc
    from citeproc import frontend as _frontend

    hedef_dizin = Path(str(citeproc.LOCALES_PATH))
    hedef = hedef_dizin / ("locales-%s.xml" % LOCALE)
    if hedef.exists():
        return hedef

    try:
        hedef_dizin.mkdir(parents=True, exist_ok=True)
        with as_file(_veri_yolu("locales-%s.xml" % LOCALE)) as kaynak:
            shutil.copyfile(kaynak, hedef)
        return hedef
    except OSError:
        gecici_dizin = tempfile.TemporaryDirectory(prefix="isnad-atif-locales-")
        _GECICI_DIZINLER.append(gecici_dizin)
        gecici = Path(gecici_dizin.name)
        for mevcut in hedef_dizin.glob("locales-*.xml"):
            try:
                (gecici / mevcut.name).symlink_to(mevcut)
            except OSError:
                shutil.copyfile(mevcut, gecici / mevcut.name)
        with as_file(_veri_yolu("locales-%s.xml" % LOCALE)) as kaynak:
            shutil.copyfile(kaynak, gecici / ("locales-%s.xml" % LOCALE))
        _frontend.LOCALES_PATH = str(gecici)
        return gecici / ("locales-%s.xml" % LOCALE)


def metinleri_uret(
    anahtarlar: list[str], csl: dict[str, dict], spec: dict[str, Any]
) -> tuple[dict[int, str], str]:
    """Belge sırasına göre dipnot ve kaynakça metinlerini döndürür."""
    if not anahtarlar:
        raise RenderHata("Atıf anahtarı yok.")

    try:
        import citeproc  # noqa: F401
        from citeproc import (
            Citation,
            CitationItem,
            CitationStylesBibliography,
            CitationStylesStyle,
            formatter,
        )
        from citeproc.source import Locator
        from citeproc.source.json import CiteProcJSON

        locale_kur()
        with as_file(_veri_yolu("%s.csl" % STIL)) as stil_dosyasi:
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore",
                    message="The following arguments for Reference are unsupported",
                )
                source = CiteProcJSON(
                    [dict(csl[k], id=k) for k in anahtarlar]
                )
                style = CitationStylesStyle(
                    str(stil_dosyasi), locale=LOCALE, validate=False
                )
                bib = CitationStylesBibliography(style, source, formatter.plain)
                cite_metin: dict[int, str] = {}
                n = 0
                for oge in spec["ogeler"]:
                    if oge.get("tip") != "p":
                        continue
                    for parca in oge.get("parcalar", []):
                        if "c" not in parca:
                            continue
                        n += 1
                        cit_ogeler = []
                        for k, sayfa in atif_ogeleri(parca):
                            if sayfa:
                                cit_ogeler.append(
                                    CitationItem(k, locator=Locator("page", sayfa))
                                )
                            else:
                                cit_ogeler.append(CitationItem(k))
                        cit = Citation(cit_ogeler)
                        bib.register(cit)
                        cite_metin[n] = str(bib.cite(cit, lambda x: None))
                bib_metin = " ".join(str(e) for e in bib.bibliography())
    except ImportError as exc:
        raise RenderHata("citeproc-py kurulu değil: %s" % exc) from exc
    except Exception as exc:
        raise RenderHata("Atıf metni üretilemedi: %s" % exc) from exc
    return cite_metin, bib_metin
