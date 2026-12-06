import { memoryGuard } from './guard-fixture.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { createTaskStore, addTask, completeTask, editTaskText, moveTaskDate, deleteTask, reorderTasks, restoreTasks } from '../task-store.js';
import { makeTask, TASK_TEXT_LIMIT_ERROR, storageKey } from '../storage.js';
import { createBackup, parseBackup } from '../backup.js';

// A serial, abortable lock double; real two-page Web Locks are tested in Chromium.
function lockManager() {
  const queues = new Map();
  return { request(name, { signal }, run) {
    return new Promise((resolve, reject) => {
      const queue = queues.get(name) ?? []; queues.set(name, queue);
      const job = { started: false, start() {
        if (signal.aborted) return abort();
        job.started = true; signal.removeEventListener('abort', abort);
        Promise.resolve().then(run).then(resolve, reject).finally(() => { queue.shift(); queue[0]?.start(); });
      }};
      function abort() {
        if (job.started) return;
        const i = queue.indexOf(job); if (i >= 0) queue.splice(i, 1);
        reject(new DOMException('aborted', 'AbortError'));
      }
      signal.addEventListener('abort', abort, { once: true });
      queue.push(job); if (queue.length === 1) job.start();
    });
  }};
}
const task = (id, text = id, date = '2026-11-12') => ({ id, date, text, completed: false });
function fixture(tasks = [], locks = lockManager(), timeout = 1000) {
  const key = storageKey('/haftalik/'); let raw = JSON.stringify(tasks), writes = 0;
  const storage = { getItem: () => raw, setItem(k, v) { assert.equal(k, key); raw = v; writes++; } };
  const guard = memoryGuard();
  const options = { storage: () => storage, key, locks, guard, timeout };
  return { guard, a: createTaskStore(options), b: createTaskStore(options), storage, get raw() { return raw; }, get tasks() { return JSON.parse(raw); }, get writes() { return writes; }, corrupt(value) { raw = value; } };
}

test('A/B eşzamanlı eklemeler kilit içinde güncel diziden seri yazılır; alanlar ve sıra kaybolmaz', async () => {
  const f = fixture([task('base')]);
  await Promise.all(Array.from({ length: 100 }, (_, i) => (i % 2 ? f.a : f.b).change(addTask(task(`new-${i}`)))));
  assert.equal(f.tasks.length, 101); assert.equal(new Set(f.tasks.map(t => t.id)).size, 101);
  assert.deepEqual(f.tasks.map(t => t.id), ['base', ...Array.from({ length: 100 }, (_, i) => `new-${i}`)]);
  assert.equal(f.writes, 100); assert(!f.a.busy && !f.b.busy);
});
test('Eski sekmenin eklemesi tamamlamayı geri almaz; aynı tamamlama niyeti tek yazma yapar', async () => {
  const f = fixture([task('A')]);
  await Promise.all([f.a.change(completeTask('A', true)), f.b.change(completeTask('A', true))]);
  assert.equal(f.writes, 1);
  await f.b.change(addTask(task('B'))); assert.equal(f.tasks[0].completed, true);
});
test('Farklı alanlar birleşir; aynı metin/tarih ve değişmiş kayıt silme çakışması güvenle reddedilir', async () => {
  const base = task('A'); const f = fixture([base]);
  await f.a.change(editTaskText(base, 'Yeni metin'));
  await f.b.change(moveTaskDate(base, '2026-11-13'));
  await f.a.change(completeTask('A', true));
  assert.deepEqual(f.tasks[0], { ...base, text: 'Yeni metin', date: '2026-11-13', completed: true });
  const before = f.raw;
  await assert.rejects(f.b.change(editTaskText(base, 'Çakışan metin')), /başka bir sekmede/);
  await assert.rejects(f.b.change(moveTaskDate(base, '2026-11-14')), /başka bir sekmede/);
  await assert.rejects(f.b.change(deleteTask(base)), /başka bir sekmede/); assert.equal(f.raw, before);
  await f.a.change(deleteTask(f.tasks[0]));
  for (const op of [completeTask('A', true), editTaskText(base, 'Eski taslak'), moveTaskDate(base, '2026-11-15')]) await assert.rejects(f.b.change(op), /silindi/);
  assert.deepEqual(f.tasks, []);
});
test('Sıralama başka günün eklemesini korur; aynı grubun dış sıralaması ve eski restore snapshot ezilmez', async () => {
  const initial = [task('A'), task('B'), task('C')]; const f = fixture(initial);
  await f.b.change(addTask(task('future', 'Gelecek', '2027-01-01')));
  await f.a.change(reorderTasks(initial, initial, 'C', 'A', false));
  assert.deepEqual(f.tasks.map(t => t.id), ['C','A','B','future']);
  const before = f.raw;
  await assert.rejects(f.b.change(reorderTasks(initial, initial, 'B', 'A', false)), /grubu başka/);
  await assert.rejects(f.b.change(restoreTasks([task('restore')], JSON.stringify(initial))), /önizlemeyi/);
  await assert.rejects(f.b.change(restoreTasks([task('restore')], before, () => false)), /iptal/);
  assert.equal(f.raw, before);
});
test('Kilit yoksa veya alınamazsa, bozuk veri ve kota hatasında eski görevler korunur', async () => {
  const no = fixture([task('A')], null); const before = no.raw;
  await assert.rejects(no.a.change(addTask(task('B'))), /Güvenli kayıt/); assert.equal(no.raw, before);
  const denied = fixture([task('A')], { request() { throw new Error('denied'); } });
  await assert.rejects(denied.a.change(addTask(task('B'))), /denied/); assert.equal(denied.writes, 0);
  const locks = lockManager(); const f = fixture([task('A')], locks, 20);
  let release; const owner = locks.request(`evudo:write:${storageKey('/haftalik/')}`, { signal: new AbortController().signal }, () => new Promise(done => { release = done; }));
  await Promise.resolve(); await Promise.resolve();
  await assert.rejects(f.a.change(addTask(task('B'))), /kilidi alınamadı/); assert.equal(f.writes, 0); assert(!f.a.busy);
  release(); await owner; await f.b.change(addTask(task('B'))); assert.equal(f.tasks.length, 2);
  const saved = f.raw; f.storage.setItem = () => { throw new Error('quota'); };
  await assert.rejects(f.a.change(completeTask('A', true)), /quota/); assert.equal(f.raw, saved);
  f.corrupt('not-json'); await assert.rejects(f.a.change(addTask(task('C')))); assert.equal(f.raw, 'not-json');
});
test('19.999/20.000 UTF-16 karakter geçerli; 20.001 kalıcı yazılamaz, legacy metin kesilmez', async () => {
  const f = fixture();
  for (const n of [19999, 20000]) await f.a.change(addTask(makeTask('2026-11-12', 'x'.repeat(n), `t${n}`)));
  assert.throws(() => makeTask('2026-11-12','x'.repeat(20001),'bad'), { message: TASK_TEXT_LIMIT_ERROR });
  assert.throws(() => makeTask('2026-11-12','🙂'.repeat(10001),'bad'), { message: TASK_TEXT_LIMIT_ERROR });
  const before = f.raw;
  await assert.rejects(f.a.change(editTaskText(f.tasks[0], 'x'.repeat(20001))), { message: TASK_TEXT_LIMIT_ERROR });
  await assert.rejects(f.a.change(addTask(task('bypass', 'x'.repeat(20001)))), { message: TASK_TEXT_LIMIT_ERROR });
  assert.equal(f.raw, before); assert.deepEqual(parseBackup(createBackup(f.tasks)), f.tasks);
  const legacy = fixture([task('legacy','x'.repeat(20001))]);
  await legacy.a.change(completeTask('legacy', true)); assert.equal(legacy.tasks[0].text.length,20001);
});
test('Toplam adet ve UTF-8 dosya sınırı değişmedi: kayıt ile yedek arasındaki kalan sınırlar belgelenir', async () => {
  const f = fixture(Array.from({ length: 20000 }, (_, i) => task(`n${i}`)));
  await f.a.change(addTask(task('last'))); assert.equal(f.tasks.length,20001);
  assert.throws(() => createBackup(f.tasks), /çok büyük/);
  const unicode = Array.from({ length: 90 }, (_, i) => task(`u${i}`,'漢'.repeat(20000)));
  const raw = JSON.stringify(unicode);
  assert(raw.length * 2 < 5 * 1024 * 1024); // fits a typical 5 MiB UTF-16 budget
  assert.throws(() => createBackup(unicode), /5 MB/);
});

test('Kuyrukta kullanıcının iptali kilit bırakıldıktan sonra bile görev yazmaz',async()=>{
 const locks=lockManager(),f=fixture([task('A')],locks);
 let release;const owner=locks.request(`evudo:write:${storageKey('/haftalik/')}`,{signal:new AbortController().signal},()=>new Promise(done=>release=done));
 await Promise.resolve();await Promise.resolve();
 const cancel=new AbortController();const pending=f.a.change(addTask(task('cancelled')),cancel.signal);
 cancel.abort();await assert.rejects(pending,{name:'AbortError'});release();await owner;
 assert.deepEqual(f.tasks,[task('A')]);assert.equal(f.writes,0);
});

test('Başka renderer eski localStorage döndürürse kalıcı hash ile uyuşana kadar yazmaz',async()=>{
 const f=fixture([task('A')]);const stale=f.raw;
 await f.a.change(addTask(task('B')));
 const latest=f.raw;let staleReads=3;
 f.storage.getItem=()=>staleReads-->0?stale:latest;
 await f.b.change(completeTask('A',true));
 assert.deepEqual(f.tasks,[{...task('A'),completed:true},task('B')]);
});
test('Güncellik metaverisi yok/başarısız/uyuşmazsa güvensiz task yazımı yoktur',async()=>{
 const f=fixture([task('A')]);f.guard.get=async()=>{throw new Error('denied');};
 await assert.rejects(f.a.change(addTask(task('B'))),/Güvenli kayıt/);assert.equal(f.writes,0);
 const g=fixture([task('A')]);g.guard.prepare=async()=>{throw new Error('metadata quota');};
 await assert.rejects(g.a.change(addTask(task('B'))),/Görevler değiştirilmedi/);assert.equal(g.writes,0);
 const h=fixture([task('A')],lockManager(),30);h.guard.get=async()=> 'not-the-current-hash';
 await assert.rejects(h.a.change(addTask(task('B'))),/güncelliği/);assert.equal(h.writes,0);
});

test('Yanıt vermeyen güncellik okuması zaman aşımında kilidi bırakır ve task yazmaz',async()=>{
 const f=fixture([task('A')],lockManager(),20);f.guard.get=()=>new Promise(()=>{});
 await assert.rejects(f.a.change(addTask(task('B'))),/güncelliği/);assert.equal(f.writes,0);assert(!f.a.busy);
});

test('Kapanış teslimi bir kez yazılır; aynı makbuz silinen görevi otomatik yeniden oluşturamaz',async()=>{
 const f=fixture(),value=task('closing');let cleared=0;
 const intent={token:'opaque-close',active:()=>true,stored:()=>cleared++};
 await f.a.change(addTask(value),undefined,intent);assert.equal(cleared,1);assert.equal(f.writes,1);
 await f.b.change(deleteTask(value));const before=f.raw;
 await assert.rejects(f.a.change(addTask(value),undefined,{...intent,recover:true}),/daha önce işlendi/);
 assert.equal(f.raw,before);assert.equal(f.writes,2);
});
test('Başlıktan sonra duran kapanış yalnız tam sonucun özeti eşleşirse tamamlanır',async()=>{
 const f=fixture([task('A')]),value=task('closing');
 const {storageHash}=await import('../write-guard.js');
 const after=JSON.stringify([...f.tasks,value]);
 await f.guard.prepare(storageKey('/haftalik/'),{version:1,id:'prepared',status:'prepared',before:await storageHash(f.raw),after:await storageHash(after),data:after,token:'prepared-close'});
 let cleared=false;
 await f.a.change(addTask(value),undefined,{token:'prepared-close',recover:true,active:()=>true,stored:()=>cleared=true});
 assert(cleared);assert.equal(f.writes,1);assert.deepEqual(f.tasks.map(t=>t.id),['A','closing']);
 await f.b.change(deleteTask(value));
 await assert.rejects(f.a.change(addTask(value),undefined,{token:'prepared-close',recover:true,active:()=>true,stored(){}}),/daha önce işlendi/);
 assert.deepEqual(f.tasks.map(t=>t.id),['A']);
});

test('Geri yükleme metaveri hazırlığında kapatılırsa son eşzamanlı kontrolde iptal edilir',async()=>{
 const f=fixture([task('A')]);let valid=true;
 const prepare=f.guard.prepare.bind(f.guard);f.guard.prepare=async(...args)=>{await prepare(...args);valid=false;};
 await assert.rejects(f.a.change(restoreTasks([task('import')],f.raw,()=>valid)),/iptal/);
 assert.equal(f.writes,0);assert.deepEqual(f.tasks,[task('A')]);
 await f.b.change(addTask(task('B')));assert.deepEqual(f.tasks,[task('A'),task('B')]);
});

const interruptionPoints = ['before-journal','after-journal','before-task','after-task','before-final-head','receipt-transaction','before-journal-cleanup','during-recovery'];
const operations = {
 add: tasks => addTask(task('new')),
 edit: tasks => editTaskText(tasks[0],'Yeni metin'),
 complete: tasks => completeTask('A',true),
 reactivate: tasks => completeTask('B',false),
 delete: tasks => deleteTask(tasks[0]),
 move: tasks => moveTaskDate(tasks[0],'2026-11-13'),
 reorder: tasks => reorderTasks(tasks,tasks,'C','A',false),
 merge: tasks => restoreTasks([...tasks,task('import')],JSON.stringify(tasks)),
 replace: tasks => restoreTasks([task('replacement')],JSON.stringify(tasks)),
 autosave: tasks => addTask(task('draft','Taslak\n• Süt\n• '))
};
for (const [name, make] of Object.entries(operations)) for (const point of interruptionPoints) {
 test(`İşlem kurtarma ${name} / ${point}: tek mantıksal sonuç, temiz günlük, yeni yazma mümkün`,async()=>{
  const initial=[task('A'),{...task('B'),completed:true},task('C')], f=fixture(initial);
  const op=make(initial),expected=op(initial),prepare=f.guard.prepare.bind(f.guard),finish=f.guard.finalize.bind(f.guard),cancel=f.guard.cancel.bind(f.guard);
  const token='handoff-'+name;
  if(point==='before-journal')f.guard.prepare=async()=>{throw Error('cut');};
  else if(point==='after-journal')f.guard.prepare=async(...args)=>{await prepare(...args);throw Error('cut');};
  else if(point==='before-task'){
   const set=f.storage.setItem;f.storage.setItem=()=>{throw Error('closed');};f.guard.cancel=async()=>{throw Error('closed');};
   f.storage.restore=()=>f.storage.setItem=set;
  }else f.guard.finalize=async()=>{throw Error('cut before atomic head/receipt/delete');};
  await assert.rejects(f.a.change(op,undefined,{token,active:()=>true,stored(){}}));
  f.guard.prepare=prepare;f.guard.finalize=finish;f.guard.cancel=cancel;f.storage.restore?.();
  if(point==='during-recovery'){
   f.guard.finalize=async()=>{throw Error('second interruption');};
   await assert.rejects(f.a.recover());assert((await f.guard.read('')).pending);f.guard.finalize=finish;
  }
  await Promise.all([f.a.recover(),f.b.recover()]);
  assert.deepEqual(f.tasks,point==='before-journal'?initial:expected);
  assert.equal((await f.guard.read('')).pending,undefined);
  assert.equal(await f.guard.has(token),point==='before-journal'?undefined:true);
  const stable=f.raw,writes=f.writes;await f.a.recover();assert.equal(f.raw,stable);assert.equal(f.writes,writes);
  await f.b.change(addTask(task('later')));assert.equal(f.tasks.at(-1).id,'later');
 });
}
test('Final head/makbuz/temizlik sonrası yanıt kaybı işlemi yeniden uygulamaz',async()=>{
 const f=fixture([task('A')]),finish=f.guard.finalize.bind(f.guard);
 f.guard.finalize=async(...args)=>{await finish(...args);throw Error('response lost');};
 await assert.rejects(f.a.change(deleteTask(f.tasks[0]),undefined,{token:'delete',stored(){}}));
 f.guard.finalize=finish;await f.b.recover();assert.deepEqual(f.tasks,[]);assert.equal(f.writes,1);
 assert.equal((await f.guard.read('')).pending,undefined);assert.equal(await f.guard.has('delete'),true);
});
test('Eski AFTER/BEFORE önbelleği günlüğü geri almaz; ABA görünümünde sonuç gerçekten yazılır',async()=>{
 const f=fixture([task('A')]),before=f.raw,after=JSON.stringify([{...task('A'),completed:true}]);
 const {storageHash}=await import('../write-guard.js');
 await f.guard.prepare('',{version:1,id:'aba',status:'prepared',before:await storageHash(before),after:await storageHash(after),data:after});
 f.storage.getItem=()=>after; // cached AFTER while real storage is still BEFORE
 await f.a.recover();assert.equal(f.raw,after);assert.equal(f.writes,1);
 f.storage.getItem=()=>f.raw;await f.b.change(addTask(task('B')));assert.equal(f.tasks[0].completed,true);
});
test('Bozuk günlük, bilinmeyen veri ve kalıcı güncellik farkı kör sıfırlanmaz/yazılmaz',async()=>{
 const {storageHash}=await import('../write-guard.js');
 for(const invalid of ['payload','status','head','unknown']){
  const f=fixture([task('A')],lockManager(),25),before=f.raw,after=JSON.stringify([task('B')]);
  const record={version:1,id:'bad',status:'prepared',before:await storageHash(before),after:await storageHash(after),data:after};
  if(invalid==='payload')record.data='[]';if(invalid==='status')record.status='unexpected';
  await f.guard.prepare('',record);if(invalid==='head')await f.guard.put('','different');if(invalid==='unknown')f.corrupt(JSON.stringify([task('foreign')]));
  const raw=f.raw;await assert.rejects(f.a.recover());assert.equal(f.raw,raw);assert.equal(f.writes,0);assert((await f.guard.read('')).pending);
 }
});
test('Kota iptali günlüğü temizler; final IDB hatası ise sonraki kurtarmaya bırakır',async()=>{
 const f=fixture([task('A')]),set=f.storage.setItem,finish=f.guard.finalize.bind(f.guard);
 f.storage.setItem=()=>{throw Error('quota');};await assert.rejects(f.a.change(addTask(task('B'))),/quota/);
 assert.equal((await f.guard.read('')).pending,undefined);f.storage.setItem=set;
 f.guard.finalize=async()=>{throw Error('IDB quota');};await assert.rejects(f.a.change(addTask(task('B'))),/Bekleyen kayıt/);
 assert((await f.guard.read('')).pending);f.guard.finalize=finish;await f.b.recover();await f.b.change(addTask(task('C')));
 assert.deepEqual(f.tasks.map(t=>t.id),['A','B','C']);assert.equal((await f.guard.read('')).pending,undefined);
});
