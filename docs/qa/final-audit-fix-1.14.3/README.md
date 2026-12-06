# Evudo 1.14.3 / PWA v25 — EV-01, EV-02 ve EV-04 doğrulaması

Denetim tarihi: **6 Aralık 2026**. Başlangıç: güncel GitHub `main`, `c1d0c3d79120b54f5dcd8abc1e40ed5b1ebe729d` (1.14.2/v24). Çalışma dalı: `fix/final-audit-data-integrity`. Bu belge tarihsel QA kayıtlarını değiştirmez.

## Kapsam ve uygulama

### EV-01 — Güncel kayıttan kilitli yazma

Bütün görev yazıcıları aynı `task-store.js` API'sine alınmıştır: yeni görev, metin, tamamlama, tarih, silme, manuel sıra, JSON birleştirme/değiştirme, otomatik kayıt ve kurtarma. Tek origin/depo anahtarı için exclusive Web Lock altında güncel kayıt okunur; değişiklik yoksa görev anahtarına yazılmaz. Eski bellek dizisi yeni kaydın üzerine doğrudan basılmaz.

Gerçek iki-renderer testinde yalnız Web Lock kullanımı, gecikmiş bir localStorage önbelleği nedeniyle aynı gruba eklenen görevi korumaya yetmedi. Bu nedenle IndexedDB'de içeriksiz bütünlük bilgisi tutulur: `evudo-write-guard-v1`, `heads` içinde son ham görev kaydının SHA-256 özeti; `receipts` içinde kapanış teslimlerinin rastgele belirteçleri. Görevler IndexedDB'ye taşınmaz veya çoğaltılmaz. Okuma özete uymuyorsa yazma bekletilir/engellenir; destek veya güncellik doğrulaması yoksa güvensiz fallback yoktur. Taslağı kopyalama ve mevcut görevleri yedekleme yolu açıktır.

Politika: farklı kayıtlar korunur; aynı kaydın bağımsız metin/tarih/tamamlama alanları birleşir. Farklı metin/tarih çakışması, değişmiş kaydın silinmesi, değişmiş grubun sıralanması ve eskimiş geri yükleme önizlemesi reddedilir. Form metni korunur. Tamamlama, istenen boolean değerdir; aynı niyetler çift toggle oluşturmaz. Silinen kayıt eski düzenleme veya tamamlama ile yeniden yaratılmaz. Değiştirme, güncel önizleme ve iki onayı korur; pencere kapandıysa kuyruktaki geri yükleme iptal edilir.

Asenkron kayıt öncesinde mevcut sessionStorage taslağı eşzamanlı korunur. Arka plana geçiş/kapanışta ayrıca `haftalik-gorevler:pending:v1:${basePath}:${UUID}` altında aynı taslak biçimiyle yerel teslim günlüğü yazılır. Sonraki açılışta işlem aynı güvenli kayıt yolundan tamamlanır. Tamamlanmış/silinmiş işlemin eski teslim günlüğü makbuz nedeniyle otomatik tekrar uygulanmaz. Belirsiz veya çakışan sonuç mevcut kurtarma formunda incelemeye bırakılır. Başarılı kayıt ve açık iptal günlükleri temizler. Sekme yeniden yüklenmesinde mevcut sekme taslağının inceleme davranışı korunur.

### EV-02 — Aynı metin sınırı

`storage.js` içindeki tek sabit, form/yazıcı ve mevcut yedek doğrulamasınca paylaşılır: **20.000 JavaScript UTF-16 kod birimi** (`string.length`). 19.999 ve 20.000 geçerlidir. 20.001 ve üzerinde mevcut hata alanı `Görev metni 20.000 karakteri aşamaz.` gösterir. Metin kesilmez, kaydedilmez; geçerli uzunluğa inince hata kalkar. Normal kullanımda sayaç/açıklama eklenmez. Eski uzun görevler topluca değiştirilmez; metin dışındaki işlemler mevcut metni korur.

### EV-04 — Güncel README

Sürüm, geniş tamamlama düğmesi, menüden düzenleme/kopyalama, çok satırlı Kaydet/İptal, Enter/Liste, sticky ortak başlık, oturum sırası, gerçek textarea ölçüleri, Soft Sliders A ve güncel test/piksel karşılaştırma yöntemi düzeltildi. Yeni kayıt güvenliği ve teknik sınırlar kayda geçirildi. Tarihsel QA belgeleri yeniden yazılmadı.

## Test ortamı ve yöntem

Node.js **v24.22.1**, Chromium **156.0.8078.79**, Python Playwright; geçici yerel sunucu, ayrı geçici profiller ve yalnız sentetik görevler. Chromium testlerinde dokunma/fare/klavye etkileşimleri, gerçek Web Locks, aynı origin/profilde iki sayfa ve gerçek service worker kullanılır. VM dublörleri ayrıca birim düzeyinde hata/kota/iptal senaryolarını kapsar.

Başlangıç `npm test`: **86/86** başarılı. Son paket: **101/101** başarılı, başarısız/atlanan yok. Orijinal 86 kontrol korunmuştur; Promise tamamlanmasını bekleyecek biçimde uyarlanmıştır. 15 yeni birim regresyonu eklenmiştir.

Tarayıcı testleri, asenkron yazımların tamamlanmasını native Web Lock bariyeri ve bir frame ile bekler; veri/sıra/yazma sayısı beklentileri gevşetilmez. Eski fixture'ların doğrudan kalıcı görev yazdığı kurulumlar da bütünlük başlığıyla tutarlı fixture API'sini kullanır. Gerçek kullanıcı yolları ayrı native olaylarla doğrulanır.

## Test sonuçları

**Sonuç: 13 mevcut + 1 yeni Chromium betiği başarılıdır.** İlk başarısız denemeler ve tekrar nedenleri aşağıda ayrıca açıklanmıştır.

| Betik | Sonuç |
|---|---|
| `browser_data_integrity.py` | Başarılı |
| `browser_brand.py` | Başarılı |
| `browser_checkbox.py` | Başarılı |
| `browser_empty_bullets.py` | Başarılı |
| `browser_evudo_transition.py` | Başarılı |
| `browser_header.py` | Başarılı |
| `browser_information.py` | Başarılı |
| `browser_interactions.py` | Başarılı (asenkron bariyer sonrası tekrar) |
| `browser_multiline.py` | Başarılı |
| `browser_order.py` | Başarılı |
| `browser_post14.py` | Başarılı |
| `browser_session_features.py` | Başarılı |
| `browser_settings_v2.py` | Başarılı |
| `browser_smoke.py` | Başarılı |

### Gerçek çoklu sekme kabul senaryoları

- A'nın eklediği görev B'nin tamamlamasıyla kaybolmaz; A'nın tamamlaması B'nin yeni göreviyle geri alınmaz.
- Gerçek kilit sahibinin arkasına iki eşzamanlı yeni kayıt alınır: iki kimlik de korunur, her sekme bir görev yazımı yapar.
- Silinen görevin diğer sekmedeki düzenlemesi reddedilir; açık taslak korunur.
- Aynı metin/tarih/silme çakışmaları reddedilir; bağımsız tarih ve metin değişiklikleri birleşir. Dış taşıma/silme formu düşürmez.
- Kilit kuyruğunda sıralama başka günün yeni kaydını korur; aynı grubun snapshot'ı değişmişse reddedilir.
- Birleştirme ve gelişmiş değiştirme, onay sonrası kilit kuyruğunda değişen güncel kayıtları ezmez; ikinci onay sıfırlanır.
- Kuyruktaki geri yüklemeyi geri kontrolüyle kapatmak görev yazmaz. Metaveri hazırlanırken kapanma ayrıca birim testinde son yazma kontrolüyle doğrulanır.
- Kilit zaman aşımı, kilit sahibinin kapanması, bekleyen kaydın iptali/yenilenmesi, kota ve bozuk harici veri güvenle ele alınır.
- Web Locks veya IndexedDB yokluğunda görev yazılmaz; taslak korunur ve yedekleme çalışır.
- Gerçek `page.close()` sırasında tamamlanamayan form bir sonraki açılışta bir kez tamamlanır. Daha sonra silinen görevin eski teslim günlüğü geri getirildiğinde otomatik yeniden oluşturulmaz; inceleme/iptal yolu korunur.
- 19.999/20.000 sessizce geçerli, 20.001 kayıt dışıdır. Yeni/düzenleme/otomatik kayıt/yeniden yükleme-kurtarma ve tam 20.000 karakter yedek turu kapsanır.

### PWA, görünüm ve korunmuş alanlar

`browser_evudo_transition.py`, tarihsel geçişlere ek olarak **gerçek 1.14.2/v24 → 1.14.3/v25** geçişini çalıştırır: worker bekleme, erteleme, yedek hatırlatması, yalnız yedeklemenin etkinleştirmemesi, çoklu pencere engeli ve açık onay. Görev anahtarının ham değeri, kimlik/tarih/metin/tamamlama ve dizi sırası değişmez; eski Envudo/Evudo JSON biçimi ve çevrimdışı açılış korunur. Smoke testi yeni modüller dahil kabuk önbelleğini, başarısız/yarım kurulumları, yanlış onaysız yenileme olmamasını ve çevrimdışı görev işlemlerini doğrular.

320, 390, 768 ve 1440 px dahil mevcut betiklerin genişlik/yükseklik matrisleri kullanılır. Gün/görevler ve görev menüsü, güncel 1.14.2 main ile **maskesiz piksel eşitliği** üzerinden karşılaştırılır; onay yuvarlağı da karşılaştırmaya dahildir. Başlık/Ayarlar ölçüleri ayrıca korunur. Sürüm metninin doğal güncellemesi dışında tasarım değişikliği yoktur.

17 dosya başlangıç main ile bayt düzeyinde aynıdır: `styles.css`, `icons.js`, V16 SVG, V2-C SVG, dört PWA/Apple PNG, `manifest.webmanifest`, `index.html`, `information.js`, `privacy.html`, `public-config.js`, `task-order.js`, `drafts.js`, `bullet-list.js`, `package.json`.

V16 SHA-256: `e91881b7d10398f732d2d259ab26ad8652adba78081233439e696bf883451ba3`.

## Başarısız ilk denemeler ve düzeltmeleri

- İlk async uyarlamada eski testler işlemin bitmesini beklemeden kayıt/odak okuyordu. Veri ve görsel beklentiler korunarak native bariyerler eklendi; kontroller atlanmadı.
- Kilit tek başınayken gecikmiş localStorage önbelleğiyle görev kaybı gerçek iki sayfada tekrar üretildi. Kalıcı özet kontrolü eklendi; aynı kuyruk/sıralama senaryoları tekrar çalıştırıldı.
- Native sekme kapatmada async kayıt bitmeden sayfa yok oluyordu. Yerel teslim günlüğü ve tekrar uygulama makbuzu eklendi. Kota, çakışma, açık iptal, tekrar yükleme ve gerçek kapanış regresyonları korundu.
- Ara bir smoke koşusunda kaynak dosyalar test sürerken değiştiği için cache/ROOT bayt karşılaştırması başarısızdı. Bu koşu başarı sayılmadı; değişmeyen son kaynakla tekrar başarılı oldu.
- Son toplu koşuda bir odak assertion'ı async tamamlama bitmeden okunuyordu. Kilit bariyeri eklenerek aynı `outlineStyle === 'none'` beklentisiyle yeniden çalıştırıldı; klavye odağı beklentisi de korunmuştur.

## Güvenlik ve doğrulama sınırları

- Yeni ağ API'si, dış servis, bağımlılık, analitik, izin veya CI yoktur. Yeni üretim satırları sır/desen, tehlikeli DOM, ağ API'si ve `localStorage.clear()` yönünden sınırlı regex ve elle diff incelemesinden geçirilmiştir; bu bir tam güvenlik taraması iddiası değildir.
- Güvenli kayıt Web Locks, IndexedDB ve güvenli bağlam desteği ister; kullanılmıyorsa yazma bilinçli engellenir. Bekleme 5 saniyede güvenli hata verir. Kaynak/cihaz çökmesinin bütün aşamalarında dağıtık atomik depolama garantisi verilmez: özet hazırlanıp görev yazılamadan kesilme halinde tam sonuç özeti eşleşen kapanış teslimi tamamlanabilir; doğrulanamayan durumda yazma durur, mevcut görevler yedeklenebilir. Site verisi/metaveri kendiliğinden temizlenmez.
- Bu garanti ortak kilide uyan güncel uygulama yazarlarını kapsar. Eski uygulama kodu veya aynı-origin başka sayfanın doğrudan localStorage değiştirmesi engellenemez; özet uyuşmazlığı güvensiz yazıma izin vermez.
- Ani OS sonlandırmasında yaşam döngüsü olayları garanti edilmez. Mevcut sessionStorage taslağı, yerel kapanış günlüğü ve tarayıcı kotası da sınırsız garanti değildir. Mevcut 200.000 kod birimi taslak / 500.000 karakter günlük sınırları korunur; aşırı büyük taslak formda kesilmez fakat kalıcılık garanti edilemez.
- **Doğrulanan kalan toplam yedek sınırı:** 20.001 küçük görev veya 90×20.000 üç baytlı Unicode karakter içeren görev yerel depoya sığabilir, ancak mevcut 20.000 görev / 5 MiB UTF-8 yedek sınırını aşar. Yeni toplam kayıt sınırı veya yeni yedek biçimi eklenmemiştir; EV-02 tek görev sınırı bu toplam sınırları gidermiş sayılmaz.
- WebKit çalıştırılabilir dosyası ortamda yoktur; WebKit ve fiziksel iPhone/Safari testi yapılmadı. Chromium mobil emülasyonu fiziksel cihaz testi olarak sunulmaz.
- **EV-03** renk kontrastı kullanıcı kararıyla bilinen sınırlamadır; `#73816D`, `#92A28C`, `#66845D` değişmedi, tam WCAG AA iddiası yoktur. **EV-05** Git geçmişi/kimlikleri yeniden yazılmadı; yeni commit noreply kullanır. **EV-06** tam DOM yenileme ve liste mimarisi korunur.

## Dosyalar ve teslim

Üretim: `app.js`, `task-store.js` (yeni), `write-guard.js` (yeni), `storage.js`, `backup.js`, `settings.js`, `updates.js`, `drag-order.js`, `sw.js`, `version.js`. Belgeler: kök `README.md`, bu yeni QA kaydı. Testler: yeni `task-store.test.js`, `browser_data_integrity.py`; mevcut `core.test.js`, `interaction.test.js`, `updates.test.js` ve 13 Chromium betiğinin async/sürüm/fixture beklentileri. Geçerli davranış kontrolleri korunmuştur.

Görev modeli ve ana anahtar, JSON formatı/sürümü, marka dosyaları, renkler ve tasarım değişmez. GitHub Pages ayarı, depo ayarı, Git tarihi, release veya canlı yayın değiştirilmez. PR inceleme içindir; birleştirme kullanıcı onayı gerektirir.
