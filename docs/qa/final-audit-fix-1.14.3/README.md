# Evudo 1.14.3 / PWA v25 — Yetkili IndexedDB geçişi

**Güncel teknik sonuç: Doğrulanan otomatik kabul ölçütleri açısından kabul edilebilir; PR incelemeye hazırdır.** Önceki localStorage/IDB çift-depo prototipindeki kabul engeli yeni mimaride yeniden üretilemedi. Fiziksel iPhone/Safari ve WebKit sınırları aşağıdadır; tüm platformlar için mutlak veri güvenliği iddiası yoktur.

Tarih: **6 Aralık 2026**. Depo `oklukk/haftalik-gorevler`; dal `fix/final-audit-data-integrity`; mevcut PR **#27**. Başlangıç PR commit'i `3fb94c8e68ad64079a5423741cc7e651a52c9700`, main `c1d0c3d79120b54f5dcd8abc1e40ed5b1ebe729d`. Sürüm **1.14.3 / v25** değişmedi. Bu bölüm son incelemedir; eski denemeler altta tarihsel olarak korunur.

## Yetkilendirme ve kök neden

Kullanıcı IndexedDB'yi tek yetkili görev deposu yapacak mimari değişikliği açıkça onayladı. Önceki engel, localStorage.setItem dönüşünün disk kalıcılığı anlamına gelmemesi ve IDB journal temizliğiyle ortak transaction kurulamamasıydı. Yeni mimari görev verisini iki depoya kesinleştirmeye çalışmaz; bütün kalıcı görev sonucu tek IDB transaction'ındadır.

## Depolama ve aktarım protokolü

Veritabanı `evudo-tasks-v1`, schema **1**. Tablolar `lists`, `meta`, `receipts`. Yol/uygulama ad alanı mevcut `haftalik-gorevler:v1:${basePath}` değeridir. `lists` aynı `{ id, date, text, completed }` dizisini aynı manuel sırayla tutar. `meta` aktarım marker'ı, kaynak özeti/kind ve revision içerir; `receipts` yalnız gerekli form belirteçleri için içeriksiz boolean makbuz tutar.

1. Meta yokken eski localStorage kaydı okunur/doğrulanır. Kaynak okuma hatası eksik veri sayılmaz; eksik anahtar ve geçerli `[]` ayrı `legacyKind` değerleridir. Bozuk JSON/model, geçersiz tarih/kimlik ve yinelenen kimlik aktarılmaz; veri boş diziyle ezilmez.
2. Liste ve tamamlanmış aktarım marker'ı **aynı readwrite transaction'ında** yazılır. İlk mutasyon doğrudan geldiyse aktarım ve bu mutasyon da aynı transaction'dadır. Başarılı tek bir ara görev/marker durumu yoktur. İki sekme eşzamanlı aktarırsa IDB seri yürütür; ikinci transaction marker'ı görür.
3. Metinler, anlamlı boşluklar, son boş madde, kimlikler, tarihler, completed ve dizi sırası değiştirilmez. Eski uzun metinler kesilmez; sınırlama yalnız yeni/değişen metne uygulanır.
4. Marker tamamlandıktan sonra eski kayıt **bir daha otomatik içe aktarılmaz**. Kaynak değişmiş, silinmiş, boş veya bozuk olsa da yeni liste onunla değiştirilmez. Yeni kod localStorage görev anahtarını ne günceller ne siler; ilk geçişin güvenlik kopyasıdır.
5. Bütün görev işlemleri güncel IDB listesi üzerinde senkron transaction callback'inde hesaplanır. Liste, revision/marker ve varsa makbuz **aynı transaction** içinde yazılır. `put` isteğinin başarısı değil, **`transaction.oncomplete`** başarıdır. Hata/iptal/kota bütün transaction'ı abort eder.
6. `durability:'strict'` istenir. Gerçek Chromium transaction'ının `durability` özelliği kesinti testlerinde **strict** olarak doğrulandı. Option'ı kabul etmeyen motorlar için varsayılan atomik IDB transaction'ı kullanılır; bu motorlarda aynı fiziksel kalıcılık seviyesi test edilmiş sayılmaz.
7. Web Locks varsa mutasyonları önden sıraya koyar; zorunlu güvenlik temeli değildir. Web Locks bulunmadığında 100 eşzamanlı birim işlemi ve gerçek tarayıcı kayıtları IDB seri transaction'larıyla güvenlidir. Okuma/yedekleme salt görev davranışıdır, uzun Web Lock kuyruğuna alınmaz; backend gerektiğinde ilk aktarımı yapabilmek için aynı atomik API'yi kullanır, mevcut kaydı değiştirmeyen okumada put yapılmaz.

Önceki `write-guard.js`, hash-head onarımı, prepare/finalize/cancel WAL protokolü ve `guard-fixture.js` kaldırıldı. `storage.js` içindeki kullanılmayan localStorage görev yazıcısı kaldırıldı. Tek yetkili veri + atomik marker/makbuz nedeniyle iki depo arasını onaracak tam görev snapshot günlüğü yoktur. Yayımlanmamış prototip DB'leri otomatik silinmez/kullanılmaz; üretim v24 geçişinin kaynağı mevcut localStorage'dır.

## Çakışma, idempotence ve kullanıcı taslakları

- Farklı görevler ve aynı kaydın bağımsız alanları korunur. Farklı metin/tarih çakışması, değişmiş kaydın silinmesi, değişmiş grubun sıralanması veya restore snapshot'ı reddedilir. Bozuk IDB/migration marker boş başarı sayılmaz.
- Tamamlama niyeti sabit boolean'dır; tekrarlamak ikinci kez toggle etmez. Silinen kayıt eski düzenleme/tarih/tamamlama veya eski teslim günlüğüyle otomatik geri gelmez.
- Form kimliği ve makbuz, commit olup yanıt/temizlik kaybolduğunda ikinci görev oluşmasını engeller. Makbuzun bulunduğu eski teslimin farklı sonuç üretmesi reddedilir. Makbuz gerekli en küçük kalıcı bilgidir; tam kurtarma payload'ı birikmez.
- Görsel oturum sırası bellekte kalır; manuel sıra yine dizide saklanır. Form/textarea/klavye/Liste/drag ve devreden görevler aynı davranıştadır.
- Mevcut sessionStorage taslağı ve kapanıştaki yerel teslim günlüğü görev deposuna dönüşmez. Validation/iptal/kota/çakışmada taslak sessizce atılmaz. Commit öncesi iptal abort eder; commit sonrasında sonuç geri alınmış gibi gösterilmez. Geçici ilk IDB hatası sonrası yeniden görünürlükte okuma ve girişler geri açılır.
- Yedekleme yetkili IDB listesini await eder; JSON biçimi/isimleri aynıdır. Restore güncel kaydı atomik callback'te tekrar denetler, varsayılan merge ve çift onaylı replace korunur. Pending restore butonları yalnız işlem sürerken devre dışıdır; kapatma/geri/iptal geçersiz önizlemeyi uygulamaz.

## Eski sürümlerle geçiş politikası ve sınır

Normal PWA güncellemesinin onay, erteleme, yedek hatırlatması ve çoklu pencere kontrolü değiştirilmedi. Gerçek **1.14.2/v24 → 1.14.3/v25** ve tarihsel geçiş betikleri bu akışı doğruladı.

Bir eski JS penceresi kontrol dışında kalıp localStorage'a yazarsa, yeni uygulama kaynak özetini/storage olayını/öne dönüşü kullanarak **mevcut hata alanında görünür uyarı** gösterir. İki kaynak otomatik birleştirilmez; güncel görevler IDB'den okunur ve güvenli şekilde yazılmaya/yedeklenmeye devam edebilir. Eski değişiklik IDB'deki silinmiş görevi geri getirmez veya yeni kaydı kaybettirmez. Kullanıcı eski ve yeni kayıtları ayrı değerlendirmelidir.

**Sınır:** Yeni sürüm, çalıştırmadığı eski kodun eski localStorage kopyasını değiştirmesini engelleyemez. Bu nedenle eski kopyanın başka kod tarafından hiç değiştirilemeyeceği iddia edilmez. Yeni kod kendisi o anahtara yazmaz. Hiçbir tehlikeli otomatik merge, head sıfırlama veya site verisi temizleme çözümü yoktur.

Testte arşivlenmiş v24 modülleri gerçek tarayıcıda yüklenip donduruldu; yalnız eski pencerede serviceWorker API'sinin kullanılamadığı koşul enjekte edildi. Yeni pencere normal v25 SW ile aktarım/ekleme/silme yaptı. Eski pencere çözülüp **gerçek native click ile v24 görev yazıcısı** çalıştırıldı. Uyarı, iki ayrı kaydın korunması, silinenin geri gelmemesi ve yetkili yedek doğrulandı. Bu kontrollü orphan koşulu sıradan onaylı PWA geçişiyle aynı test gibi sunulmaz; normal iki istemcili güncelleme güvenliği ayrı mevcut testtedir.

## Otomatik test sonuçları

Başlangıç: **185/185** birim testi geçti (bu çalışma başında yeniden çalıştırıldı). Son paket: **190/190**, fail/skip **0**. Eski iç mekanizma beklentileri aşağıdaki eşdeğer/güçlü kontrollerle değiştirildi; işlevsel iddialar kaldırılmadı.

| Önceki iç mekanizma | Yeni karşılık |
|---|---|
| localStorage yazma sayacı/kota | Gerçek `lists.put` ve yalnız commit olmuş transaction sayacı/kotası |
| Hash-head / WAL hazırlama aralıkları | Aynı veya daha güçlü atomik liste/meta/makbuz abort ve commit-sonrası yanıt kaybı |
| 10 işlem × 8 WAL kesintisi | 80 atomik transaction kesintisi; commit öncesi tam eski, commit sonrası tam yeni sonuç |
| Web Locks destek yoksa read-only | IDB'nin Locks olmadan da 100 eşzamanlı işlemi seri yapması; unsupported IDB'de güvensiz fallback olmaması |
| Eski LS'den yeniden açma/fixture | Yetkili IDB okuma + eski kopyanın ayrıca değişmediği iddiası |
| Eski policy tarihi | Yalnız depolama paragrafı ve gerçek değişim tarihi (6 Aralık); terms tarihi 3 Aralık kaldı |

Mevcut **14/14 Chromium regresyon betiği** son değişmeyen kaynak koşusunda başarılıdır:

| Betik | Sonuç |
|---|---|
| `tests/browser_data_integrity.py` | Başarılı |
| `tests/browser_checkbox.py` | Başarılı |
| `tests/browser_post14.py` | Başarılı |
| `tests/browser_interactions.py` | Başarılı |
| `tests/browser_session_features.py` | Başarılı |
| `tests/browser_header.py` | Başarılı |
| `tests/browser_order.py` | Başarılı |
| `tests/browser_multiline.py` | Başarılı |
| `tests/browser_empty_bullets.py` | Başarılı |
| `tests/browser_information.py` | Başarılı |
| `tests/browser_settings_v2.py` | Başarılı |
| `tests/browser_brand.py` | Başarılı |
| `tests/browser_evudo_transition.py` | Başarılı |
| `tests/browser_smoke.py` | Başarılı |

Ek `browser_operation_recovery.py`: **başarılı**. Gerçek IDB abort + eşzamanlı aktarım + kontrollü eski JS penceresi + **13 gerçek SIGKILL/profil yeniden açılışı**:

| İşlem / eski test adı | Kesinti ve beklenen sonuç | Sonuç |
|---|---|---|
| migration/transaction | List put sonrası açık transaction sonlandırılır; commit olmamış liste ve marker yoktur; tekrar aktarım tamdır | Geçti |
| complete/transaction | Commit olmayan tamamlanma kısmen görünmez; eski tam liste kalır | Geçti |
| add/prepared, complete/prepared | Yeni mimaride eski prepare aralığı yoktur; kabul edilmiş sonucu temsil eden atomik commit sonrası yanıt kesilir; tam yeni sonuç beklenir | Geçti |
| delete/written, replace/written | Liste ve marker/makbuz birlikte commit; yanıt öncesi süreç öldürülür | Geçti |
| **complete/finalized, reorder/finalized** | Önceki başarısız testteki **aynı görev durumu/sıra beklentisi**, commit sonrası derhal SIGKILL | **Geçti** |
| edit/reactivate/move/merge/autosave finalized | Her biri commit sonrası yanıttan önce SIGKILL | Geçti |

Her yeniden açılışta **aynı kalıcı profil**, tam görev alanları/sırası, marker/makbuz, eski localStorage kopyası, yeni UI kaydı, offline açılış ve JSON yedeği kontrol edildi. Test yalnız kendi başlattığı Chromium process group'unu öldürür; gerçek kullanıcı verisi yoktur. Bu bir JS exception simülasyonu değildir. Fiziksel güç kesintisi veya iPhone testi de değildir.

`lists.put`, `meta.put`, `receipts.put` üzerinde gerçek IDB hata enjeksiyonu transaction'ın tamamını abort eder; eski kaynak korunur, marker/receipt kısmen oluşmaz, retry başarılıdır. Node dublörleriyle hata enjeksiyonu ve gerçek motor/process deneyleri ayrı tutulur.

Kanıt: [gerçek süreç kayıtları](indexeddb-crash-results.txt), [test matrisi](indexeddb-test-results.json). Önceki başarısız test silinmedi/atlanmadı; kullanıcı sonucu gevşetilmedi. Geçici günlük olmaması nedeniyle iç kesinti noktalarının yeni atomik sınırdaki eşlemesi açıkça yukarıdadır.

## Görsel, PWA ve depolama koruması

320, 390, 768, 1440 px dahil mevcut genişlik/yükseklik matrisleri geçti. Gün/görev görünümü ve görev menüsü current main'e karşı maskesiz piksel karşılaştırmasında aynıdır. 19 korunan dosya başlangıç PR commit'iyle byte düzeyinde aynıdır: CSS, icons.js, V16/V2-C SVG, dört PNG, index.html, manifest, version.js, task-order.js, drag-order.js, bullet-list.js, drafts.js, updates.js, backup.js, public-config.js, package.json.

V16 SHA-256: `e91881b7d10398f732d2d259ab26ad8652adba78081233439e696bf883451ba3`. PWA shell v25'e `task-database.js` eklendi, kaldırılan write-guard.js artık kabukta değildir. Normal güncelleme, eski cache temizliği, kullanıcı onayı ve offline kayıt/yedekleme korunur.

Gizlilik içeriğinde yalnız teknik depolama paragrafı ve tarih güncellendi; ortak kaynaktan statik `privacy.html` üretildi ve tutarlılık testi geçti. Marka, diğer yardım/koşul/iletişim metinleri değişmedi. Yeni bağımlılık/harici servis/telemetri/izin/CI yoktur. Değişen üretim satırları güvenli DOM/sır/ağ API'si bakımından elle ve sınırlı desen incelemesiyle kontrol edildi; tam güvenlik taraması iddia edilmez.

## Performans ölçümü

100 sentetik görev, 390 px, aynı Cloud Chromium ve geçici yerel sunucu. Baseline main `c1d0c3d`, aday bu dal. Gerçek `performance.now()` kullanıldı; kabul edilen ölçümde Playwright saat taklidi yoktur. İlk yükleme tek örnektir; cache ve Cloud yükü nedeniyle hız kazanımı iddiası yapılmaz. Warm başlangıç 5, native click→tamamlanmış DOM 10, izole storage 20 örnek.

| Medyan | 1.14.2 baseline | Yeni IDB |
|---|---:|---:|
| Warm açılış | 55 ms | 54.6 ms |
| Native tamamlama → DOM | 15.75 ms | 32.65 ms |
| İzole depolama | 0.0 ms | 1.15 ms |

Atomik kalıcılık beklenmesi tamamlamanın görünür güncellenmesine yaklaşık **16,9 ms** medyan eklemiştir; bu maliyet gizlenmez. Genel DOM/render mimarisi değiştirilmemiştir. Ölçümler fiziksel telefon, üretim interneti, 20.000 görev veya tüm donanımlar için garanti değildir. [Ham ölçümler ve örnek sayıları](indexeddb-performance.json).

Depolama: güncel liste tek yetkili kopyadır; eski LS ilk geçişin sabit kaynak kopyasıdır. Sürekli çift yazım veya iki yönlü sync yoktur. Bir önceki WAL tam sonuç snapshot'ı ve hash-head yoktur. Transaction sırasında motorun atomik çalışma alanı dışında kalıcı ikinci görev günlüğü birikmez; yalnız gerekli içeriksiz form makbuzları kalır.

## İlk başarısız koşular ve düzeltmeleri

- İlk mimari uyarlamada testler eski LS kaydını güncel veri sanıyor, quota'yı artık görev yazmayan Storage.setItem'a enjekte ediyor ve yeniden açma dublörünü yeni boş IDB ile başlatıyordu. Yetkili okuma, gerçek IDB put/commit probu ve paylaşılan test DB'siyle düzeltildi; aynı veri/tek-yazma/draft/Undo/drag iddiaları korundu.
- Fixture bir uygulama zaten boş marker oluşturduktan sonra LS'ye seed yazıyordu. Bu yeni mimaride bilinçli olarak otomatik yeniden aktarılmaz. Fixture artık ilk kaynakta veya yetkili transaction API'sinde hazırlanır.
- Asenkron restore'ın bitmesini bekleme, kapalı dialog içindeki disabled düğmeyi de sayıyordu. Yalnız görünür pending kontrolleri beklenir; bütün veri doğrulama iddiaları kalır.
- Kota dublörü write olmayan read transaction'ını da düşürüyordu. Gerçek put hatasıyla eşdeğer enjeksiyona çevrildi. Geçici ilk IDB hatasından sonra girişlerin yeniden etkinleşmemesi gerçek regresyondu; düzeltildi ve yeni UI regresyonuyla doğrulandı.
- Info kapanışına eklenen gereksiz veri refresh'i erişim sayacını bozdu; kaldırıldı. Bilgi ekranlarının görev verisine erişmeme beklentisi aynen geçti.
- Dondurulmuş eski SW'yi unregister/reregister ile zorlayan ilk harness, eski cache'i tekrar kontrolcü yapabiliyordu; bu koşu başarı sayılmadı. Normal v24→v25 iki pencere kontrolü ayrı korunurken, orphan eski JS senaryosu testte sadece eski pencerede SW erişimsizliği koşulu enjekte edilerek izole edildi. V24 handler/native click gerçek kaldı; yeni sayfa normal v25 SW kullanır.
- İlk performans seed'inde namespace başındaki slash eksikti ve bir ara ölçüm saati emüleydi; bu değerler kabul ölçümü olarak kullanılmadı. Son ölçüm doğru key ve gerçek performance saatiyle yapıldı.
- Eski saveTasks ihracını kullanan bir metin testi, kaldırılan LS yazıcısı nedeniyle başarısız oldu. Aynı anlamlı boşluk/JSON/legacy değişmezliği beklentisi, gerçek task-store API'siyle daha güçlü şekilde doğrulandı.

## Sınırlar ve teknik kabul

- WebKit executable ortamda yoktur; WebKit ve fiziksel iPhone/Safari testi yapılmadı. Chromium touch/SIGKILL emülasyonu fiziksel cihaz veya güç kesintisi testi değildir.
- Tarayıcı site verisi silinmesi/eviction, fiziksel disk bozulması ve commit edilmemiş son klavye girdisi için mutlak garanti yoktur. İlk aktarım tamamlanmadan önce eski motorun kendisinin diske kalıcılaştırmadığı kaynak yazımları için de yeni sürüm geriye dönük disk garantisi vermez; migration crash testinde önceden kalıcı kaynak kullanılır. Site verisi/anahtar temizleme önerilmez.
- Kontrol dışında kalan eski JS'nin kendi kopyasında yaptığı değişiklikler yeni görevlere otomatik dönüştürülmez. İki kaydı kullanıcının değerlendirmesi gerekir; bu gizlenmeyen geçiş sınırıdır. Yeni IDB verileri korunur ve yedeklenebilir.
- Eski prototip DB'sinden aktarma yapılmaz; yayımlanmış v24 localStorage kaynağı ve eski Envudo/Evudo JSON dosyaları desteklenen geçiştir.
- 20.000 toplam görev / 5 MiB yedek sınırı tutarsızlığı bilinen sınır olarak kalır. IDB daha büyük depo tutabilir; yeni kayıt limiti veya yedek formatı eklenmedi. EV-03 kontrast kullanıcı kararıyla korunur, tam WCAG AA iddiası yoktur. EV-05 Git geçmişi ve EV-06 genel renderer kapsam dışıdır.

**Sonuç:** Doğrulanan koşullarda committed veri kaybı veya giderilebilir kesinti sonrası kalıcı kayıt engeli saptanmadı. Önceki complete/finalized ve reorder/finalized engeli tek yetkili IDB transaction'ıyla giderildi. PR incelemeye hazırdır; fiziksel cihaz kabulü ayrı kalır. Merge/release/Pages yayını kullanıcı onayı olmadan yapılmaz.

## Bu mimari aşamada değişen dosyalar

Üretim: `task-database.js` (yeni), `task-store.js`, `app.js`, `settings.js`, `storage.js`, `sw.js`; `write-guard.js` kaldırıldı. Teknik gizlilik: `information.js`, `privacy.html`. Testler: yeni `database-fixture.js`, `browser_storage_performance.py`; `guard-fixture.js` kaldırıldı; mevcut task-store/interaction/core/list-text/information unit testleri ve 14 mevcut Chromium betiği ile kesinti betiği yetkili depoya uyarlandı. Belgeler: README, bu rapor ve üç yeni IDB kanıt/ölçüm dosyası. Ayrıntılı diff PR #27'dedir.

---

<details>
<summary>Önceki aşamaların tarihsel raporları (son kabul sonucu değildir)</summary>

# PR #27 — Güvenli işlem kurtarma incelemesi (6 Aralık 2026)

**Teknik kabul: KABUL EDİLEMEZ / TASLAK.** Aşağıdaki yeni inceleme önceki teslim sonucunun yerine geçer. Sürüm **1.14.3 / PWA v25** kalır. Kaynak: PR #27, `fix/final-audit-data-integrity`, başlangıç `3b1d757e378eaac9f4ead9303c49652d009fddb9`; main `c1d0c3d79120b54f5dcd8abc1e40ed5b1ebe729d`.

## Sonuç ve durma nedeni

İstenen geçici günlük prototipi, **günlük mevcutken** kesilen işlemleri kurtarabiliyor. Ancak günlük temizlendikten hemen sonra gerçek Chromium browser süreci/grubu SIGKILL ile sonlandırıldığında, yeniden açılan aynı profilde localStorage eski değeri döndü. IndexedDB yeni özeti/makbuzu korudu, günlük yoktu. Tamamlama ve manuel sıralama için bu sonuç ayrıca tekrar doğrulandı. Bu nedenle sorun bütünüyle giderilmiş değildir; prototip inceleme için korunur, PR taslaktır. Başarısız kabul testi atlanmaz veya eski veri bekleyecek biçimde değiştirilmez.

Kullanıcının “Güvenli bir çözümün mevcut mimariyle uygulanamadığını tespit edersen kapsamlı mimari değişiklik yapmadan önce durumu ve alternatifleri raporla” sınırı uygulanmıştır. Görev deposu IndexedDB'ye taşınmadı; kalıcı ikinci görev kopyası eklenmedi. Mimari kapsam kararı gereklidir.

## Kök neden ve yeniden oluşturma

1. Eski protokolde IDB özeti görev yazımından önce ilerliyordu. Tamamlama sonrası olması gereken özeti ve eski görev verisini bırakan bağımsız Node hata enjeksiyonunda sonraki yazım zaman aşımına girdi (0 görev yazımı). Bu, önceki hata yolunun yeniden üretimidir; gerçek crash iddiası değildir.
2. Prototip önce tek geçici günlüğü ve önceki özeti IDB'de atomik oluşturur. Sonra localStorage.setItem döner. Son olarak yeni özet, makbuz ve günlük silme aynı IDB transaction'ında kesinleşir.
3. IDB transaction tamamlanması **localStorage'ın diske kalıcı yazıldığına ilişkin bir kanıt değildir**. İki bağımsız veri deposunu kapsayan ortak atomik/durable transaction bulunmaz. localStorage web API'sinde fsync/commit-await yöntemi yoktur.
4. Yeni gerçek testte önce sentetik başlangıç verisi yazıldı, `Browser.close` ile düzgün kapatıldı ve profil yeniden açıldı. Böylece ilk seed'in henüz kalıcı olmaması testle karıştırılmadı.
5. `complete` işleminde A=false → A=true; `reorder` işleminde A,B,C → C,B,A hesaplandı. Yerel işlem tamamlanıp IDB `pending` kaydı silindiği ve makbuz oluştuğu doğrulandıktan sonra, yalnız teste ait Chromium process group'u SIGKILL edildi. O arada UI onayı/JS sonlandırma kodu çalıştırılmadı.
6. Aynı profil yeniden açılıp gerçek uygulama başlatıldı. localStorage sırasıyla A=false ve A,B,C döndü; IDB özeti yeni sonucun özeti olarak kaldı. `pending=false`. Güvenli yazma bloke oldu; veri körlemesine üzerine yazılmadı.

Tekrar doğrulamasının somut özeti (yalnız sentetik veri):

| İşlem | Beklenen kalıcı sonuç | Yeniden başlatmada bulunan | IDB durumu |
|---|---|---|---|
| Tamamlama | A.completed=true | A.completed=false | Yeni özet + makbuz, günlük yok |
| Manuel sıra | C,B,A | A,B,C | Yeni özet + makbuz, günlük yok |

Kanıtlar: [süreç sonlandırma kayıtları](recovery-process-results.txt), `tests/browser_operation_recovery.py` içindeki strict `actual == expected` kontrolü. Bu başarısızlık giderilmiş veya yalnız bir test zamanlama sorunu olarak sunulmaz. Gerçek güç kesintisi ve fiziksel cihaz testi değildir.

## Uygulanan sınırlı prototip

- Aynı Web Lock adı ve bütün yazarların ortak kilitli yolu korunur. Kurtarma da aynı kilittedir; yeni mutasyondan önce bekleyen işlem ele alınır.
- IDB schema 3: mevcut `heads` ve `receipts` korunur, `pending` eklenir. Tek task key için en çok bir bekleyen kayıt vardır: `{version,id,status:'prepared',before,after,data,token?}`.
- `data`, onaylanmış işlemin serileştirilmiş **tam sonucudur**. Silme, sıralama ve tümünü değiştirmeyi kapalı sekmenin fonksiyonunu tekrar çalıştırmadan güvenle tamamlamak için genel işlem API'sinde gereklidir. Önceki tam dizi ayrıca kopyalanmaz. Normal kesinleştirmede snapshot silinir; arızada kurtarılmak üzere kalır.
- Hazırlık, görev verisinden önce kalıcı IDB transaction'ıyla oluşur. Görev yazımı başarılı olmadan bilinen kota/iptal hatasında canlı sahip yalnız kendi hazırlığını kaldırabilir. Başarılı görev yazımı geriye alınmaz.
- Kesinleştirme; yeni head, varsa form makbuzu ve günlük silmeyi **aynı transaction** içinde yapar. Makbuz yazımı veya günlük silme hatası, bütün IDB transaction'ını geri alır.
- Kurtarma günlük biçimini, payload özetini, head/before ilişkisini, görev alanlarını ve benzersiz kimlikleri doğrular. BEFORE veya AFTER gözlenirse **aynı sabit sonucu** materialize eder; sil/toggle komutunu yeniden yürütmez. AFTER de eski bir ABA önbelleği olabileceğinden, kurtarma aynı baytları yeniden yazabilir. Bu fiziksel yazma tekrarı mantıksal görevin ikinci kez uygulanması değildir.
- Bilinmeyen veri, bozuk günlük veya özete uymayan durum üzerine yazılmaz; günlük silinmez. Özet kör sıfırlanmaz. Başarı yalnız kesinleştirme başarılıysa bildirilir. Taslak/yerel teslim günlükleri korunur; yedek alma mevcut arayüzden yapılabilir.
- Başlangıç kurtarması eklendi. Bekleyen günlük/uyuşmazlık yoksa salt okunur ön kontrol normal açılışı başka sekmenin uzun kilidine sokmaz. Asenkron başlangıçta henüz oluşturulmamış başlık için ölçüm yapılmaz. İki geometrik test DOM hazır olmasını bekler; ölçü/geometri beklentileri gevşetilmez.
- Sürüm/önbellek, ana görev key'i/modeli ve JSON biçimi değişmez. Önceki EV-02 sınırı ve EV-04 açıklamaları korunur. EV-03/05/06'ya müdahale edilmez.

**Önemli işlem sınırı:** Hazırlık kaydı zaten onaylanmış niyeti temsil eder. Kurtarma yeni silme/değiştirme onayı uydurmaz. Kurtarıcıdan önce hiçbir onay verilmemiş bir işlemin günlüğü oluşturulmaz. Geri yükleme önizlemesi ve iptal kontrolü hazırlık öncesinde ve görev yazımından hemen önce denetlenir. Görev yazımından sonra sonuç belirsizse başarı söylenmez, taslak korunur; işlem sonradan kesinleşebilir.

## Testler — yeni koşu

Başlangıç `npm test`: **101/101** başarılı. Prototipin son `npm test` sonucu: **185/185**, başarısız/atlanan yok (101 mevcut + 80 işlem/kesinti kombinasyonu + 4 ek güvenlik kontrolü). Bu sayılar gerçek crash kabulü yerine geçmez.

### Hata enjeksiyonu / birim düzeyi

10 işlem: ekleme, düzenleme, tamamlama, yeniden etkinleştirme, silme, tarih, sıra, birleştirme, tümünü değiştirme, çok satırlı/liste içeren otomatik kayıt taslağı.

| Kesinti sınırı | Sonuç / yöntem |
|---|---|
| Günlük oluşmadan önce | Görev değişmez; sonraki yazma mümkün |
| Günlük oluştuktan sonra | Aynı sonuç kurtarılır; günlük temizlenir |
| Görev yazımından hemen önce | Hazırlık korunarak kapanma simüle edilir; kurtarma tamamlar |
| Görev yazımından hemen sonra | Kesinleştirme hatası; snapshot yeniden idempotent uygulanır |
| Son head / makbuz / temizleme transaction'ından önce | Transaction sınırında hata; eski head + günlük korunur |
| Makbuz yazımı / günlük temizliği esnasında | Gerçek IDB abort testleri ayrıca aşağıdadır; yarım IDB kesinleşmesi yok |
| Kurtarma sürerken tekrar kesinti | İlk kurtarma kesilir, sonraki güvenle tamamlar |
| Kesinleştirme sonrası yanıt kaybı | Birimde kayıt/durum/sıra tekrar uygulanmaz; **gerçek süreç durability testi aşağıdaki nedenle başarısız** |

Birim matrisindeki makbuz/temizlik noktaları aynı atomik transaction'ın sınırıdır; içeride ayrı kalıcı ara durum varmış gibi sunulmaz. Gerçek IDB transaction'ında bu iki farklı talebin atılması ayrıca test edildi. Kota, geçersiz günlük/payload/head, bilinmeyen veri, eski BEFORE/AFTER/ABA görünümü ve iki kurtarıcı kontrolleri vardır.

### Gerçek tarayıcı sonuçları

- **Başarılı:** Gerçek IDBObjectStore üzerinde makbuz put veya pending delete sırasında hata enjeksiyonu; tamamının atomik abort'u, günlüğün korunması, tekrar tamamlanması.
- **Başarılı:** Bir sayfa prepare sonrası gerçekten kapatılır; aynı profil/origin'de iki diğer sayfa aynı günlüğü Web Locks ile seri kurtarır. Silinen görev geri gelmez, sonraki görev yazılabilir.
- **Başarılı:** Gerçek SIGKILL + aynı kalıcı profil yeniden açılışı: `add/prepared`, `complete/prepared`, `delete/written`, `replace/written`. Kesin sonuç, makbuz, günlük temizliği, sonraki gerçek UI yazımı, çevrimdışı açılış ve JSON yedeği kontrol edildi.
- **Başarısız / engelleyici:** `reorder/finalized` sonrasında SIGKILL. Ayrıca `complete/finalized` ve `reorder/finalized` tekrar doğrulaması aynı durability açığını gösterdi. Bu kontroller atlanmadı ve beklenen verileri zayıflatılmadı.
- Tamamı deterministik kesinti kapılarıyla yürütülür. IDB/JS enjeksiyonu ile gerçek process kill birbirinden ayrıdır. Rastgele üretim crash'leri, işletim sistemi güç kaybı veya fiziksel iPhone test edilmedi.

Mevcut 14 betiğin prototipteki son sonuçları aşağıdaki teslim tablosunda kaydedilir. İlk toplu koşu: **7 başarılı / 7 başarısız**; bu ara sonuç başarı sayılmaz. Başarısızlıklar asenkron başlangıçta header ölçümü, henüz hazır olmayan DOM ve kilit arkasında bekleyen başlangıç kurtarmasıydı. Küçük başlangıç guard'ı ve salt okunur preflight uygulandı; testlerin geçerli iddiaları kaldırılmadı. Mimari engel saptandığı için bunun dışına çıkan değişiklik yapılmadı.

**Son tekrar: 14/14 mevcut Chromium betiği başarılı.** Gerçek v24 → v25 ve tarihsel geçişler, veri/JSON/çevrimdışı/marka/görünüm regresyonları bu tekrarın içindedir.

| Betik | Son sonuç |
|---|---|
| `tests/browser_data_integrity.py` | Başarılı |
| `tests/browser_checkbox.py` | Başarılı |
| `tests/browser_post14.py` | Başarılı |
| `tests/browser_interactions.py` | Başarılı |
| `tests/browser_session_features.py` | Başarılı |
| `tests/browser_header.py` | Başarılı |
| `tests/browser_order.py` | Başarılı |
| `tests/browser_multiline.py` | Başarılı |
| `tests/browser_empty_bullets.py` | Başarılı |
| `tests/browser_information.py` | Başarılı |
| `tests/browser_settings_v2.py` | Başarılı |
| `tests/browser_brand.py` | Başarılı |
| `tests/browser_evudo_transition.py` | Başarılı |
| `tests/browser_smoke.py` | Başarılı |

Yeni 15. betik `browser_operation_recovery.py`: **başarısız**; yukarıdaki finalization sonrası veri uyuşmazlığı nedeniyle. Tam test paketinin başarılı olduğu iddia edilmez.

## Depolama, performans ve korunmuş alanlar

Hazırlık sırasında tek geçici sonuç dizisi kadar ek IDB alanı, önce/sonra SHA-256 hesaplama ve IDB prepare/finalize transaction'ları gerekir. Kesinleştirmede büyük payload kaldırılır; yalnız mevcut gerekli içeriksiz form makbuzları kalır. Çöp günlükleri birikmesini engelleyen normal temizlik doğrulandı; fakat temizliğin crash dayanıklılığıyla çeliştiği de doğrudan gösterildi. Yeni görev/adet/JSON sınırı eklenmedi. Kotalar başarısız yazımı engeller, veri sessiz kesilmez. Genel liste render mimarisi değişmedi. Yeni performans benchmark'ı veya FPS ölçümü yapılmadı.

CSS, renkler, SVG/PNG'ler, bilgi/gizlilik içerikleri, storage model/key, backup biçimi, sürüm ve SW versiyonu başlangıç PR commit'iyle aynıdır. Yeni ağ API'si/harici servis/izin/bağımlılık/telemetri/CI yoktur. Test profilleri/süreçleri yalnız sentetik ve geçicidir.

## Kalan risk ve mimari seçenekler

1. **Önerilen kapsam değişikliği:** Görev verisini ve işlem kesinleştirmesini tek IndexedDB transaction'ında tutan **tek yetkili kayıt deposu**. Görev alanları ve JSON yedek biçimi korunabilir. Eski localStorage anahtarındaki veriler kayıpsız başlangıç kaynağı olarak ele alınmalıdır; kalıcı okuma/yazma mimarisindeki bu değişiklik ayrıca onay ve geçiş testleri ister. Bu çalışmada uygulanmadı.
2. **Daha dar ama açık istisna isteyen seçenek:** LocalStorage yanında IDB'de son tam durumu kalıcı kurtarma checkpoint'i olarak tutmak. Bu artık geçici günlük değildir; kalıcı ikinci görev kopyasına izin verilmesini gerektirir. Çok adımlı geri dönüş ve bilinmeyen dış veri politikası ayrıca tasarlanmalıdır. Otomatik uygulanmadı.
3. **Mevcut sınırlara devam:** Doğrulanamayan durumda fail-closed kalır, okunabilir veriler yedeklenebilir; fakat “giderilebilir kesinti kalıcı kayıt engeline dönüşmesin” kabul kriteri karşılanmaz. Çözülmüş sayılması önerilmez.

Sabit birkaç saniye beklemek, localStorage'ı yeniden okumak, API'nin desteklemediği disk kalıcılığını varsaymak, özeti sıfırlamak veya site verilerini silmek çözüm olarak kullanılmadı. Güvenli kurtarma verisi olmadan yeni head'i eski veriye uydurmak tamamlama/sıra kaybını gizler.

WebKit yürütülebilir dosyası ortamda yoktur; WebKit ve fiziksel iPhone/Safari testi yapılmadı. Mevcut 20.000 görev/5 MiB yedek toplam sınırı, EV-03 kontrast, EV-05 geçmiş kimlikleri ve EV-06 performans sınırlamaları önceki kapsam kararlarıyla korunur.

## Bu incelemede değişen dosyalar ve teslim durumu

Prototip: `task-store.js`, `write-guard.js`, `app.js`. Testler: `tests/task-store.test.js`, `tests/interaction.test.js`, `tests/guard-fixture.js` (yeni), `tests/browser_operation_recovery.py` (yeni), başlangıç hazır olma bekleyişi için `tests/browser_header.py`, `tests/browser_settings_v2.py`. Belgeler: README, bu QA raporu, yalnız sentetik süreç kanıtı.

Prototip ve başarısız kabul testi PR'da denetlenebilir şekilde korunur. **PR taslaktır, birleştirmeye hazır değildir.** Release, merge veya Pages yayını yapılmaz. Tamamlanmış işlem günlüğünün güvenle temizlenmesi ile localStorage kalıcılığı arasında kalan bu engel için kullanıcı mimari kapsam kararı beklenir.

---

## Önceki PR tesliminin tarihsel sonuçları (yeni incelemenin sonucu değildir)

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

</details>
