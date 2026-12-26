# isnad-atif

Zotero kütüphanesindeki kaynakları WordCraft belgesine **canlı Zotero alanı**
olarak İSNAD 2. Edisyon dipnotlu atıf ve kaynakça şeklinde yerleştirir.

Tek stil kullanılır: **`isnad-dipnotlu`** (resmî İSNAD 2. Edisyon dipnotlu).
İlk atıf tam künye, sonraki atıflar CSL'nin `position="subsequent"` koluyla
kısa künye (yazar + kısa başlık + sayfa) olur; `a.g.e.` / `yukarıda dn.`
üretilmez, kaynakça her zaman tam künyedir.

## Nasıl çalışır

1. `spec.json`: başlık ve paragraflar; atıf noktalarında 8 haneli Zotero
   `itemKey` (isteğe bağlı sayfa locator'ı).
2. Zotero yerel API'sinden CSL JSON, `zotero.sqlite`'ın geçici kopyasından
   sayısal `itemID` okunur.
3. `citeproc-py` + gömülü CSL + `tr-TR` locale ile atıf/kaynakça ön metni
   üretilir.
4. WordCraft CLI ile belge iki fazlı yazılır: önce gövde + kaynakça alanı,
   sonra dipnot alanları.
5. Belge tercihleri (`ZOTERO_PREF_*`: stil, `tr-TR`, `noteType=1`) belgeye
   gömülür; `wordcraft-cli zotero refresh` tüm alanları Zotero'nun kendi CSL
   motoruyla, italikleriyle yeniden biçimlendirir.
6. Üretim sonunda alan kodu sayıları denetlenir ve `wordcraft-cli validate`
   çalıştırılır.

```
spec.json ──> Zotero yerel API + sqlite (geçici kopya)
                     │
                     ▼
             citeproc-py + isnad-dipnotlu.csl + tr-TR
                     │
                     ▼
        WordCraft CLI (gövde → kaynakça → dipnotlar)
                     │
                     ▼
        ZOTERO_PREF_* + wordcraft-cli zotero refresh
                     │
                     ▼
        alan denetimi + wordcraft-cli validate → .docx
```

## Depo yapısı

```
isnad_atif/
├── cli.py          doctor | build | refresh | validate | stil-kur
├── paths.py        platform keşfi + ortam değişkenleri
├── spec.py         spec.json doğrulama, itemKey/sayfa çıkarımı
├── zotero.py       yerel API + sqlite geçici kopyası
├── render.py       citeproc-py + gömülü CSL + tr-TR locale
├── wordcraft.py    iki fazlı komutlar, ZOTERO_PREF_*, font düzeltme
├── dogrula.py      alan kodu / tercih denetimi
└── data/           isnad-dipnotlu.csl + locales-tr-TR.xml
skills/zotero-atif/ ajan talimatı (SKILL.md + references/)
plugin.json         Agent Plugins 1.0.0 manifesti
scripts/plugin-olustur.py  skill'den ayrı plugin paketi üretici
examples/spec.ornek.json   örnek spec (placeholder anahtarlar)
tests/              çevrimdışı birim testleri
```

## Gereksinimler

- **Python >= 3.10**
- **Zotero** (test edilen: 10.0.10) açık olmalı ve yerel API etkin olmalı:
  `http://127.0.0.1:23119`. İstekler `Zotero-Allowed-Request: true` başlığıyla
  yapılır. Ayarlar → Gelişmiş'te diğer uygulamalarla iletişim / yerel API
  seçeneği açık olmalıdır.
- **WordCraft CLI** (test edilen: 0.22.0) `PATH`'te veya `WORDCRAFT_CLI`
  değişkeninde olmalıdır.
- Zotero `styles/` klasöründe `isnad-dipnotlu.csl` bulunmalıdır; yoksa
  `isnad-atif stil-kur` gömülü kopyayı kurar (ya da Zotero'nun stil
  deposundan eklenir).

## Kurulum

```bash
# uv (önerilen)
uv tool install git+https://github.com/ozbayenes123-ops/isnad-atif

# pipx
pipx install git+https://github.com/ozbayenes123-ops/isnad-atif
```

Yerel klondan:

```bash
git clone https://github.com/ozbayenes123-ops/isnad-atif
cd isnad-atif
uv tool install --editable .
# geliştirme için:
uv venv && uv pip install -e . && source .venv/bin/activate
```

Kurulumdan sonra:

```bash
isnad-atif stil-kur     # gömülü CSL'yi Zotero styles klasörüne kopyalar
isnad-atif doctor       # Zotero API, stil, WordCraft, citeproc, locale denetimi
```

## Kullanım

```bash
isnad-atif doctor
cp examples/spec.ornek.json spec.json   # gerçek itemKey'lerle düzenleyin
isnad-atif build spec.json cikti.docx --font-duzelt
isnad-atif validate cikti.docx
isnad-atif refresh cikti.docx            # mevcut alanları Zotero'da yeniden biçimlendirir
```

Eski kısa kullanım da desteklenir: `isnad-atif spec.json cikti.docx`.

### `spec.json`

```json
{
  "baslik": "Örnek Makale Başlığı",
  "stil": "isnad-dipnotlu",
  "kaynakcaBasligi": "Kaynakça",
  "ogeler": [
    {"tip": "h1", "metin": "1. Giriş"},
    {"tip": "p", "parcalar": [
      {"t": "İlk cümle. "},
      {"c": ["ORNEK001", {"key": "ORNEK002", "sayfa": "212-213"}]},
      {"t": " Tekrar atıf. "},
      {"c": [{"key": "ORNEK001", "sayfa": "379"}]},
      {"t": " Atıfsız kapanış."}
    ]}
  ]
}
```

- `ogeler`: `h1` (`metin`) veya `p` (`parcalar`).
- `parcalar`: `t` (metin) ya da `c` (atıf listesi).
- `c` öğesi: 8 haneli Zotero `itemKey` string'i veya
  `{"key": "ITEMKEY1", "sayfa": "197-198"}`. `sayfa` verilirse CSL'ye
  `locator`/`label: "page"` olarak girer (TDV İA gibi cilt/sayfa için
  `"39/91-96"` yazılabilir).
- `kaynakca: false` → kaynakça alanı eklenmez (dergi yazısı kapanışı için).
- `stil` yazılmasa da `isnad-dipnotlu` varsayılır; başka stil reddedilir.

### Komutlar

| Komut | Görev |
|---|---|
| `isnad-atif doctor` | Python, citeproc-py, gömülü varlıklar, Zotero dizini/API, stil, WordCraft CLI denetimi |
| `isnad-atif build <spec> <cikti.docx>` | Canlı Zotero alanlı yeni belge üretir (üretim sonunda alanları doğrular) |
| `isnad-atif refresh <dosya.docx>` | Mevcut Zotero alanlı belgeyi Zotero'da yeniden biçimlendirir |
| `isnad-atif validate <dosya.docx>` | Alan sayıları, stil ve `ZOTERO_PREF` tercihini denetler |
| `isnad-atif stil-kur [--force]` | Gömülü `isnad-dipnotlu.csl`'yi Zotero `styles/` klasörüne kurar |

`build` seçenekleri: `--font-duzelt` (Aptos → Times New Roman/Cambria),
`--atla-dogrulama` (`wordcraft-cli validate` adımını atlar).

### Ortam değişkenleri

| Değişken | Varsayılan |
|---|---|
| `WORDCRAFT_CLI` | PATH'te `wordcraft-cli`, sonra platforma özgü bilinen konumlar |
| `ZOTERO_DATA_DIR` | `~/Zotero` (Windows dâhil kullanıcı evi altında) |
| `ZOTERO_LOCAL_API` | `http://127.0.0.1:23119` |
| `WORDCRAFT_FONT_BODY` | `Times New Roman` |
| `WORDCRAFT_FONT_HEAD` | `Cambria` |

## Ajan becerisi (skill / plugin)

`skills/zotero-atif/SKILL.md`, bir ajanın metindeki iddiaları Zotero
kaynaklarıyla eşleştirip spec yazmasını anlatır (agent skills frontmatter'ı
içerir). CLI kurulu olduğunda ajan `isnad-atif doctor` ve
`isnad-atif build ...` çağırır.

`plugin.json` Agent Plugins 1.0.0 manifestidir. Ayrı bir plugin paketi
üretmek için:

```bash
python scripts/plugin-olustur.py ../zotero-atif-plugin --surum 0.1.0
```

## Sınırlar

- `build` sıfırdan yeni `.docx` üretir; mevcut bir belgenin üzerine yazmaz.
  Mevcut Zotero alanlı belgeyi güncellemek için `refresh` kullanılır.
- Zotero kapalıyken canlı alan doğrulaması/refresh çalışmaz; kalan alan
  kodları önbellek metnini korur.
- WordCraft CLI yoksa `.docx` üretimi yapılmaz.
- Yalnız `isnad-dipnotlu` stili desteklenir.
- Kütüphane verisi, `itemKey`'ler, belgeler ve PDF'ler depoya dâhil değildir.

## Geliştirme ve test

```bash
uv venv
uv pip install -e .
uv run python -m unittest discover -s tests -v
```

Testler çevrimdışı çalışır (Zotero/WordCraft gerektirmez). Canlı uçtan uca
deneme için aynı makinede:

```bash
isnad-atif doctor
isnad-atif build examples/spec.ornek.json /tmp/ornek.docx   # gerçek anahtarlarla
```

## Lisans ve üçüncü taraf atıfları

- Bu depodaki kod: **MIT** (`LICENSE`).
- Gömülü `isnad_atif/data/isnad-dipnotlu.csl`: İSNAD Atıf Sistemi 2. Edisyon
  (dipnotlu) CSL stili, **Osman Durmaz**, **CC BY-SA 3.0**, değiştirilmemiş
  kopya — <https://www.zotero.org/styles/isnad-dipnotlu>.
- Gömülü `isnad_atif/data/locales-tr-TR.xml`: CSL Locales Türkçe, **CC BY-SA 3.0**.

Ayrıntılı künye, katkıcı listesi ve SHA-256 değerleri için
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
