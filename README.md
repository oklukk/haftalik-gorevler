# Evudo

Güncel sürüm: **1.14.3 / PWA v25**. Tipografik logo: **Evudo V16**; bağımsız simge, favicon ve PWA ikonları: **V2-C**.

Haftalık görevlerinizi kolayca ekleyin, tamamlayın ve kişisel alanınıza saygı duyan, bildirimlerle sizi bölmeyen bir uygulamada tek ekranda takip edin.

Türkçe, mobil öncelikli, statik bir PWA. HTML, CSS ve JavaScript kullanır; çalışma zamanı npm bağımlılığı, hesap, bildirim, reklam, analitik veya cihazlar arası senkronizasyon yoktur. Görevler cihazda kalır; ilk açılış listesi boştur.

## Kullanım

- Hafta pazartesi–pazar hesaplanır. Oklarla geçmiş/gelecek haftalara geçilebilir ve görev eklenebilir. Günler birbirinden bağımsız açılır/kapanır. Mevcut haftaya ilk girişte önceki günler kapalı, bugün ve sonraki günler açıktır; diğer haftalar açık başlar.
- **Görev ekle** aynı yerde çok satırlı bir metin kutusu açar. **Kaydet** kaydeder; **İptal** veya fiziksel klavyede Escape taslağı iptal eder. Form dışına çıkmak uygun taslağı otomatik kaydeder. Boş yeni görev oluşturulmaz; boş düzenleme eski metnin üzerine yazılmaz.
- **Enter/Tamam kaydetmez:** normal satırda yeni satır açar. **• Liste** bulunduğunuz satırı maddelendirir. Dolu maddede Enter yeni madde açar; boş maddede Enter, silme tuşu veya Liste işareti kaldırır, satır ve imleç konumu korunur. Liste tekrar açılabilir. İşaretler düz metindir; Türkçe ilk harf desteği kullanıcı metnini veya yapıştırmayı topluca dönüştürmez.
- Görev **metnine veya yuvarlağa** dokunmak aynı geniş düğmeden tamamlamayı değiştirir; tekrar dokunmak geri alır. Klavyede Enter/Space aynı kontrolü çalıştırır. `aria-pressed`, sayaç ve bugünün ilerlemesi başarılı kaydın hemen ardından güncellenir.
- Sağdaki üç nokta tamamlamadan bağımsızdır: **Görevi Düzenle**, **Görevi Kopyala**, **Tarihini Değiştir**, **Görevi Sil**. Düzenleme aynı satırdaki forma geçer; tarih değiştirme tek kaydı günceller; silme açık onay ister. Kopyalama yalnız metni, satırları ve anlamlı madde boşluklarını kopyalar; hata durumunda elle kopyalama alanı sunar.
- Açılışta bugün görünür. **Bugüne Dön**, bugün kapalı/ekran dışında veya başka hafta seçiliyken gösterilir; bugünü açıp ortak başlığın altına kaydırır. Normal görev işlemleri ve gün açma/kapama bugüne otomatik sıçratmaz. Eski `#gun/YYYY-AA-GG` bağlantıları ilgili haftayı/günü açar.
- **Devreden Görevler** geçmiş tarihlerdeki tamamlanmamışları en eskiden yeniye gösterir. Kopya kayıt veya tarih taşıma yapılmaz. Az önce tamamlananlar aynı görünümde geri alınabilmek için geçici tutulur; aktif sayaç yalnız tamamlanmamışları sayar. Geçmiş tamamlananlar kendi tarihlerinde kalır; ayrı toplu tamamlananlar ekranı yoktur.

## Görev sırası ve sürükleme

İlk açılış/uygulamaya dönüşte tamamlanmamışlar üstte, tamamlananlar altta; her grubun kalıcı manuel sırası korunur. **Görev tamamlandığında veya geri alındığında açık oturumdaki yeri değişmez.** Yeni görev, düzenleme, silme, tarih taşıma, gün/hafta gezinmesi ve Ayarlar bu görsel sırayı sıfırlamaz. Arka plana geçişte/yeniden açılışta normal gruplama uygulanır. Görsel sıra yalnız çalışma belleğindedir; yeni depolama alanı yoktur.

Yaklaşık **400 ms** basılı tutup sürükleme veya **Alt + Yukarı/Aşağı**, yalnız aynı gün ve aynı tamamlanma grubunu sıralar. Görev parmağı/fareyi takip eder; diğer satırlar geçici yer açar; hedef çizgisi ve kalıcı tutamaç yoktur. Üç nokta, devredenler ve açık form sürükleme başlatmaz. Eşik aşıldığında hareketsiz bırakma da tamamlamaz. Kaydırma, pointer iptali, Escape veya odak kaybı güvenle iptal eder. Başarılı ve gerçekten değişen sıra bir kez kaydedilir; hata/çatışmada önceki kalıcı sıra korunur.

## Görünüm ve ölçüler

V16 başlık logosu 132×35,75 px. Logo/Ayarlar ve hafta navigasyonu **birlikte sticky** kalır: 52 + 52 + 4 = 108 px; iPhone üst güvenli alanı ayrıca bir kez eklenir. Logo kaydırmada kaybolmaz. Başlık ve metin kutusu kaydırmaları gerçek ölçülen başlık yüksekliğini kullanır.

**Soft Sliders A Ayarlar** simgesi 30×30 px; şeffaf görünür buton 35,75×35,75 px, gerçek dokunma alanı 44×44 px. Hover yalnız destekli cihazda; basılma zemini geçicidir. Ayarlar V2 aynı bottom sheet içinde iki yalın bölümdür: Veriler ve güncelleme / Yardım ve bilgi. Geri/kapat çubuğu sabittir; sürüm en altta değişkenden alınır. Yardım, gizlilik, koşullar ve hakkında içerikleri aynı panelde; gizlilik ayrıca `./privacy.html` adresindedir.

Görev metni 14 px / 22 px satır yüksekliği; yuvarlak 22×22 px ve **ilk satıra sabit hizalıdır**. Satır CSS minimumu 48 px; üç nokta 44 px genişliktedir. Uzun görev yuvarlağı aşağı ortalanmaz.

Yeni görev/düzenleme **textarea** minimumu 42 px, fontu 16 px, satır yüksekliği 22 px'tir. Dış kenarlıkla giriş kısmı yaklaşık 44 px olabilir; **Liste/İptal/Kaydet dahil bütün form 44 px değildir**. Metin kutusu otomatik büyür, yüksekliği en çok `min(220px, 35vh)` olur ve içi kaydırılabilir. Eylem hedefleri en az 44 px kalır. Hatalar mevcut alanlarda gösterilir; normalde boş alanlar gizlidir.

## Veri güvenliği ve çoklu sekme

**IndexedDB tek yetkili görev deposudur.** Model `{ id, date, text, completed }` ve dizi içindeki manuel sıra korunur. Veritabanı `evudo-tasks-v1` (schema 1), `lists` / `meta` / `receipts` tablolarıdır; anahtar uygulama yoluna göre mevcut `haftalik-gorevler:v1:${basePath}` ad alanıdır. Bu yol aynı-origin diğer kodlara karşı güvenlik sınırı/şifreleme değildir. Ayrı cihaz/profiller bağımsızdır.

İlk açılışta eski **localStorage görev anahtarı** okunur. Görevler ve `migrated` aktarım kaydı **tek atomik transaction** içinde yazılır. Kimlik, tarih, metnin anlamlı boşluk/satırları, tamamlanma ve dizi sırası değiştirilmez. Eksik anahtar ile geçerli boş dizi ayrı `legacyKind` değerleriyle kaydedilir. Bozuk JSON/model/kimlik/tarih, IDB açılış/okuma veya kota hatası boş başarı sayılmaz; görev/marker yarım bırakılmaz. İki sekme aynı anda aktarırsa IDB transaction'ları seri çalışır; ikincisi tamamlanmış marker'ı görür.

Eski localStorage kaydına **yeni uygulama hiç yazmaz ve onu otomatik silmez**. Bu ilk aktarımın güvenlik kopyasıdır; güncel görev kaynağı veya sürekli eşitlenen ayna değildir. Marker oluşunca kaynak eksik/bozuk/değişmiş olsa da otomatik yeniden aktarılmaz. Orijinal kaydın özeti yalnız eski sürüm değişikliği tespitinde kullanılır; güncel görevler için ayrı hash-head veya işlem günlüğü yoktur.

Bütün mutasyonlar `task-store.js` → `task-database.js` yolunda güncel IDB listesine uygulanır. **Liste + revision/aktarım bilgisi + gerekli form makbuzu aynı transaction'da kesinleşir.** Başarı ve taslak temizliği yalnız `transaction.oncomplete` sonrasında olur. Desteklenen motorlarda `durability: 'strict'` istenir; option desteklenmiyorsa IDB'nin varsayılan atomik transaction'ı kullanılır. LocalStorage'a güvensiz fallback yoktur. Web Locks varsa mutasyon isteklerini önden sıraya koyar; yoksa da IDB readwrite transaction'ları veri güvenliğini sağlar. Salt okunur görünüm/yedek, başka sekmenin uzun Web Lock'una takılmaz. Kilit/transaction iptali ve zaman aşımı mevcut hata alanlarında bildirilir; mevcut kayıt ve taslak korunur, yeniden deneme mümkündür.

Çakışma politikası:

- Farklı görevlere yapılan işlemler korunur. Aynı kaydın bağımsız metin/tarih/tamamlama alanları birleşir; farklı metin/tarih çakışması reddedilir, taslak kalır.
- Tamamlama istenen boolean değeri uygular; aynı niyetler çift toggle yapmaz. Değişmiş kaydı eski silme onayı silemez. Silinen kayıt eski düzenleme/tamamlama/tarih işlemiyle geri gelmez.
- Manuel sıra yalnız ilgili grubun snapshot'ı değişmediyse kaydedilir; diğer günün eklemesi korunur. Geri yükleme güncel önizlemeyi transaction içinde tekrar doğrular; değiştirme iki onayını korur, kapatılmış önizleme uygulanmaz.
- Formun kimliği ve içeriksiz işlem makbuzu, commit sonrası yanıt/kapanış temizliği kaybolduğunda görevin çoğalmasını veya silinenin eski kapanış günlüğünden otomatik geri gelmesini önler. Tam görev kopyası içeren kalıcı kurtarma günlüğü tutulmaz.

`BroadcastChannel` yalnız yerel değişiklik bildirimi taşır; diğer sekme görevleri yeniden yetkili depodan okur. Öne dönüş de güncel veriyi okur. Açık düzenleme ve taslaklar harici değişiklik yüzünden atılmaz. BroadcastChannel bulunmayan ortamlarda öne dönüş/yeniden açılış güncel veriyi getirir; yazma yine güncel IDB transaction'ındadır.

**Eski sürüm sınırı:** Normal PWA güncellemesi açık diğer pencereler için mevcut güvenlik kontrolünü ve açık onayı korur. Buna rağmen kontrol dışında kalmış/dondurulmuş eski JS, kendi localStorage kopyasına yazabilir. Yeni uygulama bunu özet/storage olayı/öne dönüş ile görünür biçimde bildirir; eski veriyi yeniye otomatik birleştirmez, üzerine yazmaz ve yeniden içe aktarmaz. IDB'deki yeni görevlerle çalışmak ve onları yedeklemek güvenlidir. Eski pencereleri kapatıp iki kaydı ayrı incelemek gerekir. Yeni kod, kontrol etmediği eski kodun localStorage yazmasını engellediğini veya o kopyanın harici değiştirilemeyeceğini iddia etmez.

Kaydetmeden önce mevcut `haftalik-gorevler:draft:v1:${basePath}` sessionStorage taslağı eşzamanlı korunur. Arka plana/kapanışa geçişte ayrıca `haftalik-gorevler:pending:v1:${basePath}:${UUID}` yerel teslim günlüğü aynı taslak biçimini kullanır; bu kalıcı görev deposu değildir. Başarılı kayıt/açık iptal temizler; belirsiz/çakışan taslak mevcut inceleme formunda kalır. Yalnız doğrulanmış commit makbuzu ve sabit görev kimliği üzerinden tekrar güvenle değerlendirilir. Mevcut 200.000 kod birimi taslak / 500.000 karakter günlük sınırları ve tarayıcı kotası korunur; büyük girdi kesilmez ancak taslak kalıcılığı sınırsız garanti edilemez. `beforeunload` engellemesi yoktur.

Tarayıcı verisini temizlemek onarım/güncelleme yöntemi değildir. İşletim sistemi güç kaybı, depolama bozulması/silinmesi ve commit edilmemiş son klavye girdisi için mutlak güvence verilmez; düzenli JSON yedeği önerilir. IDB destek/erişim hatasında başarı veya boş görev deposu gösterilmez; mevcut veriler silinmez. Yayımlanmamış eski PR prototipinin `evudo-write-guard-v1` veritabanı kullanılmaz ve otomatik silinmez; üretim 1.14.2'den geçişin kaynağı mevcut localStorage kaydıdır.

### Geliştirici notu: metin ve toplam yedek sınırları

Yeni/düzenlenen görev en fazla **20.000 JavaScript UTF-16 kod birimi** (`string.length`) içerir; JSON doğrulaması aynı sabiti kullanır. Bazı emoji iki birimdir. Sınır aşılmadıkça sayaç/açıklama/uyarı yoktur. Aşıldığında mevcut form hatası **“Görev metni 20.000 karakteri aşamaz.”** olur; kayıt engellenir, metin kesilmez, geçerli uzunluğa dönünce hata kalkar. UI, otomatik kayıt, kurtarma ve yetkili transaction yolu kontrol eder. Eski uzun kayıtlar aktarımda kesilmez/normalize edilmez; metni değişmeyen tamamlama gibi işlemler içeriği korur.

Mevcut yedek sınırları **20.000 görev / 5 MiB UTF-8 JSON**, kimlik 200 karakter ve görev metni 20.000 kod birimidir. **Kalan toplam sınır:** IDB'ye sığan 20.001 küçük görev veya 90×20.000 üç baytlı Unicode karakter içeren görev yedek sınırını aşabilir. Yeni toplam kayıt kısıtı veya yedek biçimi eklenmemiştir. Tek görev sınırı düzeltildi diye toplam yedek sınırları çözülmüş sayılmaz.

## Yedekleme ve güncelleme

- **Verileri Yedekle:** Geçmiş/mevcut/gelecek bütün kayıtları mevcut dizi sırasıyla yerel JSON'a dönüştürür. Dosya adı `evudo-haftalik-gorevler-YYYY-AA-GG.json`, paylaşım başlığı `Evudo yedeği`. Yetkili IndexedDB kaydı okunur; destekleniyorsa kullanıcı seçimiyle paylaşım, aksi hâlde indirme sunulur. Dosyanın gerçekten saklandığı garanti edilmez. Açık kaydedilmemiş taslak yedeğe dahil değildir.
- JSON biçimi `{ format: 'haftalik-gorevler', version: 1, createdAt, tasks }`; eski Envudo/Evudo dosyaları desteklenir. Gerçek takvim tarihleri, alan/tür, boyut ve benzersiz kimlik doğrulanır; dosya seçimi yazmaz. Önizleme ayrı işlem ekranındadır.
- **Birleştir (varsayılan):** Yeni kimlikler eklenir; aynı kayıt çoğaltılmaz; çakışmada yerel kayıt korunur. Dolu cihazın mevcut sırası korunur, yalnız yeni kayıtlar eklenir.
- **Tümünü değiştir (gelişmiş):** Yedek alma uyarısı ve iki açık onay gerektirir. Geçerli onay/snapshot kilit içinde yeniden kontrol edilir. İptal/geri/kapat ve gecikmiş dosya sonuçları eski önizlemeyi uygulamaz. Hatalı/kota/çatışma durumunda eski kayıtlar korunur.
- **Güncellemeleri Kontrol Et:** Gerçek service worker kontrolüdür. Çevrimdışı/hatalı kontrol “güncel” sayılmaz. Hazır sürüm ertelenebilir. Şimdi Güncelle yedekleme hatırlatması açar; yalnız yedeklemek etkinleştirme yapmaz. Güncellemeye Devam Et açık onaydır; asenkron taslak kaydı başarısızsa etkinleştirme yoktur. Diğer uygulama pencereleri engel olursa kapatmaları istenir. Açık oturum uygulama tarafından onaysız yenilenmez; tüm eski istemciler kapandığında tarayıcı worker'ı standart davranışıyla etkinleştirebilir.

SW yalnız kabuk dosyalarını önbelleğe alır, görevleri taşımaz. Kurulum tamamlandıktan sonra çevrimdışı görev işlemleri, yedekleme ve uygun geri yükleme çalışır. Güncellemede veri anahtarı, görev modeli ve yedek sürümü değişmez. Uygulama sürümü `version.js`, kabuk cache sürümü `sw.js`, yedek sürümü `backup.js` içinde bağımsızdır. Yeni `task-store.js` ve `task-database.js` modülleri kabuğa dahildir; görevler SW önbelleğine taşınmaz.

## Test ve bakım

Codex Cloud/test ortamında Node.js 20+ ile `npm test`; npm install gerekmez. Geçerli eski davranış kontrolleri korunur. İki veri deposu arasındaki günlük/hash iç testleri, aynı veya daha güçlü atomik IDB/migration/iptal/commit-sonrası-yanıt-kaybı regresyonlarına çevrilmiştir; eşleme ve son sayılar [QA raporundadır](docs/qa/final-audit-fix-1.14.3/README.md).

Mevcut 14 Chromium regresyon betiği korunur. `tests/browser_operation_recovery.py` ayrıca gerçek IDB abort, eşzamanlı aktarım, eski v24 JS, aynı kalıcı profil üzerinde sahipli Chromium SIGKILL ve tekrar açılışı sınar. Önceki başarısız `complete/finalized` ve `reorder/finalized` veri beklentileri aynıdır. Güncel yazarların görev okuma/yazma kontrolleri IDB'den, eski kopyanın korunması ayrı localStorage assertion'larından yapılır. Kota ve yazma sayaçları gerçek `lists.put`/transaction tamamlanmasını ölçer; tarihsel eski sürüm kontrolleri eski anahtarı okumayı sürdürür. Fixture'lar yetkili transaction API'sini kullanır.

Piksel karşılaştırması güncel main'e karşı gün/görev görünümünün tamamını (22 px yuvarlak dahil) ve görev menüsünü maskesiz karşılaştırır. `tests/browser_storage_performance.py` 100 sentetik görevde başlangıç, native click→DOM ve izole depolama sürelerini gerçek `performance.now()` ile ölçer; fiziksel cihaz/üretim internet hızı veya genel benchmark değildir. Kaydetmenin atomik olarak bitmesini beklemenin ölçülen maliyeti QA'da ayrıca raporlanır. Tarihsel QA kayıtları eski koşuların kanıtıdır; yeni koşu yerine gösterilmez.

Fiziksel iPhone/Safari, iOS klavyesi, gerçek safe area ve ana ekran PWA'sı ayrı cihaz kabulü gerektirir. Chromium touch emülasyonu fiziksel test değildir. WebKit çalıştırılamadıysa raporda açıkça belirtilir.

**Bilinen ve kapsam dışında kalanlar:** EV-03 kontrast sınırlaması kullanıcı kararıyla korunur (`#73816D`, `#92A28C`, `#66845D` değişmedi); tüm WCAG AA kriterleri karşılanıyor denmez. EV-05 için geçmiş kimlikler/Git tarihi değiştirilmez; yeni commit no-reply kimliği kullanır. EV-06 için mevcut tam DOM yenileme yaklaşımı korunur; yeni render sistemi/kütüphane yoktur.

## GitHub Pages ve dosyalar

Yayın `https://oklukk.github.io/haftalik-gorevler/`. Statik dosyaların tamamı depo kökünde tutulur; mevcut Pages `main:/` yapısı, manifest kimliği, göreli yollar, servis kapsamı ve `.nojekyll` korunur. Değişiklikler ayrı dal/PR ile incelenir; PR açılması birleştirme veya yayın onayı değildir. Depo içindeki `AGENTS.md` geliştirme/gizlilik kuralları geçerlidir. Tarayıcı/site verilerini silmek görevleri silebilir; veri temizleme güncelleme yöntemi değildir.

`app.js` görünüm/form/yaşam döngüsü; `storage.js` eski kaynak doğrulama/model ve metin normalizasyonu; `task-store.js` yetkili işlem/aktarım/çakışma politikası; `task-database.js` atomik IDB liste/metadata/makbuz transaction’ı; `task-order.js` kalıcı/gruplu/oturum sırası; `drag-order.js` geçici sürükleme; `drafts.js` sekme taslakları; `bullet-list.js` Liste; `backup.js` JSON doğrulama; `settings.js` Ayarlar/dosya ekranları; `updates.js` SW akışı; `dates.js` yerel takvim; `information.js`/`public-config.js` merkezi bilgi/iletişim; `privacy.html` bağımsız gizlilik; `icons.js`, `icons/`, `styles.css`, `index.html`, manifest ve SW kabuğu. Üretimde framework/harici servis/çalışma zamanı paketi yoktur.
