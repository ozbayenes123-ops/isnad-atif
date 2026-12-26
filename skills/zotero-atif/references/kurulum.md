# Kurulum ve taşınabilirlik

`isnad-atif` Linux, macOS ve Windows için taşınabilir yazıldı; platforma özgü
yolları kendisi keşfeder, gerekirse ortam değişkeniyle geçersiz kılınır.
Linux'ta canlı uçtan uca test edildi; Windows/macOS'ta canlı Zotero + WordCraft
testi henüz yapılmadı (yol keşfi ve birim testleri platformdan bağımsız).

## Gereksinimler

- Python >= 3.10
- Zotero (test: 10.0.10) — açık olmalı, yerel API etkin olmalı
- WordCraft CLI (test: 0.22.0) — PATH'te veya `WORDCRAFT_CLI`
- Zotero `styles/` klasöründe `isnad-dipnotlu.csl`

WordCraft CLI yoksa `build`/`refresh` çalışmaz; `doctor`, `stil-kur` ve iç
`validate` yine çalışır. Ayrıntılı durum tablosu README'dedir.

## Varsayılan yollar ve ortam değişkenleri

| Ayar | Ortam değişkeni | Varsayılan |
|---|---|---|
| WordCraft CLI | `WORDCRAFT_CLI` | PATH'te `wordcraft-cli`; platforma özgü bilinen konumlar |
| Zotero veri klasörü | `ZOTERO_DATA_DIR` | `~/Zotero` (kullanıcı evi altında) |
| Zotero yerel API | `ZOTERO_LOCAL_API` | `http://127.0.0.1:23119` |
| Gövde fontu | `WORDCRAFT_FONT_BODY` | `Times New Roman` |
| Başlık fontu | `WORDCRAFT_FONT_HEAD` | `Cambria` |

`isnad-atif doctor` bu değerleri, Zotero API durumunu, stil dosyasını,
WordCraft sürümünü ve citeproc-py/locale durumunu tek seferde raporlar.

## Zotero yerel API

Zotero açık olmalı ve Ayarlar → Gelişmiş'te diğer uygulamalarla iletişim /
yerel API seçeneği etkin olmalıdır. Kontrol:

```bash
curl -H "Zotero-Allowed-Request: true" \
  "http://127.0.0.1:23119/api/users/0/items?limit=1"
```

Yanıt HTTP 200 olmalıdır. `Zotero-Allowed-Request: true` başlığı olmadan
Zotero bağlantıyı kapatır.

## Stil dosyası

Gömülü `isnad-dipnotlu.csl` resmî İSNAD 2. Edisyon (dipnotlu) stilinin
değiştirilmemiş kopyasıdır (CC BY-SA 3.0, Osman Durmaz). Zotero'nun `styles/`
klasörüne kurmak için:

```bash
isnad-atif stil-kur
```

Zotero'da farklı bir `isnad-dipnotlu.csl` varsa komut üzerine yazmaz,
çıkış kodu 1 döner; `--force` gerekir. Alternatif olarak Zotero → Ayarlar →
Alıntı → Stiller bölümünden `isnad-dipnotlu` seçilebilir. Zotero açıksa
stil listesinin yenilenmesi için yeniden başlatın.

## citeproc-py ve tr-TR locale

Atıf ön metni `citeproc-py` ile üretilir; nihai biçimlendirmeyi Zotero
yapar. Paket, `tr-TR` locale dosyasını içinde taşır ve citeproc-py'nin
locale klasöründe yoksa ilk `build` sırasında oraya kopyalar. Paket dizini
salt okunursa mevcut locale'lerin bağlandığı geçici bir dizin kullanılır.

## Kurulum

```bash
# git'ten doğrudan (önerilen)
uv tool install git+https://github.com/ozbayenes123-ops/isnad-atif
# veya
pipx install git+https://github.com/ozbayenes123-ops/isnad-atif
```

Yerel klon:

```bash
git clone https://github.com/ozbayenes123-ops/isnad-atif
cd isnad-atif
uv tool install --editable .
```

Geliştirme ortamı:

```bash
uv venv
uv pip install -e .
uv run python -m unittest discover -s tests -v
```

## Kütüphane kimliği

Alan kodundaki `uris` şu biçimdedir:
`http://zotero.org/users/local/<kütüphane>/items/<KEY>`. `<kütüphane>` değeri
Zotero `zotero.sqlite` içindeki `settings` tablosundan (`localUserKey`)
okunur; kayıt kendi CSL `id` URI'sini taşıyorsa (ör. grup kütüphanesi) onun
tabanı kullanılır — elle ayarlanması gerekmez.

## Agent Plugins paketi

`skills/zotero-atif` tek doğruluk kaynağıdır. Ayrı bir plugin paketi üretmek
için:

```bash
python scripts/plugin-olustur.py ../zotero-atif-plugin --surum 0.2.0
```

Bu komut hedef klasöre `plugin.json` (Agent Plugins 1.0.0) ve
`skills/zotero-atif/` kopyasını yazar. Paket üretilen bir çıktıdır; elle
düzenlenmez.
