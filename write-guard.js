// Local integrity metadata only: a SHA-256 head and opaque handoff receipts.
// Task lists/texts remain in the existing localStorage task key.
export function createWriteGuard(database) {
  try { if (database === undefined) database = globalThis.indexedDB; } catch { database = null; }
  let opening;
  function open() {
    if (!database) return Promise.reject(new Error('Güncellik denetimi kullanılamıyor.'));
    return opening ??= new Promise((resolve, reject) => {
      let blocked = false;
      const request = database.open('evudo-write-guard-v1', 2);
      request.onupgradeneeded = () => {
        for (const name of ['heads', 'receipts']) if (!request.result.objectStoreNames.contains(name)) request.result.createObjectStore(name);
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
      const transaction = db.transaction(stores, mode);
      const request = run(transaction);
      transaction.oncomplete = () => resolve(request.result);
      transaction.onabort = () => reject(transaction.error ?? new Error('Güncellik kaydı tamamlanamadı.'));
      transaction.onerror = () => {}; // onabort is the final transaction result.
    });
  }
  return {
    supported: Boolean(database),
    get: key => access(['heads'], 'readonly', tx => tx.objectStore('heads').get(key)),
    has: token => access(['receipts'], 'readonly', tx => tx.objectStore('receipts').get(token)),
    put: (key, hash, token, discard = false) => access(token ? ['heads', 'receipts'] : ['heads'], 'readwrite', tx => {
      if (token) {
        const receipts = tx.objectStore('receipts');
        if (discard) receipts.delete(token); else receipts.put(true, token);
      }
      return tx.objectStore('heads').put(hash, key);
    })
  };
}
export async function storageHash(raw) {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(raw ?? 'null'));
  return [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, '0')).join('');
}
