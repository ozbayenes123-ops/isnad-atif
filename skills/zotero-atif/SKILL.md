---
name: zotero-atif
description: Zotero kütüphanesindeki kaynakları WordCraft belgesine İSNAD 2. Edisyon dipnotu ve kaynakça olarak, canlı Zotero alanı şeklinde yerleştirir; hangi kaynağın hangi cümleye gideceğine kendisi karar verir. Belge Zotero'da Refresh edilebilir, stili tek tıkla değiştirilebilir, elle eklenen atıflarla karışabilir. Tetik - "atıf ekle", "atıf yerleştir", "dipnotlu yaz", "kaynakça ekle", "zotero'dan atıf yap", "İSNAD ile yaz", "şu kaynaklara atıf yap", "deneme/makale yaz ve kaynak göster", "mevcut metnime atıf koy". Kullanma - yalnız kütüphane işi (kaynak arama, ekleme, metadata, PDF) → zotero MCP; PDF düzenleme → pdfcraft; sunum → deckcraft; atıf içermeyen düz belge yazımı → wordcraft MCP.
---

# Zotero → WordCraft atıf yerleştirme

Kullanıcının metnindeki iddiaları Zotero kaynaklarıyla eşleştirir, İSNAD 2.
Edisyon dipnotlarını ve kaynakçayı **canlı Zotero alanı** olarak belgeye
yazar. Diyalog açılmaz, kullanıcıdan onay istenmez.

`isnad-atif` CLI'sı spec → canlı alanlı `.docx` dönüşümünü ve Zotero Refresh'i
kendisi yapar. Ayrıntılı motor anlatımı README ve `references/` altındadır.

## Ön koşullar (başlamadan doğrula)

1. **CLI kurulu:** `isnad-atif --version`. Yoksa `uv tool install` / `pipx
   install` ile kur (README → Kurulum).
2. **Zotero açık ve yerel API etkin.** `isnad-atif doctor` → Zotero API 200,
   `isnad-dipnotlu.csl` yerinde, WordCraft CLI bulunmalı. Stil eksikse
   `isnad-atif stil-kur`; WordCraft yoksa kullanıcıya söyle.
3. **Atıflanacak kaynaklar kütüphanede.** Eksikse `zotero_add_item` ile ekle
   (DOI tercih et) ve künyeyi geri okuyarak doğrula.

Gerekirse ayarlar: `WORDCRAFT_CLI`, `ZOTERO_DATA_DIR`, `ZOTERO_LOCAL_API`.
Ayrıntı: `references/kurulum.md`.

## İş akışı

### 1. Metni ve kaynakları topla

- Metin kullanıcının elindeyse onu kullan; "bir deneme yaz" dendiyse metni sen
  yaz.
- Kaynaklar: kullanıcı hangi eserleri istediğini söylediyse onlar;
  söylemediyse `zotero_search_items` / `zotero_advanced_search` ile konuya
  uygun kaynakları kütüphaneden bul.
- **Kütüphanede yeterli kaynak yoksa uydurma.** DOI ile ekle, eklediğin her
  kaynağın künyesini geri okuyup doğrula, sonra kullanıcıya hangi kaynakları
  eklediğini söyle.

### 2. Kaynağı doğru cümleye bağla (asıl yargı işi)

Her atıf, metinde gerçekten dayanağı olan bir yere gitmeli:

- **İddiayı oku, kaynağın ne dediğine bak.** Kaynağın başlığı ve özeti
  iddiayı desteklemiyorsa o kaynağı oraya koyma.
- **Aynı kaynak tekrar ediyorsa sorun yok; ilk atıf tam, sonraki atıflar kısa
  künye.** Varsayılan stil `isnad-dipnotlu` (Zotero `position="subsequent"`
  kolu ikinci ve sonraki atıfları yazar + kısa başlık + locator biçimine
  otomatik çevirir; `a.g.e.` / `yukarıda dn.` üretilmez). Kaynakça her zaman
  tam künyedir.
- **Bir dipnot birden çok kaynak taşıyabilir.** Aynı cümle iki kaynağa
  dayanıyorsa ikisini de aynı dipnota koy.
- **Her cümleye atıf koyma.** Genel bilgi, geçiş cümlesi ve kendi yorumun
  atıfsız kalır. Akademik metinde her paragrafta bir-iki atıf tipiktir.
- **Sayfa numarası doğrulanmışsa locator ver.** Uydurma; kaynağın sayfasını
  gördüğün/güvenilir biçimde doğruladığın yerde `sayfa` alanını kullan,
  emin değilsen verme ve bunu raporda belirt.
- **Emin değilsen atıf koyma** ve bunu raporunda belirt. Yanlış eşleştirme,
  atıfsız cümleden kötüdür.

### 3. Spec dosyasını yaz

`spec.json` biçimi (parçalar sırayla birleşir; `c` parçası o noktada dipnot
açar):

```json
{
  "baslik": "Belge Başlığı",
  "stil": "isnad-dipnotlu",
  "kaynakcaBasligi": "Kaynakça",
  "ogeler": [
    {"tip": "h1", "metin": "1. Bölüm"},
    {"tip": "p", "parcalar": [
        {"t": "Metnin ilk kısmı. "},
        {"c": ["AEGHP84K"]},
        {"t": " Devam eden cümle. "},
        {"c": [{"key": "U9V9XDHG", "sayfa": "212-213"}, "I8KAQ5D9"]}
    ]},
    {"tip": "p", "parcalar": [{"t": "Atıfsız kapanış paragrafı."}]}
  ]
}
```

- `c` içindeki anahtarlar Zotero itemKey'leridir (8 karakter, ör. `AEGHP84K`).
- Sayfa için `{"key": "AEGHP84K", "sayfa": "197-198"}` yazılır.
- `"kaynakca": false` dergi yazısı kapanışı için kaynakçayı kapatır.
- `stil` yazılmasa da `isnad-dipnotlu` uygulanır; başka stil reddedilir.

### 4. Çalıştır

```bash
isnad-atif doctor
isnad-atif build spec.json cikti.docx --font-duzelt
```

`build`, var olan bir çıktı dosyasını varsayılan olarak **ezmez**; bilinçli
üzerine yazma için `--force` gerekir. Yeni dosya adı tercih edilir.

`build` sırayla: Zotero API'sinden CSL JSON + sqlite'tan sayısal itemID →
citeproc-py ile ön metin → WordCraft komutlarını iki fazlı yazar (gövde +
kaynakça alanı, sonra dipnotlar) → `ZOTERO_PREF_*` tercihlerini gömer →
`wordcraft-cli zotero refresh` → isteğe bağlı font düzeltmesi → alan denetimi
→ `wordcraft-cli validate`.

### 4b. Mevcut belgeye atıf ekle (`ekle`)

Kullanıcının var olan `.docx` metnini koruyarak atıf eklemek için `build`
değil `ekle` kullanılır. Spec, metinde aranacak ifade (`ara`) ile o noktaya
girecek Zotero anahtarlarını (`c`) taşır:

```json
{
  "atamalar": [
    {"ara": "1938'de Meclis-i Teşriî'nin kararı", "c": ["QAHZX4IZ", "K9LWD6XU"]},
    {"ara": "25 Şubat 1981'de 67/1980 ile ilga edilmiştir", "c": ["P27CCYA9"]}
  ]
}
```

```bash
isnad-atif ekle mevcut.docx atama.json --cikti yeni.docx
isnad-atif ekle mevcut.docx atama.json --force   # aynı dosyanın üzerine
```

- `ara` metinde bulunmalıdır; birden çok geçişten belirli birini seçmek için
  `kacinci` (1 tabanlı) verilir.
- Atamalar belge sırasına göre dizilir; dipnot numaraları 1..n olur.
- Kaynakça alanı varsa korunur; yoksa belgenin sonuna eklenir.
- `ekle` sonunda `ZOTERO_PREF_*`, `zotero refresh`, alan denetimi ve
  `wordcraft-cli validate` çalışır.

### 4c. Arapça başlıkların latinizasyonu (`latinize`)

İSNAD 2. Edisyon'a göre Arapça eser ve kanun adları Türkçe latinizasyonla
verilir. `latinize` bilinen başlıkları sözlükten, bilinmeyenleri harf
eşlemesiyle çevirir:

```bash
isnad-atif latinize "مدى تأثر القانون المدني الكويتي بالقانون المصري"
isnad-atif latinize --zotero --json
isnad-atif latinize --zotero --keys 9IBGPE7I,SQ4ZI2MG --apply
```

- `--zotero` Zotero'daki Arapça yazılı başlıkları tarar.
- `--apply` Zotero MCP `zotero_update_item` için güncelleme taslağı yazar;
  Zotero yerel API'si salt okunurdur, taslağı MCP ile uygula.
- `build` ve `ekle`, atıf verisinde Arapça yazılı başlık varsa uyarı verir.

### 5. Doğrula (atlamak yasak)

- **Dipnot yerleşimi:** `references/alan-kodu.md` içindeki paragraf dökümü
  betiğiyle `w:footnoteReference` konumlarını oku. Referanslar doğru
  paragraflarda mı? Belgenin sonunda yığılmış mı?
- **Alanlar:** `isnad-atif validate cikti.docx` → dipnot başvurusu = Zotero
  atıf alanı sayısı, kaynakça alanı beklenen sayıda, stil
  `http://www.zotero.org/styles/isnad-dipnotlu`, locale `tr-TR`, tercih
  parçaları eksiksiz.
- **Görsel:** `wordcraft-cli render cikti.docx sayfa1.png --page 1 --scale 2`
  ile ilk sayfayı çiz ve gözle bak — italik dergi/kitap adları geliyor mu,
  gövde düz mü.
- **Sayı:** `wordcraft-cli info cikti.docx`. Kullanıcı sayfa hedefi verdiyse
  karşılaştır.

Doğrulamadan "oldu" deme.

## Tuzaklar (motor bunları çözer, ama bil)

| Tuzak | Belirti | Neden |
|---|---|---|
| Alan kodu sınırı | `bad field code` | Kod ~3800 karakteri geçti; `abstract`/`language` çıkarılmalı |
| İki fazlı yerleştirme | Dipnotlar belgenin sonunda yığılır | Metin yazımı ile dipnot yerleştirme karıştı |
| Stil mirası | Gövde metni başlık gibi görünür, sayfa sayısı şişer | Yeni paragraf önceki stili devralır; `para.style Normal` şart |
| Aptos fontu | Gövde eğik görünür | Şablonun varsayılan fontu bu makinede kurulu değil; `--font-duzelt` |
| `inspect` sırası | Dipnotlar yanlış görünür | `parts` sırası belge sırası değil; `w:footnoteReference` kullan |
| BetterBibTeX citation-key | `Zotero'da bulunamayan anahtarlar` | CSL JSON'da `id` URI yerine citation-key olabilir; motor her 8 haneli itemKey'i tek tek sorgular |
| Zotero kapalı | `Zotero yerel API'sine ulaşılamadı` | Canlı Refresh için Zotero açık olmalı; kendiliğinden başlatma |
| Stil eksik | `Zotero stil dosyası yok` | `isnad-atif stil-kur` ya da Zotero stil deposundan `isnad-dipnotlu` |

## Ne zaman kullanıcıya sor

- Metnin konusu belirsizse ve sen yazacaksan: konuyu sor.
- Kütüphaneye yeni kaynak eklemen gerekiyorsa: hangi kaynakları eklediğini
  söyle (izin isteyip bekleme, ama şeffaf ol).
- Kaynağın iddiayı gerçekten destekleyip desteklemediğinden emin değilsen: o
  cümleyi atıfsız bırak ve raporda belirt.
- Belge kullanıcının mevcut dosyasıysa: üzerine yazmadan önce yeni adla
  kaydet; sadece güncelleme istendiyse `isnad-atif refresh`, metne yeni atıf
  eklenecekse `isnad-atif ekle` kullan.
- Kullanıcı sayfa sayısı, font veya biçim belirttiyse uy; belirtmediyse
  varsayılanı kullan ve ne yaptığını söyle.

## Çıktıyı kullanıcıya nasıl anlat

- Kaç kaynak, kaç dipnot, kaç sayfa
- Hangi kaynağın kaç kez geçtiği (kısa forma geçenler dahil)
- Sayfa locator'ı verilen/verilmeyen dipnotlar
- Atıfsız bıraktığın yerler ve nedeni
- Belgenin yolu
- Zotero'da Refresh'in artık çalışacağını, stilin tek tıkla
  değişebileceğini

Token, kütüphane kimliği veya ham protokol dökümü paylaşma.
