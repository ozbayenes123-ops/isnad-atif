"""WordCraft .docx üretimi: Zotero alanları, tercihler ve Zotero Refresh."""
from __future__ import annotations

import html
import json
import os
import random
import re
import secrets
import shutil
import string
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from . import STIL
from .render import metinleri_uret
from .spec import anahtarlari_cikar, atif_ogeleri
from .zotero import api_durumu, veri_topla

SCHEMA = "https://github.com/citation-style-language/schema/raw/master/csl-citation.json"
ZOTERO_SURUM_VARSAYILAN = "10.0.10"


class WordcraftHata(RuntimeError):
    """WordCraft CLI çalıştırılamadı ya da beklenmeyen çıktı verdi."""


def _rastgele(n: int = 8) -> str:
    return "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(n))


def atif_alani(
    ogeler: list[tuple[str, str | None]],
    metin: str,
    note_index: int,
    ids: dict[str, int],
    csl: dict[str, dict],
    uri_tabani: str,
) -> str:
    items = []
    for k, sayfa in ogeler:
        d = dict(csl[k])
        d["id"] = ids[k]
        # abstract ve language alan kodu çok uzatıyor; Zotero refresh'te
        # item'ları URI'den yeniden okuduğu için bunlar gerekmiyor.
        d.pop("abstract", None)
        d.pop("language", None)
        item = {
            "id": ids[k],
            "uris": ["%s/items/%s" % (uri_tabani, k)],
            "itemData": d,
        }
        if sayfa:
            item["locator"] = sayfa
            item["label"] = "page"
        items.append(item)
    payload = {
        "citationID": _rastgele(),
        "properties": {
            "formattedCitation": metin,
            "plainCitation": metin,
            "noteIndex": note_index,
        },
        "citationItems": items,
        "schema": SCHEMA,
    }
    return " ADDIN ZOTERO_ITEM CSL_CITATION " + json.dumps(payload, ensure_ascii=False)


def komutlari_uret(
    spec: dict[str, Any],
    ids: dict[str, int],
    csl: dict[str, dict],
    cite_metin: dict[int, str],
    bib_metin: str,
    uri_tabani: str,
) -> tuple[list[dict], int, int]:
    cmds: list[dict] = []
    ilk = True
    blok = 0
    plan: list[tuple[int, int, list[tuple[str, str | None]]]] = []

    cmds.append({"command": "text.insert", "params": {"text": spec["baslik"]}})
    cmds.append({"command": "para.style", "params": {"style": "Title"}})
    blok += 1
    ilk = False

    for oge in spec["ogeler"]:
        if not ilk:
            cmds.append({"command": "text.newParagraph"})
        ilk = False
        if oge["tip"] == "h1":
            cmds.append({"command": "text.insert", "params": {"text": oge["metin"]}})
            cmds.append({"command": "para.style", "params": {"style": "Heading 1"}})
            blok += 1
            continue
        tam = "".join(p["t"] for p in oge["parcalar"] if "t" in p)
        cmds.append({"command": "text.insert", "params": {"text": tam}})
        cmds.append({"command": "para.style", "params": {"style": "Normal"}})
        off = 0
        for p in oge["parcalar"]:
            if "t" in p:
                off += len(p["t"].encode("utf-8"))
            else:
                plan.append((blok, off, atif_ogeleri(p)))
        blok += 1

    # Kaynakça gövdede, dipnotlardan önce; dergi yazılarında kapatılabilir.
    if spec.get("kaynakca", True):
        cmds.append({"command": "text.newParagraph"})
        cmds.append(
            {
                "command": "text.insert",
                "params": {"text": spec.get("kaynakcaBasligi", "Kaynakça")},
            }
        )
        cmds.append({"command": "para.style", "params": {"style": "Heading 1"}})
        cmds.append({"command": "text.newParagraph"})
        cmds.append(
            {
                "command": "insert.field",
                "params": {
                    "instr": ' ADDIN ZOTERO_BIBL {"uncited":[],"omitted":[],"custom":[]} CSL_BIBLIOGRAPHY ',
                    "result": bib_metin,
                },
            }
        )

    # FAZ 2: dipnotlar — tüm metin yazıldıktan SONRA
    for i, (b, off, anahtarlar) in enumerate(plan, start=1):
        cmds.append(
            {
                "command": "caret.set",
                "params": {"pos": {"story": "body", "path": [b], "off": off}},
            }
        )
        cmds.append({"command": "references.footnote", "params": {}})
        cmds.append(
            {
                "command": "insert.field",
                "params": {
                    "instr": atif_alani(
                        anahtarlar, cite_metin[i], i, ids, csl, uri_tabani
                    ),
                    "result": cite_metin[i],
                },
            }
        )
    return cmds, blok, len(plan)


def belge_tercihleri_yaz(
    dosya: Path | str,
    stil_adi: str = STIL,
    zotero_surum: str | None = None,
) -> None:
    """Belgeye Zotero stil/dil/dipnot tercihini (ZOTERO_PREF_1..n) yazar.

    Zotero bazen refresh sırasında boş <style id=""> yazabilir; belgeye
    tercihleri önceden gömmek Belge Tercihleri penceresini engeller ve stili
    kalıcı kılar.
    """
    dosya = Path(dosya)
    surum = (zotero_surum or ZOTERO_SURUM_VARSAYILAN).strip() or ZOTERO_SURUM_VARSAYILAN
    surum = re.sub(r"[^0-9A-Za-z._+-]", "", surum) or ZOTERO_SURUM_VARSAYILAN
    veri = (
        '<data data-version="3" zotero-version="%s">'
        '<session id="%s"/>'
        '<style id="http://www.zotero.org/styles/%s" locale="tr-TR" '
        'hasBibliography="1" bibliographyStyleHasBeenSet="1"/>'
        '<prefs><pref name="fieldType" value="Field"/>'
        '<pref name="automaticJournalAbbreviations" value="true"/>'
        '<pref name="noteType" value="1"/></prefs></data>'
    ) % (surum, _rastgele(), stil_adi)

    gecici = dosya.with_name(dosya.name + ".pref.tmp")
    try:
        with zipfile.ZipFile(dosya) as zin, zipfile.ZipFile(
            gecici, "w", zipfile.ZIP_DEFLATED
        ) as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename == "docProps/custom.xml":
                    metin = data.decode("utf-8")
                    metin = re.sub(
                        r'<property[^>]*name="ZOTERO_PREF_\d+".*?</property>',
                        "",
                        metin,
                        flags=re.S,
                    )
                    parcalar = "".join(
                        '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" '
                        'pid="%d" name="ZOTERO_PREF_%d"><vt:lpwstr>%s</vt:lpwstr></property>'
                        % (i + 2, i + 1, html.escape(veri[i : i + 255], quote=True))
                        for i in range(0, len(veri), 255)
                    )
                    metin = metin.replace("</Properties>", parcalar + "</Properties>")
                    data = metin.encode("utf-8")
                zout.writestr(info, data)
        shutil.move(str(gecici), str(dosya))
    except KeyError as exc:
        raise WordcraftHata(
            "WordCraft çıktısında docProps/custom.xml bulunamadı: %s" % exc
        ) from exc
    finally:
        if gecici.exists():
            try:
                gecici.unlink()
            except OSError:
                pass


def font_duzelt(
    dosya: Path | str,
    font_body: str = "Times New Roman",
    font_head: str = "Cambria",
) -> list[str]:
    """Şablonda kurulu olmayan Aptos fontunu verilen fontlarla değiştirir."""
    dosya = Path(dosya)
    gecici = dosya.with_name(dosya.name + ".font.tmp")
    degisen: list[str] = []
    try:
        with zipfile.ZipFile(dosya) as zin, zipfile.ZipFile(
            gecici, "w", zipfile.ZIP_DEFLATED
        ) as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename.endswith((".xml", ".rels")):
                    try:
                        metin = data.decode("utf-8")
                    except UnicodeDecodeError:
                        zout.writestr(info, data)
                        continue
                    yeni = metin.replace("Aptos Display", font_head).replace(
                        "Aptos", font_body
                    )
                    if yeni != metin:
                        degisen.append(info.filename)
                        data = yeni.encode("utf-8")
                zout.writestr(info, data)
        shutil.move(str(gecici), str(dosya))
    finally:
        if gecici.exists():
            try:
                gecici.unlink()
            except OSError:
                pass
    return degisen


def _calistir(wc: str, args: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            [wc] + args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise WordcraftHata("WordCraft CLI bulunamadı: %s" % wc) from exc
    except subprocess.TimeoutExpired as exc:
        raise WordcraftHata(
            "WordCraft CLI zaman aşımına uğradı (%s): %s" % (timeout, " ".join(args[:3]))
        ) from exc


def _cikti_ozeti(p: subprocess.CompletedProcess, adim: str) -> None:
    if p.returncode != 0:
        ayrinti = (p.stderr or p.stdout or "").strip()[:400]
        raise WordcraftHata("%s başarısız (exit=%s): %s" % (adim, p.returncode, ayrinti))


def info_al(wc: str, dosya: Path | str) -> dict:
    p = _calistir(wc, ["info", str(dosya)], timeout=300)
    if p.returncode != 0:
        raise WordcraftHata(
            "wordcraft-cli info başarısız: %s" % (p.stderr or p.stdout or "").strip()[:300]
        )
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        raise WordcraftHata("wordcraft-cli info JSON çıktısı okunamadı: %s" % p.stdout[:200])


def belge_uret(
    spec: dict[str, Any],
    cikti: Path | str,
    *,
    wc: str,
    zotero_dizin: Path,
    api_url: str,
    font_duzelt_uygula: bool = False,
    font_body: str = "Times New Roman",
    font_head: str = "Cambria",
) -> dict:
    """Spec'ten canlı Zotero alanlı .docx üretir ve doğrulama özetini döndürür."""
    anahtarlar = anahtarlari_cikar(spec)
    durum = api_durumu(api_url)
    if not durum["ok"]:
        raise WordcraftHata(durum["mesaj"])
    zotero_surum = durum.get("surum") or ZOTERO_SURUM_VARSAYILAN

    ids, csl, uri_tabani = veri_topla(anahtarlar, zotero_dizin, api_url)
    cite_metin, bib_metin = metinleri_uret(anahtarlar, csl, spec)
    cmds, blok, dipnot = komutlari_uret(
        spec, ids, csl, cite_metin, bib_metin, uri_tabani
    )
    print("blok: %d | dipnot: %d | komut: %d" % (blok, dipnot, len(cmds)))

    hedef = Path(cikti).expanduser().resolve()
    hedef.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="isnad-atif-") as gecici:
        script_yolu = Path(gecici) / "wc-atifici-script.json"
        script_yolu.write_text(
            json.dumps(
                {
                    "template": "blank",
                    "commands": cmds,
                    "save": [str(hedef).replace("\\", "/")],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        p = _calistir(wc, ["run", "--script", str(script_yolu)])
        _cikti_ozeti(p, "WordCraft belge yazımı")
        print("belge: yazıldı")

    belge_tercihleri_yaz(hedef, STIL, zotero_surum)
    p = _calistir(
        wc, ["zotero", "refresh", str(hedef), "--save", str(hedef)]
    )
    _cikti_ozeti(p, "Zotero refresh")
    print("zotero refresh: tamam")

    degisen: list[str] = []
    if font_duzelt_uygula:
        degisen = font_duzelt(hedef, font_body, font_head)
        print("font düzeltilen parçalar: %s" % (degisen or "yok"))

    bilgi = info_al(wc, hedef)
    print(
        "sayfa: %s | paragraf: %s | kelime: %s"
        % (bilgi.get("pages"), bilgi.get("paragraphs"), bilgi.get("words"))
    )
    return {
        "dosya": str(hedef),
        "blok": blok,
        "dipnot": dipnot,
        "komut": len(cmds),
        "font_degisen": degisen,
        "info": bilgi,
    }


def refresh(dosya: Path | str, *, wc: str, api_url: str) -> None:
    dosya = Path(dosya).expanduser().resolve()
    if not dosya.exists():
        raise WordcraftHata("Dosya bulunamadı: %s" % dosya)
    durum = api_durumu(api_url)
    if not durum["ok"]:
        raise WordcraftHata(durum["mesaj"])
    p = _calistir(wc, ["zotero", "refresh", str(dosya), "--save", str(dosya)])
    _cikti_ozeti(p, "Zotero refresh")
    cikti = (p.stdout or "").strip()
    print(cikti or "zotero refresh: tamam")
