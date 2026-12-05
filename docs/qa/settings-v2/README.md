# Evudo — Ayarlar V2 doğrulaması

Başlangıç: güncel GitHub `main`, `d79544f9401aa304c52e0dbf550e3453ab854c25`, **1.13.0 / PWA v21**. Yeni dal: `feat/evudo-settings-v2`. Hedef: **1.14.0 / v22**. Çalışma yeni bir bulut klonunda yapıldı; önceki çalışma klasörleri kaynak alınmadı.

## Onaylanan tasarım

**Soft Sliders A:** verilen tek path ve üç gerçek SVG circle, viewBox 24×24, stroke 1.8, round uç/birleşimler aynen kullanıldı. Yalnız başlıktaki Ayarlar SVG’si 30 px. Butonun mevcut 40 px yerleşim yuvası korunuyor: 35,75 px görünür alan ve iki yanda 2,125 px margin; saydam pseudo-element 44 px gerçek hedefi koruyor. Önceki butonun merkezi ve 44 px hedef konumu değişmedi. Native dokunmalar görünür kutunun dört kenarının 3,5 px dışından da pencereyi açtı.

| Bileşen | Ölçülen / doğrulanan |
|---|---|
| Görünür buton | 35,75 × 35,75 CSS px |
| SVG | 30 × 30 px; stroke 1,8; renk #50765B |
| Gerçek hit alanı | 44 × 44 px |
| Köşe yarıçapı | 10 px |
| Logo | 132 × 35,75 px; SVG kaynağı değişmedi |
| Logo ve buton üst/alt Y, safe-area 0 | 8,125 / 43,875 px; ortak merkez 26 px |
| Marka / hafta / toplam başlık | 52 / 52 / 108 px, aynı |
| Normal / hover / basılı | şeffaf / #EDF2E9 / #DDE4D9 |
| Geçiş | yalnız background-color, 120 ms; reduced-motion’da 0 ms |
| Ayarlar başlığı | 16 px / 600 |
| Bölüm başlıkları | 13 px / 500, simgesiz |
| Seçenek yazısı | 14 px / 400 |
| Sol simge / bilgi yön oku | 18 / 16 px |
| Satır | minimum 44 px |
| Yatay pencere dolgusu / simge aralığı | 18 / 10 px |
| Bölümler arası boşluk | 16 px; ortasında tek ince ayırıcı |
| Sürüm / üst köşeler | 12 px / 18 px |

Hover yalnız `(hover:hover) and (pointer:fine)` cihazlarda çalışır. Fare hover/down/up ve gerçek touch bırakma/kapatma sonrasında renkler ölçüldü; dokunmada hover takılı kalmıyor. Klavye Tab odağı görünür; normal dokunma sonrası gereksiz outline yok. Ölçek/dönme/hareket animasyonu eklenmedi.

Yardım sorularının native mavi tap vurgusu yalnız Ayarlar içinde kapatıldı; basılı soru zemini de #EDF2E9 kullanır. Klavye focus-visible göstergesi korunur. Görsel incelemedeki bu son palet düzenlemesinden sonra yeni Ayarlar, bilgi ekranları, smoke ve gerçek sürüm geçişi testleri tekrar geçti.

**C — Yalın Liste:** iki bölüm “Veriler ve güncelleme” ve “Yardım ve bilgi”. Doğrudan yedekleme/geri yükleme/güncelleme eylemlerinde sağ ok yok; dört bilgi ekranında var. Her seçeneğin bir sol işlev simgesi var. Satır ayraçları, bölüm simgeleri ve sürüm bilgi simgesi kaldırıldı. En altta APP_VERSION kaynağından `Evudo · 1.14.0` gösteriliyor. Yeni sürüm hazır olduğunda mevcut Şimdi Güncelle satırı ve bildirim korunuyor.

## İşlem ekranları ve güvenlik

- Yedek doğrudan mevcut File/Web Share veya indirme işleviyle oluşturulur. Evudo dosya adı, başlığı ve JSON biçimi aynıdır. İşlem geri bildirimi seçeneğin hemen ardından, role=status canlı bölgesinde gösterilir; dosyanın gerçekten kaydedildiği varsayılmaz. Geç tamamlanan paylaşım başka ekrandaki geri bildirimi değiştirmez.
- Geçerli dosya, aynı dialog içinde ayrı **Yedeği Geri Yükle** ekranını açar. Ana liste gizlenir. Varsayılan merge, yerel çakışmayı koruma, snapshot yeniden kontrolü, taslak koruması, tek güvenli kayıt ve iki aşamalı replace algoritmaları aynı kaldı. Yalnız başarılı işlemden sonra menüye dönülüp içe aktarma satırında bilgi verilir.
- Native select’in mevcut 16 px form yazısı korundu; gelişmiş yöntem etiketi küçük ekranlarda kesilmemesi için “Tümünü değiştir (gelişmiş)” olarak kısaltıldı. Gerçek ölçümle merge/replace etiketleri 320 px’de de sığıyor. Menü seçenekleri 14 px’tir.
- Geri/iptal/kapat; gelen dosyayı, ikinci onayı ve bekleyen okuma sırasını geçersiz kılar. Geç tamamlanan veya daha eski dosya sonucu ekranı yeniden açamaz ya da kayıt yapamaz. Gizli eski onay eylemi de kayıt oluşturmaz. Yeni dosya seçilince önceki yavaş dosya sonucu uygulanmaz.
- Güncelleme onayı ayrı işlem ekranındadır. Yedek hatırlatması, Verileri Yedekle / Daha Sonra / Güncellemeye Devam Et korunur. Geri veya kapatma onay vermez. Güncelleme/worker algoritması değiştirilmedi.
- Menüdeki durum metni ve konumu bellekte korunur; bilgi/işlem ekranından dönüşte seçeneğin kaydırma konumu ve odağı geri gelir. Pencere kapandığında ana sayfa konumu ve önceki kontrol odağı korunur.
- Güncelleme kontrolü alt ekran açıkken tamamlanırsa sonuç menüye saklanır; dönüşte eski “kontrol ediliyor” mesajı görünmez. Testte gerçek worker kontrolünün dönüşü geciktirilerek bu durum da doğrulanır; kontrol API’si ürün kodunda değiştirilmez.
- Dört bilgi ekranının metinleri ve son güncelleme tarihleri değişmedi. Hakkında’da mevcut V15 logo, onaylı açıklama, mevcut koşullu iletişim alanları ve dinamik sürüm yer alır. Tek dialog, sticky geri/başlık/kapat ve native modal odak yönetimi devam eder.

## Test sonuçları

Başlangıç `npm test`: **82/82**. Son durum: **83/83**, 0 fail / 0 skip / 0 cancel. Yeni birim testi Soft Sliders A path, circle merkez/radius, stroke ve erişilebilirlik SVG özelliklerini onaylanan geometriyle karşılaştırır; diğer simge stroke’u değişmemiştir.

**13 Chromium betiğinin tamamı başarılı (çıkış 0):**

| Betik | Sonuç / ana kapsam |
|---|---|
| browser_settings_v2.py (yeni) | 320/390/430/768/1440 × 568/667/844, 15 görünüm; tüm ölçüler, gerçek hover/press/touch kenarları, keyboard/reduced-motion; restore/replace küçük ekranları, geç dosya okuma, geri/close/iptal, yeni dosyanın kazanması, geri bildirim ve bilgi navigasyonu |
| browser_header.py | 7 genişlik × 3 yükseklik; V15, ortak sticky başlık, today/week/legacy/scroll, modal/odak/taslak, gerçek drag üst sınırı ve autoscroll |
| browser_brand.py | V2-C/V15, kaynak PNG tekrar üretimi/alpha/maskable güvenli alan, manifest/favikon, çevrimdışı; yeni menü metrikleri |
| browser_information.py | Dört ekran, 5 genişlik, FAQ/klavye/odak/scroll; doğrudan privacy/JS kapalı/depolama engelli/çevrimdışı; yeni geri dönüşte import iptali |
| browser_smoke.py | Görev/Ayarlar, güvenli yedek/merge/replace/validation/kota, tüm eski cache geçişleri; gerçek worker/erteleme/onay/taslak/multi-window |
| browser_interactions.py | Güncel main ile görev/gün pikselleri ve geometri birebir; **görev işlem penceresi pikselleri de birebir**; 450/600 ms touch/mouse hold, normal sonraki click, keyboard, reduced motion |
| browser_session_features.py | Oturum sırası/completed/CRUD/hafta/devreden/hidden/reload, karışık grup drag/kota/tek kayıt; gerçek Clipboard API ve fallback; sticky Ayarlar/bilgi/odak/scroll |
| browser_checkbox.py | 28 px yuvarlak, 44 px hedef, metin genişliği ve 0/11/22 px sınırlı ortalama, uzun/wrap/list/tarih, drag/observer |
| browser_order.py | Gerçek touch/mouse sıralama, sınır/iptal/kota/klavye, 16 px girişler, JSON/çevrimdışı |
| browser_multiline.py | İki form, çok satır/Liste, Kaydet/İptal/dışarı/yaşam döngüsü kayıt, IME/selection/Undo/Redo, taslak/kota, JSON |
| browser_post14.py | Tamamlama/metin/menü ayrımı, yaşam döngüsü ve caret/Liste/Türkçe harf regresyonları |
| browser_empty_bullets.py | Boş madde Backspace/Enter/Liste, eski kayıt/son boşluk, taslak/JSON/çevrimdışı |
| browser_evudo_transition.py | Gerçek yayımlanmış v20 ve **v21 → v22**; onaylı etkinleştirme, eski yedek ve bayt düzeyinde veri koruması |

### Gerçek sürüm geçişi

`d79544f9401aa304c52e0dbf550e3453ab854c25` yayımlanmış 1.13.0/v21 ve eski 1.12.0/v20 ayrı origin’lerde gerçek worker’larla kuruldu. Geçmiş/gelecek, tamamlanmış ve manuel C/B/A sıralı, son boş maddeli sentetik görevler ve başka bir localStorage anahtarı oluşturuldu. Aynı URL’de v22’ye geçişte:

1. Waiting ve yedek uyarısı görüldü; yalnız yedek indirme etkinleştirmedi.
2. Daha Sonra eski uygulamada bıraktı; yeniden kontrolle devam edildi.
3. Başka açık pencere gerçek worker tarafından engellendi; kapatılınca açık onayla etkinleşti.
4. Bütün localStorage anahtar/değerleri ve ham görev JSON’u bayt düzeyinde aynı kaldı. Kimlik/tarih/text/completed ve kalıcı manuel sıra korundu; normal gruplama C/A/B oldu.
5. Eski Envudo/Evudo yedeği yeni görünümde önizleme ve merge ile çoğaltmadan yüklendi. JSON formatı/sürümü/alanları aynı. Yeni Evudo indirme/paylaşım adı standardı korundu.
6. v22 cache’inde SVG ve dosya baytları güncel; çevrimdışı yeniden açılışta görevler ve logo erişilebilir.

Smoke ayrıca v1/v2/v3/v5/v7/v10/v11/v12/v13/v14/v15/v16/v17/v18/v19/v20/**v21→v22** senaryolarının hepsini geçti. Önceki commit/sürüm referansları korunup yalnız yayımlanmış v21 eklendi. Yeni Ayarlar’ın gerçek waiting worker/onay ekranı ayrıca v22→test v23 ile sınandı; burada yayımlanan `update.png` bu gerçek worker senaryosundandır. Yeni testte worker bulunabilirliği oluşturmadan yapılan ek kontrol yalnız işlem ekranı yerleşimi içindir; güncelleme tespiti/etkinleştirme kanıtı olarak kullanılmaz.

## Korunan kaynaklar ve kapsam

Ana dalla bayt düzeyinde aynı: `app.js`, `storage.js`, `backup.js`, `drafts.js`, `task-order.js`, `drag-order.js`, `dates.js`, `updates.js`, `information.js`, `privacy.html`, `public-config.js`, `index.html`, manifest, package.json, V2-C/V15 ve dört PWA/Apple PNG. Ayarlar haricindeki task/menü/header/logo/week/policy CSS kuralları aynıdır. Dışarıdaki native görev işlem penceresi ayrıca piksel testiyle karşılaştırıldı.

V2-C SHA-256: `db1b65580ee9edc186977a4323693b86db8755fe57bcf1a536ccfd7b3c9d6f88`

V15 SHA-256: `caded3cdca53e165bd830b61ad32cdcac8602c78943f677479167b24e0c59c03`

`settings.js` içindeki preview/snapshot/restore onay ve güvenli commit kodu, yalnız başarı sonrası görünüm/geri bildirim satırı dışında eski kodla birebir karşılaştırıldı. File/Blob/paylaşım/indirme payload algoritması da yalnız geri bildirim callback’i dışında aynı. Yeni kalıcı ayar, alan veya depolama anahtarı yok; menu/screen/feedback durumu yalnız çalışma belleğindedir. README’de yalnız sürüm satırı güncellendi; diğer eski QA kayıtları/tarihsel kaynaklar değiştirilmedi.

Ürün farkı: `icons.js`, `settings.js`, ilgili `styles.css`, `version.js`, `sw.js` ve README sürüm satırı. Testler yeni ölçü/iki bölüm/ayrı import ekranı ve geriyle iptal davranışına uyarlanıp güçlendirildi. Görev ve diğer işlev testleri atlanmadı veya etkisizleştirilmedi. Eski Ayarlar’ın birebir piksel eşitliği artık yeni onaylı tasarım metrikleriyle denetlenir; değişmemesi gereken görev/gün/görev menüsü karşılaştırması katıdır, yeni maske/tolerans eklenmedi.

## Güvenlik ve sınırlamalar

Diff tehlikeli DOM, sır/kimlik bilgisi, yeni fetch/API/veri aktarımı, yıkıcı storage ve yeni izin açısından incelendi; böyle bir ekleme yok. Güvenli DOM/textContent kullanılıyor. Yeni çalışma zamanı/npm bağımlılığı, harici servis/font/simge/animasyon/analitik eklenmedi. Commit mevcut GitHub noreply kimliğiyle oluşturulur; gerçek e-posta yazılmaz. `git diff --check` temiz. Bu bağımsız bir penetrasyon testi değildir; gerçek telefon kayıtlarına erişilmedi.

Son durumda başarısız kalan test yok. Geliştirme sırasında eski v21/UI beklentileri yeni sözleşmeye uyarlandı. Yeni testteki reduced-motion computed style varsayımı ve File.text test dublörünün Playwright tarafından yanlışlıkla çağrılması gibi test kurulum sorunları düzeltildi; bunlar ürün güvenlik mekanizması değiştirilerek giderilmedi. Eski önizlemeyi info geçişinde koruma beklentisi, bu görevde açıkça istenen **geriyle iptal** davranışına çevrildi.

WebKit browser binary’si ortamda kurulu değildi; WebKit çalıştırılmadı. Fiziksel iPhone/Safari, gerçek iOS standalone/ekran klavyesi/VoiceOver ve OS paylaşım penceresi test edilmedi. Chromium touch ve klavye/viewport simülasyonları fiziksel cihaz testi değildir. Mevcut header safe-area testi 28 px test CSS’i simülasyonudur; gerçek cihaz env() testi olarak sunulmaz. Ekran okuyucu için role=status ve klavye/odak semantiği denetlendi; gerçek yardımcı teknoloji testinin yerine geçmez.

## Gerçek uygulama görüntüleri

Yalnız sentetik test görevleri; tarayıcı çıktıları düzenlenmedi. Renk/hover/press görüntüleri gerçek fare olaylarıyla; alt ekranlar mevcut uygulama kontrolleriyle açıldı. Güncelleme görüntüsü gerçek waiting worker senaryosundan alındı.

- Buton: [önce](button-before.png), [normal](button-normal.png), [hover](button-hover.png), [basılı](button-pressed.png)
- [Ana başlık ve görev ekranı](header.png)
- [Ayarlar ana menü](menu.png)
- [Geri yükleme önizlemesi](restore.png)
- [Gelişmiş değiştirme](replace.png), [ikinci onay](replace-confirm.png)
- [Gerçek güncelleme onayı](update.png)
- [Yardım](help.png), [Gizlilik ve Veri Güvenliği](privacy.png), [Kullanım Koşulları](terms.png), [Hakkında ve İletişim](about.png)

PR inceleme ve kullanıcı onayı içindir. Main’e doğrudan gönderim, PR birleştirme veya GitHub Pages yayını yapılmadı.
