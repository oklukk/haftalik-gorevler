// Atomic, serial IDB double. Physical IDB transactions have Chromium coverage.
export function memoryDatabase() {
  let state = {}, queue = Promise.resolve();
  const receipts = new Map();
  const api = {
    supported: true, fault: null, onWrite: null,
    peek: () => structuredClone(state),
    corrupt(value) { state = value; },
    transact(key, token, work, signal) {
      const job = queue.then(async () => {
        signal?.throwIfAborted();
        if (api.fault) await api.fault('before',state);
        const next = work({ ...structuredClone(state), receipt: receipts.get(token) });
        if (api.fault) await api.fault('staged',next);
        signal?.throwIfAborted();
        if (next.write) {
          const changed = next.meta.revision > (state.meta?.revision ?? 0);
          state = structuredClone({ tasks: next.tasks, meta: next.meta });
          if (token) receipts.set(token,true);
          if (changed) api.onWrite?.();
        }
        if (api.fault) await api.fault('committed',next);
        return structuredClone(next);
      });
      queue = job.catch(()=>{});return job;
    }
  };
  return api;
}
