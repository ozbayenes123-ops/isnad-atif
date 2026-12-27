"""Mevcut bir .docx'e canlı Zotero dipnotları ekler.

`build` sıfırdan belge üretir; bu modül ise kullanıcının var olan metnini
koruyarak, metinde aranan bir ifadenin hemen ardına İSNAD 2. Edisyon dipnotu
(canlı `ZOTERO_ITEM` alanı) yerleştirir. Kaynakça alanı belgede varsa
korunur; yoksa belgenin sonuna eklenir.
"""
from __future__ import annotations

import json
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from . import STIL
from . import dogrula, latinize, paths, wordcraft, zotero
from .render import metinleri_uret
from .spec import KEY_DESENI, SpecHata, atif_ogeleri
from .wordcraft import WordcraftHata

_UST_ALANLAR = {"stil", "atamalar"}
_ATAMA_ALANLARI = {"ara", "c", "kacinci"}


def _fazla_alan(oge: dict[str, Any], izinli: set[str], yer: str) -> None:
    fazla = set(oge) - izinli
    if fazla:
        raise SpecHata(
            "%s: tanınmayan alan(lar): %s" % (yer, ", ".join(sorted(fazla)))
        )


def spec_dogrula(spec: Any) -> None:
    """`ekle` spec'ini doğrular."""
    if not isinstance(spec, dict):
        raise SpecHata("Spec bir JSON nesnesi olmalı.")
    _fazla_alan(spec, _UST_ALANLAR, "Spec")
    stil = spec.get("stil", STIL)
    if stil != STIL:
        raise SpecHata(
            "Bu paket yalnız '%s' stilini destekler; spec'teki 'stil': %r"
            % (STIL, stil)
        )
    atamalar = spec.get("atamalar")
    if not isinstance(atamalar, list) or not atamalar:
        raise SpecHata("Spec içinde en az bir 'atamalar' öğesi gerekli.")
    for i, atama in enumerate(atamalar):
        yer = "atamalar[%d]" % i
        if not isinstance(atama, dict):
            raise SpecHata("%s bir nesne olmalı." % yer)
        _fazla_alan(atama, _ATAMA_ALANLARI, yer)
        ara = atama.get("ara")
        if not isinstance(ara, str) or not ara.strip():
            raise SpecHata("%s.ara boş olmayan bir string olmalı." % yer)
        kacinci = atama.get("kacinci", 1)
        if not isinstance(kacinci, int) or isinstance(kacinci, bool) or kacinci < 1:
            raise SpecHata("%s.kacinci pozitif bir tam sayı olmalı." % yer)
        anahtarlar = atama.get("c")
        if not isinstance(anahtarlar, list) or not anahtarlar:
            raise SpecHata("%s.c boş olmayan bir anahtar listesi olmalı." % yer)
        atif_ogeleri(atama)


def anahtarlari_cikar(spec: dict[str, Any]) -> list[str]:
    """Belge sırasındaki benzersiz Zotero itemKey'lerini döndürür."""
    spec_dogrula(spec)
    anahtarlar: list[str] = []
    for atama in spec["atamalar"]:
        for k, _ in atif_ogeleri(atama):
            if k not in anahtarlar:
                anahtarlar.append(k)
    return anahtarlar


def _konumlari_bul(metin: str, atamalar: list[dict[str, Any]]) -> list[tuple[int, int, dict[str, Any]]]:
    """Her atamanın belge metnindeki konumunu bulur ve belge sırasına dizer.

    Dönen liste: (konum, özgün_sıra, atama). Metinde bulunmayan ya da
    `kacinci` değerinden az geçen atamalar SpecHata verir.
    """
    sonuc: list[tuple[int, int, dict[str, Any]]] = []
    for sira, atama in enumerate(atamalar):
        ara = atama["ara"]
        kacinci = atama.get("kacinci", 1)
        konum = -1
        baslangic = 0
        for _ in range(kacinci):
            konum = metin.find(ara, baslangic)
            if konum < 0:
                break
            baslangic = konum + 1
        if konum < 0:
            raise SpecHata(
                "atamalar[%d].ara metinde bulunamadı (kacinci=%d): %r"
                % (sira, kacinci, ara[:80])
            )
        sonuc.append((konum, sira, atama))
    sonuc.sort(key=lambda x: (x[0], x[1]))
    return sonuc


def komutlari_uret(
    sira_listesi: list[tuple[int, int, dict[str, Any]]],
    ids: dict[str, int],
    csl: dict[str, dict],
    cite_metin: dict[int, str],
    uri_tabani: str,
    kaynakca_ekle: bool = False,
) -> list[dict[str, Any]]:
    """WordCraft komutlarını üretir.

    `sira_listesi` belge sırasına dizilmiş (konum, özgün_sıra, atama)
    üçlüleridir. Dipnot numarası bu sıraya göre 1..n olur.
    """
    cmds: list[dict[str, Any]] = []
    if kaynakca_ekle:
        cmds.extend(
            [
                {"command": "caret.docEnd"},
                {"command": "text.newParagraph"},
                {
                    "command": "insert.field",
                    "params": {
                        "instr": ' ADDIN ZOTERO_BIBL {"uncited":[],"omitted":[],"custom":[]} CSL_BIBLIOGRAPHY ',
                        "result": "{Bibliography}",
                    },
                },
            ]
        )
    for i, (_konum, _sira, atama) in enumerate(sira_listesi, start=1):
        ara = atama["ara"]
        kacinci = atama.get("kacinci", 1)
        cmds.append({"command": "edit.goto", "params": {"paragraph": 1}})
        cmds.append({"command": "edit.find", "params": {"text": ara}})
        for _ in range(kacinci - 1):
            cmds.append({"command": "edit.findNext", "params": {"text": ara}})
        cmds.append({"command": "caret.right"})
        cmds.append({"command": "references.footnote"})
        cmds.append(
            {
                "command": "insert.field",
                "params": {
                    "instr": wordcraft.atif_alani(
                        atif_ogeleri(atama), cite_metin[i], i, ids, csl, uri_tabani
                    ),
                    "result": cite_metin[i],
                },
            }
        )
    return cmds


def _kaynakca_alani_var_mi(dosya: Path) -> bool:
    try:
        with zipfile.ZipFile(dosya) as z:
            doc = z.read("word/document.xml").decode("utf-8", "replace")
    except (zipfile.BadZipFile, KeyError) as exc:
        raise WordcraftHata("Belge okunamadı: %s" % exc) from exc
    return "ZOTERO_BIBL" in doc


def _belge_metni(wc: str, dosya: Path) -> str:
    p = wordcraft._calistir(wc, ["text", str(dosya)], timeout=300)
    if p.returncode != 0:
        raise WordcraftHata(
            "wordcraft-cli text başarısız: %s" % (p.stderr or p.stdout or "").strip()[:300]
        )
    return p.stdout or ""


def belge_ekle(
    dosya: Path | str,
    spec: dict[str, Any],
    *,
    wc: str,
    zotero_dizin: Path,
    api_url: str,
    cikti: Path | str | None = None,
    uzerine_yaz: bool = False,
    atla_dogrulama: bool = False,
) -> dict[str, Any]:
    """Mevcut belgeye spec'teki atamaları canlı Zotero dipnotu olarak ekler."""
    spec_dogrula(spec)
    kaynak = Path(dosya).expanduser().resolve()
    if not kaynak.is_file():
        raise WordcraftHata("Belge bulunamadı: %s" % kaynak)
    hedef = Path(cikti).expanduser().resolve() if cikti else kaynak
    if hedef != kaynak and hedef.exists() and not uzerine_yaz:
        raise WordcraftHata(
            "Çıktı dosyası zaten var: %s\nBilinçli olarak üzerine yazmak için --force kullanın."
            % hedef
        )

    anahtarlar = anahtarlari_cikar(spec)
    durum = zotero.api_durumu(api_url)
    if not durum["ok"]:
        raise WordcraftHata(durum["mesaj"])
    zotero_surum = durum.get("surum") or wordcraft.ZOTERO_SURUM_VARSAYILAN

    ids, csl, uri_tabani = zotero.veri_topla(anahtarlar, zotero_dizin, api_url)
    arapca = latinize.uyar_arapca_basliklar(csl)
    if arapca:
        print(
            "UYARI: Arapça yazılı başlığı olan kayıtlar: %s. "
            "Bunları `isnad-atif latinize --zotero --apply` ile latinize edin."
            % ", ".join(arapca)
        )

    metin = _belge_metni(wc, kaynak)
    sira_listesi = _konumlari_bul(metin, spec["atamalar"])

    # citeproc ön metinleri: atamaları belge sırasına göre sentetik spec'e koy.
    sentetik = {
        "ogeler": [
            {"tip": "p", "parcalar": [{"c": atama["c"]}]}
            for _konum, _sira, atama in sira_listesi
        ]
    }
    cite_metin, _bib_metin = metinleri_uret(anahtarlar, csl, sentetik)

    kaynakca_ekle = not _kaynakca_alani_var_mi(kaynak)
    cmds = komutlari_uret(
        sira_listesi, ids, csl, cite_metin, uri_tabani, kaynakca_ekle=kaynakca_ekle
    )

    hedef.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="isnad-atif-") as gecici:
        script_yolu = Path(gecici) / "wc-ekle-script.json"
        script_yolu.write_text(
            json.dumps(
                {
                    "file": str(kaynak),
                    "commands": cmds,
                    "save": [str(hedef)],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        p = wordcraft._calistir(wc, ["run", "--script", str(script_yolu)])
        wordcraft._cikti_ozeti(p, "WordCraft belge güncelleme")

    wordcraft.belge_tercihleri_yaz(hedef, STIL, zotero_surum)
    wordcraft.refresh(hedef, wc=wc, api_url=api_url)

    ozet = dogrula.belge_dogrula(
        hedef,
        beklenen_dipnot=len(sira_listesi),
        kaynakca_bekleniyor=True,
    )
    if not atla_dogrulama:
        kod, cikti_metni = wordcraft.validate_belge(wc, hedef)
        if kod != 0:
            raise dogrula.DogrulamaHata(
                "wordcraft-cli validate başarısız (exit=%s): %s"
                % (kod, (cikti_metni or "").strip()[:300])
            )
    bilgi = wordcraft.info_al(wc, hedef)
    return {
        "dosya": str(hedef),
        "dipnot": len(sira_listesi),
        "kaynakca_eklendi": kaynakca_ekle,
        "info": bilgi,
        "ozet": ozet,
    }
