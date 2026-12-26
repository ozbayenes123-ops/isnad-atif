"""Üretilen .docx içindeki Zotero alanlarının ve belge tercihlerinin denetimi."""
from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path

from . import LOCALE


class DogrulamaHata(RuntimeError):
    """Belge beklenen Zotero alan yapısında değil."""


def _tercihleri_birlestir(custom_xml: str) -> tuple[list[str], str]:
    parcalar: list[tuple[int, str]] = []
    for m in re.finditer(
        r'<property\b[^>]*name="ZOTERO_PREF_(\d+)"[^>]*>(.*?)</property>',
        custom_xml,
        re.S,
    ):
        sira = int(m.group(1))
        icerik = m.group(2)
        deger_eslesme = re.search(r"<vt:lpwstr>(.*?)</vt:lpwstr>", icerik, re.S)
        deger = deger_eslesme.group(1) if deger_eslesme else icerik
        parcalar.append((sira, html.unescape(deger)))
    parcalar.sort()
    return [s for s, _ in parcalar], "".join(d for _, d in parcalar)


def ozetle(dosya: Path | str) -> dict:
    dosya = Path(dosya)
    if not dosya.is_file():
        raise DogrulamaHata("Dosya bulunamadı ya da dosya değil: %s" % dosya)
    try:
        with zipfile.ZipFile(dosya) as z:
            isimler = set(z.namelist())
            if "word/footnotes.xml" not in isimler:
                raise DogrulamaHata("word/footnotes.xml yok: %s" % dosya)
            foot = z.read("word/footnotes.xml").decode("utf-8", "replace")
            doc = z.read("word/document.xml").decode("utf-8", "replace")
            custom = (
                z.read("docProps/custom.xml").decode("utf-8", "replace")
                if "docProps/custom.xml" in isimler
                else ""
            )
    except zipfile.BadZipFile as exc:
        raise DogrulamaHata("Geçersiz .docx (zip okunamadı): %s" % dosya) from exc

    sirali, tercih = _tercihleri_birlestir(custom)
    stil_eslesme = re.search(r'<style\s+id="([^"]+)"', tercih)
    locale_eslesme = re.search(r'<style\b[^>]*locale="([^"]+)"', tercih)
    return {
        "dosya": str(dosya),
        "dipnot_ref": len(re.findall(r"<w:footnoteReference\b", doc)),
        "atif_alani": foot.count("ADDIN ZOTERO_ITEM CSL_CITATION"),
        "kaynakca_alani": doc.count("ZOTERO_BIBL"),
        "stil_id": stil_eslesme.group(1) if stil_eslesme else None,
        "locale": locale_eslesme.group(1) if locale_eslesme else None,
        "tercih_sayisi": len(sirali),
        "tercih_sirali": bool(sirali) and sirali == list(range(1, len(sirali) + 1)),
    }


def belge_dogrula(
    dosya: Path | str,
    beklenen_dipnot: int | None = None,
    kaynakca_bekleniyor: bool | None = None,
    siki_esitlik: bool = True,
) -> dict:
    ozet = ozetle(dosya)
    hatalar: list[str] = []
    stil = (ozet["stil_id"] or "").rstrip("/")
    if not stil.endswith("/isnad-dipnotlu"):
        hatalar.append(
            "Belge tercihi isnad-dipnotlu değil (bulunan: %r)." % ozet["stil_id"]
        )
    if (ozet["locale"] or "").lower() != LOCALE.lower():
        hatalar.append(
            "Belge locale'i %s değil (bulunan: %r)." % (LOCALE, ozet["locale"])
        )
    if ozet["tercih_sayisi"] and not ozet["tercih_sirali"]:
        hatalar.append(
            "ZOTERO_PREF parçaları eksik ya da sırasız (bulunan: %d parça)."
            % ozet["tercih_sayisi"]
        )
    if ozet["atif_alani"] == 0:
        hatalar.append("Hiç Zotero atıf alanı yok.")
    if beklenen_dipnot is not None:
        if ozet["atif_alani"] != beklenen_dipnot:
            hatalar.append(
                "Beklenen dipnot alanı %d, bulunan %d."
                % (beklenen_dipnot, ozet["atif_alani"])
            )
        if ozet["dipnot_ref"] != beklenen_dipnot:
            hatalar.append(
                "Beklenen dipnot başvurusu %d, bulunan %d."
                % (beklenen_dipnot, ozet["dipnot_ref"])
            )
    elif siki_esitlik and ozet["atif_alani"] != ozet["dipnot_ref"]:
        hatalar.append(
            "Dipnot sayısı (%d) ile Zotero atıf alanı sayısı (%d) eşit değil "
            "(elle eklenen dipnot olabilir)."
            % (ozet["dipnot_ref"], ozet["atif_alani"])
        )
    if kaynakca_bekleniyor is True:
        if ozet["kaynakca_alani"] != 1:
            hatalar.append(
                "Beklenen 1 kaynakça alanı, bulunan %d." % ozet["kaynakca_alani"]
            )
    elif kaynakca_bekleniyor is False:
        if ozet["kaynakca_alani"] != 0:
            hatalar.append(
                "Kaynakça kapalıyken %d kaynakça alanı bulundu."
                % ozet["kaynakca_alani"]
            )
    elif ozet["kaynakca_alani"] > 1:
        hatalar.append("Birden fazla kaynakça alanı var: %d." % ozet["kaynakca_alani"])

    if hatalar:
        raise DogrulamaHata(" ".join(hatalar))
    return ozet
