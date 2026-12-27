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
├── cli.py          doctor | build | ekle | refresh | validate | stil-kur | latinize
├── paths.py        platform keşfi + ortam değişkenleri
├── spec.py         spec.json doğrulama, itemKey/sayfa çıkarımı
├── zotero.py       yerel API + sqlite geçici kopyası
├── render.py       citeproc-py + gömülü CSL + tr-TR locale
├── wordcraft.py    iki fazlı komutlar, ZOTERO_PREF_*, font düzeltme
├── mevcut.py       var olan .docx'e canlı dipnot ekleme (ekle)
├── latinize.py     Arapça başlıklar için İSNAD 2 Türkçe latinizasyonu
├── dogrula.py      alan kodu / tercih denetimi
└── data/           isnad-dipnotlu.csl + locales-tr-TR.xml
skills/zotero-atif/ ajan talimatı (SKILL.md + references/)
plugin.json         Agent Plugins 1.0.0 manifesti
scripts/plugin-olustur.py  skill'den ayrı plugin paketi üretici
examples/spec.ornek.json   örnek spec (placeholder anahtarlar)
tests/              çevrimdışı birim testleri
CHANGELOG.md        sürüm notları
```

## Gereksinimler

- **Python >= 3.10**
- **Zotero** (test edilen: 10.0.10) açık olmalı ve yerel API etkin olmalı:
  `http://127.0.0.1:23119`. İstekler `Zotero-Allowed-Request: true` başlığıyla
  yapılır. Ayarlar → Gelişmiş'te diğer uygulamalarla iletişim / yerel API
  seçeneği açık olmalıdır.
- **WordCraft CLI** (test edilen: 0.22.0) `PATH`'te veya `WORDCRAFT_CLI`
  değişkeninde olmalıdır. WordCraft CLI yoksa `doctor`, `stil-kur` ve
  `validate` (iç denetim) çalışır; `build` ve `refresh` çalışmaz.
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
isnad-atif build spec.json cikti.docx --force   # var olan çıktının üzerine yaz
isnad-atif validate cikti.docx
isnad-atif refresh cikti.docx            # mevcut alanları Zotero'da yeniden biçimlendirir
isnad-atif ekle mevcut.docx atama.json  # var olan metne canlı dipnot ekler
isnad-atif latinize "مدى تأثر القانون المدني"  # Arapça başlığı latinize eder
isnad-atif latinize --zotero --apply    # Zotero'daki Arapça başlıklar için taslak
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

### Mevcut belgeye atıf ekleme (`ekle`)

`build` sıfırdan belge üretir; `ekle` ise kullanıcının var olan `.docx` metnini
koruyarak, metinde aranan bir ifadenin hemen ardına canlı Zotero dipnotu
yerleştirir. Kaynakça alanı belgede varsa korunur; yoksa belgenin sonuna
eklenir.

```json
{
  "atamalar": [
    {"ara": "1938'de Meclis-i Teşriî'nin kararı", "c": ["QAHZX4IZ", "K9LWD6XU"]},
    {"ara": "25 Şubat 1981'de 67/1980 ile ilga edilmiştir", "c": ["P27CCYA9"]},
    {"ara": "tekrar eden ifade", "kacinci": 2, "c": [{"key": "ABCD1234", "sayfa": "12"}]}
  ]
}
```

- `ara`: belge metninde aranacak ifade. Varsayılan olarak ilk geçiş bulunur;
  birden çok geçişten belirli birini seçmek için `kacinci` (1 tabanlı) verilir.
- `c`: o noktada dipnota girecek Zotero `itemKey`'leri; `build` spec'indeki
  `c` ile aynı biçim (`{"key": "...", "sayfa": "..."}` desteklenir).
- Atamalar belge sırasına göre otomatik dizilir; dipnot numaraları 1..n olur.
- `isnad-atif ekle <dosya> <spec> [--cikti OUT] [--force] [--atla-dogrulama]`
- `--cikti` verilmezse belge yerinde güncellenir; farklı çıktı için `--force`
  var olan dosyayı ezmek için gerekir.
- `ekle` sonunda `ZOTERO_PREF_*` tercihleri yazılır, `wordcraft-cli zotero
  refresh` çalıştırılır, alan sayıları denetlenir ve `wordcraft-cli validate`
  uygulanır.

### Arapça başlıkların latinizasyonu (`latinize`)

İSNAD 2. Edisyon'un 8. (Arapça Eser Adlarının Yazımı) ve 25. (Çeviri Yazı
Alfabesi/Transkripsiyon) bölümleri esas alınarak Arapça yazılı başlıklar
Türkçe latinizasyona çevrilir. Bilinen başlıklar doğrulanmış sözlükten birebir
döner; bilinmeyen metinlerde harf eşlemesi uygulanır.

```bash
isnad-atif latinize "مدى تأثر القانون المدني الكويتي بالقانون المصري"
isnad-atif latinize --zotero --json
isnad-atif latinize --zotero --keys 9IBGPE7I,SQ4ZI2MG --apply
```

- `--zotero`: Zotero kütüphanesindeki Arapça yazılı başlıkları tarar.
- `--keys`: virgülle ayrılmış itemKey listesiyle taramayı sınırlar.
- `--apply`: Zotero güncelleme taslağını JSON olarak yazar
  (varsayılan `zotero_latinize.json`). Zotero yerel API'si salt okunurdur;
  taslak Zotero MCP `zotero_update_item` ile uygulanır.
- `build` ve `ekle`, atıf verisinde Arapça yazılı başlık varsa uyarı verir.

### Komutlar

| Komut | Görev |
|---|---|
| `isnad-atif doctor` | Python, citeproc-py, gömülü varlıklar, Zotero dizini/API, stil, WordCraft CLI denetimi |
| `isnad-atif build <spec> <cikti.docx>` | Canlı Zotero alanlı yeni belge üretir; var olan çıktıyı varsayılan olarak ezmez (üretim sonunda alanları doğrular) |
| `isnad-atif ekle <dosya.docx> <spec.json>` | Var olan metne canlı Zotero dipnotları ekler; kaynakça alanını korur/ekler |
| `isnad-atif refresh <dosya.docx>` | Mevcut Zotero alanlı belgeyi Zotero'da yeniden biçimlendirir |
| `isnad-atif validate <dosya.docx>` | Alan sayıları, stil ve `ZOTERO_PREF` tercihini denetler |
| `isnad-atif stil-kur [--force]` | Gömülü `isnad-dipnotlu.csl`'yi Zotero `styles/` klasörüne kurar |
| `isnad-atif latinize <metin>` | Arapça yazılı metni İSNAD 2 Türkçe latinizasyonuna çevirir |
| `isnad-atif latinize --zotero [--keys ...] [--apply]` | Zotero'daki Arapça başlıkları tarar; `--apply` güncelleme taslağı yazar |

`build` seçenekleri: `--font-duzelt` (Aptos → Times New Roman/Cambria),
`--force` (var olan çıktının üzerine yazar), `--atla-dogrulama`
(`wordcraft-cli validate` adımını atlar).

### Durumlar ve çıkış kodları

| Durum | `doctor` | `build` | `refresh` | `validate` | `stil-kur` |
|---|---|---|---|---|---|
| Hazır | 0 | 0 | 0 | 0 | 0 |
| Zotero veri dizini yok | 1 | 1 | 1 | çalışır | 1 |
| Zotero kapalı | 1 (API) | 1 | 1 | çalışır | çalışır |
| citeproc-py yok | 1 | 1 (render) | çalışır | iç denetim | çalışır |
| WordCraft CLI yok | 1 | 1 | 1 | iç denetim 0 + uyarı | çalışır |
| `isnad-dipnotlu.csl` yok | 1 | 1 | 1 | alanlara göre | kurar |
| Zotero'daki stil farklı | 0 + uyarı | 0/1 + uyarı | 0/1 + uyarı | — | `--force` yoksa 1 |
| Çıktı zaten var | — | 1 (`--force` yoksa) | günceller | — | — |
| Spec geçersiz / itemKey yok | — | 1 | — | — | — |

- `--atla-dogrulama` yalnız dış `wordcraft-cli validate` adımını atlar; iç alan,
  tercih ve locale denetimi her zaman çalışır.
- `build`, `--force` yoksa var olan çıktıyı ezmez. `refresh` mevcut belgeyi
  yerinde günceller.
- `build` WordCraft yazımından sonra `zotero refresh` veya doğrulamada
  başarısız olursa süreç 1 ile biter; oluşan `.docx` önbellek alanlarıyla
  diskte kalır (inceleme/onarım için).
- `stil-kur`, Zotero veri dizini yoksa 1 döner; farklı bir stil varsa
  `--force` olmadan dokunmaz ve 1 döner. Kurulumdan sonra Zotero açıksa
  yeniden başlatın.
- Zotero kapalıyken `validate` mevcut `.docx` üzerinde çalışır; `doctor` API
  hatasını raporlar, `build`/`refresh` çalışmaz.
- WordCraft CLI yokken `build`/`refresh` çalışmaz; `validate` iç denetimi
  geçerse 0 döner ve dış doğrulamanın atlandığını uyarı olarak yazar.
- `citeproc-py` yokken `doctor` 1 döner; `build` render aşamasında
  `citeproc-py kurulu değil` hatası verir; `refresh`, `validate` (iç) ve
  `stil-kur` çalışır.
- `doctor`, Zotero'daki stil gömülü kopyadan farklıysa uyarı verir; son biçim
  Zotero'nun kendi stiliyle üretilir. Güncellemek için `stil-kur --force`.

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
python scripts/plugin-olustur.py ../zotero-atif-plugin --surum 0.2.0
```

## Sınırlar

- `build` sıfırdan yeni `.docx` üretir; var olan çıktının üzerine yazmaz.
  Bilinçli üzerine yazma için `--force` gerekir. Mevcut Zotero alanlı belgeyi
  güncellemek için `refresh` kullanılır.
- Zotero kapalıyken canlı alan doğrulaması/refresh çalışmaz; kalan alan
  kodları önbellek metnini korur. `validate` ve `stil-kur` Zotero'ya ihtiyaç
  duymaz.
- WordCraft CLI yoksa `.docx` üretimi yapılmaz; `doctor`, `stil-kur` ve iç
  `validate` yine çalışır.
- Yalnız `isnad-dipnotlu` stili desteklenir.
- Kütüphane verisi, `itemKey`'ler, belgeler ve PDF'ler depoya dâhil değildir.
- Windows/macOS'ta canlı Zotero + WordCraft uçtan uca testi henüz yapılmadı;
  yol keşfi, birim testleri ve platformdan bağımsız kod yolu hazırdır.

## Sürüm notları

Bkz. [`CHANGELOG.md`](CHANGELOG.md).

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
