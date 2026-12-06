import { icon } from './icons.js';
import { APP_VERSION } from './version.js';
import { dateKey } from './dates.js';
import { createBackup, parseBackup, previewMerge, MAX_BACKUP_BYTES } from './backup.js';
import { setupUpdates } from './updates.js';
import { INFORMATION, renderInformation } from './information.js';

export function setupSettings({ getTasks, commitTasks, beforeOpen, afterClose, prepareUpdate }) {
  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const action = (className, text, handler) => {
    const node = make('button', className, text);
    const name = className.includes('export-backup') ? 'download' : className.includes('import-backup') ? 'upload' : className.includes('check-updates') || className.includes('activate-update') ? 'refresh' : className === 'sheet-close' ? 'x' : null;
    if (name) {
      node.replaceChildren(icon(name));
      if (className !== 'sheet-close') node.append(make('span', 'setting-copy', text));
    }
    node.type = 'button';
    node.addEventListener('click', handler);
    return node;
  };
  const dialog = make('dialog', 'settings-sheet');
  dialog.setAttribute('aria-labelledby', 'settings-title');
  const title = make('h2', '', 'Ayarlar'); title.id = 'settings-title';
  const close = action('sheet-close', '×', () => dialog.close());
  close.setAttribute('aria-label', 'Ayarları kapat');
  const top = make('div', 'sheet-heading'); top.append(title, close);
  const back = action('sheet-back', '', () => leaveScreen(true));
  back.append(icon('chevron-left')); back.hidden = true;
  back.setAttribute('aria-label', 'Ayarlara dön'); top.prepend(back);
  const status = make('p', 'settings-status settings-feedback'); status.setAttribute('role', 'status');
  const report = (text, anchor) => {
    if (screen === 'menu' && anchor) { menuFeedback = { text, anchor }; anchor.after(status); }
    else if (screen !== 'menu') dialog.append(status);
    status.hidden = screen === 'information'; status.textContent = text;
  };
  let opener, scrollY = 0, incoming = null, snapshot = null, fileSequence = 0;
  let screen = 'menu';
  let menuFeedback = { text: '', anchor: null };
  const preview = make('section', 'restore-preview'); preview.hidden = true;
  const summary = make('p', 'restore-summary');
  const mode = make('select', 'restore-mode');
  mode.setAttribute('aria-label', 'Geri yükleme yöntemi');
  for (const [value, text] of [['merge', 'Mevcut görevlerle birleştir'], ['replace', 'Tümünü değiştir (gelişmiş)']]) {
    const option = make('option', '', text); option.value = value; mode.append(option);
  }
  const warning = make('p', 'replace-warning', 'Dikkat: Bu cihazdaki tüm görevler değiştirilecek. Önce ayrıca yedek alın; dosyanın gerçekten kaydedildiğini kendiniz kontrol edin.');
  warning.hidden = true;
  const second = make('div', 'replace-confirmation'); second.hidden = true;
  second.append(make('p', '', 'İkinci onay: Mevcut tüm görevlerin yerine bu yedeği yüklemek istediğinizden emin misiniz?'));
  const final = action('danger-confirm', 'Evet, tüm görevleri değiştir', () => restore(true));
  second.append(final);
  const apply = action('restore-apply', 'Birleştirmeyi Onayla', () => {
    if (mode.value === 'replace') { second.hidden = false; final.focus({ preventScroll: true }); }
    else restore(false);
  });
  mode.addEventListener('change', () => {
    second.hidden = true; warning.hidden = mode.value !== 'replace';
    apply.textContent = mode.value === 'replace' ? 'Değiştirme işlemine devam et' : 'Birleştirmeyi Onayla';
  });
  const cancel = action('restore-cancel', 'Geri yüklemeyi iptal et', () => leaveScreen(true));
  preview.append(summary, mode, warning, apply, second, cancel);
  function resetImport() {
    incoming = null; snapshot = null; preview.hidden = true; second.hidden = true;
    mode.value = 'merge'; warning.hidden = true; apply.textContent = 'Birleştirmeyi Onayla';
  }
  async function readPreview(sequence = fileSequence) {
    const current = await getTasks();
    if (sequence !== fileSequence || !incoming) return null;
    snapshot = JSON.stringify(current);
    const result = previewMerge(current, incoming);
    summary.textContent = `Yedek: ${result.total} görev · Cihazda: ${result.current} · Yeni: ${result.added} · Aynı: ${result.identical} · Çakışan: ${result.conflicts}. Birleştirmede ${result.added} görev eklenecek; ${result.conflicts} çakışmada mevcut kayıt korunacak.`;
    return result;
  }
  let restoring = false;
  async function restore(replace) {
    if (!incoming || restoring) return;
    restoring = true; apply.disabled = final.disabled = true;
    const sequence = fileSequence, approved = incoming, approvedSnapshot = snapshot;
    const valid = () => sequence === fileSequence && dialog.open && screen === 'restore';
    try {
      // Recheck after the preview: another tab must not be silently overwritten.
      const current = await getTasks();
      if (JSON.stringify(current) !== snapshot) {
        await readPreview(sequence); second.hidden = true;
        report('Cihazdaki görevler değişti. Güncel önizlemeyi kontrol edip yeniden onaylayın.'); return;
      }
      if (!await prepareUpdate()) { report('Açık görev taslağı kaydedilemedi. Geri yükleme yapılmadı.'); return; }
      if (!valid()) return;
      if (JSON.stringify(await getTasks()) !== approvedSnapshot) {
        await readPreview(sequence); second.hidden = true;
        report('Taslak kaydedildi. Güncellenen önizlemeyi yeniden onaylayın.'); return;
      }
      const next = replace ? approved : previewMerge(current, approved).tasks;
      const saved = await commitTasks(next, approvedSnapshot, valid);
      if (!valid()) return;
      if (!saved) { await readPreview(sequence); second.hidden = true; report('Kaydedilemedi. Önceki görevler korundu. Güncel önizlemeyi kontrol edip yeniden onaylayın.'); return; }
      leaveScreen(true); report('Geri yükleme tamamlandı. Görevler bu cihazda kaydedildi.', importButton);
    } catch { report('Mevcut görevler okunamadı. Hiçbir kayıt değiştirilmedi.'); }
    finally { restoring = false; apply.disabled = final.disabled = false; }
  }
  const file = make('input', 'backup-file'); file.type = 'file'; file.accept = '.json,application/json'; file.hidden = true;
  file.addEventListener('change', async () => {
    const sequence = ++fileSequence;
    resetImport();
    const selected = file.files?.[0];
    if (!selected) return;
    try {
      if (selected.size > MAX_BACKUP_BYTES) throw new Error('Yedek en fazla 5 MB olabilir.');
      const parsed = parseBackup(await selected.text());
      if (sequence !== fileSequence || !dialog.open) return;
      incoming = parsed; if (!await readPreview(sequence) || sequence !== fileSequence || !dialog.open) return; enterScreen('restore', importButton, 'Yedeği Geri Yükle');
      report('Dosya doğrulandı. Henüz hiçbir kayıt değiştirilmedi.');
    } catch (error) { if (sequence === fileSequence && dialog.open) { leaveScreen(true); report(error.message, importButton); } }
    finally { if (sequence === fileSequence) file.value = ''; }
  });
  async function exportData(anchor = exportButton) {
    const origin = screen;
    const feedback = text => { if (dialog.open && screen === origin) report(text, anchor); };
    try {
      const text = createBackup(await getTasks());
      const name = `evudo-haftalik-gorevler-${dateKey(new Date())}.json`;
      const blob = new File([text], name, { type: 'application/json' });
      if (navigator.canShare?.({ files: [blob] }) && navigator.share) {
        await navigator.share({ files: [blob], title: 'Evudo yedeği' });
        feedback('Paylaşım penceresi kapandı. Yedeğin seçtiğiniz konuma kaydedildiğini kontrol edin.');
      } else {
        const url = URL.createObjectURL(blob);
        const link = make('a'); link.href = url; link.download = name;
        document.body.append(link); link.click(); link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 60000);
        feedback('Yedek dosyası indirmeye sunuldu. Cihazınıza kaydedildiğini kontrol edin.');
      }
    } catch (error) { feedback(error.name === 'AbortError' ? 'Paylaşım iptal edildi; görevler değişmedi.' : 'Yedek oluşturulamadı. Görevleriniz değişmedi.'); }
  }
  const exportButton = action('export-backup sheet-action', 'Verileri Yedekle', () => exportData());
  const importButton = action('import-backup sheet-action', 'Yedeği Geri Yükle', () => file.click());
  const check = action('check-updates sheet-action', 'Güncellemeleri Kontrol Et', () => updates.check());
  const activate = action('activate-update sheet-action', 'Şimdi Güncelle', () => confirmUpdate(activate));
  activate.hidden = true;
  const version = make('p', 'app-version', `Evudo · ${APP_VERSION}`);
  const content = make('div', 'settings-content');
  const dataGroup = make('section', 'settings-group');
  dataGroup.append(make('h3', 'settings-section-title', 'Veriler ve güncelleme'), exportButton, importButton, file, check, activate);
  const informationGroup = make('section', 'settings-group');
  informationGroup.append(make('h3', 'settings-section-title', 'Yardım ve bilgi'));
  content.append(dataGroup, informationGroup);
  let informationOpener = null, menuScroll = 0;
  const information = make('section', 'settings-information'); information.hidden = true;
  for (const [name, page] of Object.entries(INFORMATION)) {
    const entry = action(`information-${name} sheet-action`, '', () => {
      const document = renderInformation(name);
      if (name === 'about') {
        const logo = make('img', 'settings-about-logo');
        logo.src = './icons/evudo-logo-v16.svg'; logo.alt = 'Evudo'; logo.width = 1200; logo.height = 325;
        document.querySelector('h3').replaceChildren(logo);
      }
      information.replaceChildren(document);
      enterScreen('information', entry, page.title);
      dialog.setAttribute('data-information', name);
    });
    entry.append(icon(page.icon), make('span', 'setting-copy', page.title), icon('chevron-right'));
    informationGroup.append(entry);
  }
  content.append(version);
  function enterScreen(next, source, heading) {
    if (screen === 'menu') { menuScroll = dialog.scrollTop; informationOpener = source; }
    if (next !== 'restore') { fileSequence++; resetImport(); }
    screen = next;
    if (next !== 'information') { information.replaceChildren(); dialog.removeAttribute('data-information'); }
    content.hidden = true; information.hidden = next !== 'information';
    preview.hidden = next !== 'restore'; confirmation.hidden = next !== 'update';
    back.hidden = false; status.hidden = next === 'information'; dialog.append(status);
    dialog.setAttribute('data-screen', next);
    title.textContent = heading; title.tabIndex = -1;
    close.setAttribute('aria-label', `${heading} ekranını kapat`);
    dialog.scrollTop = 0; title.focus({ preventScroll: true });
  }
  function leaveScreen(restoreFocus) {
    fileSequence++; resetImport(); file.value = ''; screen = 'menu';
    information.hidden = true; information.replaceChildren(); back.hidden = true;
    confirmation.hidden = true; dialog.removeAttribute('data-screen'); status.textContent = menuFeedback.text;
    menuFeedback.anchor?.after(status);
    content.hidden = false; status.hidden = false; dialog.removeAttribute('data-information');
    title.textContent = 'Ayarlar'; close.setAttribute('aria-label', 'Ayarları kapat');
    if (restoreFocus) { dialog.scrollTop = menuScroll; informationOpener?.focus({ preventScroll: true }); }
  }
  const confirmation = make('section', 'update-confirmation'); confirmation.hidden = true;
  confirmation.append(make('p', 'settings-status', 'Uygulamayı güncellemeden önce görevlerinizi yedeklemeyi değerlendirin. Mevcut verileriniz normalde korunur ancak yedek almak ek güvence sağlar.'));
  const backupFirst = action('update-backup sheet-action', 'Verileri Yedekle', () => exportData(backupFirst));
  backupFirst.replaceChildren(icon('download'), make('span', 'setting-copy', 'Verileri Yedekle'));
  const postpone = action('update-confirm-later sheet-action', 'Daha Sonra', () => { updates.later(); dialog.close(); });
  const proceed = action('update-confirm-continue sheet-action', 'Güncellemeye Devam Et', () => updates.apply());
  postpone.replaceChildren(icon('history'), make('span', 'setting-copy', 'Daha Sonra'));
  proceed.replaceChildren(icon('refresh'), make('span', 'setting-copy', 'Güncellemeye Devam Et'));
  confirmation.append(backupFirst, postpone, proceed);
  function confirmUpdate(source) {
    open(source);
    enterScreen('update', activate, 'Güncelleme Hazır');
    report(''); backupFirst.focus({ preventScroll: true });
  }
  dialog.append(top, content, information, preview, confirmation, status);
  document.body.append(dialog);
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientY < rect.top || event.clientY > rect.bottom || event.clientX < rect.left || event.clientX > rect.right) dialog.close();
  });
  dialog.addEventListener('close', () => {
    leaveScreen(false); informationOpener = null;
    content.hidden = false; confirmation.hidden = true;
    title.textContent = 'Ayarlar'; close.setAttribute('aria-label', 'Ayarları kapat');
    document.body.style.position = ''; document.body.style.top = ''; document.body.style.width = '';
    window.scrollTo({ top: scrollY, behavior: 'instant' });
    afterClose(); opener?.focus({ preventScroll: true });
  });
  function open(source) {
    if (dialog.open) return;
    beforeOpen(); opener = source; scrollY = window.scrollY;
    document.body.style.position = 'fixed'; document.body.style.top = `-${scrollY}px`; document.body.style.width = '100%';
    dialog.showModal(); close.focus({ preventScroll: true });
  }
  const banner = make('aside', 'update-banner'); banner.hidden = true;
  banner.setAttribute('aria-label', 'Güncelleme Hazır');
  banner.setAttribute('aria-live', 'polite');
  banner.append(make('strong', '', 'Güncelleme Hazır'), make('p', '', 'Uygulamanın yeni bir sürümü hazır.'));
  const later = action('update-later', 'Daha Sonra', () => updates.later());
  const now = action('update-now', 'Şimdi Güncelle', () => confirmUpdate(now));
  const preserveDraft = () => {
    beforeOpen();
    setTimeout(() => { if (!dialog.open) afterClose(); }, 0);
  };
  now.addEventListener('pointerdown', preserveDraft);
  banner.append(later, now); document.body.append(banner);
  const updates = setupUpdates({
    onStatus: text => {
      if (screen !== 'menu') menuFeedback = { text, anchor: check };
      if (screen === 'menu' || screen === 'update') report(text, check);
    },
    onReady: value => { banner.hidden = !value; activate.hidden = !value; }, prepareUpdate: async () => screen === 'update' && dialog.open && await prepareUpdate() && screen === 'update' && dialog.open
  });
  return { open, isOpen: () => dialog.open, preserveDraft };
}
