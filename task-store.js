import { readTasks, saveTasks, MAX_TASK_TEXT_LENGTH, TASK_TEXT_LIMIT_ERROR } from './storage.js';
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

// Each synchronous read/change/write runs inside the same origin-scoped Web Lock.
// No localStorage lease or check-then-write fallback can provide that guarantee.
export function createTaskStore({ storage, key, locks, guard = createWriteGuard(), timeout = 5000 }) {
  let pending = 0;
  return {
    get supported() { return typeof locks?.request === 'function' && guard.supported; },
    get busy() { return pending > 0; },
    async change(operation, signal, intent) {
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
          let expected;
          try { expected = await abortableRead(guard.get(key), controller.signal); }
          catch (error) { if (controller.signal.aborted) throw error; throw messageError(WRITE_UNAVAILABLE); }
          let raw = storage().getItem(key);
          let currentHash = await storageHash(raw);
          // A close can stop after preparing the head but before task.setItem.
          // Finish only if the complete replay result matches that durable head;
          // a later delete/edit changes it and cannot be silently resurrected.
          if (intent?.recover && expected !== undefined && currentHash !== expected) {
            const previous = readTasks({ getItem: () => raw }, key);
            if (new Set(previous.map(task => task.id)).size !== previous.length) throw messageError('Görev kimlikleri geçersiz.');
            const replay = operation(previous);
            if (await storageHash(JSON.stringify(replay)) === expected) {
              await guard.put(key, expected, intent.token);
              controller.signal.throwIfAborted();
              saveTasks(storage(), key, replay);
              intent.stored(); return replay;
            }
          }
          // IndexedDB transaction completion orders this head across renderers.
          // Wait for the corresponding localStorage cache update; never guess
          // that a stale value became current merely because the lock is held.
          while (expected !== undefined && currentHash !== expected) {
            controller.signal.throwIfAborted();
            await new Promise(resolve => setTimeout(resolve, 10));
            const latest = storage().getItem(key);
            if (latest !== raw) { raw = latest; currentHash = await storageHash(raw); }
          }
          controller.signal.throwIfAborted();
          const current = readTasks({ getItem: () => raw }, key);
          if (new Set(current.map(task => task.id)).size !== current.length) throw messageError('Görev kimlikleri geçersiz. Hiçbir kayıt değiştirilmedi.');
          const next = operation(current);
          // Legacy long records remain intact; only new/changed text is bounded.
          const known = new Map(current.map(task => [task.id, task]));
          for (const task of next) if (known.get(task.id)?.text !== task.text) textValid(task.text);
          const changed = JSON.stringify(next) !== JSON.stringify(current);
          const before = expected ?? currentHash;
          const hash = changed ? await storageHash(JSON.stringify(next)) : before;
          controller.signal.throwIfAborted();
          // Prepare the durable head before the task write. If this fails, no
          // task changes. A crash in the gap fails closed on the next writer.
          if (expected !== hash) {
            try { await guard.put(key, hash); }
            catch { throw messageError('Güvenli kayıt bilgisi tamamlanamadı. Görevler değiştirilmedi. Mevcut görevlerinizi yedekleyin ve taslağınızı kopyalayın.'); }
          }
          let consumed, written = false;
          try {
            // A close handoff can appear while the metadata write is pending.
            // Check immediately before the synchronous task write as well.
            if (intent?.active()) {
              if (await guard.has(intent.token)) throw messageError('Bu kapanış kaydının sonucu daha önce işlendi veya kesinleştirilemedi. Taslağı gözden geçirip Kaydet ya da İptal seçeneğini kullanın.');
              consumed = intent.token;
              await guard.put(key, hash, consumed);
            }
            controller.signal.throwIfAborted();
            operation.check?.();
            if (changed) { saveTasks(storage(), key, next); written = true; }
            intent?.stored();
          } catch (error) {
            // localStorage.setItem is atomic; quota/cancel keeps the old value.
            // Restore its head before another cooperating writer can proceed.
            try {
              if (written) { if (raw === null) storage().removeItem(key); else storage().setItem(key, raw); }
              await guard.put(key, before, consumed, true);
            }
            catch { throw messageError('Kayıt güvenliği doğrulanamadı. Görev verileri korunuyor; mevcut görevlerinizi yedekleyin ve taslağınızı kopyalayın.'); }
            throw error;
          }
          return next;
        });
      } catch (error) {
        if (signal?.aborted) throw new DOMException('Kayıt iptal edildi.', 'AbortError');
        if (error.name === 'AbortError') throw messageError(acquired ? 'Kayıt güncelliği doğrulanamadı. Taslağınız korunuyor; mevcut görevlerinizi yedekleyin ve diğer sekmeleri kapatıp yeniden deneyin.' : 'Güvenli kayıt kilidi alınamadı. Taslağınız korunuyor; diğer sekmedeki işlemin bitmesini bekleyip yeniden deneyin.');
        throw error;
      } finally { clearTimeout(timer); signal?.removeEventListener('abort', abort); pending--; }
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
