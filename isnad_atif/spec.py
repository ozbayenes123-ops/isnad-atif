"""Spec doğrulama ve atıf anahtarlarının çıkarılması."""
from __future__ import annotations

import re
from typing import Any

from . import STIL

KEY_DESENI = re.compile(r"^[A-Za-z0-9]{8}$")


class SpecHata(ValueError):
    """spec.json yapısal olarak geçersiz."""


def _atif_ogesi_coz(oge: Any, yer: str) -> tuple[str, str | None]:
    if isinstance(oge, str):
        anahtar, sayfa = oge, None
    elif isinstance(oge, dict):
        fazla = set(oge) - {"key", "sayfa"}
        if fazla:
            raise SpecHata("%s: tanınmayan alan(lar): %s" % (yer, ", ".join(sorted(fazla))))
        anahtar = oge.get("key")
        sayfa = oge.get("sayfa")
        if sayfa is not None and (not isinstance(sayfa, str) or not sayfa.strip()):
            raise SpecHata("%s.sayfa boş olmayan bir string olmalı." % yer)
        if isinstance(sayfa, str):
            sayfa = sayfa.strip()
    else:
        raise SpecHata("%s bir itemKey ya da {'key','sayfa'} nesnesi olmalı." % yer)
    if not isinstance(anahtar, str) or not KEY_DESENI.match(anahtar):
        raise SpecHata(
            "%s: geçersiz Zotero itemKey (8 harf/rakam olmalı): %r" % (yer, anahtar)
        )
    return anahtar, sayfa


def atif_ogeleri(parca: dict[str, Any]) -> list[tuple[str, str | None]]:
    """Bir parçadaki 'c' listesini (itemKey, sayfa) çiftlerine çevirir."""
    sonuc: list[tuple[str, str | None]] = []
    for i, oge in enumerate(parca.get("c", [])):
        sonuc.append(_atif_ogesi_coz(oge, "parça.c[%d]" % i))
    return sonuc


def dogrula(spec: Any) -> None:
    if not isinstance(spec, dict):
        raise SpecHata("Spec bir JSON nesnesi olmalı.")
    if not isinstance(spec.get("baslik"), str) or not spec["baslik"].strip():
        raise SpecHata("Spec içinde 'baslik' (başlık metni) gerekli.")
    stil = spec.get("stil", STIL)
    if stil != STIL:
        raise SpecHata(
            "Bu paket yalnız '%s' stilini destekler; spec'teki 'stil': %r"
            % (STIL, stil)
        )
    if "kaynakca" in spec and not isinstance(spec["kaynakca"], bool):
        raise SpecHata("'kaynakca' true veya false olmalı.")
    if "kaynakcaBasligi" in spec and not isinstance(spec["kaynakcaBasligi"], str):
        raise SpecHata("'kaynakcaBasligi' bir string olmalı.")
    ogeler = spec.get("ogeler")
    if not isinstance(ogeler, list) or not ogeler:
        raise SpecHata("Spec içinde en az bir 'ogeler' öğesi gerekli.")

    atif_var = False
    for i, oge in enumerate(ogeler):
        if not isinstance(oge, dict):
            raise SpecHata("ogeler[%d] bir nesne olmalı." % i)
        tip = oge.get("tip")
        if tip == "h1":
            if not isinstance(oge.get("metin"), str):
                raise SpecHata("ogeler[%d] (h1) için 'metin' (string) gerekli." % i)
            continue
        if tip != "p":
            raise SpecHata(
                "ogeler[%d] için 'tip' yalnız 'h1' veya 'p' olabilir: %r" % (i, tip)
            )
        parcalar = oge.get("parcalar")
        if not isinstance(parcalar, list):
            raise SpecHata("ogeler[%d] (p) için 'parcalar' listesi gerekli." % i)
        for j, parca in enumerate(parcalar):
            if not isinstance(parca, dict):
                raise SpecHata("ogeler[%d].parcalar[%d] bir nesne olmalı." % (i, j))
            if "t" in parca and "c" in parca:
                raise SpecHata(
                    "ogeler[%d].parcalar[%d] hem 't' hem 'c' içeremez." % (i, j)
                )
            if "t" in parca:
                if not isinstance(parca["t"], str):
                    raise SpecHata(
                        "ogeler[%d].parcalar[%d].t bir string olmalı." % (i, j)
                    )
            elif "c" in parca:
                anahtarlar = parca["c"]
                if not isinstance(anahtarlar, list) or not anahtarlar:
                    raise SpecHata(
                        "ogeler[%d].parcalar[%d].c boş olmayan bir anahtar listesi olmalı."
                        % (i, j)
                    )
                for k, _ in atif_ogeleri(parca):
                    if not KEY_DESENI.match(k):
                        raise SpecHata("Geçersiz Zotero itemKey: %r" % (k,))
                atif_var = True
            else:
                raise SpecHata(
                    "ogeler[%d].parcalar[%d] 't' (metin) ya da 'c' (anahtar listesi) içermeli."
                    % (i, j)
                )
    if not atif_var:
        raise SpecHata("Spec içinde hiç atıf yok.")


def anahtarlari_cikar(spec: dict[str, Any]) -> list[str]:
    """Belge sırasındaki benzersiz Zotero itemKey'lerini döndürür."""
    dogrula(spec)
    anahtarlar: list[str] = []
    for oge in spec["ogeler"]:
        if oge["tip"] != "p":
            continue
        for parca in oge["parcalar"]:
            if "c" in parca:
                for k, _ in atif_ogeleri(parca):
                    if k not in anahtarlar:
                        anahtarlar.append(k)
    return anahtarlar
