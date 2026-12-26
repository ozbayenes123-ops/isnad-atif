"""Zotero yerel API ve sqlite köprüsü."""
from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from pathlib import Path

BASLIK_ISTEK = {"Zotero-Allowed-Request": "true"}


class ZoteroHata(RuntimeError):
    """Zotero'ya erişilemiyor ya da kayıt bulunamıyor."""


def _istek(url: str, timeout: float = 30.0):
    req = urllib.request.Request(url, headers=BASLIK_ISTEK)
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        ayrinti = ""
        try:
            ayrinti = exc.read().decode("utf-8", "replace")[:300].strip()
        except Exception:
            pass
        raise ZoteroHata(
            "Zotero API HTTP %s: %s" % (exc.code, ayrinti or exc.reason)
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ZoteroHata(
            "Zotero yerel API'sine ulaşılamadı (%s). Zotero açık mı ve yerel API "
            "etkin mi? Ayrıntı: %s" % (url, exc)
        ) from exc


def _json_oku(yanit, baglam: str):
    try:
        return json.loads(yanit.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ZoteroHata("Zotero yanıtı okunamadı (%s): %s" % (baglam, exc)) from exc


def api_durumu(api_url: str, timeout: float = 3.0) -> dict:
    """Yerel API'yi yoklar; sürüm ve durum bilgisini döndürür."""
    url = "%s/api/users/0/items?limit=1" % api_url
    try:
        with _istek(url, timeout=timeout) as yanit:
            return {
                "ok": yanit.status == 200,
                "durum": yanit.status,
                "surum": yanit.headers.get("X-Zotero-Version"),
                "mesaj": "Tamam",
            }
    except ZoteroHata as exc:
        return {"ok": False, "durum": None, "surum": None, "mesaj": str(exc)}


@contextmanager
def _sqlite_kopyasi(zotero_dizin: Path):
    """Zotero açıkken kilitli veritabanının geçici kopyasını açar, sonra siler."""
    kaynak = zotero_dizin / "zotero.sqlite"
    if not kaynak.is_file():
        raise ZoteroHata("Zotero veritabanı bulunamadı: %s" % kaynak)
    with tempfile.TemporaryDirectory(prefix="isnad-atif-") as gecici:
        hedef = Path(gecici) / "zotero.sqlite"
        try:
            shutil.copy2(kaynak, hedef)
            for ek in ("-wal", "-shm"):
                yan = zotero_dizin / ("zotero.sqlite" + ek)
                if yan.exists():
                    shutil.copy2(yan, Path(gecici) / ("zotero.sqlite" + ek))
            con = sqlite3.connect(str(hedef))
        except (OSError, sqlite3.Error) as exc:
            raise ZoteroHata("Zotero veritabanı kopyalanamadı/açılamadı: %s" % exc) from exc
        try:
            yield con
        finally:
            con.close()


def veri_topla(
    anahtarlar: list[str], zotero_dizin: Path, api_url: str
) -> tuple[dict[str, int], dict[str, dict], str]:
    """İstenen itemKey'ler için CSL JSON, sayısal itemID ve URI tabanını döndürür."""
    anahtarlar = list(dict.fromkeys(anahtarlar))
    if not anahtarlar:
        raise ZoteroHata("Atıf anahtarı yok.")

    csl: dict[str, dict] = {}
    for k in anahtarlar:
        sorgu = urllib.parse.urlencode(
            {
                "itemKey": k,
                "itemType": "-attachment",
                "format": "csljson",
                "limit": "1",
            }
        )
        url = "%s/api/users/0/items?%s" % (api_url, sorgu)
        with _istek(url) as yanit:
            items = _json_oku(yanit, k)
        if not isinstance(items, list) or not items:
            raise ZoteroHata("Zotero'da bulunamayan itemKey: %s" % k)
        if not isinstance(items[0], dict):
            raise ZoteroHata("Zotero'da geçersiz kayıt verisi: %s" % k)
        csl[k] = items[0]

    try:
        with _sqlite_kopyasi(zotero_dizin) as con:
            yer_tutucu = ",".join("?" * len(anahtarlar))
            satirlar = con.execute(
                "SELECT itemID, key FROM items WHERE key IN (%s)" % yer_tutucu,
                anahtarlar,
            ).fetchall()
            try:
                satir = con.execute(
                    "SELECT value FROM settings "
                    "WHERE setting='account' AND key='localUserKey'"
                ).fetchone()
            except sqlite3.Error:
                satir = None
            yerel_kullanici = satir[0] if satir and satir[0] else None
    except sqlite3.Error as exc:
        raise ZoteroHata("Zotero sqlite okunamadı: %s" % exc) from exc
    ids = {k: int(i) for i, k in satirlar}
    eksik = [k for k in anahtarlar if k not in ids]
    if eksik:
        raise ZoteroHata(
            "Zotero sqlite'ında bulunamayan itemKey'ler: %s" % ", ".join(eksik)
        )

    # Yerel kullanıcı anahtarı sqlite'tan gelir; API'deki BetterBibTeX
    # citation-key'leri URI tabanını bozamaz.
    uri_tabani = (
        "http://zotero.org/users/local/%s" % yerel_kullanici
        if yerel_kullanici
        else None
    )
    if not uri_tabani:
        # Çok eski/istisnai kütüphanelerde settings kaydı yoksa API'den örnek al.
        sorgu = urllib.parse.urlencode(
            {"itemType": "-attachment", "format": "csljson", "limit": "30"}
        )
        with _istek("%s/api/users/0/items?%s" % (api_url, sorgu)) as yanit:
            ornek = _json_oku(yanit, "URI tabanı")
        if not isinstance(ornek, list):
            raise ZoteroHata("Zotero kütüphane URI tabanı okunamadı.")
        uri_tabani = next(
            (
                it["id"].rsplit("/items/", 1)[0]
                for it in ornek
                if isinstance(it, dict)
                and isinstance(it.get("id"), str)
                and "/items/" in it["id"]
            ),
            None,
        )
    if not uri_tabani:
        raise ZoteroHata(
            "Zotero kütüphane URI tabanı belirlenemedi; kütüphanede en az bir kayıt gerekli."
        )
    return ids, csl, uri_tabani
