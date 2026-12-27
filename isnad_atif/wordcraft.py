"""WordCraft .docx üretimi: Zotero alanları, tercihler ve Zotero Refresh."""
from __future__ import annotations

import html
import json
import os
import re
import secrets
import string
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from . import STIL
from . import latinize
from .render import metinleri_uret
from .spec import anahtarlari_cikar, atif_ogeleri
from .zotero import api_durumu, veri_topla

SCHEMA = "https://github.com/citation-style-language/schema/raw/master/csl-citation.json"
ZOTERO_SURUM_VARSAYILAN = "10.0.10"


class WordcraftHata(RuntimeError):
    """WordCraft CLI çalıştırılamadı ya da beklenmeyen çıktı verdi."""


def _rastgele(n: int = 8) -> str:
    return "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(n))


def _metin_ekle(cmds: list[dict], metin: str) -> None:
    """Boş metin için WordCraft'a gereksiz text.insert göndermez."""
    if metin:
        cmds.append({"command": "text.insert", "params": {"text": metin}})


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
        # Kayıt kendi URI tabanını taşıyorsa (ör. grup kütüphanesi) onu kullan;
        # BetterBibTeX citation-key döndürdüğünde varsayılan tabana düş.
        ham_id = csl[k].get("id")
        taban = (
            ham_id.rsplit("/items/", 1)[0]
            if isinstance(ham_id, str) and "/items/" in ham_id
            else uri_tabani
        )
        item = {
            "id": ids[k],
            "uris": ["%s/items/%s" % (taban, k)],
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

    _metin_ekle(cmds, spec["baslik"])
    cmds.append({"command": "para.style", "params": {"style": "Title"}})
    blok += 1
    ilk = False

    for oge in spec["ogeler"]:
        if not ilk:
            cmds.append({"command": "text.newParagraph"})
        ilk = False
        if oge["tip"] == "h1":
            _metin_ekle(cmds, oge["metin"])
            cmds.append({"command": "para.style", "params": {"style": "Heading 1"}})
            blok += 1
            continue
        tam = "".join(p["t"] for p in oge["parcalar"] if "t" in p)
        _metin_ekle(cmds, tam)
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
        _metin_ekle(cmds, spec.get("kaynakcaBasligi", "Kaynakça"))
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


def _tercih_parcalari(veri: str, mevcut_pidler: list[int]) -> str:
    ilk_pid = max(mevcut_pidler, default=1) + 1
    parcalar = []
    for sira, baslangic in enumerate(range(0, len(veri), 255), start=1):
        parcalar.append(
            '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" '
            'pid="%d" name="ZOTERO_PREF_%d"><vt:lpwstr>%s</vt:lpwstr></property>'
            % (
                ilk_pid + sira - 1,
                sira,
                html.escape(veri[baslangic : baslangic + 255], quote=True),
            )
        )
    return "".join(parcalar)


def _icerik_tipi_ekle(metin: str) -> str:
    if re.search(r'<Override\b[^>]*PartName="/docProps/custom\.xml"', metin):
        return metin
    if "</Types>" not in metin:
        raise WordcraftHata("[Content_Types].xml geçersiz.")
    return metin.replace(
        "</Types>",
        '<Override PartName="/docProps/custom.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.'
        'custom-properties+xml"/></Types>',
    )


def _iliski_ekle(metin: str) -> str:
    if "relationships/custom-properties" in metin:
        return metin
    if "</Relationships>" not in metin:
        raise WordcraftHata("_rels/.rels geçersiz.")
    mevcut = [int(x) for x in re.findall(r'Id="rId(\d+)"', metin)]
    rid = max(mevcut, default=0) + 1
    return metin.replace(
        "</Relationships>",
        '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/'
        'officeDocument/2006/relationships/custom-properties" '
        'Target="docProps/custom.xml"/></Relationships>' % rid,
    )


def belge_tercihleri_yaz(
    dosya: Path | str,
    stil_adi: str = STIL,
    zotero_surum: str | None = None,
) -> None:
    """Belgeye Zotero stil/dil/dipnot tercihini (ZOTERO_PREF_1..n) yazar.

    Zotero bazen refresh sırasında boş <style id=""> yazabilir; belgeye
    tercihleri önceden gömmek Belge Tercihleri penceresini engeller ve stili
    kalıcı kılar. WordCraft boş şablonda `docProps/custom.xml` üretmez; bu
    durumda gerekli OOXML parçasını ve ilişkilerini burada oluştururuz.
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
    kok = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/'
        '2006/custom-properties" xmlns:vt="http://schemas.openxmlformats.org/'
        'officeDocument/2006/docPropsVTypes">'
    )

    gecici = dosya.with_name(dosya.name + ".pref.tmp")
    try:
        with zipfile.ZipFile(dosya) as zin, zipfile.ZipFile(
            gecici, "w", zipfile.ZIP_DEFLATED
        ) as zout:
            isimler = set(zin.namelist())
            if "[Content_Types].xml" not in isimler or "_rels/.rels" not in isimler:
                raise WordcraftHata(
                    "WordCraft çıktısında [Content_Types].xml veya _rels/.rels yok."
                )
            if "docProps/custom.xml" in isimler:
                custom = zin.read("docProps/custom.xml").decode("utf-8")
            else:
                custom = kok + "</Properties>"
            custom = re.sub(
                r'<property[^>]*name="ZOTERO_PREF_\d+".*?</property>',
                "",
                custom,
                flags=re.S,
            )
            mevcut_pidler = [
                int(p)
                for p in re.findall(r'<property\b[^>]*\bpid="(\d+)"', custom)
            ]
            parcalar = _tercih_parcalari(veri, mevcut_pidler)
            if "</Properties>" in custom:
                custom = custom.replace("</Properties>", parcalar + "</Properties>")
            elif custom.rstrip().endswith("/>"):
                custom = custom.rstrip()[:-2] + ">" + parcalar + "</Properties>"
            else:
                raise WordcraftHata("docProps/custom.xml geçersiz: </Properties> yok.")

            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename == "[Content_Types].xml":
                    data = _icerik_tipi_ekle(data.decode("utf-8")).encode("utf-8")
                elif info.filename == "_rels/.rels":
                    data = _iliski_ekle(data.decode("utf-8")).encode("utf-8")
                elif info.filename == "docProps/custom.xml":
                    data = custom.encode("utf-8")
                zout.writestr(info, data)
            if "docProps/custom.xml" not in isimler:
                zout.writestr("docProps/custom.xml", custom)
        os.replace(gecici, dosya)
    except WordcraftHata:
        raise
    except (KeyError, UnicodeDecodeError, zipfile.BadZipFile) as exc:
        raise WordcraftHata("Belge tercihleri yazılamadı: %s" % exc) from exc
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
                    # Yalnız font adı özniteliklerini değiştir; gövde metnindeki
                    # "Aptos" kelimesine dokunma.
                    yeni = re.sub(
                        r'(\b[A-Za-z:]+=")Aptos Display(")',
                        lambda m: m.group(1) + font_head + m.group(2),
                        metin,
                    )
                    yeni = re.sub(
                        r'(\b[A-Za-z:]+=")Aptos(")',
                        lambda m: m.group(1) + font_body + m.group(2),
                        yeni,
                    )
                    if yeni != metin:
                        degisen.append(info.filename)
                        data = yeni.encode("utf-8")
                zout.writestr(info, data)
        os.replace(gecici, dosya)
    except zipfile.BadZipFile as exc:
        raise WordcraftHata("Font düzeltmesi için .docx okunamadı: %s" % exc) from exc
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
    except OSError as exc:
        raise WordcraftHata("WordCraft CLI çalıştırılamadı: %s" % exc) from exc


def _cikti_ozeti(p: subprocess.CompletedProcess, adim: str) -> None:
    if p.returncode != 0:
        ayrinti = (p.stderr or p.stdout or "").strip()[:400]
        raise WordcraftHata("%s başarısız (exit=%s): %s" % (adim, p.returncode, ayrinti))


def validate_belge(wc: str, dosya: Path | str) -> tuple[int, str]:
    """`wordcraft-cli validate` çalıştırır; (exit kodu, özet) döndürür."""
    p = _calistir(wc, ["validate", str(dosya)], timeout=300)
    return p.returncode, (p.stdout or p.stderr or "").strip()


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
    uzerine_yaz: bool = False,
) -> dict:
    """Spec'ten canlı Zotero alanlı .docx üretir ve doğrulama özetini döndürür."""
    hedef = Path(cikti).expanduser().resolve()
    if hedef.exists() and not uzerine_yaz:
        raise WordcraftHata(
            "Çıktı dosyası zaten var: %s\n"
            "Bilinçli olarak üzerine yazmak için --force kullanın." % hedef
        )

    anahtarlar = anahtarlari_cikar(spec)
    durum = api_durumu(api_url)
    if not durum["ok"]:
        raise WordcraftHata(durum["mesaj"])
    zotero_surum = durum.get("surum") or ZOTERO_SURUM_VARSAYILAN

    ids, csl, uri_tabani = veri_topla(anahtarlar, zotero_dizin, api_url)
    arapca = latinize.uyar_arapca_basliklar(csl)
    if arapca:
        print(
            "UYARI: Arapça yazılı başlığı olan kayıtlar: %s. "
            "Bunları `isnad-atif latinize --zotero --apply` ile latinize edin."
            % ", ".join(arapca)
        )
    cite_metin, bib_metin = metinleri_uret(anahtarlar, csl, spec)
    cmds, blok, dipnot = komutlari_uret(
        spec, ids, csl, cite_metin, bib_metin, uri_tabani
    )
    print("blok: %d | dipnot: %d | komut: %d" % (blok, dipnot, len(cmds)))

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
    if not dosya.is_file():
        raise WordcraftHata("Dosya bulunamadı ya da dosya değil: %s" % dosya)
    durum = api_durumu(api_url)
    if not durum["ok"]:
        raise WordcraftHata(durum["mesaj"])
    p = _calistir(wc, ["zotero", "refresh", str(dosya), "--save", str(dosya)])
    _cikti_ozeti(p, "Zotero refresh")
    cikti = (p.stdout or "").strip()
    print(cikti or "zotero refresh: tamam")
