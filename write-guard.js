// Integrity metadata and ONE temporary write-ahead snapshot per task key.
// Final head, handoff receipt and journal deletion commit atomically.
export function createWriteGuard(database) {
  try { if (database === undefined) database = globalThis.indexedDB; } catch { database = null; }
  let opening;
  function open() {
    if (!database) return Promise.reject(new Error('Güncellik denetimi kullanılamıyor.'));
    return opening ??= new Promise((resolve, reject) => {
      let blocked = false;
      const request = database.open('evudo-write-guard-v1', 3);
      request.onupgradeneeded = () => {
        for (const name of ['heads', 'receipts', 'pending']) if (!request.result.objectStoreNames.contains(name)) request.result.createObjectStore(name);
      };
      request.onerror = () => { opening = null; reject(request.error); };
      request.onblocked = () => { blocked = true; opening = null; reject(new Error('Güncellik denetimi açılamadı.')); };
      request.onsuccess = () => {
        const db = request.result;
        if (blocked) { db.close(); return; }
        db.onversionchange = () => { db.close(); opening = null; };
        db.onclose = () => { opening = null; };
        resolve(db);
      };
    });
  }
  async function access(stores, mode, run) {
    const db = await open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(stores, mode, { durability: 'strict' });
      let result, failure;
      const fail = error => { failure = error; tx.abort(); };
      try { result = run(tx, fail); } catch (error) { fail(error); }
      tx.oncomplete = () => resolve(result?.());
      tx.onabort = () => reject(failure ?? tx.error ?? new Error('Güncellik kaydı tamamlanamadı.'));
      tx.onerror = () => {}; // onabort is the final transaction result.
    });
  }
  const read = key => access(['heads', 'pending'], 'readonly', tx => {
    const head = tx.objectStore('heads').get(key), pending = tx.objectStore('pending').get(key);
    return () => ({ head: head.result, pending: pending.result });
  });
  const mutate = (key, run) => access(['heads', 'pending', 'receipts'], 'readwrite', (tx, fail) => {
    const heads = tx.objectStore('heads'), journals = tx.objectStore('pending');
    const head = heads.get(key), pending = journals.get(key);
    pending.onsuccess = () => {
      try { run({ head: head.result, pending: pending.result, heads, journals, receipts: tx.objectStore('receipts') }); }
      catch (error) { fail(error); }
    };
  });
  return {
    supported: Boolean(database), read,
    has: token => access(['receipts'], 'readonly', tx => { const r = tx.objectStore('receipts').get(token); return () => r.result; }),
    prepare: (key, record) => mutate(key, state => {
      if (state.pending || (state.head !== undefined && state.head !== record.before)) throw new Error('İşlem başlangıcı değişti.');
      state.heads.put(record.before, key);
      state.journals.put(record, key);
    }),
    finalize: (key, id) => mutate(key, state => {
      const record = state.pending;
      if (!record || record.id !== id || state.head !== record.before) throw new Error('İşlem günlüğü değişti.');
      state.heads.put(record.after, key);
      if (record.token) state.receipts.put(true, record.token);
      state.journals.delete(key);
    }),
    // Only the live owner may cancel, before it has attempted a successful task
    // write. Recovery NEVER rolls back/deletes a journal on a stale LS read.
    cancel: (key, id) => mutate(key, state => {
      if (!state.pending || state.pending.id !== id || state.head !== state.pending.before) throw new Error('İşlem günlüğü değişti.');
      state.journals.delete(key);
    })
  };
}
export async function storageHash(raw) {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(raw ?? 'null'));
  return [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, '0')).join('');
}
