import { readTasks, MAX_TASK_TEXT_LENGTH, TASK_TEXT_LIMIT_ERROR } from './storage.js';
import { moveInGroup } from './task-order.js';
import { parseDate } from './dates.js';
import { createTaskDatabase, legacyDigest } from './task-database.js';

export const WRITE_UNAVAILABLE = 'Güvenli kayıt bu tarayıcıda kullanılamıyor. Güncel bir tarayıcıyla yeniden açın. Mevcut görevlerinizi Ayarlar’dan yedekleyebilirsiniz; açık taslağınızı da kopyalayın.';
const messageError = message => Object.assign(new Error(message), { userMessage: message });
const conflict = () => messageError('Görev başka bir sekmede değişti veya silindi. Taslağınız korunuyor. Güncel kaydı kontrol edin; gerekirse metninizi kopyalayıp İptal ile yeniden açın.');
const same = (a, b) => ['id', 'date', 'text', 'completed'].every(field => a[field] === b[field]);
const find = (tasks, id) => { const task = tasks.find(task => task.id === id); if (!task) throw conflict(); return task; };
const textValid = text => { if (text.length > MAX_TASK_TEXT_LENGTH) throw messageError(TASK_TEXT_LIMIT_ERROR); };

const parse = raw => {
  const tasks = readTasks({ getItem: () => raw }, '');
  if (tasks.some(task => !task.id.trim() || !parseDate(task.date)) || new Set(tasks.map(task => task.id)).size !== tasks.length) throw messageError('Görev kimlikleri geçersiz. Hiçbir kayıt değiştirilmedi.');
  return tasks;
};

export function createTaskStore({ storage, key, locks, database = createTaskDatabase(), timeout = 5000 }) {
  let pending = 0, channel, cachedRaw, cachedDigest, legacyConflict = false;
  const listeners = new Set();
  const notify = () => listeners.forEach(listener => listener());
  async function run(operation, signal, intent) {
    if (!database.supported) throw messageError(WRITE_UNAVAILABLE);
    const controller = new AbortController(), abort = () => controller.abort();
    if (signal?.aborted) controller.abort();
    signal?.addEventListener('abort', abort, { once: true });
    const timer = setTimeout(abort, timeout); pending++;
    try {
      const perform = async () => {
        // Legacy data is sampled ONLY for first import and conflict detection.
        // A read failure is never a missing/empty task list.
        let raw, digest, legacyError;
        try {
          raw = storage().getItem(key);
          if (cachedDigest === undefined || raw !== cachedRaw) { cachedDigest = await legacyDigest(raw); cachedRaw = raw; }
          digest = cachedDigest;
        } catch (error) { legacyError = error; }
        const result = await database.transact(key, intent?.token, state => {
          let meta = state.meta, current = state.tasks, imported = false;
          if (meta === undefined) {
            if (legacyError) throw legacyError;
            if (current !== undefined) throw messageError('Görev aktarım kaydı bulunamadı. Mevcut veri değiştirilmedi.');
            if (storage().getItem(key) !== raw) throw messageError('Eski görev kaydı aktarım sırasında değişti. Yeniden deneyin.');
            current = parse(raw);
            meta = { version: 1, migrated: true, legacyDigest: digest, legacyKind: raw === null ? 'missing' : current.length ? 'data' : 'empty', revision: 0 };
            imported = true;
          } else {
            if (meta.version !== 1 || meta.migrated !== true || (!Number.isSafeInteger(meta.revision) || meta.revision < 0) || !/^[a-f0-9]{64}$/.test(meta.legacyDigest) || current === undefined) throw messageError('Görev deposu doğrulanamadı. Hiçbir kayıt değiştirilmedi.');
            parse(JSON.stringify(current));
          }
          const legacyChanged = Boolean(legacyError) || meta.legacyDigest !== digest || storage().getItem(key) !== raw;
          let next = current;
          if (operation) {
            operation.check?.(); next = operation(current);
            const known = new Map(current.map(task => [task.id, task]));
            for (const task of next) if (known.get(task.id)?.text !== task.text) textValid(task.text);
            parse(JSON.stringify(next));
            if (intent?.recover && state.receipt && JSON.stringify(next) !== JSON.stringify(current)) throw messageError('Bu kapanış kaydının sonucu daha önce işlendi. Taslağı gözden geçirip Kaydet ya da İptal seçeneğini kullanın.');
            operation.check?.();
          }
          const changed = JSON.stringify(next) !== JSON.stringify(current);
          return { tasks: next, meta: { ...meta, revision: meta.revision + (changed ? 1 : 0) },
            write: imported || changed || Boolean(intent?.token && !state.receipt), legacyChanged };
        }, controller.signal);
        // No success or draft clearing before transaction.oncomplete.
        legacyConflict = result.legacyChanged;
        intent?.stored();
        if (result.write) channel?.postMessage({ type: 'changed' });
        return result;
      };
      return operation && typeof locks?.request === 'function'
        ? await locks.request(`evudo:write:${key}`, { mode: 'exclusive', signal: controller.signal }, perform)
        : await perform(); // IDB readwrite transactions serialize even without Web Locks.
    } catch (error) {
      if (error.name === 'AbortError' && !signal?.aborted) throw messageError('Güvenli kayıt zaman aşımına uğradı. Taslağınız korunuyor; yeniden deneyin.');
      throw error;
    } finally { clearTimeout(timer); signal?.removeEventListener('abort', abort); pending--; }
  }
  return {
    get supported() { return database.supported; },
    get busy() { return pending > 0; },
    get legacyChanged() { return legacyConflict; },
    change: async (...args) => (await run(...args)).tasks,
    read: () => run(null),
    recover: async () => (await run(null)).tasks,
    subscribe(listener) {
      listeners.add(listener);
      if (!channel && typeof window !== 'undefined' && typeof BroadcastChannel === 'function') {
        channel = new BroadcastChannel(`evudo:tasks:${key}`); channel.onmessage = notify;
      }
      return () => listeners.delete(listener);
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
