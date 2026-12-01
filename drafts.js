import { parseDate } from './dates.js';
import { normalizeTaskText, withTrailingBulletSpace } from './storage.js';

// sessionStorage is isolated per tab and never changes the durable task key.
export function createDraftJournal(storage, basePath) {
  const key = `haftalik-gorevler:draft:v1:${basePath}`;
  let stored = false;
  const valid = draft => draft && draft.version === 1 && ['add', 'edit'].includes(draft.kind) &&
    typeof draft.id === 'string' && draft.id.length > 0 && typeof draft.date === 'string' && parseDate(draft.date) &&
    typeof draft.text === 'string' && draft.text.length <= 200000 &&
    (draft.review === undefined || typeof draft.review === 'boolean') &&
    Number.isInteger(draft.start) && Number.isInteger(draft.end) && draft.start >= 0 && draft.end >= draft.start && draft.end <= draft.text.length &&
    (draft.kind === 'add' || (draft.base && draft.base.id === draft.id && draft.base.date === draft.date &&
      typeof draft.base.text === 'string' && typeof draft.base.completed === 'boolean'));
  return {
    load() {
      const raw = storage().getItem(key);
      stored = raw !== null;
      if (!stored) return null;
      if (raw.length > 500000) throw new Error('Geçici taslak çok büyük.');
      const draft = JSON.parse(raw);
      if (draft?.version === 1 && draft.discarded === true) return null;
      if (!valid(draft)) throw new Error('Geçici taslak geçersiz.');
      return draft;
    },
    save(draft) {
      if (!valid(draft)) throw new Error('Geçici taslak geçersiz.');
      const raw = JSON.stringify(draft);
      if (raw.length > 500000) throw new Error('Geçici taslak çok büyük.');
      storage().setItem(key, raw); stored = true;
    },
    clear() {
      if (!stored) return true;
      try { storage().removeItem(key); }
      catch {
        try { storage().setItem(key, JSON.stringify({ version: 1, discarded: true })); }
        catch { return false; }
      }
      stored = false; return true;
    }
  };
}

export function draftRecovery(draft, tasks) {
  const text = normalizeTaskText(draft.text);
  if (draft.kind === 'add' && !text) return null;
  const task = tasks.find(task => task.id === draft.id);
  // A crash between the atomic task write and journal removal cannot duplicate it.
  if (task && withTrailingBulletSpace(task.text) === text) return null;
  const unchanged = draft.kind === 'edit' && task &&
    ['id', 'date', 'text', 'completed'].every(field => task[field] === draft.base[field]);
  return { kind: unchanged ? 'edit' : 'add', conflict: draft.review === true || (!unchanged && (!!task || draft.kind === 'edit')), reuseId: draft.kind === 'add' && !task };
}
