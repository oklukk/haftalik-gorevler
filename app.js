import { createSessionOrder } from './task-order.js';
import { createTaskStore, addTask, editTaskText, completeTask, moveTaskDate, deleteTask, reorderTasks, restoreTasks, WRITE_UNAVAILABLE } from './task-store.js';
import { setupTaskDrag } from './drag-order.js';
import { setupBulletList } from './bullet-list.js';
import { createDraftJournal, draftRecovery } from './drafts.js';
import { icon } from './icons.js';
import { setupSettings } from './settings.js';
import { dateKey, parseDate, weekDays, shortDate, fullDate, weekLabel, shiftWeek, weekTitle } from './dates.js';
import { storageKey, makeTask, normalizeTaskText, withTrailingBulletSpace, MAX_TASK_TEXT_LENGTH, TASK_TEXT_LIMIT_ERROR } from './storage.js';

const app = document.querySelector('#app');
const notice = document.querySelector('#notice');
const basePath = new URL('./', import.meta.url).pathname;
const key = storageKey(basePath);
const taskStore = createTaskStore({ storage: () => localStorage, key, locks: navigator.locks });
const drafts = createDraftJournal(() => sessionStorage, basePath);
const handoffPrefix = `haftalik-gorevler:pending:v1:${basePath}:`;
let inheritedHandoffs = [];
function handoffJournal(token) {
  return { token, ...createDraftJournal(() => ({
    getItem: () => localStorage.getItem(token),
    setItem: (_, value) => localStorage.setItem(token, value),
    removeItem: () => localStorage.removeItem(token)
  }), basePath) };
}
let tasks = [];
let canWrite = true;
let visibleToday = dateKey(new Date());
let selectedWeek = weekDays()[0];
let editor = null;
let recoveringDraft = false;
const expandedDays = new Map();
const dayLists = new Map();
const daySections = new Map();
// View state only: no duplicate task records or changes to original dates.
const retainedCompleted = new Set();
const sessionOrder = createSessionOrder();
let orderResetPending = false;
let carryOpen = true;
let header, todayButton, carryHost;
let framePending = false;
let settings;
let holdEditor = false;
let taskDrag;
let taskDialog, menuOpener, menuScroll = 0, menuLocked = false;
let menuSequence = 0, copyTimer;
const copyNotice = document.createElement('p');
copyNotice.className = 'copy-notice'; copyNotice.hidden = true;
copyNotice.setAttribute('aria-hidden', 'true'); document.body.append(copyNotice);
// Keep the live region in the accessibility tree, including between notices.
const copyAnnouncement = document.createElement('p'); copyAnnouncement.className = 'sr-only copy-announcement';
copyAnnouncement.setAttribute('role', 'status'); document.body.append(copyAnnouncement);

function showNotice(message) {
  if (notice.textContent !== message) notice.textContent = message;
  notice.hidden = false;
}
let writeError = '';
if (!taskStore.supported) showNotice(WRITE_UNAVAILABLE);
async function persist(operation, signal, intent) {
  try {
    tasks = await taskStore.change(operation, signal, intent);
    canWrite = true;
    sessionOrder.sync(tasks);
    if (taskStore.legacyChanged) showNotice('Eski uygulama kaydı aktarım sonrasında değişti. Yeni görevleriniz IndexedDB’de korunuyor; eski pencereleri kapatın ve kayıtları ayrı yedekleyip inceleyin.');
    else notice.hidden = true;
    writeError = '';
    return true;
  } catch (error) {
    if (error.name === 'AbortError' && signal?.aborted) return null;
    writeError = error.userMessage ?? 'Görev kaydedilemedi. Cihazın boş alanını ve tarayıcının depolama iznini kontrol edip yeniden deneyin.';
    showNotice(writeError);
    // Surface the latest records without losing a conflicting open form.
    syncExternalTasks(false);
    return false;
  }
}
async function syncExternalTasks(render = true) {
  const wasWritable = canWrite;
  try {
    const { tasks: latest, legacyChanged } = await taskStore.read();
    canWrite = true;
    if (legacyChanged) showNotice('Eski uygulama kaydı aktarım sonrasında değişti. Yeni görevleriniz korunuyor. Eski pencereleri kapatın ve Ayarlar’dan güncel görevlerinizi yedekleyin.');
    if (wasWritable && JSON.stringify(latest) === JSON.stringify(tasks)) return;
    tasks = latest; sessionOrder.sync(tasks);
    checkpointDraft();
    if (render && header) {
      const y = window.scrollY;
      refreshTasks(true); window.scrollTo({ top: y, behavior: 'instant' });
    }
  } catch (error) { canWrite = false; showNotice(error.userMessage ?? 'Bu cihazdaki görevler okunamadı. Hiçbir kayıt değiştirilmedi; yeniden açmadan önce verilerinizi koruyun.'); }
}
window.addEventListener('storage', event => {
  if ((event.key === key || event.key === null) && event.storageArea === localStorage) syncExternalTasks();
});
function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function button(className, text, label) {
  const node = element('button', className, text);
  node.type = 'button';
  if (label) node.setAttribute('aria-label', label);
  return node;
}
function disclosure(control, open) {
  control.setAttribute('aria-expanded', String(open));
  const arrow = element('span', 'chevron');
  arrow.append(icon(open ? 'chevron-up' : 'chevron-down', document));
  arrow.setAttribute('aria-hidden', 'true');
  control.append(arrow);
}
function taskRow(task, carry = false) {
  const item = element('li', 'task-row');
  const control = element('div', 'task');
  control.setAttribute('data-completed', String(task.completed));
  control.setAttribute('data-task-id', task.id);
  const toggle = button('task-toggle', undefined, `${task.text} — ${task.completed ? 'Tamamlanmayı geri al' : 'Tamamla'}`);
  toggle.setAttribute('aria-pressed', String(task.completed));
  toggle.disabled = !canWrite;
  if (!carry) {
    toggle.setAttribute('aria-keyshortcuts', 'Alt+ArrowUp Alt+ArrowDown');
    toggle.setAttribute('aria-description', 'Sıralamak için basılı tutup sürükleyin; klavyede Alt ve yukarı veya aşağı oklarını kullanın.');
  }
  const mark = element('span', 'task-mark');
  mark.setAttribute('aria-hidden', 'true');
  mark.append(icon('circle', document), icon('check', document));
  const text = element('span', 'task-content');
  text.append(element('span', 'task-text', task.text));
  if (carry) {
    const date = parseDate(task.date);
    text.append(element('small', 'task-date', date ? `${shortDate(date)} ${date.getFullYear()}` : task.date));
  }
  toggle.append(mark, text); control.append(toggle);
  // Keep the clicked action alive until its click can finish the previous form.
  // Otherwise blur autosave can replace the row between pointerdown and click.
  toggle.addEventListener('pointerdown', preserveTaskDraft);
  toggle.addEventListener('click', async () => {
    if (toggle.disabled) return;
    toggle.disabled = true;
    if (editor && !await finishEditor()) { toggle.disabled = !canWrite; return; }
    if (editor) { toggle.disabled = !canWrite; return; }
    const current = tasks.find(value => value.id === task.id);
    if (!current) return;
    const updated = { ...current, completed: !current.completed };
    if (!await persist(completeTask(updated.id, updated.completed))) { toggle.disabled = !canWrite; refreshTasks(true); return; }
    if (carry && updated.completed) retainedCompleted.add(updated.id);
    if (!updated.completed) retainedCompleted.delete(updated.id);
    refreshTasks();
    // Replacing rows keeps the data in sync in both original and carryover lists.
    // Restore keyboard focus without changing the user's scroll position.
    const replacement = (carry ? carryHost : dayLists.get(task.date))?.querySelector(`[data-task-id="${CSS.escape(task.id)}"]`);
    replacement?.querySelector('.task-toggle')?.focus({ preventScroll: true });
  });
  const more = button('task-more', undefined, `${task.text} — Görev işlemleri`);
  more.disabled = !canWrite;
  more.setAttribute('aria-haspopup', 'dialog');
  more.append(icon('ellipsis', document));
  more.addEventListener('pointerdown', preserveTaskDraft);
  more.addEventListener('click', async () => {
    if (editor && !await finishEditor()) return;
    if (editor) return;
    openTaskMenu(task.id, more, carry);
  });
  item.append(control, more);
  return item;
}
async function finishEditor() {
  if (!editor) return true;
  if (editor.input.composing) return false;
  const active = editor;
  const ok = await active.finish();
  if (!ok && editor === active) active.input.focus({ preventScroll: true });
  return ok;
}
function preserveTaskDraft() {
  holdEditor = true;
  setTimeout(() => { if (!taskDialog?.open && !settings?.isOpen()) holdEditor = false; }, 0);
}
function draftSnapshot() {
  const { input, kind, taskId, dayKey, base, requiresReview } = editor;
  return { version: 1, kind, id: taskId, date: dayKey, text: input.value,
    start: input.selectionStart, end: input.selectionEnd, ...(base ? { base } : {}), ...(requiresReview ? { review: true } : {}) };
}
function checkpointDraft() {
  if (!editor || recoveringDraft) return;
  try { drafts.save(draftSnapshot()); }
  catch { showNotice('Geçici taslak korunamadı. Ayrılmadan önce Kaydet seçeneğini kullanın.'); }
}
function clearDraft() {
  if (drafts.clear() && (!editor?.handoff || editor.handoff.clear()) && inheritedHandoffs.map(journal => journal.clear()).every(Boolean)) {
    inheritedHandoffs = []; return true;
  }
  showNotice('Geçici taslak temizlenemedi. Lütfen yeniden deneyin.');
  return false;
}
function draftNeedsReview() {
  if (!editor?.requiresReview) return false;
  showNotice('Asıl görev değişti. Kurtarılan taslağı gözden geçirip Kaydet veya İptal seçeneğini kullanın.');
  return true;
}
function leavePage() {
  taskDrag?.cancel();
  sessionOrder.clear(); orderResetPending = true; retainedCompleted.clear();
  if (!editor) return;
  checkpointDraft();
  if (!editor.committed) {
    try { editor.handoff.save(draftSnapshot()); editor.handoffRequired = true; }
    catch { showNotice('Kapanış taslağı korunamadı. Metninizi kopyalayın veya ayrılmadan önce Kaydet seçeneğini kullanın.'); }
  }
  // Journal synchronously before requesting the lock. If the page freezes or
  // closes before the async write, recovery never relies on that write finishing.
  return editor.finish();
}
// Focus may move to either action without leaving the editor. In Safari a
// pointer-pressed button may not receive focus, so also track that gesture.
function bindTaskForm(form, input, cancel, save, finish, restoreFocus, error) {
  let insidePointer = false;
  let pendingComposition = false;
  const resize = () => {
    input.style.height = 'auto';
    input.style.height = `${input.scrollHeight}px`;
    if (input.value.length > MAX_TASK_TEXT_LENGTH) error.textContent = TASK_TEXT_LIMIT_ERROR;
    else if (error.textContent === TASK_TEXT_LIMIT_ERROR) error.textContent = '';
    checkpointDraft();
  };
  const list = button('edit-list', '• Liste');
  cancel.parentElement.prepend(list);
  editor.syncList = setupBulletList(input, list, resize);
  const leave = async () => {
    if (editor?.input !== input || form.contains(document.activeElement) || holdEditor || settings?.isOpen()) return;
    if (input.composing) { pendingComposition = true; return; }
    if (!await finish()) input.focus({ preventScroll: true });
  };
  form.addEventListener('pointerdown', () => {
    insidePointer = true;
    setTimeout(() => { insidePointer = false; }, 0);
  });
  form.addEventListener('focusout', event => {
    if (!insidePointer && !holdEditor && !settings?.isOpen() && !form.contains(event.relatedTarget)) setTimeout(leave, 0);
  });
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('keydown', async event => {
    if (event.key === 'Escape' && !event.isComposing && !input.composing) {
      event.preventDefault(); if (await finish(true)) restoreFocus();
    }
  });
  cancel.addEventListener('click', async () => { if (await finish(true)) restoreFocus(); });
  save.addEventListener('click', async () => {
    if (editor?.input === input) editor.requiresReview = false;
    if (await finishEditor()) restoreFocus();
  });
  input.addEventListener('input', resize);
  input.addEventListener('compositionstart', () => { input.composing = true; });
  input.addEventListener('compositionend', () => {
    input.composing = false;
    if (pendingComposition) { pendingComposition = false; setTimeout(leave, 0); }
  });
  editor.resize = resize;
  resize();
  input.focus();
  revealEditor();
}
function revealEditor() {
  if (!editor || document.activeElement !== editor.input || document.hidden || settings?.isOpen() || taskDialog?.open) return;
  const rect = editor.input.getBoundingClientRect();
  const viewport = window.visualViewport;
  const top = Math.max(header.getBoundingClientRect().bottom, viewport?.offsetTop ?? 0);
  const bottom = viewport ? viewport.offsetTop + viewport.height : window.innerHeight;
  if (rect.top < top || rect.bottom > bottom) editor.input.scrollIntoView({ block: 'nearest', behavior: 'instant' });
}
function formFinisher(input, cancel, save, error, write, done) {
  let finished = false, pending = null, controller, cancelRequested = false;
  return (discard = false) => {
    if (finished) return Promise.resolve(true);
    if (pending) {
      if (discard) { cancelRequested = true; controller.abort(); }
      return pending;
    }
    if (!discard && draftNeedsReview()) return Promise.resolve(false);
    if (discard) {
      if (!clearDraft()) return Promise.resolve(false);
      finished = true; done(); return Promise.resolve(true);
    }
    if (input.value.length > MAX_TASK_TEXT_LENGTH) {
      error.textContent = TASK_TEXT_LIMIT_ERROR; checkpointDraft(); return Promise.resolve(false);
    }
    checkpointDraft();
    const active = editor;
    const intent = {
      token: active.handoffToken,
      active: () => Boolean(active.handoffRequired),
      stored: () => {
        active.handoff.clear(); inheritedHandoffs.forEach(journal => journal.clear());
        active.committed = true;
      }
    };
    const listControl = input.parentElement.querySelector('.edit-list');
    controller = new AbortController();
    input.readOnly = true; save.disabled = true;
    if (listControl) listControl.disabled = true;
    pending = (async () => {
      try {
        const saved = await write(controller.signal, intent);
        if (cancelRequested && (saved === null || saved === true)) {
          if (!clearDraft()) return false;
          finished = true; done(); return true;
        }
        if (!saved) { error.textContent ||= writeError; return false; }
        clearDraft(); finished = true; done(); return true;
      } finally {
        pending = null; input.readOnly = false; cancel.disabled = save.disabled = false;
        if (listControl) listControl.disabled = false;
        if (!finished && editor === active) {
          checkpointDraft();
          if (active.handoffRequired) {
            try { active.handoff.save({ ...draftSnapshot(), review: true }); } catch {}
          }
        }
      }
    })();
    return pending;
  };
}
function beginEdit(id, row, carry) {
  taskDrag?.cancel();
  const task = tasks.find(value => value.id === id);
  if (!task) return;
  const form = element('form', 'task-edit');
  const input = element('textarea');
  input.rows = 1; input.value = withTrailingBulletSpace(task.text);
  input.setAttribute('autocapitalize', 'sentences');
  input.setAttribute('aria-label', 'Görev metni');
  input.setAttribute('enterkeyhint', 'enter');
  const actions = element('div', 'edit-actions');
  const cancel = button('edit-cancel', 'İptal');
  const save = button('edit-save', 'Kaydet');
  const error = element('p', 'edit-error'); error.setAttribute('role', 'status');
  actions.append(cancel, save); form.append(input, actions, error);
  row.replaceChildren(form);
  const restoreFocus = () => {
    const source = carry ? carryHost : dayLists.get(task.date);
    source?.querySelector(`[data-task-id="${CSS.escape(id)}"]`)?.querySelector('.task-toggle')?.focus({ preventScroll: true });
  };
  const base = { ...task };
  const finish = formFinisher(input, cancel, save, error, async (signal, intent) => {
    const text = normalizeTaskText(input.value);
    if (!text) { error.textContent = 'Görev metni boş olamaz.'; return false; }
    return persist(editTaskText(base, text), signal, intent);
  }, () => { editor = null; refreshTasks(); });
  editor = { input, finish, dayKey: task.date, taskId: id, kind: 'edit', base: { ...task } };
  editor.handoffToken = handoffPrefix + crypto.randomUUID(); editor.handoff = handoffJournal(editor.handoffToken);
  bindTaskForm(form, input, cancel, save, finish, restoreFocus, error);
}
function releaseTaskMenu(restoreFocus = true) {
  if (!menuLocked) return;
  menuSequence++;
  menuLocked = false;
  document.body.style.position = ''; document.body.style.top = ''; document.body.style.width = '';
  window.scrollTo({ top: menuScroll, behavior: 'instant' });
  holdEditor = false;
  if (restoreFocus) {
    if (menuOpener?.isConnected) menuOpener.focus({ preventScroll: true });
    else app.focus({ preventScroll: true });
  }
}
function closeTaskMenu(restoreFocus = true) {
  taskDialog.close(); releaseTaskMenu(restoreFocus);
}
function openTaskMenu(id, source, carry) {
  if (!taskDialog) {
    taskDialog = element('dialog', 'task-sheet');
    taskDialog.setAttribute('aria-labelledby', 'task-sheet-title');
    document.body.append(taskDialog);
    taskDialog.addEventListener('close', () => releaseTaskMenu());
    taskDialog.addEventListener('click', event => {
      if (event.target !== taskDialog) return;
      const rect = taskDialog.getBoundingClientRect();
      if (event.clientY < rect.top || event.clientY > rect.bottom || event.clientX < rect.left || event.clientX > rect.right) closeTaskMenu();
    });
  }
  const task = tasks.find(value => value.id === id);
  if (!task) return;
  menuOpener = source; menuScroll = window.scrollY; menuLocked = true; holdEditor = true;
  document.body.style.position = 'fixed'; document.body.style.top = `-${menuScroll}px`; document.body.style.width = '100%';
  function render(mode = 'menu') {
    const sequence = ++menuSequence;
    taskDialog.replaceChildren();
    const title = element('h2', '', mode === 'delete' ? 'Görev silinsin mi?' : mode === 'date' ? 'Tarihini Değiştir' : mode === 'copy' ? 'Görevi Kopyala' : 'Görev işlemleri');
    title.id = 'task-sheet-title';
    const close = button('task-sheet-close', undefined, 'Görev işlemlerini kapat');
    close.append(icon('x', document)); close.addEventListener('click', () => closeTaskMenu());
    const heading = element('div', 'sheet-heading'); heading.append(title, close);
    const description = element('p', 'selected-task', task.text);
    description.hidden = mode === 'copy';
    taskDialog.append(heading, description);
    const status = element('p', 'task-menu-status'); status.setAttribute('role', 'status');
    if (mode === 'menu') {
      for (const [name, label, cls, run] of [
        ['pencil', 'Görevi Düzenle', 'task-edit-action', () => {
          closeTaskMenu(false);
          // The opener may have been replaced when a prior draft was saved.
          const host = carry ? carryHost : dayLists.get(task.date);
          const control = host?.querySelector(`[data-task-id="${CSS.escape(id)}"]`);
          if (control) beginEdit(id, control.parentElement, carry);
        }],
        ['copy', 'Görevi Kopyala', 'task-copy-action', async event => {
          const action = event.currentTarget; action.disabled = true;
          clearTimeout(copyTimer); copyNotice.hidden = true; copyNotice.textContent = '';
          copyAnnouncement.textContent = '';
          try {
            // Invoke directly in this user gesture; do not query permissions or
            // transform the task's literal text before handing it to the OS.
            await navigator.clipboard.writeText(task.text);
            if (!taskDialog.open || sequence !== menuSequence) return;
            closeTaskMenu();
            clearTimeout(copyTimer); copyNotice.hidden = false;
            copyNotice.textContent = 'Görev metni kopyalandı.';
            copyAnnouncement.textContent = copyNotice.textContent;
            copyTimer = setTimeout(() => { copyNotice.hidden = true; copyNotice.textContent = ''; }, 3500);
          } catch {
            if (!taskDialog.open || sequence !== menuSequence) return;
            render('copy');
          } finally { action.disabled = false; }
        }],
        ['calendar', 'Tarihini Değiştir', 'task-date-action', () => render('date')],
        ['trash', 'Görevi Sil', 'task-delete-action', () => render('delete')]
      ]) {
        const action = button(`task-menu-action ${cls}`);
        action.append(icon(name, document), element('span', '', label));
        action.addEventListener('click', run); taskDialog.append(action);
      }
    } else if (mode === 'date') {
      const label = element('label', 'date-label', 'Yeni tarih'); label.htmlFor = 'task-new-date';
      const input = element('input', 'task-date-input'); input.type = 'date'; input.value = task.date; input.id = 'task-new-date';
      const apply = button('task-date-save', 'Kaydet');
      apply.addEventListener('click', async () => {
        if (apply.disabled) return;
        if (!parseDate(input.value)) { status.textContent = 'Geçerli bir takvim tarihi seçin.'; return; }
        apply.disabled = true;
        if (!await persist(moveTaskDate(task, input.value))) { status.textContent = writeError; apply.disabled = false; refreshTasks(true); return; }
        if (input.value >= visibleToday) retainedCompleted.delete(id);
        refreshTasks(); closeTaskMenu();
      });
      const cancel = button('task-date-cancel', 'İptal'); cancel.addEventListener('click', () => closeTaskMenu());
      const controls = element('div', 'dialog-actions'); controls.append(cancel, apply);
      taskDialog.append(label, input, controls);
    } else if (mode === 'copy') {
      status.id = 'task-copy-status'; status.setAttribute('role', 'alert');
      status.textContent = 'Panoya kopyalanamadı. Metni seçip cihazınızın Kopyala işlemini kullanabilirsiniz.';
      const input = element('textarea', 'task-copy-text'); input.readOnly = true; input.value = task.text;
      input.setAttribute('aria-label', 'Elle kopyalanacak görev metni');
      input.setAttribute('aria-describedby', status.id);
      const back = button('task-menu-action task-copy-back', 'Görev menüsüne dön');
      back.addEventListener('click', () => { render(); taskDialog.querySelector('.task-copy-action').focus({ preventScroll: true }); });
      taskDialog.append(input, back);
    } else {
      taskDialog.append(element('p', 'delete-warning', 'Bu görev kalıcı olarak silinecek.'));
      const cancel = button('task-delete-cancel', 'Vazgeç'); cancel.addEventListener('click', () => closeTaskMenu());
      const remove = button('task-delete-confirm', 'Görevi Sil');
      remove.addEventListener('click', async () => {
        if (remove.disabled) return;
        remove.disabled = true;
        if (!await persist(deleteTask(task))) { status.textContent = writeError; remove.disabled = false; refreshTasks(true); return; }
        retainedCompleted.delete(id); refreshTasks(); closeTaskMenu();
      });
      const controls = element('div', 'dialog-actions'); controls.append(cancel, remove); taskDialog.append(controls);
    }
    taskDialog.append(status);
    if (taskDialog.open) close.focus({ preventScroll: true });
  }
  render(); taskDialog.showModal();
}
function listFor(date) {
  const container = element('div');
  const list = element('ul', 'tasks daily-tasks');
  list.setAttribute('aria-label', `${fullDate(date)} görevleri`);
  const dayKey = dateKey(date);
  dayLists.set(dayKey, list);
  const add = element('button', 'add');
  add.append(icon('plus', document), element('span', '', 'Görev ekle'));
  add.type = 'button';
  add.disabled = !canWrite;
  add.setAttribute('aria-label', `${fullDate(date)} için görev ekle`);
  const openEditor = async () => {
    // No await on a fresh form: keep keyboard focus inside this input gesture.
    if (editor && !await finishEditor()) return;
    if (editor) return;
    const form = element('form', 'editor');
    const input = element('textarea');
    input.rows = 1;
    input.setAttribute('autocapitalize', 'sentences');
    input.placeholder = 'Yeni görev';
    input.setAttribute('aria-label', `${fullDate(date)} için yeni görev`);
    input.setAttribute('enterkeyhint', 'enter');
    input.autocomplete = 'off';
    const actions = element('div', 'edit-actions');
    const cancel = button('edit-cancel', 'İptal');
    const save = button('edit-save', 'Kaydet');
    actions.append(cancel, save);
    const error = element('p', 'edit-error'); error.setAttribute('role', 'status');
    form.append(input, actions, error);
    add.hidden = true;
    container.append(form);
    const taskId = crypto.randomUUID();
    const finish = formFinisher(input, cancel, save, error, async (signal, intent) => {
      const task = makeTask(dayKey, input.value, editor.taskId);
      return !task || await persist(addTask(task), signal, intent);
    }, () => {
      editor = null; refreshTasks(); form.remove(); add.hidden = false;
    });
    editor = { input, finish, dayKey, taskId, kind: 'add' };
    editor.handoffToken = handoffPrefix + crypto.randomUUID(); editor.handoff = handoffJournal(editor.handoffToken);
    bindTaskForm(form, input, cancel, save, finish, () => add.focus({ preventScroll: true }), error);
  };
  add.openEditor = openEditor; add.addEventListener('click', openEditor);
  container.append(list, add);
  return container;
}

function renderCarryover(preserveEditor = false) {
  if (!carryHost) return;
  const editing = preserveEditor && editor?.kind === 'edit' && carryHost.contains(editor.input) ? editor.input.parentElement.parentElement : null;
  carryHost.replaceChildren();
  const past = tasks.filter(task => task.date < visibleToday && parseDate(task.date))
    .sort((a, b) => a.date.localeCompare(b.date));
  const active = past.filter(task => !task.completed || retainedCompleted.has(task.id));
  carryHost.hidden = active.length === 0 && !editing;
  if (!active.length && !editing) return;
  const heading = element('h3');
  const toggle = button('carry-title');
  toggle.append(icon('history', document), element('span', '', `Devreden Görevler (${past.filter(task => !task.completed).length})`));
  toggle.setAttribute('aria-controls', 'carry-content');
  disclosure(toggle, carryOpen);
  toggle.addEventListener('click', async () => {
    if (editor?.kind === 'edit' && !await finishEditor()) return;
    carryOpen = !carryOpen;
    renderCarryover();
    carryHost.querySelector('.carry-title')?.focus({ preventScroll: true });
    scheduleVisibility();
  });
  heading.append(toggle);
  const body = element('div');
  body.id = 'carry-content';
  body.hidden = !carryOpen;
  const list = element('ul', 'tasks carry-tasks');
  active.forEach(task => list.append(editing && task.id === editor.taskId ? editing : taskRow(task, true)));
  if (editing && !list.contains(editing)) list.append(editing);
  body.append(list);
  carryHost.append(heading, body);
}
function refreshTasks(preserveEditor = false) {
  for (const list of dayLists.values()) { const add = list.parentElement?.querySelector('.add'); if (add) add.disabled = !canWrite; }
  taskDrag?.cancel();
  const focused = preserveEditor && editor && document.activeElement === editor.input ? editor.input : null;
  for (const [date, list] of dayLists) {
    const editingRow = preserveEditor && editor?.kind === 'edit' ? [...list.children].find(row => row.contains(editor.input)) : null;
    const daily = tasks.filter(task => task.date === date);
    const rows = sessionOrder.order(daily, date).map(task => editingRow && task.id === editor.taskId ? editingRow : taskRow(task));
    if (editingRow && !rows.includes(editingRow)) rows.push(editingRow);
    list.replaceChildren(...rows);
    const progress = daySections.get(date).querySelector('.day-progress');
    if (progress) {
      const percent = daily.length ? daily.filter(task => task.completed).length / daily.length * 100 : 0;
      progress.hidden = !daily.length;
      progress.setAttribute('aria-valuenow', String(percent));
      progress.querySelector('.progress-fill').style.width = `${percent}%`;
    }
    daySections.get(date).querySelector('.day-count').textContent = daily.length ? `${daily.filter(task => task.completed).length}/${daily.length} tamamlandı` : 'Görev yok';
  }
  renderCarryover(preserveEditor);
  focused?.focus({ preventScroll: true });
  scheduleVisibility();
}
function currentWeek() { return dateKey(selectedWeek) === dateKey(weekDays(parseDate(visibleToday))[0]); }
function setDayOpen(date, open) {
  expandedDays.set(date, open);
  const section = daySections.get(date);
  const control = section.querySelector('.day-title');
  section.querySelector('.day-body').hidden = !open;
  control.querySelector('.chevron').replaceChildren(icon(open ? 'chevron-up' : 'chevron-down', document));
  control.setAttribute('aria-expanded', String(open));
  scheduleVisibility();
}
function renderWeek() {
  taskDrag?.cancel();
  app.replaceChildren();
  dayLists.clear();
  daySections.clear();
  carryHost = null;
  const days = weekDays(selectedWeek);
  const identity = element('div', 'app-heading');
  const gear = button('settings-button', undefined, 'Ayarlar');
  gear.append(icon('settings', document));
  gear.setAttribute('aria-haspopup', 'dialog');
  gear.addEventListener('pointerdown', () => settings.preserveDraft());
  gear.addEventListener('click', () => settings.open(gear));
  const brand = element('div', 'app-brand');
  const badge = element('img', 'brand-icon');
  badge.setAttribute('src', './icons/evudo-logo-v16.svg'); badge.setAttribute('alt', 'Evudo');
  badge.setAttribute('width', '132'); badge.setAttribute('height', '42');
  brand.append(badge);
  identity.append(brand, gear);
  header = element('header', 'page-header');
  const navigation = element('nav', 'week-nav');
  navigation.setAttribute('aria-label', 'Hafta seçimi');
  const previous = button('week-arrow previous-week', undefined, 'Önceki hafta');
  previous.append(icon('chevron-left', document));
  const next = button('week-arrow next-week', undefined, 'Sonraki hafta');
  next.append(icon('chevron-right', document));
  previous.addEventListener('click', () => navigateWeek(-1));
  next.addEventListener('click', () => navigateWeek(1));
  const heading = element('h1', '', weekTitle(selectedWeek, parseDate(visibleToday)));
  const summary = element('div', 'week-summary');
  const range = element('p', 'week-range', weekLabel(days));
  range.setAttribute('aria-live', 'polite');
  summary.append(heading, range);
  navigation.append(previous, summary, next);
  header.append(identity, navigation);
  app.append(header);
  days.forEach(date => {
    const dayKey = dateKey(date);
    const today = dayKey === visibleToday;
    if (!expandedDays.has(dayKey)) expandedDays.set(dayKey, !currentWeek() || dayKey >= visibleToday);
    const open = expandedDays.get(dayKey);
    const section = element('section', `day${today ? ' today' : ''}`);
    section.id = `day-${dayKey}`;
    daySections.set(dayKey, section);
    const heading = element('h2');
    const toggle = button('day-title');
    const dayText = element('span', 'day-heading-text');
    dayText.append(element('span', 'day-label', fullDate(date)));
    toggle.append(dayText);
    if (today) {
      toggle.setAttribute('aria-current', 'date');
      dayText.append(element('span', 'today-label', 'Bugün'));
    }
    toggle.append(element('span', 'day-count', 'Görev yok'));
    toggle.setAttribute('aria-controls', `body-${dayKey}`);
    disclosure(toggle, open);
    toggle.addEventListener('click', async () => {
      if (editor?.dayKey === dayKey && !await finishEditor()) return;
      if (editor?.dayKey === dayKey) return;
      setDayOpen(dayKey, !expandedDays.get(dayKey));
    });
    heading.append(toggle);
    const body = element('div', 'day-body');
    body.id = `body-${dayKey}`;
    body.hidden = !open;
    if (today) {
      const progress = element('div', 'day-progress');
      progress.setAttribute('role', 'progressbar');
      progress.setAttribute('aria-label', 'Bugünün görevleri');
      progress.setAttribute('aria-valuemin', '0'); progress.setAttribute('aria-valuemax', '100');
      progress.append(element('span', 'progress-fill'));
      body.append(progress);
    }
    body.append(listFor(date));
    if (today && currentWeek()) {
      carryHost = element('section', 'carryover');
      body.append(carryHost);
    }
    section.append(heading, body);
    app.append(section);
  });
  todayButton = button('today-button', 'Bugüne Dön');
  todayButton.hidden = true;
  todayButton.addEventListener('click', goToday);
  app.append(todayButton);
  refreshTasks();
  measureHeader();
}
function measureHeader() {
  if (!header) return;
  document.documentElement.style.setProperty('--header-height', `${header.getBoundingClientRect().height}px`);
  scheduleVisibility();
}
function scheduleVisibility() {
  if (!header || !todayButton) return;
  if (framePending) return;
  framePending = true;
  requestAnimationFrame(() => {
    framePending = false;
    const section = daySections.get(visibleToday);
    const rect = section?.getBoundingClientRect();
    const viewport = window.visualViewport;
    const top = Math.max(header.getBoundingClientRect().bottom, viewport?.offsetTop ?? 0);
    const bottom = viewport ? viewport.offsetTop + viewport.height : window.innerHeight;
    const visible = rect && rect.bottom > top + 1 && rect.top < bottom - 1;
    todayButton.hidden = Boolean(currentWeek() && visible && expandedDays.get(visibleToday));
  });
}
function scrollDay(date) {
  requestAnimationFrame(() => {
    measureHeader();
    daySections.get(date)?.scrollIntoView({ block: 'start', behavior: 'instant' });
    scheduleVisibility();
  });
}
async function navigateWeek(offset) {
  if (editor && !await finishEditor()) return;
  if (editor) return;
  selectedWeek = shiftWeek(selectedWeek, offset);
  retainedCompleted.clear();

  renderWeek();
  if (currentWeek()) {
    setDayOpen(visibleToday, true);
    scrollDay(visibleToday);
  } else {
    window.scrollTo({ top: 0, behavior: 'instant' });
    scheduleVisibility();
  }
}
async function goToday() {
  if (editor && !await finishEditor()) return;
  if (editor) return;
  if (!currentWeek()) {
    selectedWeek = weekDays(parseDate(visibleToday))[0];
    retainedCompleted.clear();

    renderWeek();
  }
  setDayOpen(visibleToday, true);
  scrollDay(visibleToday);
}
async function handleLegacyLink() {
  if (!location.hash.startsWith('#gun/')) return false;
  const date = parseDate(location.hash.slice(5));
  if (editor && !await finishEditor()) return true;
  if (editor) return true;
  history.replaceState(null, '', location.pathname + location.search);
  if (!date) return false;
  selectedWeek = weekDays(date)[0];
  expandedDays.set(dateKey(date), true);
  retainedCompleted.clear();

  renderWeek();
  scrollDay(dateKey(date));
  return true;
}
async function refreshDate() {
  const nextToday = dateKey(new Date());
  if (nextToday === visibleToday || (editor && !await finishEditor()) || editor) return;
  const followingCurrent = currentWeek();
  visibleToday = nextToday;
  retainedCompleted.clear();
  if (followingCurrent) selectedWeek = weekDays(parseDate(visibleToday))[0];
  // A calendar change must not reset manually opened/closed days or scroll.
  const y = window.scrollY;
  renderWeek();
  window.scrollTo({ top: y, behavior: 'instant' });
}
window.addEventListener('hashchange', handleLegacyLink);
window.addEventListener('popstate', handleLegacyLink);
window.addEventListener('scroll', scheduleVisibility, { passive: true });
window.addEventListener('resize', () => { measureHeader(); editor?.resize(); revealEditor(); });
window.visualViewport?.addEventListener('resize', () => { scheduleVisibility(); revealEditor(); });
window.visualViewport?.addEventListener('scroll', scheduleVisibility);
if ('ResizeObserver' in window) new ResizeObserver(measureHeader).observe(app);
// Pointer-triggered focus restoration must not inherit the previous keyboard ring.
document.addEventListener('pointerdown', () => document.documentElement.setAttribute('data-input', 'pointer'), true);
document.addEventListener('keydown', event => {
  const textEntry = event.target instanceof Element && event.target.matches('input, textarea, [contenteditable="true"]');
  if (event.key === 'Tab' || (!textEntry && !['Shift', 'Control', 'Alt', 'Meta'].includes(event.key))) {
    document.documentElement.setAttribute('data-input', 'keyboard');
  }
}, true);
document.addEventListener('selectionchange', () => editor?.syncList());
async function resumePage() {
  await syncExternalTasks();
  if (orderResetPending) {
    orderResetPending = false; sessionOrder.clear();
    const y = window.scrollY; refreshTasks(true); window.scrollTo({ top: y, behavior: 'instant' });
  }
  await refreshDate();
}
document.addEventListener('visibilitychange', () => document.hidden ? leavePage() : resumePage());
window.addEventListener('pagehide', leavePage);
window.addEventListener('pageshow', resumePage);
setInterval(refreshDate, 30_000);
taskDrag = setupTaskDrag({
  root: app,
  getTasks: () => tasks,
  canStart: () => canWrite && !taskStore.busy && !editor && !taskDialog?.open && !settings?.isOpen(),
  drop: async (id, target, after) => {
    const source = tasks.find(task => task.id === id);
    if (!source) return false;
    const snapshot = tasks;
    const visual = sessionOrder.order(tasks, source.date);
    if (!await persist(reorderTasks(snapshot, visual, id, target, after))) { showNotice('Sıralama kaydedilemedi. Önceki görev sırası korundu. ' + writeError); refreshTasks(true); return false; }
    sessionOrder.acceptMove(tasks, id);
    refreshTasks();
    dayLists.get(source.date)?.querySelector(`[data-task-id="${CSS.escape(id)}"]`)?.querySelector('.task-toggle')?.focus({ preventScroll: true });
    return true;
  }
});
settings = setupSettings({
  getTasks: async () => (await taskStore.read()).tasks,
  commitTasks: async (next, snapshot, valid) => {
    if (!await persist(restoreTasks(next, snapshot, valid))) return false;
    retainedCompleted.clear();
    refreshTasks();
    return true;
  },
  beforeOpen: () => { holdEditor = true; },
  afterClose: () => { holdEditor = false; },
  prepareUpdate: finishEditor
});
async function recoverHandoffs() {
  if (!canWrite) return;
  let own;
  try { own = drafts.load(); } catch { return; }
  const tokens = [];
  try { for (let i = 0; i < localStorage.length; i++) { const token = localStorage.key(i); if (token?.startsWith(handoffPrefix)) tokens.push(token); } }
  catch { return; }
  for (const token of tokens) {
    const journal = handoffJournal(token);
    try {
      const draft = journal.load();
      if (!draft) { journal.clear(); continue; }
      if (!draftRecovery(draft, tasks)) { journal.clear(); continue; }
      // Reload/back navigation retains a tab-local draft. Resume its existing
      // review flow instead of silently retrying a previous failed save.
      if (own?.id === draft.id && own.text === draft.text) { inheritedHandoffs.push(journal); continue; }
      const text = normalizeTaskText(draft.text);
      const valid = !draft.review && draft.text.length <= MAX_TASK_TEXT_LENGTH && text;
      const operation = !valid ? null : draft.kind === 'add' ? addTask(makeTask(draft.date, draft.text, draft.id)) : editTaskText(draft.base, text);
      if (valid && await persist(operation, undefined, { token, recover: true, active: () => true, stored: () => { journal.clear(); } })) continue;
      // Unknown/partial/invalid/conflicting intents are never silently replayed.
      // Reuse the existing recovery form and require the existing Save action.
      if (!own || (own.id === draft.id && own.text === draft.text)) {
        own = { ...draft, review: true }; drafts.save(own); inheritedHandoffs.push(journal);
      }
    } catch { showNotice('Kapanış taslağı okunamadı. Mevcut görevleriniz değiştirilmedi.'); }
  }
}
async function initialize() {
try { const state = await taskStore.read(); tasks = state.tasks; if (state.legacyChanged) showNotice('Eski uygulama kaydı aktarım sonrasında değişti. Yeni görevleriniz IndexedDB’de korunuyor; eski pencereleri kapatın.'); }
catch (error) { canWrite = false; showNotice(error.userMessage ?? 'Görev deposu açılamadı. Eski görevleriniz korunuyor; yeniden deneyin.'); }
await recoverHandoffs();
if (!await handleLegacyLink()) { renderWeek(); scrollDay(visibleToday); }
// Recovery reuses the existing forms. Conflicts become an unsaved new task,
// leaving the changed/deleted original untouched and explaining the conflict.
if (canWrite) {
  try {
    const draft = drafts.load();
    if (draft) {
      const recovery = draftRecovery(draft, tasks);
      if (!recovery) clearDraft();
      else {
        recoveringDraft = true;
        selectedWeek = weekDays(parseDate(draft.date))[0]; expandedDays.set(draft.date, true);
        renderWeek();
        if (recovery.kind === 'edit') {
          const row = dayLists.get(draft.date)?.querySelector(`[data-task-id="${CSS.escape(draft.id)}"]`)?.parentElement;
          if (row) beginEdit(draft.id, row, false);
        } else await dayLists.get(draft.date)?.parentElement.querySelector('.add')?.openEditor();
        if (editor) {
          // Continue the same handoff across recovery/reload, including when a
          // conflicted edit becomes a reviewed new task with a fresh task id.
          if (inheritedHandoffs.length) {
            editor.handoff = inheritedHandoffs[0]; editor.handoffToken = editor.handoff.token;
          }
          if (recovery.reuseId) editor.taskId = draft.id;
          editor.requiresReview = recovery.conflict;
          editor.input.value = withTrailingBulletSpace(draft.text);
          const caret = position => position === draft.text.length ? editor.input.value.length : position;
          editor.input.setSelectionRange(caret(draft.start), caret(draft.end));
          editor.syncList();
          recoveringDraft = false; editor.resize(); scrollDay(draft.date);
          showNotice(recovery.conflict ? 'Taslak kurtarıldı. Asıl görev değiştiği için taslak ayrı bir görev olarak açıldı; lütfen gözden geçirin.' : 'Kaydedilmemiş taslak kurtarıldı.');
        }
      }
    }
  } catch { showNotice('Geçici taslak okunamadı. Mevcut görevleriniz değiştirilmedi.'); }
  recoveringDraft = false;
}

}
taskStore.subscribe(() => syncExternalTasks());
const initialized = initialize();
