import { APP_VERSION } from './version.js';
import { PUBLIC_CONFIG } from './public-config.js';

// Edit policy dates only when the corresponding text changes. After changing
// privacy, run: node scripts/build-privacy.mjs (npm test checks the static copy).
export const INFORMATION = {
  help: {
    title: 'Yardım', icon: 'help',
    questions: [
      ['Görevlerimi nasıl yönetebilirim?', 'İstediğiniz güne görev ekleyebilirsiniz. Görev metnine veya başındaki yuvarlak işarete dokunarak görevi tamamlayabilir, tekrar dokunarak tamamlanmayı geri alabilirsiniz. Sağdaki üç nokta menüsünden görevi düzenleyebilir, kopyalayabilir, tarihini değiştirebilir veya silebilirsiniz.'],
      ['Görevlerimi nasıl sıralayabilirim?', 'Göreve kısa bir süre (yaklaşık 400 ms) basılı tutarak aynı gün içindeki uygun konuma sürükleyebilirsiniz. Tamamlanan ve tamamlanmayan görevler kendi gruplarında sıralanır. Devreden Görevler bölümünde sürükleme yapılmaz. Klavyede Alt ve yukarı/aşağı oklarını kullanabilirsiniz.'],
      ['Liste özelliği nasıl kullanılır?', 'Görev eklerken veya düzenlerken • Liste butonuyla bulunduğunuz satırı maddeli listeye dönüştürebilirsiniz. Maddeli satırda Enter\'a basarak yeni madde oluşturabilirsiniz. Boş bir maddede Enter\'a, silme tuşuna veya Liste butonuna bastığınızda madde işareti kaldırılır; imleç aynı satırda kalır. Liste butonuna tekrar basarak maddelendirmeyi yeniden açabilirsiniz. Normal satırlarda Enter yalnızca yeni satır oluşturur.'],
      ['Devreden Görevler nedir?', 'Önceki günlerden tamamlanmamış görevler bugünün altındaki Devreden Görevler bölümünde gösterilir. Görevlerin asıl tarihleri değiştirilmez. Az önce tamamladığınız devreden görevi aynı oturumda tekrar işaretleyerek geri alabilirsiniz.'],
      ['Görevlerim başka cihazda görünür mü?', 'Mevcut sürümde kullanıcı hesabı veya cihazlar arası otomatik senkronizasyon bulunmaz. Görevler kullanılan cihazın tarayıcı depolamasında tutulur.'],
      ['Görevlerimi nasıl yedekleyebilirim?', 'Ayarlar bölümünden Verileri Yedekle seçeneğini kullanarak JSON yedeği oluşturabilirsiniz. Dosyanın seçtiğiniz konuma kaydedildiğini kontrol edin. Yedeği Geri Yükle ile dosyayı içe aktarabilir; önizlemeyi inceleyip birleştirmeyi veya mevcut görevlerin yerine yüklemeyi onaylayabilirsiniz.'],
      ['Uygulamayı internetsiz kullanabilir miyim?', 'Gerekli uygulama dosyaları daha önce yüklenmişse uygulamanın temel işlevlerini çevrimdışı kullanabilirsiniz.'],
      ['Uygulamayı nasıl güncellerim?', 'Ayarlar bölümünden Güncellemeleri Kontrol Et seçeneğini kullanabilirsiniz. Yeni sürüm hazır olduğunda güncellemeyi onaylayabilirsiniz. Güncellemeden önce görevlerinizi yedeklemeniz önerilir.']
    ]
  },
  privacy: {
    title: 'Gizlilik ve Veri Güvenliği', icon: 'database', updated: '2026-12-06',
    sections: [
      ['Giriş', ['Evudo, kullanıcıların haftalık görevlerini planlaması ve takip etmesi amacıyla geliştirilmiştir. Bu metin, uygulamanın mevcut sürümünde verilerin nasıl saklandığını ve kullanıldığını açıklar.']],
      ['1. Saklanan veriler', ['Uygulama; görev metinlerini, tarihlerini, tamamlanma durumlarını ve görevleri yönetmek için gerekli teknik tanımlayıcıları cihazınızın yerel depolamasında saklar.', 'Kaydedilmemiş metin taslakları, kurtarma amacıyla sekmeye özel geçici depolamada da tutulabilir. Bu taslakların oturum sonrasında korunması tarayıcının davranışına bağlıdır.', 'Mevcut sürümde kullanıcı hesabı ve cihazlar arası otomatik eşitleme bulunmaz.']],
      ['2. Verilerin kullanım amacı', ['Görev verileri; görev oluşturma, düzenleme, görüntüleme, tamamlama, sıralama ve yedekleme işlevlerini gerçekleştirmek için kullanılır.', 'Mevcut uygulama kodunda reklam, pazarlama veya kullanıcı davranışlarını izleme amacıyla bir analitik sistemi bulunmamaktadır.']],
      ['3. Yerel depolama ve veri güvenliği', ['Görevler kullanılan tarayıcının veya uygulama ortamının IndexedDB veritabanında tutulur. Önceki sürümdeki yerel kayıtlar ilk aktarımın güvenlik kopyası olarak cihazda korunur; bu eski kopya güncellenmez ve yeniden görev kaynağı olarak kullanılmaz.', 'Veriler uçtan uca şifrelenmiş özel bir kasada saklanmaz. Cihaza veya ilgili tarayıcı profiline erişimi olan kişiler verilere erişebilir. Aynı web kökenindeki diğer sayfaların da ilgili tarayıcı depolamasına erişebilmesi mümkündür.', 'Tarayıcı verilerinin silinmesi, cihaz sorunları veya uygulamanın kaldırılması veri kaybına neden olabilir. Bu nedenle düzenli yedekleme önerilir.']],
      ['4. Barındırma ve teknik veriler', ['Uygulamanın mevcut web sürümü GitHub Pages üzerinden sunulmaktadır.', 'Barındırma hizmetinin sağlanması ve güvenliği kapsamında IP adresi gibi teknik ziyaretçi verileri hizmet sağlayıcı tarafından işlenebilir.', 'Bu durum, görev metinlerinin uygulama tarafından sunucuya yüklenmesi anlamına gelmez. İleride barındırma hizmeti değişirse bu bölüm güncellenecektir.']],
      ['5. Verilerin paylaşılması', ['Uygulama, görevlerinizi kendi işlevleri kapsamında üçüncü taraf hizmetlere otomatik olarak göndermez.', 'Yedek dosyası indirme veya paylaşma işlemlerinde dosyanın saklanacağı konumu ya da paylaşılacağı hizmeti kullanıcı belirler. Bu durumda seçilen üçüncü taraf hizmetin kendi gizlilik koşulları geçerli olabilir.']],
      ['6. Verilerin saklanması ve silinmesi', ['Görev verileri, kullanıcı tarafından silinene veya ilgili yerel depolama temizlenene kadar cihazda kalabilir.', 'Uygulama içinden görevler silinebilir. Tarayıcı/site verileri temizlendiğinde yerel görev kayıtları da silinebilir. Geçici taslaklar başarılı kayıt veya açık iptal sonrasında temizlenir; ani sonlandırmalarda kurtarma garanti edilmez.', 'Önceden oluşturulmuş yedek dosyaları cihazda veya kullanıcının seçtiği konumda ayrıca bulunabilir.']],
      ['7. Destek iletişimi', ['Destek veya gizlilik konusunda iletişime geçildiğinde kullanıcı tarafından gönüllü olarak paylaşılan bilgiler, başvurunun değerlendirilmesi ve yanıtlanması amacıyla kullanılabilir.', 'Doğrulanmış iletişim bilgileri tanımlandığında Hakkında ve İletişim bölümünde gösterilir. Destek taleplerinde özel görev içeriklerinizi veya hassas bilgilerinizi paylaşmanız gerekmez.']],
      ['8. Metin güncellemeleri', ['Uygulamanın özellikleri, veri saklama yöntemleri veya kullanılan hizmetler değiştiğinde bu metin güncellenebilir. Güncel metne uygulama üzerinden ulaşılabilir.']]
    ]
  },
  terms: {
    title: 'Kullanım Koşulları', icon: 'list-checks', updated: '2026-12-03',
    sections: [
      ['Giriş', ['Evudo, haftalık görev yönetimi amacıyla sunulan bir uygulamadır.']],
      ['1. Kullanım amacı', ['Uygulamayı görevlerinizi oluşturmak, düzenlemek ve takip etmek için kullanabilirsiniz.']],
      ['2. Kullanıcı verileri', ['Mevcut sürümde görevler cihazın yerel depolamasında saklanır. Kullanıcıların verilerini düzenli olarak yedeklemeleri önerilir.']],
      ['3. Hizmetin sunulması', ['Uygulamanın kesintisiz, hatasız veya her cihazda aynı şekilde çalışacağı garanti edilmez. Geliştirme çalışmaları kapsamında özellikler güncellenebilir.', 'Bu açıklamalar yürürlükteki mevzuattan doğan kullanıcı haklarını ortadan kaldırmaz.']],
      ['4. Değişiklikler', ['Uygulamanın özellikleri ve kullanım koşulları gerektiğinde güncellenebilir.']],
      ['5. İletişim', ['Kullanım koşullarına ilişkin doğrulanmış iletişim bilgileri tanımlandığında Hakkında ve İletişim bölümünden sunulur.']]
    ]
  },
  about: {
    title: 'Hakkında ve İletişim', icon: 'info',
    introduction: 'Haftalık görevlerinizi kolayca ekleyin, tamamlayın ve kişisel alanınıza saygı duyan, bildirimlerle sizi bölmeyen bir uygulamada tek ekranda takip edin.',
    note: 'Uygulamayla ilgili görüşlerinizi, karşılaştığınız sorunları ve geliştirme önerilerinizi paylaşabilirsiniz. Destek taleplerinde özel görev içeriklerinizi veya hassas bilgilerinizi paylaşmanız gerekmez.'
  }
};

export const informationDate = iso => new Intl.DateTimeFormat('tr-TR', {
  day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'
}).format(new Date(`${iso}T12:00:00Z`));

export function renderInformation(name, doc = document, config = PUBLIC_CONFIG) {
  const page = INFORMATION[name];
  const make = (tag, text) => { const node = doc.createElement(tag); if (text !== undefined) node.textContent = text; return node; };
  const content = make('article'); content.className = 'info-document';
  if (page.updated) {
    const updated = make('p', `Son güncelleme: ${informationDate(page.updated)}`); updated.className = 'info-updated'; content.append(updated);
  }
  for (const [question, answer] of page.questions ?? []) {
    const item = make('details'); item.append(make('summary', question), make('p', answer)); content.append(item);
  }
  for (const [heading, paragraphs] of page.sections ?? []) {
    const section = make('section'); section.append(make('h3', heading));
    for (const text of paragraphs) section.append(make('p', text));
    content.append(section);
  }
  if (name === 'privacy') {
    const link = make('a', 'Gizlilik metnini ayrı sayfada aç'); link.href = './privacy.html'; link.target = '_blank'; link.rel = 'noopener noreferrer'; content.append(link);
  }
  if (name === 'about') {
    content.append(make('h3', config.appName), make('p', page.introduction));
    const list = make('dl');
    const row = (label, text, href) => {
      if (!text?.trim()) return;
      const value = make('dd');
      if (href) { const link = make('a', text); link.href = href; if (!href.startsWith('mailto:')) { link.target = '_blank'; link.rel = 'noopener noreferrer'; } value.append(link); }
      else value.textContent = text;
      list.append(make('dt', label), value);
    };
    row('Uygulama adı', config.appName); row('Uygulama sürümü', APP_VERSION);
    row('Geliştirici / Yayımcı', config.publisher);
    for (const [label, email] of [['Destek ve geri bildirim', config.supportEmail], ['Gizlilik başvuruları', config.privacyEmail]]) {
      if (typeof email === 'string' && /^[^\s@<>:]+@[^\s@<>:]+\.[^\s@<>:]+$/.test(email)) row(label, email, `mailto:${email}`);
    }
    if (typeof config.projectUrl === 'string' && config.projectUrl.startsWith('https://github.com/')) row('Proje sayfası', config.projectUrl, config.projectUrl);
    content.append(list, make('p', page.note));
  }
  return content;
}
