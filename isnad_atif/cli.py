"""isnad-atif komut satırı arayüzü."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
from importlib.resources import as_file, files
from pathlib import Path

from . import LOCALE, STIL, __version__
from . import dogrula, paths, wordcraft, zotero
from .render import RenderHata
from .spec import SpecHata
from .wordcraft import WordcraftHata
from .zotero import ZoteroHata

KOMUTLAR = ("doctor", "build", "refresh", "validate", "stil-kur")


def _argv_duzelt(argv: list[str]) -> list[str]:
    """Eski kullanımı korur: `isnad-atif spec.json cikti.docx` → build."""
    if argv and argv[0] not in KOMUTLAR and not argv[0].startswith("-"):
        return ["build"] + argv
    return argv


def _wc_gerekli() -> str:
    wc = paths.wordcraft_cli_bul()
    if not wc or not paths.komut_mevcut_mu(wc):
        raise WordcraftHata(
            "WordCraft CLI bulunamadı. Kurun ya da WORDCRAFT_CLI ile tam yol verin."
        )
    return wc


def _veri_dosyasi(ad: str):
    return files("isnad_atif") / "data" / ad


def cmd_doctor(_args: argparse.Namespace) -> int:
    sorunlar: list[str] = []
    print("isnad-atif doctor (%s)" % __version__)
    print("  Python: %s (%s %s)" % (
        sys.version.split()[0], platform.system(), platform.machine()
    ))
    if sys.version_info < (3, 10):
        sorunlar.append("Python >= 3.10 gerekli")
        print("  [HATA] Python >= 3.10 gerekli")
    else:
        print("  [OK] Python sürümü yeterli")

    # citeproc-py
    try:
        import citeproc  # noqa: F401
        from citeproc import LOCALES_PATH
        surum = importlib.metadata.version("citeproc-py")
        print("  [OK] citeproc-py %s" % surum)
        if (Path(str(LOCALES_PATH)) / ("locales-%s.xml" % LOCALE)).exists():
            print("  [OK] tr-TR locale citeproc verisinde hazır")
        else:
            print(
                "  [UYARI] tr-TR locale henüz citeproc verisinde yok; "
                "ilk build sırasında otomatik kopyalanır"
            )
    except Exception as exc:  # ImportError, PackageNotFoundError vb.
        sorunlar.append("citeproc-py kurulamadı/import edilemedi")
        print("  [HATA] citeproc-py: %s" % exc)

    # gömülü varlıklar
    try:
        csl = _veri_dosyasi("%s.csl" % STIL).read_bytes()
        locale = _veri_dosyasi("locales-%s.xml" % LOCALE).read_bytes()
        print(
            "  [OK] Gömülü varlıklar: %s.csl (%d bayt), locales-%s.xml (%d bayt)"
            % (STIL, len(csl), LOCALE, len(locale))
        )
    except Exception as exc:
        sorunlar.append("gömülü stil/locale varlıkları eksik")
        print("  [HATA] Gömülü varlıklar: %s" % exc)

    # Zotero veri dizini ve stil
    zd = paths.zotero_veri_dizini()
    print("  Zotero veri dizini: %s" % zd)
    if not zd.exists():
        sorunlar.append("Zotero veri dizini bulunamadı")
        print("  [HATA] Zotero veri dizini yok (ZOTERO_DATA_DIR ile belirtin)")
    else:
        if (zd / "zotero.sqlite").exists():
            print("  [OK] zotero.sqlite bulundu")
        else:
            sorunlar.append("zotero.sqlite bulunamadı")
            print("  [HATA] zotero.sqlite yok: %s" % (zd / "zotero.sqlite"))
        stil = paths.stil_dosyasi(zd)
        if stil.exists():
            print("  [OK] Zotero stil dosyası: %s" % stil)
        else:
            sorunlar.append("Zotero styles klasöründe isnad-dipnotlu.csl yok")
            print("  [HATA] Zotero stil dosyası yok: %s" % stil)
            print("         Kurmak için: isnad-atif stil-kur")

    # Zotero yerel API
    api = paths.zotero_api_adresi()
    durum = zotero.api_durumu(api)
    if durum["ok"]:
        print(
            "  [OK] Zotero yerel API: %s (Zotero %s)"
            % (api, durum.get("surum") or "sürüm bilinmiyor")
        )
    else:
        sorunlar.append("Zotero yerel API erişilemiyor")
        print("  [HATA] Zotero yerel API: %s" % durum["mesaj"])
        print(
            "         Zotero'yu açın; Ayarlar → Gelişmiş'te diğer uygulamalarla "
            "iletişim / yerel API seçeneğini etkinleştirin."
        )

    # WordCraft CLI
    wc = paths.wordcraft_cli_bul()
    if not wc or not paths.komut_mevcut_mu(wc):
        sorunlar.append("WordCraft CLI bulunamadı")
        print("  [HATA] WordCraft CLI bulunamadı (WORDCRAFT_CLI ile tam yol verin)")
    else:
        try:
            p = subprocess.run(
                [wc, "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            if p.returncode == 0:
                print("  [OK] WordCraft CLI: %s (%s)" % (wc, (p.stdout or "").strip()))
            else:
                sorunlar.append("WordCraft CLI --version başarısız")
                print("  [HATA] WordCraft CLI --version: %s" % (p.stderr or p.stdout or "").strip())
        except (OSError, subprocess.TimeoutExpired) as exc:
            sorunlar.append("WordCraft CLI çalıştırılamadı")
            print("  [HATA] WordCraft CLI çalıştırılamadı: %s" % exc)

    font_body, font_head = paths.fontlar()
    print("  Fontlar: gövde=%s | başlık=%s" % (font_body, font_head))
    print(
        "  Ayar geçersiz kılmaları: WORDCRAFT_CLI, ZOTERO_DATA_DIR, ZOTERO_LOCAL_API, "
        "WORDCRAFT_FONT_BODY, WORDCRAFT_FONT_HEAD"
    )
    if sorunlar:
        print("Sonuç: %d sorun bulundu." % len(sorunlar))
        return 1
    print("Sonuç: hazır.")
    return 0


def cmd_stil_kur(args: argparse.Namespace) -> int:
    hedef = paths.stil_dosyasi()
    hedef.parent.mkdir(parents=True, exist_ok=True)
    with as_file(_veri_dosyasi("%s.csl" % STIL)) as kaynak:
        kaynak = Path(kaynak)
        kaynak_bayt = kaynak.read_bytes()
        if hedef.exists():
            mevcut_bayt = hedef.read_bytes()
            if mevcut_bayt == kaynak_bayt:
                print("Stil zaten güncel: %s" % hedef)
                return 0
            if not args.force:
                print(
                    "Zotero'da farklı bir isnad-dipnotlu.csl var: %s\n"
                    "Gömülü kopyayla değiştirmek için --force kullanın." % hedef
                )
                return 0
            print("Mevcut stil gömülü kopyayla değiştiriliyor (--force).")
        shutil.copyfile(kaynak, hedef)
    print("Stil kuruldu: %s" % hedef)
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    wc = _wc_gerekli()
    spec_yolu = Path(args.spec).expanduser()
    if not spec_yolu.exists():
        raise SpecHata("Spec dosyası bulunamadı: %s" % spec_yolu)
    try:
        spec = json.loads(spec_yolu.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SpecHata("Spec geçersiz JSON (%s): %s" % (spec_yolu, exc)) from exc

    zdir = paths.zotero_veri_dizini()
    api = paths.zotero_api_adresi()
    stil = paths.stil_dosyasi(zdir)
    if not stil.exists():
        raise WordcraftHata(
            "Zotero styles klasöründe isnad-dipnotlu.csl yok: %s\n"
            "Kurmak için: isnad-atif stil-kur" % stil
        )
    font_body, font_head = paths.fontlar()
    sonuc = wordcraft.belge_uret(
        spec,
        args.cikti,
        wc=wc,
        zotero_dizin=zdir,
        api_url=api,
        font_duzelt_uygula=args.font_duzelt,
        font_body=font_body,
        font_head=font_head,
    )
    ozet = dogrula.belge_dogrula(
        sonuc["dosya"],
        beklenen_dipnot=sonuc["dipnot"],
        kaynakca_bekleniyor=bool(spec.get("kaynakca", True)),
    )
    print(
        "alan denetimi: %d dipnot alanı, %d kaynakça alanı, tercih=%s, locale=%s"
        % (
            ozet["atif_alani"],
            ozet["kaynakca_alani"],
            ozet["stil_id"],
            ozet["locale"],
        )
    )
    if not args.atla_dogrulama:
        p = wordcraft._calistir(wc, ["validate", sonuc["dosya"]], timeout=300)
        cikti = (p.stdout or p.stderr or "").strip()
        print("wordcraft-cli validate: %s" % (cikti or ("exit=%s" % p.returncode)))
        if p.returncode != 0:
            raise dogrula.DogrulamaHata(
                "wordcraft-cli validate başarısız (exit=%s)." % p.returncode
            )
    print("yazıldı: %s" % sonuc["dosya"])
    return 0


def cmd_refresh(args: argparse.Namespace) -> int:
    wc = _wc_gerekli()
    wordcraft.refresh(args.dosya, wc=wc, api_url=paths.zotero_api_adresi())
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    dosya = Path(args.dosya).expanduser()
    ozet = dogrula.belge_dogrula(dosya, siki_esitlik=False)
    print("dosya: %s" % ozet["dosya"])
    print(
        "dipnot başvurusu: %d | Zotero atıf alanı: %d | kaynakça alanı: %d"
        % (ozet["dipnot_ref"], ozet["atif_alani"], ozet["kaynakca_alani"])
    )
    print(
        "stil: %s | locale: %s | ZOTERO_PREF parça: %d"
        % (ozet["stil_id"], ozet["locale"], ozet["tercih_sayisi"])
    )
    wc = paths.wordcraft_cli_bul()
    if not wc or not paths.komut_mevcut_mu(wc):
        print("[UYARI] WordCraft CLI bulunamadı; dış doğrulama atlandı.", file=sys.stderr)
        return 0
    p = wordcraft._calistir(wc, ["validate", str(dosya.resolve())], timeout=300)
    cikti = (p.stdout or p.stderr or "").strip()
    print("wordcraft-cli validate: %s" % (cikti or ("exit=%s" % p.returncode)))
    return 0 if p.returncode == 0 else 1


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="isnad-atif",
        description="Zotero kaynaklarından WordCraft belgesine canlı İSNAD 2. Edisyon atıfları.",
    )
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    alt = p.add_subparsers(dest="komut", required=True, metavar="KOMUT")

    d = alt.add_parser("doctor", help="Kurulumu ve bağımlılıkları denetler")
    d.set_defaults(func=cmd_doctor)

    b = alt.add_parser("build", help="Spec'ten canlı Zotero alanlı .docx üretir")
    b.add_argument("spec", help="spec.json yolu")
    b.add_argument("cikti", help="üretilecek .docx yolu")
    b.add_argument(
        "--font-duzelt",
        action="store_true",
        help="Aptos fontunu Times New Roman/Cambria ile değiştirir",
    )
    b.add_argument(
        "--atla-dogrulama",
        action="store_true",
        help="wordcraft-cli validate adımını atlar",
    )
    b.set_defaults(func=cmd_build)

    r = alt.add_parser("refresh", help="Mevcut .docx'i Zotero'da yeniden biçimlendirir")
    r.add_argument("dosya", help=".docx yolu")
    r.set_defaults(func=cmd_refresh)

    v = alt.add_parser("validate", help="Üretilen .docx'in Zotero alanlarını denetler")
    v.add_argument("dosya", help=".docx yolu")
    v.set_defaults(func=cmd_validate)

    s = alt.add_parser("stil-kur", help="Gömülü CSL stilini Zotero styles klasörüne kurar")
    s.add_argument(
        "--force", action="store_true", help="Farklı mevcut stil dosyasının üzerine yazar"
    )
    s.set_defaults(func=cmd_stil_kur)
    return p


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        try:
            akis.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ham = list(sys.argv[1:] if argv is None else argv)
    ham = _argv_duzelt(ham)
    parser = _parser()
    args = parser.parse_args(ham)
    try:
        return args.func(args)
    except (SpecHata, ZoteroHata, WordcraftHata, RenderHata, dogrula.DogrulamaHata, OSError) as exc:
        print("Hata: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
