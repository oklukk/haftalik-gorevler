export const MAX_TASK_TEXT_LENGTH = 20000;
export const TASK_TEXT_LIMIT_ERROR = 'Görev metni 20.000 karakteri aşamaz.';

// The URL namespace keeps other apps on the same GitHub Pages origin separate.
export const storageKey = basePath => `haftalik-gorevler:v1:${basePath}`;

export function readTasks(storage, key) {
  const raw = storage.getItem(key);
  if (raw === null) return [];
  const tasks = JSON.parse(raw);
  if (!Array.isArray(tasks) || tasks.some(task =>
    !task || typeof task.id !== 'string' || typeof task.date !== 'string' ||
    typeof task.text !== 'string' || !task.text.trim() || typeof task.completed !== 'boolean'
  )) throw new Error('Geçersiz görev verisi');
  return tasks;
}

export function saveTasks(storage, key, tasks) {
  storage.setItem(key, JSON.stringify(tasks));
}

// Normalize only the legacy final empty marker, in an editor or on an explicit
// save. Reading existing tasks and importing/exporting backups stay lossless.
export const withTrailingBulletSpace = text => text.replace(/(^|\n)•$/, '$1• ');

export function normalizeTaskText(text) {
  // Keep ordinary trimming, but retain the final bullet's meaningful delimiter.
  const trimmed = text.trim();
  if (!trimmed.split('\n').some(line => line.trim() && !/^•\s*$/.test(line.trim()))) return '';
  return withTrailingBulletSpace(trimmed);
}

export function makeTask(date, text, id = crypto.randomUUID()) {
  if (text.length > MAX_TASK_TEXT_LENGTH) throw new Error(TASK_TEXT_LIMIT_ERROR);
  const normalized = normalizeTaskText(text);
  return normalized ? { id, date, text: normalized, completed: false } : null;
}
