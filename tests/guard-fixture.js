// In-memory IDB transaction double. Native transactions/crashes have separate
// Chromium coverage; no production fault hooks are added.
export function memoryGuard() {
  let head, pending;
  const receipts = new Map();
  return {
    supported: true,
    async get() { return head; },
    async put(key, value) { head = value; }, // legacy mismatch injection only
    async read(key) { return { head: await this.get(key), pending: pending && structuredClone(pending) }; },
    async has(token) { return receipts.get(token); },
    async prepare(key, record) {
      if (pending || (head !== undefined && head !== record.before)) throw Error('head changed');
      head = record.before; pending = structuredClone(record);
    },
    async finalize(key, id) {
      if (!pending || pending.id !== id || head !== pending.before) throw Error('journal changed');
      head = pending.after;
      if (pending.token) receipts.set(pending.token, true);
      pending = undefined;
    },
    async cancel(key, id) {
      if (!pending || pending.id !== id || head !== pending.before) throw Error('journal changed');
      pending = undefined;
    }
  };
}
