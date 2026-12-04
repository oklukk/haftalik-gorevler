# Evudo V15 — marka geçişi denetimi

4 Aralık 2026. Kaynak: GitHub'dan yeni alınan `main` = `97e84b8f1e64ea51ec8666eaaec2dfa9638bc3a5` (1.12.0 / PWA v20). Hazır entegrasyon dalı `feat/evudo-brand-transition`, başlangıç commit'i `0089c2fbe8f574eda8581bf42604cffd5ae24b22`; hedef 1.13.0 / v21. Yeni bir geliştirme dalı açılmadı. Hazırlanmış ürün entegrasyonu yeniden yazılmadı.

Bu klasör yalnız QA kanıtıdır. Marka Kimliği Kılavuzu ve marka dosya paketi değiştirilmedi. Görsellerdeki bütün görevler sentetik test kayıtlarıdır.

## Marka ve SVG

- Başlık, manifest name/short_name, iOS başlığı, erişilebilir logo adı, Hakkında/politika/README: **Evudo**.
- Sabit sekme başlığı: **Evudo - Haftalık görevler**. Hafta geçişleri ve dört bilgi ekranının tamamında değişmediği gerçek tarayıcıda denetlendi.
- İndirme: `evudo-haftalik-gorevler-YYYY-AA-GG.json`; paylaşım başlığı: `Evudo yedeği`. JSON formatı `haftalik-gorevler`, sürümü 1 ve görev alanları aynıdır.
- Onaylı açıklama index, manifest, README ve Hakkında metinlerinde aynen korunuyor: “Haftalık görevlerinizi kolayca ekleyin, tamamlayın ve kişisel alanınıza saygı duyan, bildirimlerle sizi bölmeyen bir uygulamada tek ekranda takip edin.”
- Aktif uygulama kaynaklarında Envudo/V8 referansı yok. `icons/envudo-logo-v8.svg` değiştirilmeden bırakılmış, aktif başlıkta veya v21 shell listesinde kullanılmayan tarihsel bir dosyadır. Eski isimler yalnız bu tarihsel dosyada ve eski sürüm/yedek geçiş testlerinde bulunur. Tarihsel commit/sürüm listeleri ana dalla karşılaştırıldı; önceki kayıtlar korunup yalnız v20 referansı eklendi.

`icons/evudo-logo-v15.svg` SHA-256:

```text
caded3cdca53e165bd830b61ad32cdcac8602c78943f677479167b24e0c59c03
```

Bu değer, **değiştirilmeyen mevcut marka testindeki beklenen değerle** ve başlangıç `0089c2f` dosya baytlarıyla eşleşiyor. SVG kaynak dosyası düzenlenmedi, optimize/format edilmedi veya bir raster dosyayla değiştirilmedi.

**Bağımsız onaylı V15 kaynak dosyası erişilebilir değildi.** Bu nedenle hash eşleşmesi bağımsız kaynak/orijinallik doğrulaması olarak sunulmuyor. V12/V14 orijinalleriyle bağımsız geometri karşılaştırması da yapılamadı.

İçerik denetimi: 1200×325 px; arka plan şekli yok, çizgiler fill=none; tek `userSpaceOnUse` dikey gradyan, x1=x2=0; duraklar 0% #75A67A, 28% #75A67A, 100% #4F8659. E/V/UDO aynı gradyana bağlı. HTTP üzerinden özgün SVG'nin 1200×325 tarayıcı görüntüsünde köşelerin alpha değeri 0; çizim sınırı `(43,44)–(1157,281)`, tuval dışına taşma/kırpılma yok. Bu inceleme bağımsız onaylı kaynak eksikliğinin yerine geçmez.

## Yerleşim

320/360/375/390/412/768/1440 px × 568/667/844 px: 21 görünümde ana dal ve yeni sürüm birlikte ölçüldü.

| Öğe | Yayındaki Envudo | Evudo |
|---|---:|---:|
| Logo genişliği | 132 px | 132 px |
| Logo yüksekliği | 42 px | 35,75 px |
| Logo üst Y, safe-area 0 | 5 px | 8,125 px |
| Marka / hafta satırı | 52 / 52 px | 52 / 52 px |
| Ortak başlık | 108 px | 108 px |
| Ayarlar görseli | 40×40 px | 40×40 px |
| Ayarlar gerçek hit alanı | 44×44 px | 44×44 px |

Logo solda, oranı korunmuş ve dikey ortalıdır. Bütün 21 görünümde marka/hafta/header/gear kutularının koordinat ve boyutları ana dalla birebir aynı; yalnız onaylı yeni logonun kendi yüksekliği değişmiştir. Yatay taşma yok. Ayarlar simgesi, metin tipografisi ve renk paleti değişmedi. 132 px ölçü kendiliğinden değiştirilmedi.

## Test sonuçları

Node.js **v24.22.1** (gereken ≥20). Başlangıç `npm test`: **81/81**. Son `npm test`: **82/82**, 0 fail / 0 skipped / 0 cancelled. Yeni test SVG'nin saydam zemin/tek dikey gradyan yapısını ek olarak korur; mevcut hash beklentisi değiştirilmedi.

| Chromium betiği | Sonuç |
|---|---|
| browser_brand.py | PASS |
| browser_header.py | PASS |
| browser_information.py | PASS |
| browser_smoke.py | PASS |
| browser_interactions.py | PASS |
| browser_session_features.py | PASS |
| browser_checkbox.py | PASS |
| browser_order.py | PASS |
| browser_multiline.py | PASS |
| browser_post14.py | PASS |
| browser_empty_bullets.py | PASS |
| browser_evudo_transition.py (yeni) | PASS |

12 betiğin son çalışmaları çıkış kodu 0 ile tamamlandı. Görev oluşturma/düzenleme/tamamlama/silme/tarih/kopyalama, 400 ms dokunmatik/fare sürükleme, karışık tamamlanma grupları, oturum sırası, gün/hafta/bugün, devredenler, liste/IME/Undo/Redo, kota/taslak, güvenli JSON önizleme/birleştirme/iki onay, Ayarlar/dört bilgi ekranı/odak/kaydırma ve bağımsız gizlilik/çevrimdışı regresyonları geçti.

Görsel karşılaştırma görevlere yuvarlaklar dahil tam piksel ve geometri kontrolü uyguluyor. Önceden onaylanmış Ayarlar boyut normalizasyonu korunuyor; bu marka görevi için yeni bir maske veya tolerans eklenmedi. Mevcut görsel baseline commit'i değiştirilmedi. Eski sürümlerden geçiş fixture'ları topluca yeni marka adına çevrilmedi.

### v20 → v21 ve yedekler

Yeni test, GitHub'daki yayımlanmış v20 commit'ini gerçek service worker ile kurar; tamamlanmış/tamamlanmamış, geçmiş/gelecek, çok satırlı/son boş maddeli ve manuel sırası C/B/A olan sentetik kayıtlar ekler. Eski uygulamadan **gerçek Envudo JSON indirmesi** alır, sonra aynı URL'deki dosyaları v21 ile değiştirir:

1. Yeni worker waiting durumunda kalır; açık sayfa onaysız yenilenmez.
2. Yedek hatırlatması açılır. Yalnız yedek indirmek etkinleştirme mesajı göndermez.
3. Daha Sonra eski sürümde kalır; kullanıcı yeniden kontrol ederek güncellemeye dönebilir.
4. İkinci açık pencere etkinleştirmeyi engeller; kapatıldıktan sonra açık onayla v21 etkinleşir.
5. Geçişte **bütün localStorage anahtar/değerleri ve ham görev JSON dizesi bayt düzeyinde aynı** kalır. Kimlik/tarih/metin/completed ve kalıcı manuel sıra korunur; normal günlük gruplama C/A/B olur.
6. Yeni Evudo indirmesinin JSON alanları/format/sürüm/görevleri eski yedekle aynı; yalnız dosya adı yenidir. Eski `envudo-...json`, önizlemede 5 aynı / 0 yeni / 0 çakışan gösterir, açık birleştirme ile yüklenir ve kayıtlar çoğalmaz.
7. Kullanıcı tıklamasıyla başlatılan paylaşımın `Evudo yedeği` başlığı, yeni dosya adı ve içeriği Web Share API test dublörüyle doğrulanır. Gerçek OS paylaşım penceresi test edildiği iddia edilmez.
8. v21 önbelleğindeki V15 baytları kaynakla aynı; v20 cache'i kaldırılmıştır. Çevrimdışı yeniden yüklemede Evudo başlığı, doğru logo ve eski kayıtlar korunur.

Mevcut smoke testi ayrıca v1/v2/v3/v5/v7/v10/v11/v12/v13/v14/v15/v16/v17/v18/v19/**v20 → v21** geçişlerinin tamamında shell ve ikon dosyalarını bayt düzeyinde karşılaştırır; eski görevleri ve çevrimdışı açılışı doğrular. Gerçek waiting worker, erteleme, iki giriş noktasında kullanıcı onayı, taslak kaydı/kota engeli, çoklu pencere güvenliği testleri de geçti.

## İlk başarısızlık ve düzeltme

İlk çok satırlı testte, native modal kapandıktan sonraki asenkron close işleyicisi tamamlanmadan form elle odaklandı; textarea sonradan yerinden kaldırılınca Escape adımı zaman aşımına uğradı. Ayarlar ve görev uygulama kodları ana dalla aynıydı; ayrıca ana dalın aynı testi ayrı çalıştırmada geçti. Ürün davranışı değiştirilmedi. Test, uygulamanın body kilidini bırakmasını bekleyip **taslağın hâlâ aynı olduğuna ek assertion** koyacak şekilde düzeltildi. Ardından desktop ve touch senaryoları geçti. Test/senaryo kaldırılmadı veya başarılı göstermek için zayıflatılmadı.

Yeni geçiş testi de ertelemeden sonra gerçek UI akışındaki “Güncellemeleri Kontrol Et” adımını kullanır; gizlenmiş eylemi zorla tıklatmaz. Son durumda başarısız kalan test yoktur.

## Değişmeyen dosyalar ve güvenlik

Ana dalla bayt düzeyinde eşit: `styles.css`, V2-C `icons/icon.svg`, dört PWA/Apple PNG, `icons.js`, `storage.js`, `backup.js`, `drafts.js`, `task-order.js`, `drag-order.js`, `updates.js`, `bullet-list.js`, `dates.js`, `package.json`, ikon üreticisi ve `AGENTS.md`. Manifest'te yalnız name/short_name değişir; ID/start_url/scope ve bütün diğer alanlar aynıdır. `app.js` yalnız logo src/alt, `settings.js` yalnız görünen yedek adı/paylaşım başlığı bakımından farklıdır. Tarayıcı testleri bu akışları da gerçekten çalıştırır.

Depo adı, Pages yolu, yerel görev/taslak anahtarları, JSON formatı/sürümü ve görev alanları aynı. Yeni bağımlılık, dış servis/font, analitik/telemetri/bildirim/izin, uygulama API çağrısı veya görev veri aktarımı eklenmedi. Diff güvenli DOM, yıkıcı depolama, yeni ağ işlemi ve yaygın gizli bilgi örüntüleri açısından incelendi; böyle bir ekleme bulunmadı. Bu bağımsız bir güvenlik sertifikası/penetrasyon testi değildir. Kullanıcıların gerçek telefon verilerine erişilmedi.

Başlangıç dal commit'inin author/committer adreslerinin GitHub noreply olduğu doğrulandı. Denetim commit'i de mevcut doğrulanabilir noreply kimliğiyle oluşturulur; gerçek e-posta çıktıya yazılmaz. `git diff --check` temiz. Zorla gönderim, main gönderimi, merge veya Pages yayını yapılmadı.

## Tamamlanamayan kontroller ve değerlendirme

- Bağımsız onaylı V15, V12 ve V14 orijinal dosyaları erişilebilir değildi; repo hash eşleşmesi bağımsız kaynak onayı sayılmıyor.
- Fiziksel iPhone/Safari, gerçek iOS standalone PWA, gerçek OS paylaşım penceresi/ana ekran ikon yenilenmesi test edilmedi. Chromium mobile/touch bu testler olarak sunulmaz.
- Header betiği safe-area'yı mevcut 28 px test CSS'iyle simüle eder; bu Chromium'da gerçek CDP env() override yoktur. Gerçek cihaz safe-area testi değildir.
- Marka adı uygunluk/tescil araştırması kapsam dışıdır ve yapılmadı.

Zorunlu otomatik ve Chromium kabul kontrolleri tamamlandı, devam eden kritik hata saptanmadı. **İnsan incelemesi ve kullanıcı onayına hazırdır**; bağımsız kaynak ve fiziksel cihaz sınırları ayrıca değerlendirilmelidir. Bu rapor birleştirme/yayın onayı değildir.

## Görsel kanıtlar

[320 px](320.png) · [390 px](390.png) · [768 px](768.png)

Bu PNG'ler son v21 uygulamasının değiştirilmemiş Chromium ekran görüntüleridir; yalnız sentetik test görevleri içerir.
