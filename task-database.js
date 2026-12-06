// One authoritative transaction: list order, migration marker and receipts.
// No localStorage task writes, shadow list, write-ahead log or hash-head repair.
export function createTaskDatabase(database) {
  try { if (database === undefined) database = globalThis.indexedDB; } catch { database = null; }
  let opening;
  function open() {
    if (!database) return Promise.reject(new Error('IndexedDB kullanılamıyor.'));
    return opening ??= new Promise((resolve, reject) => {
      let blocked = false;
      const request = database.open('evudo-tasks-v1', 1);
      request.onupgradeneeded = () => {
        for (const name of ['lists', 'meta', 'receipts']) request.result.createObjectStore(name);
      };
      request.onerror = () => { opening = null; reject(request.error); };
      request.onblocked = () => { blocked = true; opening = null; reject(new Error('Görev deposu açılamadı. Diğer eski uygulama pencerelerini kapatıp yeniden deneyin.')); };
      request.onsuccess = () => {
        const db = request.result;
        if (blocked) { db.close(); return; }
        db.onversionchange = () => { db.close(); opening = null; };
        db.onclose = () => { opening = null; };
        resolve(db);
      };
    });
  }
  return {
    supported: Boolean(database),
    async transact(key, token, work, signal) {
      const db = await open();
      signal?.throwIfAborted();
      return new Promise((resolve, reject) => {
        let tx;
        try { tx = db.transaction(['lists', 'meta', 'receipts'], 'readwrite', { durability: 'strict' }); }
        catch (error) {
          if (!(error instanceof TypeError)) throw error;
          tx = db.transaction(['lists', 'meta', 'receipts'], 'readwrite');
        }
        let result, failure, completed = false;
        const abort = () => { if (!completed) { try { tx.abort(); } catch {} } };
        signal?.addEventListener('abort', abort, { once: true });
        const fail = error => { failure = error; abort(); };
        const lists = tx.objectStore('lists'), meta = tx.objectStore('meta'), receipts = tx.objectStore('receipts');
        const listRequest = lists.get(key), metaRequest = meta.get(key);
        const receiptRequest = receipts.get([key, token ?? '']);
        receiptRequest.onsuccess = () => {
          try {
            signal?.throwIfAborted();
            result = work({ tasks: listRequest.result, meta: metaRequest.result, receipt: receiptRequest.result });
            signal?.throwIfAborted();
            if (result.write) {
              lists.put(result.tasks, key); meta.put(result.meta, key);
              if (token) receipts.put(true, [key, token]);
            }
          } catch (error) { fail(error); }
        };
        tx.oncomplete = () => { completed = true; signal?.removeEventListener('abort', abort); resolve(result); };
        tx.onabort = () => { completed = true; signal?.removeEventListener('abort', abort); reject(failure ?? (signal?.aborted ? new DOMException('Kayıt iptal edildi.', 'AbortError') : tx.error ?? new Error('Görev kaydı tamamlanamadı.'))); };
        tx.onerror = () => {}; // Completion, not an individual request, is success.
        if (signal?.aborted) abort();
      });
    }
  };
}
export async function legacyDigest(raw) {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(raw === null ? 'missing' : 'value:' + raw));
  return [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, '0')).join('');
}
