# Zotero alan kodu — şema ve sınırlar

`isnad-atif` bu ayrıntıları kendisi üretir; bu dosya **bozulduğunda teşhis**
ve **elle onarım** içindir.

## Atıf alanı

```
 ADDIN ZOTERO_ITEM CSL_CITATION {…json…}
```

```json
{
  "citationID": "<8 rastgele harf/rakam>",
  "properties": {
    "formattedCitation": "<biçimlenmiş metin>",
    "plainCitation": "<düz metin>",
    "noteIndex": 1
  },
  "citationItems": [
    {
      "id": 2,
      "uris": ["http://zotero.org/users/local/<kütüphane>/items/<KEY>"],
      "itemData": { "…CSL JSON…": "…", "id": 2 },
      "locator": "197-198",
      "label": "page"
    }
  ],
  "schema": "https://github.com/citation-style-language/schema/raw/master/csl-citation.json"
}
```

- `id` = Zotero'nun **sayısal** itemID'si (`zotero.sqlite` → `SELECT itemID, key FROM items`).
- `uris` = item'ın tam URI'si. Zotero refresh'te item'ı buradan yeniden okur.
- `itemData` = item'ın CSL JSON'u. Önbellektir; **`abstract` ve `language` çıkarılmalıdır** (aşağıdaki sınıra bak).
- `locator` + `label: "page"`: doğrulanmış sayfa bilgisi; yoksa ikisi de yazılmaz.
- Çok kaynaklı dipnot: `citationItems` dizisine birden çok öğe konur, metin noktalı virgülle birleşir.

## Kaynakça alanı

```
 ADDIN ZOTERO_BIBL {"uncited":[],"omitted":[],"custom":[]} CSL_BIBLIOGRAPHY
```

Gövdeye, kendi paragrafına konur. Zotero refresh içeriğini alfabetik üretir.

## Belge tercihleri

`docProps/custom.xml` içinde `ZOTERO_PREF_1..n` parçaları (255'er karakter)
olarak durur. Stil `http://www.zotero.org/styles/isnad-dipnotlu`, locale
`tr-TR`, `noteType=1` (dipnot), `fieldType=Field` değerlerini taşır.

## Kritik sınır

WordCraft alan kodu uzunluğunu sınırlar; **~3800 karakteri geçen kod `bad
parameters: bad field code` hatası verir.** En büyük israf `abstract`
alanıdır (tek başına 1000+ karakter). `abstract` ve `language` çıkarıldığında
5135 → ~2600'e iner ve hata kaybolur.

Hâlâ sınıra yaklaşıyorsan sıradaki adaylar: `URL`, `ISSN`, `publisher`.
Bunlar kaynakça çıktısını etkileyebilir; çıkarmadan önce `zotero refresh`
sonrası kaynakçayı gözle kontrol et.

## Bozuk alanı teşhis etme

```python
import zipfile, re
z = zipfile.ZipFile("belge.docx")
foot = z.read("word/footnotes.xml").decode("utf-8", "replace")
for m in re.finditer(r"<w:instrText[^>]*>(.*?)</w:instrText>", foot, re.S):
    kod = m.group(1).replace("&quot;", '"')
    if "CSL_CITATION" in kod:
        print(len(kod), kod[:80])
```

Uzunluklar 3800'ü geçiyorsa alan reddedilmiş demektir. Doğru sınır:
`body = kod.replace(" ADDIN ZOTERO_ITEM CSL_CITATION ", "").strip()` →
`json.loads(body)` çalışıyor mu?

## Doğrulama (her belgede)

Önce `isnad-atif validate belge.docx` çalıştırılır. Yerleşimi görmek için
paragraf paragraf `w:footnoteReference` konumlarına bakılır:

```python
import zipfile, re
z = zipfile.ZipFile("belge.docx")
paras = re.findall(r"<w:p\b.*?</w:p>", z.read("word/document.xml").decode("utf-8", "replace"), re.S)
for i, p in enumerate(paras):
    refs = re.findall(r'footnoteReference w:id="(\d+)"', p)
    metin = "".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, re.S))
    print(i, refs, metin[:50])
```

**`wordcraft-cli inspect` çıktısındaki `parts` sırası belge sırası DEĞİLDİR**
— yanıltır, kullanılmaz.

## Beklenen çıktı yapısı

| Parça | İçerik |
|---|---|
| `word/footnotes.xml` | Her atıf bir `ZOTERO_ITEM` alanı |
| `word/document.xml` | Bir `ZOTERO_BIBL` alanı (kaynakça açıksa) |
| `docProps/custom.xml` | `ZOTERO_PREF_1…n` belge tercihleri |
