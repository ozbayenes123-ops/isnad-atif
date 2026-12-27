# Değişiklikler

## 0.3.0 — 2026-12-27

Mevcut belgeye atıf ekleme ve Arapça başlık latinizasyonu.

### Eklenenler

- **`isnad-atif ekle <docx> <spec.json>`:** Var olan `.docx` metnini koruyarak
  aranan ifadenin hemen ardına canlı Zotero dipnotu (`ZOTERO_ITEM`) ekler.
  Atamalar belge sırasına göre dizilir; dipnot numaraları 1..n olur. Kaynakça
  alanı varsa korunur, yoksa belgenin sonuna eklenir. `--cikti`, `--force`,
  `--atla-dogrulama` seçenekleri vardır.
- **`isnad-atif latinize <metin>`:** Arapça yazılı başlıkları İSNAD 2. Edisyon
  Türkçe latinizasyonuna çevirir. Bilinen başlıklar doğrulanmış sözlükten
  birebir döner; bilinmeyen metinlerde harf eşlemesi uygulanır.
- **`isnad-atif latinize --zotero [--keys ...] [--json] [--apply]`:** Zotero
  kütüphanesindeki Arapça yazılı başlıkları tarar; `--apply` ile Zotero MCP
  `zotero_update_item` için güncelleme taslağı yazar.
- `build` ve `ekle`, atıf verisinde Arapça yazılı başlık varsa uyarı verir.
- `tests/test_latinize.py`, `tests/test_mevcut.py` (14 yeni test).

### Not

- Zotero yerel API'si salt okunurdur; latinize güncellemeleri `--apply`
  taslağı üzerinden Zotero MCP ile uygulanır.

## 0.2.0 — 2026-12-26

Genişletilmiş denetim ve sertleştirme turu.

### Düzeltilen hatalar

- **`docProps/custom.xml` yokluğu:** WordCraft boş şablonu `custom.xml`
  üretmiyor; eski kod tercihleri sessizce atlıyordu. Artık `custom.xml`,
  `[Content_Types].xml` override'ı ve `_rels/.rels` ilişkisi gerekirse
  oluşturulur.
- **`ZOTERO_PREF` parçaları:** 255 karakterlik parçaların adları ve `pid`
  değerleri artık `1..n` ve ardışık; önceden `1, 256, ...` gibi hatalı
  numaralanıyordu.
- **Çıktı güvenliği:** `build`, var olan çıktı dosyasını varsayılan olarak
  ezmez; bilinçli üzerine yazma için `--force` gerekir.
- **Doğrulama:** `validate` artık `locale` (`tr-TR`) ve `ZOTERO_PREF` parça
  sırası/bütünlüğünü de denetler.
- **Font düzeltme:** `font_duzelt` yalnız font adı özniteliklerini değiştirir;
  gövde metnindeki “Aptos” kelimesine dokunmaz.
- **URI tabanı:** Yerel kullanıcı anahtarı `settings.localUserKey` üzerinden
  alınır (BetterBibTeX citation-key `id` sorununa karşı); grup kütüphanesi
  kayıtlarında kaydın kendi URI tabanı kullanılır.
- **Windows uyumluluğu:** Geçici `.docx` dosyaları `shutil.move` yerine
  atomik `os.replace` ile değiştirilir.
- **Stil ve Zotero denetimi:** `refresh` öncesi stil kontrolü; `doctor` ve
  `build`/`refresh` stil gömülü kopyadan farklıysa uyarı; `stil-kur` Zotero
  veri dizinini yoksa ve farklı stil varsa `--force` olmadan 1 döner.
- **Bağımlılık direnci:** `citeproc-py` yokken `--version` ve `doctor` çalışır,
  `build` anlaşılır `RenderHata` verir.
- **Spec doğrulama:** Bilinmeyen alanlar, yan yana iki atıf parçası, boş
  `kaynakcaBasligi` ve geçersiz `tip` türü reddedilir; UTF-8 olmayan spec
  anlaşılır hata verir.
- **Spec hata mesajları:** Satır/sütun yerine `ogeler[i].parcalar[j]` yolu
  kullanılır.

### Eklenenler

- `tests/test_cli.py` (stil-kur durumları, UTF-8 olmayan spec).
- Kenar durum testleri: atıfla başlayan/sadece atıflı paragraf, eksik
  `custom.xml`, pid çakışması, font öznitelik düzeltmesi, yanlış locale.
- README'de durum/çıkış kodu tablosu.
- `CHANGELOG.md`.

### Test

- 42 çevrimdışı birim testi; Python 3.10.22 + citeproc-py 0.12.3 ve
  Python 3.14.10 + citeproc-py 0.13.2 üzerinde geçti.
- Canlı uçtan uca: 3 dipnot + kaynakça; sadece atıflı ve atıfla başlayan
  paragraflar, boş paragraf, `--force` davranışı, `validate: PASS`.
- GitHub Actions: Python 3.10 / 3.12 / 3.13.

## 0.1.0 — 2026-12-26

- İlk taşınabilir sürüm: `isnad-atif` CLI (`doctor`, `build`, `refresh`,
  `validate`, `stil-kur`), gömülü İSNAD CSL + `tr-TR` locale, WordCraft iki
  fazlı üretim, `ZOTERO_PREF_*`, Zotero refresh, alan doğrulaması, 24 test.
