"""Spec doğrulama ve atıf anahtarlarının çıkarılması."""
from __future__ import annotations

import re
from typing import Any

from . import STIL

KEY_DESENI = re.compile(r"^[A-Za-z0-9]{8}$")

_UST_ALANLAR = {"baslik", "stil", "kaynakcaBasligi", "kaynakca", "ogeler"}
_OGE_ALANLARI = {
    "h1": {"tip", "metin"},
    "p": {"tip", "parcalar"},
}
_PARCA_ALANLARI = {"t", "c"}


class SpecHata(ValueError):
    """spec.json yapısal olarak geçersiz."""


def _fazla_alan(oge: dict[str, Any], izinli: set[str], yer: str) -> None:
    fazla = set(oge) - izinli
    if fazla:
        raise SpecHata(
            "%s: tanınmayan alan(lar): %s" % (yer, ", ".join(sorted(fazla)))
        )


def _atif_ogesi_coz(oge: Any, yer: str) -> tuple[str, str | None]:
    if isinstance(oge, str):
        anahtar, sayfa = oge, None
    elif isinstance(oge, dict):
        _fazla_alan(oge, {"key", "sayfa"}, yer)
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
    _fazla_alan(spec, _UST_ALANLAR, "Spec")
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
    if "kaynakcaBasligi" in spec:
        if not isinstance(spec["kaynakcaBasligi"], str):
            raise SpecHata("'kaynakcaBasligi' bir string olmalı.")
        if not spec["kaynakcaBasligi"].strip():
            raise SpecHata("'kaynakcaBasligi' boş olamaz.")
    ogeler = spec.get("ogeler")
    if not isinstance(ogeler, list) or not ogeler:
        raise SpecHata("Spec içinde en az bir 'ogeler' öğesi gerekli.")

    atif_var = False
    for i, oge in enumerate(ogeler):
        if not isinstance(oge, dict):
            raise SpecHata("ogeler[%d] bir nesne olmalı." % i)
        tip = oge.get("tip")
        if not isinstance(tip, str) or tip not in _OGE_ALANLARI:
            raise SpecHata(
                "ogeler[%d] için 'tip' yalnız 'h1' veya 'p' olabilir: %r" % (i, tip)
            )
        _fazla_alan(oge, _OGE_ALANLARI[tip], "ogeler[%d]" % i)
        if tip == "h1":
            if not isinstance(oge.get("metin"), str):
                raise SpecHata("ogeler[%d] (h1) için 'metin' (string) gerekli." % i)
            continue
        parcalar = oge.get("parcalar")
        if not isinstance(parcalar, list):
            raise SpecHata("ogeler[%d] (p) için 'parcalar' listesi gerekli." % i)
        son_atif = False
        for j, parca in enumerate(parcalar):
            yer = "ogeler[%d].parcalar[%d]" % (i, j)
            if not isinstance(parca, dict):
                raise SpecHata("%s bir nesne olmalı." % yer)
            _fazla_alan(parca, _PARCA_ALANLARI, yer)
            if "t" in parca and "c" in parca:
                raise SpecHata("%s hem 't' hem 'c' içeremez." % yer)
            if "t" in parca:
                if not isinstance(parca["t"], str):
                    raise SpecHata("%s.t bir string olmalı." % yer)
                # Boş olmayan metin iki atıf noktasını ayırır; boş metin ayırmaz.
                if parca["t"]:
                    son_atif = False
            elif "c" in parca:
                if son_atif:
                    raise SpecHata(
                        "%s: iki atıf parçası arasında metin olmalı; aynı noktadaki "
                        "kaynakları tek 'c' listesinde birleştirin." % yer
                    )
                anahtarlar = parca["c"]
                if not isinstance(anahtarlar, list) or not anahtarlar:
                    raise SpecHata("%s.c boş olmayan bir anahtar listesi olmalı." % yer)
                atif_ogeleri(parca)
                atif_var = True
                son_atif = True
            else:
                raise SpecHata(
                    "%s 't' (metin) ya da 'c' (anahtar listesi) içermeli." % yer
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
