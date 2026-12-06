import { readTasks, MAX_TASK_TEXT_LENGTH, TASK_TEXT_LIMIT_ERROR } from './storage.js';
import { moveInGroup } from './task-order.js';
import { createWriteGuard, storageHash } from './write-guard.js';

export const WRITE_UNAVAILABLE = 'Güvenli kayıt bu tarayıcıda kullanılamıyor. Güncel bir tarayıcıyla yeniden açın. Mevcut görevlerinizi Ayarlar’dan yedekleyebilirsiniz; açık taslağınızı da kopyalayın.';
const messageError = message => Object.assign(new Error(message), { userMessage: message });
const conflict = () => messageError('Görev başka bir sekmede değişti veya silindi. Taslağınız korunuyor. Güncel kaydı kontrol edin; gerekirse metninizi kopyalayıp İptal ile yeniden açın.');
const same = (a, b) => ['id', 'date', 'text', 'completed'].every(field => a[field] === b[field]);
const find = (tasks, id) => { const task = tasks.find(task => task.id === id); if (!task) throw conflict(); return task; };
const textValid = text => { if (text.length > MAX_TASK_TEXT_LENGTH) throw messageError(TASK_TEXT_LIMIT_ERROR); };

function abortableRead(promise, signal) {
  return new Promise((resolve, reject) => {
    const abort = () => { signal.removeEventListener('abort', abort); reject(new DOMException('Kayıt iptal edildi.', 'AbortError')); };
    signal.addEventListener('abort', abort, { once: true });
    Promise.resolve(promise).then(value => { signal.removeEventListener('abort', abort); resolve(value); }, error => { signal.removeEventListener('abort', abort); reject(error); });
    if (signal.aborted) abort();
  });
}

const recoveryError = () => messageError('Bekleyen kayıt güvenle tamamlanamadı. Görevleriniz ve taslağınız korunuyor; depolama alanını kontrol edip yeniden deneyin. Mevcut görevlerinizi yedekleyebilirsiniz.');
const parse = raw => {
  const tasks = readTasks({ getItem: () => raw }, '');
  if (new Set(tasks.map(task => task.id)).size !== tasks.length) throw messageError('Görev kimlikleri geçersiz. Hiçbir kayıt değiştirilmedi.');
  return tasks;
};

// All writers and recovery share one origin-scoped lock. A prepared journal
// commits to an already authorized result, never to a replayed toggle/delete.
export function createTaskStore({ storage, key, locks, guard = createWriteGuard(), timeout = 5000 }) {
  let pending = 0;
  async function observe(hashes, signal) {
    let raw, hash;
    for (;;) {
      signal.throwIfAborted();
      const latest = storage().getItem(key);
      if (hash === undefined || latest !== raw) { raw = latest; hash = await storageHash(raw); }
      if (hashes.includes(hash)) return { raw, hash };
      await new Promise(resolve => setTimeout(resolve, 10));
    }
  }
  async function recover(record, head, signal) {
    if (!record || record.version !== 1 || record.status !== 'prepared' ||
        typeof record.id !== 'string' || !record.id ||
        !/^[a-f0-9]{64}$/.test(record.before) || !/^[a-f0-9]{64}$/.test(record.after) ||
        typeof record.data !== 'string' || (record.token !== undefined && typeof record.token !== 'string') ||
        head !== record.before || await storageHash(record.data) !== record.after) throw recoveryError();
    parse(record.data);
    await observe([record.before, record.after], signal);
    signal.throwIfAborted();
    // Even an AFTER read might be an old cached value (ABA). Materialize the
    // exact authorized snapshot; repeated recovery is logically idempotent.
    storage().setItem(key, record.data);
    await guard.finalize(key, record.id);
  }
  async function run(operation, signal, intent) {
    if (typeof locks?.request !== 'function' || !guard.supported) throw messageError(WRITE_UNAVAILABLE);
    const controller = new AbortController();
    const abort = () => controller.abort();
    if (signal?.aborted) controller.abort();
    signal?.addEventListener('abort', abort, { once: true });
    const timer = setTimeout(() => controller.abort(), timeout);
    pending++;
    let acquired = false;
    try {
      return await locks.request(`evudo:write:${key}`, { mode: 'exclusive', signal: controller.signal }, async () => {
        acquired = true;
        let state;
        try { state = await abortableRead(guard.read(key), controller.signal); }
        catch (error) { if (controller.signal.aborted) throw error; throw messageError(WRITE_UNAVAILABLE); }
        if (state.pending) {
          try { await recover(state.pending, state.head, controller.signal); }
          catch (error) { if (controller.signal.aborted) throw error; throw recoveryError(); }
          state = { head: state.pending.after };
        }
        const currentView = state.head === undefined
          ? { raw: storage().getItem(key) } : await observe([state.head], controller.signal);
        const current = parse(currentView.raw);
        if (!operation) return current;
        if (intent?.recover && await guard.has(intent.token)) {
          if (JSON.stringify(operation(current)) === JSON.stringify(current)) { intent.stored(); return current; }
          throw messageError('Bu kapanış kaydının sonucu daha önce işlendi veya kesinleştirilemedi. Taslağı gözden geçirip Kaydet ya da İptal seçeneğini kullanın.');
        }
        const next = operation(current);
        const known = new Map(current.map(task => [task.id, task]));
        for (const task of next) if (known.get(task.id)?.text !== task.text) textValid(task.text);
        const changed = JSON.stringify(next) !== JSON.stringify(current);
        if (!changed && !intent) return current;
        const data = changed ? JSON.stringify(next) : currentView.raw;
        const record = { version: 1, id: crypto.randomUUID(), status: 'prepared',
          before: state.head ?? await storageHash(currentView.raw), after: await storageHash(data), data,
          ...(intent?.token ? { token: intent.token } : {}) };
        controller.signal.throwIfAborted(); operation.check?.();
        try { await guard.prepare(key, record); }
        catch { throw messageError('Güvenli kayıt bilgisi tamamlanamadı. Görevler değiştirilmedi. Mevcut görevlerinizi yedekleyin ve taslağınızı kopyalayın.'); }
        // Until setItem succeeds this live owner knows no task write occurred;
        // it may atomically discard its own preparation on quota/cancellation.
        try {
          controller.signal.throwIfAborted(); operation.check?.();
          if (changed) storage().setItem(key, data);
        } catch (error) {
          try { await guard.cancel(key, record.id); }
          catch { throw recoveryError(); }
          throw error;
        }
        // After task write: NEVER roll back. If finalization fails/crashes, the
        // prepared snapshot survives for the next same-lock recovery attempt.
        try { await guard.finalize(key, record.id); }
        catch { throw recoveryError(); }
        intent?.stored();
        return next;
      });
    } catch (error) {
      if (error.name === 'AbortError') {
        if (signal?.aborted) throw new DOMException('Kayıt iptal edildi.', 'AbortError');
        throw messageError(acquired ? 'Kayıt güncelliği doğrulanamadı. Taslağınız korunuyor; mevcut görevlerinizi yedekleyin ve diğer sekmeleri kapatıp yeniden deneyin.' : 'Güvenli kayıt kilidi alınamadı. Taslağınız korunuyor; diğer sekmedeki işlemin bitmesini bekleyip yeniden deneyin.');
      }
      throw error;
    } finally { clearTimeout(timer); signal?.removeEventListener('abort', abort); pending--; }
  }
  return {
    get supported() { return typeof locks?.request === 'function' && guard.supported; },
    get busy() { return pending > 0; },
    change: run,
    async recover() {
      if (typeof locks?.request !== 'function' || !guard.supported) throw messageError(WRITE_UNAVAILABLE);
      // Read-only preflight avoids queueing a normal launch behind another
      // tab's long-held lock. Any journal/mismatch still goes through run().
      const controller = new AbortController(), timer = setTimeout(() => controller.abort(), timeout);
      try {
        const state = await abortableRead(guard.read(key), controller.signal);
        const raw = storage().getItem(key);
        if (!state.pending && (state.head === undefined || state.head === await storageHash(raw))) return parse(raw);
      } catch { throw recoveryError(); }
      finally { clearTimeout(timer); }
      return run(null);
    }
  };
}

export const addTask = task => tasks => {
  textValid(task.text);
  const existing = tasks.find(value => value.id === task.id);
  if (existing) { if (same(existing, task)) return tasks; throw conflict(); }
  return [...tasks, task];
};
export const editTaskText = (base, text) => tasks => {
  textValid(text);
  const current = find(tasks, base.id);
  if (current.text !== base.text && current.text !== text) throw conflict();
  return tasks.map(task => task.id === base.id ? { ...task, text } : task);
};
// Set the user's intended boolean instead of toggling a potentially stale value.
// Two concurrent identical intents are idempotent, not a double toggle.
export const completeTask = (id, completed) => tasks => {
  find(tasks, id);
  return tasks.map(task => task.id === id ? { ...task, completed } : task);
};
export const moveTaskDate = (base, date) => tasks => {
  const current = find(tasks, base.id);
  if (current.date !== base.date && current.date !== date) throw conflict();
  return tasks.map(task => task.id === base.id ? { ...task, date } : task);
};
export const deleteTask = base => tasks => {
  const current = tasks.find(task => task.id === base.id);
  if (!current) return tasks;
  if (!same(current, base)) throw conflict();
  return tasks.filter(task => task.id !== base.id);
};
export function reorderTasks(snapshot, visual, id, target, after) {
  const source = find(snapshot, id);
  const group = tasks => tasks.filter(task => task.date === source.date && task.completed === source.completed).map(task => task.id);
  const expected = JSON.stringify(group(snapshot));
  return tasks => {
    if (JSON.stringify(group(tasks)) !== expected) throw messageError('Görev grubu başka bir sekmede değişti. Güncel sırayla yeniden deneyin.');
    const current = new Map(tasks.map(task => [task.id, task]));
    return moveInGroup(tasks, id, target, after, visual.map(task => current.get(task.id)).filter(Boolean));
  };
}
export function restoreTasks(next, snapshot, valid = () => true) {
  const check = () => { if (!valid()) throw messageError('Geri yükleme iptal edildi. Hiçbir kayıt değiştirilmedi.'); };
  return Object.assign(tasks => {
    check();
    if (JSON.stringify(tasks) !== snapshot) throw messageError('Cihazdaki görevler değişti. Güncel önizlemeyi açıp yeniden onaylayın.');
    return next;
  }, { check });
}
