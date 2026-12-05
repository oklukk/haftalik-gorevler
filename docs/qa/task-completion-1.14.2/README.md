# Evudo 1.14.2 — görev tamamlama doğrulaması

Başlangıç: güncel `main` `f2182b06d1b11a9aea13826604a20abbcb8532e6` (1.14.1 / PWA v23).
Hedef: 1.14.2 / PWA v24. Dal: `fix/restore-task-completion-interaction`.

## Değişiklik

Metin ve yuvarlak tek şeffaf, `aria-pressed` durumlu native tamamlama butonunda birleşti. Üç nokta bağımsız; düzenleme mevcut menüden açılır. Devreden görevler aynı kontrolü ve mevcut kayıtları kullanır. Simge 22×22 px ve ilk satıra sabittir. Simgeye özel ResizeObserver, dinamik ofset ve temizleme kodu kaldırıldı; başlık ölçüm gözlemcisi korundu. Sürükleme algoritmasında yalnızca yeni butona odak seçicisi uyarlandı. Yardımda yalnızca istenen yanıt değişti.

Geometri referansı `1472d2443216539fa25bec0b3d3557dd3c484a33` kaynak CSS'i: 22 px simge, ilk satır merkezi. Önce/sonra karşılaştırması ise güncel main ile yapıldı.

## Ölçümler

| Özellik | Önce | Sonra |
|---|---:|---:|
| Simge kutusu | 28×28 px | 22×22 px |
| Dikey kayma | 0–22 px | 0 px, ilk satır |
| Tamamlama hedefi | Ayrı 44×44 px buton | Metin ve simge boyunca, en az 46 px yükseklik |
| Metin / satır yüksekliği | 14 / 22 px | 14 / 22 px |
| Görev satırı CSS minimumu | 48 px | 48 px |
| Marka / navigasyon / ortak başlık | 52 / 52 / 108 px | 52 / 52 / 108 px |

| Ekran | Metin başlangıcı X: önce / sonra | Kullanılabilir genişlik: önce / sonra |
|---|---|---|
| 320 px | 53 / 53 px | 202 / 202 px |
| 390 px | 53 / 53 px | 272 / 272 px |
| 768 px | 111 / 111 px | 534 / 534 px |

320/360/375/390/412/768 px'de aynı metin başlangıcı, kullanılabilir genişlik, satır sarılması, satır yüksekliği ve üç nokta koordinatları doğrulandı. 1/2/3/4/10/20 satırlı, otomatik sarılan, maddeli, tamamlanan ve tarihli devreden görevlerde simge merkezi ilk satır merkezinden **0 px** uzaktadır. 1 satırlı örnek satırın ölçülen yüksekliği kenarlık dahil önce/sonra 49 px'dir; CSS minimumu 48 px kalmıştır.

## Otomatik kontroller

- Başlangıç `npm test`: 85/85; son `npm test`: 86/86, atlanan test yok.
- Chromium: `browser_checkbox.py`, `browser_post14.py`, `browser_interactions.py`, `browser_session_features.py`, `browser_header.py`, `browser_order.py`, `browser_multiline.py`, `browser_empty_bullets.py`, `browser_information.py`, `browser_settings_v2.py`, `browser_smoke.py`, `browser_evudo_transition.py`.
- Fare, gerçek CDP touch olayları, kısa dokunma, metin/simge ile geri alma, Enter/Space, tek görev yazımı; 450/600 ms hareketsiz uzun basma, sentetik tıklama bastırma, sonraki geçerli dokunma, kaydırma, iptal ve sürükleme.
- Oturum sırası, sayaç/ilerleme, grup sınırları, değişken yükseklikte sürükleme, klavye sıralaması, devreden görevlerde geri alma, açık formun otomatik kaydı, kota hatası/taslak kurtarma, liste/IME/undo ve JSON yedekleri.
- Smoke güncelleme testi gerçek navigasyonu ve test sürümü 1.14.3/v25'in görünmesini bekler; bu test örneğidir, teslim sürümü 1.14.2/v24'tür. Önceki eski-footer beklemesinden doğan test zamanlaması hatası böyle giderildi; ürün güncelleme kodu değiştirilmedi.
- Beklenen simge farkı hariç görev/gün pikselleri, satır geometrisi ve görev işlem penceresi piksel karşılaştırmaları korunur. Yeni simge geometri testinde ayrıca ölçülür; genel tolerans eklenmedi.
- Gerçek service worker: yayınlanmış 1.14.1/v23 → 1.14.2/v24; ayrıca v20/v21/v22 geçişleri. Bekleme, yedekleme hatırlatması, yalnız yedeklemenin etkinleştirmemesi, erteleme, çoklu pencere engeli ve açık kullanıcı onayı doğrulandı. Geçişte bütün localStorage değerleri ve görev JSON'u birebir aynı kaldı. Tamamlanma, kimlik, tarih, metin ve manuel sıra korundu. V16 önbellekte ve uygulama çevrimdışı kullanılabilir.

## Korunan alanlar ve inceleme

`storage.js`, `backup.js`, `drafts.js`, `bullet-list.js`, `task-order.js`, `settings.js`, `updates.js`, `icons.js`, `index.html`, `manifest.webmanifest`, `public-config.js`, `privacy.html`, V16 SVG, V2-C SVG ve tüm PWA PNG'leri main ile byte düzeyinde aynı. Gizlilik/kullanım koşulları/tarih metinleri değişmedi. CSS değişikliği görev tamamlama yerleşimiyle sınırlı. Yeni bağımlılık, ağ isteği, izin, tehlikeli HTML işlemi, kullanıcı verisi veya gizli bilgi eklenmedi. Depolama ve yedek biçimleri aynı.

## Ekran görüntüleri

Gerçek uygulama, Chromium mobil görünüm; yalnızca sentetik görevler. Görüntülere sonradan tasarım/çizim eklenmedi.

| Genişlik | Önce (1.14.1) | Sonra (1.14.2) |
|---|---|---|
| 320 px | [Önce](before-320.png) | [Sonra](after-320.png) |
| 390 px | [Önce](before-390.png) | [Sonra](after-390.png) |
| 768 px | [Önce](before-768.png) | [Sonra](after-768.png) |

![390 px yeni görünüm](after-390.png)

## Sınırlar

Fiziksel iPhone/Safari ve WebKit testi yapılmadı. Chromium touch emülasyonu fiziksel cihaz testi değildir. Başlık testindeki safe-area kontrolü 28 px test CSS'iyle geometri simülasyonudur; gerçek iPhone env() ölçümü değildir. Canlı yayına müdahale edilmedi.
