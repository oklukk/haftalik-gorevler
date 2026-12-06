# Evudo

> **PR #27 — kurtarma prototipi henüz kabul edilmedi.** Günlük temizlendikten sonraki gerçek Chromium süreç sonlandırmasında localStorage eski veriye dönebildi. Ayrıntılar ve gerekli mimari karar için [QA raporuna](docs/qa/final-audit-fix-1.14.3/README.md) bakın. Bu dal birleştirmeye hazır değildir.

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

Kalıcı model **`{ id, date, text, completed }`**, anahtar **`haftalik-gorevler:v1:${basePath}`**. Yol ad çakışmasını azaltır; aynı web kökenindeki diğer sayfalara karşı güvenlik sınırı veya şifreleme değildir. Ayrı cihaz/profiller bağımsızdır; aynı profil ve uygulama adresindeki sekmeler aynı veriyi paylaşır.

Bu sürümün bütün kalıcı yazımları `task-store.js` üzerinden **Web Locks API'nin aynı origin ve anahtara ait exclusive kilidinde** çalışır. Renderer'lar arası eski localStorage önbelleğini de ayırt etmek için `write-guard.js`, IndexedDB’de son kaydın **SHA-256 özetini** ve kapanış işlemlerinin içeriksiz, rastgele belirteç makbuzlarını tutar (`evudo-write-guard-v1`, `heads` / `receipts` / `pending`; özet anahtarı görev deposunun yoludur). Prototipte yalnız devam eden işlem için tek geçici sonuç snapshot’ı da tutulur; kalıcı ikinci görev deposu oluşturulmaz. Genel işlem API’sinin silme/sıralama/tümünü değiştirme sonucunu kapalı sekmenin fonksiyonunu yeniden çalıştırmadan kurtarmak için bu tam sonuç gereklidir. Günlük; işlem kimliği, önce/sonra özeti, `prepared` durumu ve varsa taslak makbuz belirtecini içerir. Normal kesinleştirmede snapshot kaldırılır; arızada kurtarma için kalır. Kilit içindeki okuma, kalıcı özetle uyuşana kadar beklenir; işlem güncel kayda uygulanır ve değişiklik varsa tek görev `setItem`'ı yapılır. Önce işlem günlüğü ve eski özet atomik yazılır. Sonra görev yazılır; yeni özet, makbuz ve günlüğün silinmesi tek IndexedDB işlemiyle kesinleşir. Görev yazılmadan bilinen kota/iptal hatasında yalnız hazırlık iptal edilir; başarılı görev yazımı eski veriye geri alınmaz. Yeni yazıcıdan önce bekleyen işlem aynı kilitte kurtarılır. Eski BEFORE/AFTER önbelleği geri alma veya günlük silme gerekçesi değildir; aynı onaylı sonuç idempotent yazılır. Eski bellek dizisi bütünüyle depoya basılmaz. `storage` olayları ve öne dönüş güncel görünümü yeniler; olay dinlemek atomiklik mekanizması değildir. Harici değişiklik açık metin taslağını kaldırmaz.

Çakışma politikası:

- Farklı görevlere yapılan işlemler korunur. Aynı görevde metin ve tarih/tamamlama gibi farklı alanlar güncel kayda uygulanır, diğer alanlar korunur.
- Metin veya tarih başka sekmede farklı bir değere dönmüşse eski düzenleme reddedilir; taslak kalır. Aynı hedef değer idempotenttir. Tamamlama istenen boolean durumu yazar; iki aynı niyet çift toggle yapmaz, zıt niyetler kilit sırasıyla uygulanır.
- Değişmiş bir kaydı eski silme onayı silemez. Silinmiş görev düzenleme/tamamlama/tarih işlemiyle yeniden oluşturulmaz.
- Manuel sıralama, ilgili grubun kimlik ve kalıcı sıra snapshot'ı değişmişse reddedilir; diğer güne ait ekleme korunur. Görsel sıra ve model alanları değişmez.
- JSON geri yükleme önizlemesi kilit içinde tekrar doğrulanır. Değişiklik varsa güncel önizleme/yeniden onay gerekir; gelişmiş değiştirme ikinci onayı tekrar ister.

Web Locks veya IndexedDB güncellik denetimi desteği olmayan tarayıcıda güvensiz yazma fallback'i yoktur: mevcut veriler korunur, durum mesajı gösterilir; kullanıcı taslağını kopyalayabilir ve Ayarlar'dan mevcut görevleri yedekleyebilir. Kilit/güncellik beklemesi 5 saniyeyi aşarsa işlem hata verir; taslak/önceki kayıtlar korunur ve tekrar denenebilir. Web Locks için güvenli tarayıcı bağlamı gerekir; yayın HTTPS'tir. Geçici günlük durduğu sürece doğrulanan BEFORE/AFTER durumları otomatik tamamlanabilir. Bilinmeyen veri veya bozuk günlük üzerine yazılmaz. **Ancak localStorage için diske kesin yazım API’si bulunmadığından, günlük temizlendikten hemen sonraki süreç sonlandırması halen veri/özet uyumsuzluğu oluşturabilir; bu kabul engelidir.** Bu durumda yazma durur, mevcut okunabilen kayıtlar yedeklenebilir; site verisini temizlemek çözüm olarak kullanılmaz. Otomatik olarak site verisi veya metaveri temizlenmez. Bu garanti, bu sürümün ortak kilide uyan yazma yollarını kapsar; aynı-origin başka kodun doğrudan depolamayı değiştirmesini engellemez.

Kayıt asenkrondur. Formun metni **kilit isteğinden önce eşzamanlı** olarak mevcut `haftalik-gorevler:draft:v1:${basePath}` sessionStorage günlüğüne alınır. Kapanış/arka plana geçişte ayrıca aynı doğrulanan taslak biçimiyle `haftalik-gorevler:pending:v1:${basePath}:${UUID}` yerel teslim günlüğü tutulur; görev anahtarı değiştirilmez. Bu günlük yalnız tamamlanmamış form işlemidir, ikinci görev listesi değildir. Sonraki açılışta güvenli işlem aynı kilitten tamamlanır; başarılı kayıt veya açık iptal günlüğü temizler. İçeriksiz makbuzlar, daha önce uygulanıp sonra silinmiş bir görevin eski günlükten otomatik yeniden yaratılmasını engeller. Sonucu belirsiz/çakışan/geçersiz taslak otomatik uygulanmaz, mevcut kurtarma formunda incelemeye bırakılır. Yeniden yüklemede mevcut sekme taslağı varsa mevcut inceleme akışı korunur. Aynı formun yinelenen bitirme olayları tek işlemi paylaşır. `visibilitychange`/`pagehide` kayıt denemesi yapar; kapanış/freeze nedeniyle tamamlanamazsa görev başarıyla kaydedilmiş gibi gösterilmez ve kurtarma günlüğü korunur. Sekme/OS'un günlüğü koruması, olayların çalışması veya kota garantisi verilemez; hata mesajını dikkate alıp taslağı kopyalayın. Mevcut geçici günlük sınırları (200.000 kod birimi metin, 500.000 karakter serileştirilmiş günlük) korunur; bu sınırlar veya tarayıcı kotası aşılırsa formdaki metin kesilmez ancak kalıcı taslak koruması garanti edilemez ve mevcut uyarı gösterilir. `beforeunload` engellemesi yoktur. Boş/başarısız/çakışmış kayıt eski veriyi değiştirmez; açık iptal taslağı temizler.

### Geliştirici notu: metin ve toplam yedek sınırları

Bir yeni/düzenlenmiş görev metni en fazla **20.000 JavaScript UTF-16 kod birimi** (`string.length`) içerir; bu JSON doğrulamasıyla aynıdır. Bazı emoji iki birim sayılır. Kullanıcı girdisi kesilmez. Sınır aşılmadıkça sayaç/açıklama/uyarı yoktur; aşıldığında mevcut form hatası **“Görev metni 20.000 karakteri aşamaz.”** olur, kayıt engellenir, düzeltilince hata kalkar. UI, otomatik kayıt, taslak kurtarma ve kilitli yazma yolları doğrular. Eski uzun kayıtlar topluca değiştirilmez, kesilmez veya silinmez; metni değişmeyen tamamlama gibi işlemler eski içeriği korur.

Yedekte mevcut **20.000 toplam görev**, **5 MiB UTF-8 JSON**, 200 karakter kimlik ve 20.000 karakter metin sınırları korunur. **Kalan sınır:** yerel depoya sığan 20.001 küçük görev veya 90 adet 20.000 karakterlik üç baytlı Unicode metin, toplam yedek sınırını aşabilir. Bu durum testle doğrulanmıştır; kullanıcı onayı olmadan yeni toplam kayıt kısıtı veya yedek biçimi eklenmemiştir. Tek görev metin sınırının düzeltilmesi bu toplam sınırları çözmüş sayılmaz.

## Yedekleme ve güncelleme

- **Verileri Yedekle:** Geçmiş/mevcut/gelecek bütün kayıtları mevcut dizi sırasıyla yerel JSON'a dönüştürür. Dosya adı `evudo-haftalik-gorevler-YYYY-AA-GG.json`, paylaşım başlığı `Evudo yedeği`. Destekleniyorsa kullanıcı seçimiyle paylaşım, aksi hâlde indirme sunulur. Dosyanın gerçekten saklandığı garanti edilmez. Açık kaydedilmemiş taslak yedeğe dahil değildir.
- JSON biçimi `{ format: 'haftalik-gorevler', version: 1, createdAt, tasks }`; eski Envudo/Evudo dosyaları desteklenir. Gerçek takvim tarihleri, alan/tür, boyut ve benzersiz kimlik doğrulanır; dosya seçimi yazmaz. Önizleme ayrı işlem ekranındadır.
- **Birleştir (varsayılan):** Yeni kimlikler eklenir; aynı kayıt çoğaltılmaz; çakışmada yerel kayıt korunur. Dolu cihazın mevcut sırası korunur, yalnız yeni kayıtlar eklenir.
- **Tümünü değiştir (gelişmiş):** Yedek alma uyarısı ve iki açık onay gerektirir. Geçerli onay/snapshot kilit içinde yeniden kontrol edilir. İptal/geri/kapat ve gecikmiş dosya sonuçları eski önizlemeyi uygulamaz. Hatalı/kota/çatışma durumunda eski kayıtlar korunur.
- **Güncellemeleri Kontrol Et:** Gerçek service worker kontrolüdür. Çevrimdışı/hatalı kontrol “güncel” sayılmaz. Hazır sürüm ertelenebilir. Şimdi Güncelle yedekleme hatırlatması açar; yalnız yedeklemek etkinleştirme yapmaz. Güncellemeye Devam Et açık onaydır; asenkron taslak kaydı başarısızsa etkinleştirme yoktur. Diğer uygulama pencereleri engel olursa kapatmaları istenir. Açık oturum uygulama tarafından onaysız yenilenmez; tüm eski istemciler kapandığında tarayıcı worker'ı standart davranışıyla etkinleştirebilir.

SW yalnız kabuk dosyalarını önbelleğe alır, görevleri taşımaz. Kurulum tamamlandıktan sonra çevrimdışı görev işlemleri, yedekleme ve uygun geri yükleme çalışır. Güncellemede veri anahtarı, görev modeli ve yedek sürümü değişmez. Uygulama sürümü `version.js`, kabuk cache sürümü `sw.js`, yedek sürümü `backup.js` içinde bağımsızdır. Yeni `task-store.js` ve `write-guard.js` modülleri kabuğa dahildir; görevler SW önbelleğine taşınmaz.

## Test ve bakım

Codex Cloud/test ortamında Node.js 20+ ile `npm test`; `npm install` gerekmez. Başlangıçtaki 101 test korunur; prototipte kesinti regresyonlarıyla 185 birim testi geçmiştir. Bu sonuç gerçek süreç sonlandırmasındaki kritik bulgunun giderildiği anlamına gelmez; asenkron handler'ların tamamlanması beklenir ve ek güvenlik regresyonları çalışır. DOM dublörleri gerçek tarayıcı garantisi değildir.

Mevcut Python Playwright ve Chromium ortamında 13 regresyon betiği `tests/browser_*.py` içindedir; bu sürüm ayrıca **`python tests/browser_data_integrity.py`** ekler. Bu veri bütünlüğü betiği aynı origin/profilde gerçek iki sayfa ve gerçek Web Locks ile eşzamanlı ekleme, eski kayıt kaybı, silinmenin geri gelmesi, metin/tarih/silme çakışmaları, açık taslak, sıra/restore yarışı, kilit zaman aşımı/sahip kapanışı, kota, bozuk veri, destek yokluğu ve 19.999/20.000/20.001 sınırlarını kontrol eder. Testler yalnız sentetik veri ve geçici sunucu/profil kullanır.

Ek `tests/browser_operation_recovery.py` gerçek IDB abort ve sahipli Chromium SIGKILL testidir; finalization sonrası kabul kontrolü halen başarısızdır. Tam paketin başarılı olduğu iddia edilmez.

Tarayıcı kayıt kontrolleri, native kilit sırasına bir bariyer ekleyip bir frame bekleyerek **gerçek işlemin bitmesini** gözler; beklentiler gevşetilmez. Piksel karşılaştırması güncel 1.14.2 main ile simgeler dahil bütün gün/görev görünümünü ve görev menüsünü maskesiz karşılaştırır; 22 px simge ayrıca gerçek koordinatlarla ölçülür. Tarihsel QA belgeleri eski sürümün kayıtlarıdır; güncel ürün kılavuzu sayılmaz ve yeniden yazılmaz.

Fiziksel iPhone/Safari, iOS klavyesi, gerçek safe area ve ana ekran PWA'sı ayrı cihaz kabulü gerektirir. Chromium touch simülasyonu fiziksel test değildir. Test ortamında WebKit yoksa yapılmış gibi raporlanmaz.

**Bilinen ve kapsam dışında kalanlar:** EV-03 kontrast sınırlaması kullanıcı kararıyla korunur (`#73816D`, `#92A28C`, `#66845D` değişmedi); tüm WCAG AA kriterleri karşılanıyor denmez. EV-05 için geçmiş kimlikler/Git tarihi değiştirilmez; yeni commit no-reply kimliği kullanır. EV-06 için mevcut tam DOM yenileme yaklaşımı korunur; yeni render sistemi/kütüphane yoktur.

## GitHub Pages ve dosyalar

Yayın `https://oklukk.github.io/haftalik-gorevler/`. Statik dosyaların tamamı depo kökünde tutulur; mevcut Pages `main:/` yapısı, manifest kimliği, göreli yollar, servis kapsamı ve `.nojekyll` korunur. Değişiklikler ayrı dal/PR ile incelenir; PR açılması birleştirme veya yayın onayı değildir. Depo içindeki `AGENTS.md` geliştirme/gizlilik kuralları geçerlidir. Tarayıcı/site verilerini silmek görevleri silebilir; veri temizleme güncelleme yöntemi değildir.

`app.js` görünüm/form/yaşam döngüsü; `storage.js` veri/model ve metin normalizasyonu; `task-store.js` kilitli güncel kayıt işlemleri; `write-guard.js` yerel bütünlük özeti, geçici işlem günlüğü ve içeriksiz kapanış makbuzları; `task-order.js` kalıcı/gruplu/oturum sırası; `drag-order.js` geçici sürükleme; `drafts.js` sekme taslakları; `bullet-list.js` Liste; `backup.js` JSON doğrulama; `settings.js` Ayarlar/dosya ekranları; `updates.js` SW akışı; `dates.js` yerel takvim; `information.js`/`public-config.js` merkezi bilgi/iletişim; `privacy.html` bağımsız gizlilik; `icons.js`, `icons/`, `styles.css`, `index.html`, manifest ve SW kabuğu. Üretimde framework/harici servis/çalışma zamanı paketi yoktur.
