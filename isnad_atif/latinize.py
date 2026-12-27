"""Arapça yazılı başlıkları İSNAD 2. Edisyon Türkçe latinizasyonuna çevirir.

İSNAD 2. Edisyon'un 8. (Arapça Eser Adlarının Yazımı) ve 25. (Çeviri Yazı
Alfabesi/Transkripsiyon) bölümleri esas alınır. Türkçe latinizasyonda
okunabilirlik için â/î/û ve kesme işareti kullanılır; tam akademik
transkripsiyon işaretleri (ḥ, ṣ, ḫ, ʿ, ʾ, ġ, ḳ, ẕ, s̱, ṭ, ẓ, ḍ/ż) yerine
Türkçe karşılıklar tercih edilir.

Bilinen başlıklar sözlükten birebir döner; bilinmeyen metinlerde harf
eşlemesi ve basit hece kuralları uygulanır. Sözlük, Zotero'daki Arapça
başlıkların doğrulanmış latinizasyonlarını içerir.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from typing import Any

from .zotero import BASLIK_ISTEK, ZoteroHata, _istek, _json_oku

# Zotero'daki Arapça başlık -> İSNAD 2 Türkçe latinizasyonu.
# Anahtarlar boşluk ve noktalama farklarından arındırılarak karşılaştırılır.
ARAPCA_LATINIZASYON: dict[str, str] = {
    "مدى تأثر القانون المدني الكويتي بالقانون المصري": (
        "el-Kânûnu'l-Medenî el-Mısrî ve Medâ Te'essüri'l-Kânûni'l-Medenî "
        "el-Kuveytî Bihî"
    ),
    "مرآة المجلة: شرح مجلة القوانين الشرعية والأحكام العدلية": (
        "Mir'âtü'l-Mecelle ve Hiye Şerhu Mecelleti'l-Kavânîni'ş-Şer'iyye "
        "ve'l-Ahkâmi'l-Adliyye"
    ),
    "قضايا في التاريخ السياسي والاجتماعي — الكويت": (
        "Kadâyâ fi't-Târîhi's-Siyâsî ve'l-İctimâ'î — el-Kuveyt"
    ),
    "مجلة الأحكام العدلية: مصادرها وأثرها في قوانين الشرق": (
        "Mecelletü'l-Ahkâmi'l-Adliyye: Masâdiruhâ ve Eseruhâ fî "
        "Kavânîni'ş-Şarkı'l-İslâmî"
    ),
    "مستقبل التقنين في الفقه الإسلامي": (
        "Müstakbelü't-Taknîn mine'l-Fıkhi'l-İslâmî ma'a Dirâse "
        "li'l-Kavânîni'l-Kuveytiyyeti'l-Müstemedde mine'ş-Şerî'ati'l-İslâmiyye"
    ),
    "تساؤلات في القانون المدني الكويتي الجديد": (
        "Tesâ'ülât fi'l-Kânûni'l-Medenî el-Kuveytî el-Cedîd"
    ),
    "تحديد مفهوم «مباشر الضرر» وفق المادة 19 مكرر": (
        "Tahdîdü Mefhûmi «Mübâşiri'd-Darar» Vifka'l-Mâddeti 19 Mükerrer "
        "min Kânûni Tanzîmi'l-Mu'âmelâti'l-Medeniyyeti'l-Kuveytî"
    ),
    "القانون المدني الكويتي: ماضيه وحاضره — دراسة مقارنة": (
        "el-Kânûnu'l-Medenî el-Kuveytî: Mâzîhî ve Hâziruhû — Dirâse Mukârane"
    ),
    "تأثر تشريعات الخليج بالدولة العثمانية": (
        "Te'essürü Teşrî'âti Düveli'l-Halîci'l-Arabî ve'l-Cezîreti'l-Arabiyye "
        "bi-Teşrî'âti ve Nüzumi'd-Devleti'l-Osmâniyye"
    ),
}

_ARAPCA_DESENI = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")

# Basit harf eşlemesi (İSNAD 2 Türkçe latinizasyonunun okunabilir karşılığı).
_HARF = {
    "ا": "a",
    "ب": "b",
    "ت": "t",
    "ث": "s",
    "ج": "c",
    "ح": "h",
    "خ": "h",
    "د": "d",
    "ذ": "z",
    "ر": "r",
    "ز": "z",
    "س": "s",
    "ش": "ş",
    "ص": "s",
    "ض": "d",
    "ط": "t",
    "ظ": "z",
    "ع": "'",
    "غ": "g",
    "ف": "f",
    "ق": "k",
    "ك": "k",
    "ل": "l",
    "م": "m",
    "ن": "n",
    "ه": "h",
    "و": "v",
    "ي": "y",
    "ى": "a",
    "ة": "a",
    "ء": "'",
    "آ": "â",
    "أ": "a",
    "إ": "i",
    "ؤ": "u",
    "ئ": "i",
    "پ": "p",
    "چ": "ç",
    "ژ": "j",
    "گ": "g",
    "ڭ": "ñ",
}

_HAREKE = {
    "\u064e": "e",  # fetha
    "\u064f": "u",  # damme
    "\u0650": "i",  # kesre
    "\u0652": "",   # sükûn
    "\u0651": "",   # şedde (önceki harfi ikizler)
    "\u064b": "en",  # fethateyn
    "\u064c": "un",  # dammeteyn
    "\u064d": "in",  # kesreteyn
}

# Yaygın özel yazımlar (sözlükte olmayan kısa ifadeler için).
_OZEL = {
    "الله": "Allâh",
    "عبد الله": "Abdullâh",
    "عبد الرحمن": "Abdurrahmân",
    "عبد الفتاح": "Abdülfettâh",
    "عبد الكريم": "Abdülkerîm",
    "عبد القادر": "Abdülkâdir",
    "عبد الباقي": "Abdülbâkî",
    "عبد الرسول": "Abdürrasûl",
    "عبد الرضا": "Abdürrızâ",
    "عبد العزيز": "Abdülazîz",
    "عبد الحميد": "Abdülhamîd",
    "عبد المجيد": "Abdülmecîd",
    "عبد الوهاب": "Abdülvehhâb",
    "أبو": "Ebû",
    "ابن": "İbn",
    "بن": "b.",
    "بنت": "bint",
    "الدين": "dîn",
    "الإسلامي": "İslâmî",
    "الإسلامية": "İslâmiyye",
    "العثمانية": "Osmâniyye",
    "العثماني": "Osmânî",
    "الكويت": "Kuveyt",
    "الكويتي": "Kuveytî",
    "الكويتية": "Kuveytiyye",
    "المدني": "Medenî",
    "المدنية": "Medeniyye",
    "القانون": "Kânûn",
    "القوانين": "Kavânîn",
    "المجلة": "Mecelle",
    "الأحكام": "Ahkâm",
    "العدلية": "Adliyye",
    "الشرعية": "Şer'iyye",
    "الشرق": "Şark",
    "التاريخ": "Târîh",
    "السياسي": "Siyâsî",
    "الاجتماعي": "İctimâ'î",
    "الاقتصاد": "İktisâd",
    "الحقوق": "Hukûk",
    "الحكم": "Hükm",
    "المادة": "Mâdde",
    "مكرر": "mükerrer",
    "دراسة": "Dirâse",
    "مقارنة": "Mukârane",
    "ماضيه": "Mâzîhî",
    "حاضره": "Hâziruhû",
    "مصادرها": "Masâdiruhâ",
    "أثرها": "Eseruhâ",
    "مستقبل": "Müstakbel",
    "التقنين": "Taknîn",
    "الفقه": "Fıkıh",
    "الفقهي": "Fıkhî",
    "الفقهية": "Fıkhiyye",
    "تساؤلات": "Tesâ'ülât",
    "الجديد": "Cedîd",
    "تحديد": "Tahdîd",
    "مفهوم": "Mefhûm",
    "وفق": "Vifka",
    "تأثر": "Te'essür",
    "تشريعات": "Teşrî'ât",
    "دول": "Düvel",
    "الخليج": "Halîc",
    "العربي": "Arabî",
    "العربية": "Arabiyye",
    "الجزيرة": "Cezîre",
    "ونظم": "ve Nüzum",
    "الدولة": "Devlet",
    "المقارن": "Mukâren",
    "المقارنة": "Mukârane",
    "في": "fî",
    "من": "min",
    "على": "alâ",
    "إلى": "ilâ",
    "عن": "ani",
    "مع": "ma'a",
    "بين": "beyne",
    "حول": "havle",
    "وفقا": "vifka",
    "وفقاً": "vifka",
    "دراسات": "Dirâsât",
    "مجلة": "Mecelle",
    "مجلس": "Meclis",
    "وزارة": "Vezâret",
    "العدل": "Adl",
    "المحامي": "Muhâmî",
    "المحامين": "Muhâmîn",
    "القضاء": "Kadâ",
    "التشريع": "Teşrî'",
    "الفتوى": "Fetvâ",
    "الوزراء": "Vüzerâ",
    "المذكرة": "Müzekkire",
    "الإيضاحية": "Îzâhiyye",
    "الرسمية": "Resmiyye",
    "الجريدة": "Cerîde",
    "العالمية": "Âlemiyye",
    "الجامعة": "Câmia",
    "الكلية": "Külliyye",
    "العدد": "Aded",
    "المجلد": "Mücellid",
    "الصفحات": "Safahât",
    "المؤلف": "Müellif",
    "المصدر": "Masdar",
    "العنوان": "Unvân",
    "الميلادي": "Mîlâdî",
    "الهجري": "Hicrî",
    "الطبعة": "Tab'a",
    "الأولى": "Ûlâ",
    "الثانية": "Sâniye",
    "الثالثة": "Sâlise",
    "بيروت": "Beyrut",
    "القاهرة": "Kâhire",
    "بغداد": "Bağdâd",
    "دمشق": "Dımaşk",
    "عمان": "Ammân",
    "إستانبول": "İstanbul",
    "اسطنبول": "İstanbul",
    "دار": "Dâr",
    "مطبعة": "Matbaa",
    "مكتبة": "Mektebe",
    "جامعة": "Câmiat",
    "مركز": "Merkez",
    "البحوث": "Buhûs",
    "الدراسات": "Dirâsât",
    "الاستشارات": "İstişârât",
    "الثقافية": "Sekâfiyye",
    "العلمية": "İlmiyye",
    "النشر": "Neşr",
    "التوزيع": "Tevzî'",
    "الطباعة": "Tıbâ'a",
    "الناشر": "Nâşir",
    "المطبعة": "Matbaa",
    "الرسالة": "Risâle",
    "الجامعية": "Câmiiyye",
    "الدكتوراه": "Doktora",
    "الماجستير": "Magister",
    "البحث": "Bahs",
    "العلمي": "İlmî",
    "المقالة": "Makâle",
    "المقال": "Makâl",
    "الكتاب": "Kitâb",
    "الجزء": "Cüz",
    "الأجزاء": "Eczâ",
    "الفصل": "Fasl",
    "الباب": "Bâb",
    "القسم": "Kısım",
    "الملحق": "Mülhak",
    "الفهرس": "Fihrist",
    "المحتويات": "Muhteviyât",
    "المقدمة": "Mukaddime",
    "الخاتمة": "Hâtime",
    "النتائج": "Netâic",
    "التوصيات": "Tavsiyât",
    "المراجع": "Merâci",
    "المصادر": "Masâdır",
    "الهوامش": "Havâmiş",
    "الحواشي": "Havâşî",
    "الملاحظات": "Mülâhazât",
    "التعليقات": "Ta'lîkât",
    "الشروح": "Şürûh",
    "التحقيق": "Tahkîk",
    "المحقق": "Muhakkik",
    "تحقيق": "Tahkîk",
    "تقديم": "Takdîm",
    "تعليق": "Ta'lîk",
    "ترجمة": "Tercüme",
    "المترجم": "Mütercim",
    "طبعة": "Tab'a",
    "بلا": "bilâ",
    "بدون": "bi-dûn",
    "تاريخ": "târîh",
    "سنة": "sene",
    "عام": "âm",
    "قرن": "karn",
    "القرن": "karn",
    "هـ": "h.",
    "م": "m.",
    "قانون": "Kânûn",
    "مدني": "Medenî",
    "مدنية": "Medeniyye",
    "جديد": "Cedîd",
    "قوانين": "Kavânîn",
    "أحكام": "Ahkâm",
    "عدلية": "Adliyye",
    "شرعية": "Şer'iyye",
    "شرق": "Şark",
    "سياسي": "Siyâsî",
    "اجتماعي": "İctimâ'î",
    "اقتصاد": "İktisâd",
    "حقوق": "Hukûk",
    "حكم": "Hükm",
    "مادة": "Mâdde",
    "مقارن": "Mukâren",
    "مصادر": "Masâdır",
    "أثر": "Eser",
    "تقنين": "Taknîn",
    "فقه": "Fıkıh",
    "فقهي": "Fıkhî",
    "فقهية": "Fıkhiyye",
    "خليج": "Halîc",
    "عربي": "Arabî",
    "عربية": "Arabiyye",
    "جزيرة": "Cezîre",
    "نظم": "Nüzum",
    "دولة": "Devlet",
    "عثمانية": "Osmâniyye",
    "عثماني": "Osmânî",
    "كويت": "Kuveyt",
    "كويتي": "Kuveytî",
    "كويتية": "Kuveytiyye",
    "إسلامي": "İslâmî",
    "إسلامية": "İslâmiyye",
    "عدل": "Adl",
    "محامي": "Muhâmî",
    "محامين": "Muhâmîn",
    "قضاء": "Kadâ",
    "تشريع": "Teşrî'",
    "فتوى": "Fetvâ",
    "وزراء": "Vüzerâ",
    "مذكرة": "Müzekkire",
    "إيضاحية": "Îzâhiyye",
    "جريدة": "Cerîde",
    "رسمية": "Resmiyye",
    "عالمية": "Âlemiyye",
    "كلية": "Külliyye",
    "عدد": "Aded",
    "مجلد": "Mücellid",
    "صفحات": "Safahât",
    "مؤلف": "Müellif",
    "مصدر": "Masdar",
    "عنوان": "Unvân",
    "ميلادي": "Mîlâdî",
    "هجري": "Hicrî",
    "أولى": "Ûlâ",
    "ثانية": "Sâniye",
    "ثالثة": "Sâlise",
    "قاهرة": "Kâhire",
    "بحوث": "Buhûs",
    "نشر": "Neşr",
    "توزيع": "Tevzî'",
    "رسالة": "Risâle",
    "دكتوراه": "Doktora",
    "ماجستير": "Magister",
    "بحث": "Bahs",
    "علمي": "İlmî",
    "مقالة": "Makâle",
    "كتاب": "Kitâb",
    "جزء": "Cüz",
    "فصل": "Fasl",
    "باب": "Bâb",
    "قسم": "Kısım",
    "فهرس": "Fihrist",
    "مقدمة": "Mukaddime",
    "خاتمة": "Hâtime",
    "نتائج": "Netâic",
    "توصيات": "Tavsiyât",
    "مراجع": "Merâci",
    "هوامش": "Havâmiş",
    "حواشي": "Havâşî",
    "ملاحظات": "Mülâhazât",
    "تعليقات": "Ta'lîkât",
    "شروح": "Şürûh",
    "محقق": "Muhakkik",
    "مترجم": "Mütercim",
}


def arapca_mi(metin: str | None) -> bool:
    """Metinde Arapça yazı karakteri var mı?"""
    return bool(metin and _ARAPCA_DESENI.search(metin))


def _sadelestir(metin: str) -> str:
    """Sözlük karşılaştırması için boşluk/noktalama farklarını yumuşatır."""
    metin = metin.replace("\u00a0", " ")
    metin = re.sub(r"\s+", " ", metin).strip()
    metin = metin.replace("ـ", "")  # tatvil
    return metin


def _sozluk_ara(metin: str) -> str | None:
    sade = _sadelestir(metin)
    if sade in ARAPCA_LATINIZASYON:
        return ARAPCA_LATINIZASYON[sade]
    # Noktalama ve boşluk farklarını yok sayan ikinci deneme.
    anahtar = re.sub(r"[\s:،,.;؛\-–—()\[\]«»\"'’]+", "", sade)
    for k, v in ARAPCA_LATINIZASYON.items():
        if re.sub(r"[\s:،,.;؛\-–—()\[\]«»\"'’]+", "", k) == anahtar:
            return v
    return None


def _kelime_cevir(kelime: str) -> str:
    if not kelime:
        return kelime
    if kelime in _OZEL:
        return _OZEL[kelime]
    # "عبد ال..." -> "Abdül-..."
    if kelime.startswith("عبدال") and len(kelime) > 5:
        return "Abdül" + _kelime_cevir(kelime[5:])
    # Tanımlık: "ال..." -> "el-..."
    if kelime.startswith("ال") and len(kelime) > 2:
        return "el-" + _kelime_cevir(kelime[2:])
    cikti: list[str] = []
    i = 0
    while i < len(kelime):
        ch = kelime[i]
        if ch in _HAREKE:
            # Şedde: önceki ünsüzü ikizle.
            if ch == "\u0651" and cikti and cikti[-1] and cikti[-1][-1].isalpha():
                cikti.append(cikti[-1][-1])
            elif _HAREKE[ch]:
                cikti.append(_HAREKE[ch])
            i += 1
            continue
        if ch in _HARF:
            # Uzun ünlü/med harfleri için basit bağlam kuralları.
            if ch == "ا":
                # Kelime başında "a", içeride uzun "â".
                cikti.append("â" if i > 0 else "a")
            elif ch == "و":
                # Önceki hareke damme ise "û", değilse "v".
                onceki = kelime[i - 1] if i > 0 else ""
                cikti.append("û" if onceki == "\u064f" else "v")
            elif ch == "ي":
                onceki = kelime[i - 1] if i > 0 else ""
                cikti.append("î" if onceki == "\u0650" else "y")
            else:
                cikti.append(_HARF[ch])
            i += 1
            continue
        # Arapça olmayan karakter (Latin, rakam, noktalama) olduğu gibi kalır.
        cikti.append(ch)
        i += 1
    return "".join(cikti)


def latinize_arapca(metin: str) -> str:
    """Arapça yazılı bir başlığı İSNAD 2 Türkçe latinizasyonuna çevirir.

    Bilinen başlıklar sözlükten birebir döner. Bilinmeyen metinlerde kelime
    kelime basit harf eşlemesi uygulanır; bu çıktı doğrulama gerektirebilir.
    """
    if not metin:
        return metin
    if not arapca_mi(metin):
        return metin
    sozluk = _sozluk_ara(metin)
    if sozluk is not None:
        return sozluk
    # Arapça olmayan parçaları (Latin, rakam, noktalama) koru.
    parcalar = re.split(r"(\s+)", metin)
    sonuc: list[str] = []
    for p in parcalar:
        if not p or p.isspace():
            sonuc.append(p)
        elif arapca_mi(p):
            # Noktalama işaretlerini kelimeden ayır.
            onek = ""
            son = ""
            while p and not arapca_mi(p[0]):
                onek += p[0]
                p = p[1:]
            while p and not arapca_mi(p[-1]):
                son = p[-1] + son
                p = p[:-1]
            sonuc.append(onek + _kelime_cevir(p) + son)
        else:
            sonuc.append(p)
    return "".join(sonuc)


def zotero_arapca_basliklar(
    api_url: str, anahtarlar: list[str] | None = None
) -> list[dict[str, Any]]:
    """Zotero'da Arapça yazılı başlığı olan kayıtları döndürür.

    Dönen her kayıt: key, title, latinized, extra, itemType.
    """
    if anahtarlar:
        kayitlar: list[dict[str, Any]] = []
        for k in anahtarlar:
            sorgu = urllib.parse.urlencode(
                {"itemKey": k, "itemType": "-attachment", "format": "csljson", "limit": "1"}
            )
            url = "%s/api/users/0/items?%s" % (api_url, sorgu)
            with _istek(url) as yanit:
                items = _json_oku(yanit, k)
            if not isinstance(items, list) or not items:
                raise ZoteroHata("Zotero'da bulunamayan itemKey: %s" % k)
            kayitlar.append(items[0])
    else:
        kayitlar = []
        baslangic = 0
        while True:
            sorgu = urllib.parse.urlencode(
                {"format": "csljson", "limit": "100", "start": str(baslangic)}
            )
            url = "%s/api/users/0/items?%s" % (api_url, sorgu)
            with _istek(url) as yanit:
                items = _json_oku(yanit, "tüm kayıtlar")
            if not isinstance(items, list) or not items:
                break
            kayitlar.extend(items)
            if len(items) < 100:
                break
            baslangic += len(items)

    sonuc: list[dict[str, Any]] = []
    for d in kayitlar:
        if not isinstance(d, dict):
            continue
        baslik = d.get("title") or ""
        if not arapca_mi(baslik):
            continue
        ham_id = d.get("id") or ""
        key = ham_id.rsplit("/items/", 1)[-1] if "/items/" in ham_id else ham_id
        sonuc.append(
            {
                "key": key,
                "itemType": d.get("type"),
                "title": baslik,
                "latinized": latinize_arapca(baslik),
                "extra": d.get("note") or "",
            }
        )
    return sonuc


def uyar_arapca_basliklar(csl: dict[str, dict]) -> list[str]:
    """CSL verisinde Arapça yazılı başlığı olan itemKey'leri döndürür."""
    return [k for k, v in csl.items() if arapca_mi(v.get("title"))]
