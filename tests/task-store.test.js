import test from 'node:test';
import assert from 'node:assert/strict';
import { memoryDatabase } from './database-fixture.js';
import { createTaskStore, addTask, editTaskText, completeTask, deleteTask, moveTaskDate, reorderTasks, restoreTasks } from '../task-store.js';
import { makeTask, TASK_TEXT_LIMIT_ERROR } from '../storage.js';
import { createBackup,parseBackup,previewMerge } from '../backup.js';
const task=(id,text=id,date='2026-11-12')=>({id,date,text,completed:false});
const key='haftalik-gorevler:v1:/test/';
function fixture(initial=[task('A'),{...task('B'),completed:true},task('C')],raw=JSON.stringify(initial)){
 let legacy=raw,writes=0;
 const database=memoryDatabase();database.onWrite=()=>writes++;
 const storage={getItem:()=>legacy,setItem(){throw Error('production must never write legacy');}};
 const options={storage:()=>storage,key,database};
 const a=createTaskStore(options),b=createTaskStore(options);
 return {a,b,database,storage,get tasks(){return database.peek().tasks;},get raw(){return legacy;},get writes(){return writes;},external(value){legacy=value;}};
}

test('Eksiksiz ilk aktarım: sıra/alan/boşluk aynı, marker ve veri atomik, eski key hiç yazılmaz',async()=>{
 const initial=[task('C','Başlık\n• Süt\n• '),{...task('A'),completed:true},task('B','  Eski boşluklar  ')],f=fixture(initial);
 await Promise.all([f.a.read(),f.b.read()]);assert.deepEqual(f.tasks,initial);assert.equal(f.raw,JSON.stringify(initial));
 assert.equal(f.database.peek().meta.migrated,true);assert.equal(f.writes,0);
 await f.a.change(deleteTask(initial[0]));await f.b.read();assert.deepEqual(f.tasks,initial.slice(1));assert.equal(f.raw,JSON.stringify(initial));
});
for(const [name,raw,kind]of [['missing',null,'missing'],['empty','[]','empty']])test(`İlk aktarım ${name} ayrı kayda alınır`,async()=>{
 const f=fixture([],raw);await f.a.read();assert.deepEqual(f.tasks,[]);assert.equal(f.database.peek().meta.legacyKind,kind);assert.equal(f.raw,raw);
});
for(const raw of ['broken','{}','[null]','[{"id":"A"}]',JSON.stringify([task('A'),task('A')]),JSON.stringify([task('bad','Geçersiz','2026-02-31')])])test(`Bozuk kaynak boş sayılmaz: ${raw.slice(0,25)}`,async()=>{
 const f=fixture([],raw);await assert.rejects(f.a.read());assert.equal(f.database.peek().meta,undefined);assert.equal(f.raw,raw);
});
test('IDB açılış/okuma/kota hatası boş depo veya LS fallback değildir; sonra yeniden deneme mümkün',async()=>{
 const f=fixture();f.database.fault=()=>{throw Error('IDB quota');};await assert.rejects(f.a.read());assert.equal(f.database.peek().tasks,undefined);
 f.database.fault=null;await f.a.read();const before=f.tasks;
 f.database.fault=stage=>{if(stage==='staged')throw Error('quota');};await assert.rejects(f.a.change(addTask(task('X'))));assert.deepEqual(f.tasks,before);
 f.database.fault=null;await f.a.change(addTask(task('X')));assert.equal(f.tasks.at(-1).id,'X');
});
test('Aktarımdan sonra eski sekme değişikliği okunabilir IDB verisini ezmez veya yeniden aktarmaz; IDB yazımı kaynakları karıştırmaz',async()=>{
 const f=fixture();await f.a.read();await f.a.change(deleteTask(f.tasks[0]));const before=f.tasks;
 f.external(JSON.stringify([task('old')]));const state=await f.b.read();assert(state.legacyChanged);assert.deepEqual(state.tasks,before);
 await f.b.change(addTask(task('new')));assert(f.b.legacyChanged);assert.deepEqual(f.tasks,[...before,task('new')]);assert.deepEqual(parseBackup(createBackup(state.tasks)),before);assert.equal(f.raw,JSON.stringify([task('old')]));
});
test('Web Locks olmadan IDB seri transaction güvenliği: 100 eşzamanlı ekleme ve boolean niyet tek uygulanır',async()=>{
 const f=fixture();await f.a.read();await Promise.all(Array.from({length:100},(_,i)=>(i%2?f.a:f.b).change(addTask(task('n'+i)))));
 assert.equal(f.tasks.length,103);assert.equal(f.writes,100);
 await Promise.all([f.a.change(completeTask('A',true)),f.b.change(completeTask('A',true))]);assert.equal(f.writes,101);assert(f.tasks[0].completed);
});
test('Aynı metin/tarih/silme çakışması reddedilir; bağımsız alanlar birleşir; silinen kayıt geri gelmez',async()=>{
 const f=fixture(),base=task('A');await f.a.change(editTaskText(base,'Yeni'));await f.b.change(moveTaskDate(base,'2026-11-13'));await f.a.change(completeTask('A',true));
 assert.deepEqual(f.tasks[0],{...base,text:'Yeni',date:'2026-11-13',completed:true});
 for(const op of [editTaskText(base,'Çakışan'),moveTaskDate(base,'2026-11-14'),deleteTask(base)])await assert.rejects(f.b.change(op),/başka bir sekmede/);
 await f.a.change(deleteTask(f.tasks[0]));for(const op of [editTaskText(base,'Eski'),completeTask('A',false),moveTaskDate(base,'2026-11-15')])await assert.rejects(f.b.change(op),/silindi/);
});
test('Manuel sıra başka günün eklemesini korur; değişmiş grup ve restore snapshot ezilmez',async()=>{
 const f=fixture(),initial=structuredClone((await f.a.read()).tasks);await f.b.change(addTask(task('future','F','2027-01-01')));
 await f.a.change(reorderTasks(initial,initial,'C','A',false));assert.deepEqual(f.tasks.map(t=>t.id),['C','B','A','future']);
 await assert.rejects(f.b.change(reorderTasks(initial,initial,'A','C',true)),/grubu/);
 await assert.rejects(f.b.change(restoreTasks([task('restore')],JSON.stringify(initial))),/önizlemeyi/);
 await assert.rejects(f.b.change(restoreTasks([],JSON.stringify(f.tasks),()=>false)),/iptal/);
});
test('Tam 20.000 UTF-16 korunur; 20.001 tüm yazıcılarda engellenir, legacy uzun kayıt değiştirilmez',async()=>{
 const f=fixture([]);for(const n of [19999,20000])await f.a.change(addTask(makeTask('2026-11-12','x'.repeat(n),'n'+n)));
 const before=f.tasks;for(const op of [addTask(task('bad','x'.repeat(20001))),editTaskText(f.tasks[0],'x'.repeat(20001))])await assert.rejects(f.a.change(op),{message:TASK_TEXT_LIMIT_ERROR});
 assert.deepEqual(f.tasks,before);assert.deepEqual(parseBackup(createBackup(f.tasks)),before);
 const old=fixture([task('old','x'.repeat(20001))]);await old.a.change(completeTask('old',true));assert.equal(old.tasks[0].text.length,20001);
});
test('Toplam yedek sınırı değiştirilmez: 20.001 kayıt ve 90×20k üç baytlı metin kalan sınırdır',async()=>{
 const f=fixture(Array.from({length:20000},(_,i)=>task('n'+i)));await f.a.change(addTask(task('extra')));assert.throws(()=>createBackup(f.tasks),/çok büyük/);
 assert.throws(()=>createBackup(Array.from({length:90},(_,i)=>task('u'+i,'漢'.repeat(20000)))),/5 MB/);
});
test('Transaction içindeyken iptal veri/makbuz bırakmaz; kilit desteği olmayan tarayıcı güvenli çalışır',async()=>{
 const f=fixture();await f.a.read();let release,staged;const gate=new Promise(done=>staged=done);
 f.database.fault=async stage=>{if(stage==='staged'){staged();await new Promise(done=>release=done)}};
 const controller=new AbortController(),job=f.a.change(addTask(task('X')),controller.signal);await gate;controller.abort();release();await assert.rejects(job,{name:'AbortError'});
 assert.equal(f.tasks.length,3);f.database.fault=null;await f.b.change(addTask(task('Y')));assert.equal(f.tasks.at(-1).id,'Y');
});
test('IDB destek yoksa veya veri/marker tutarsızsa mevcut veri silinmez',async()=>{
 const f=fixture();f.database.supported=false;await assert.rejects(f.a.read(),/Güvenli kayıt/);assert.equal(f.raw,JSON.stringify([task('A'),{...task('B'),completed:true},task('C')]));
 f.database.supported=true;f.database.corrupt({tasks:[task('foreign')]});await assert.rejects(f.a.read(),/aktar.*bulunamadı/);assert.deepEqual(f.tasks,[task('foreign')]);
});
const operations={add:t=>addTask(task('new')),edit:t=>editTaskText(t[0],'Yeni'),complete:t=>completeTask('A',true),reactivate:t=>completeTask('B',false),delete:t=>deleteTask(t[0]),move:t=>moveTaskDate(t[0],'2026-11-13'),reorder:t=>reorderTasks(t,t,'C','A',false),merge:t=>restoreTasks(previewMerge(t,[task('import')]).tasks,JSON.stringify(t)),replace:t=>restoreTasks([task('replacement')],JSON.stringify(t)),autosave:t=>addTask(task('draft','Taslak\n• Süt\n• '))};
// Old 80 WAL cut-point cases become atomic before/after commit cases. The
// internal head/receipt/journal split no longer exists; no assertion is skipped.
for(const [name,make]of Object.entries(operations))for(const point of ['before-read','after-read','before-list-put','after-list-put','before-meta-put','receipt-put','before-commit','after-commit'])test(`Atomik ${name}/${point}: ya eski ya tam yeni sonuç, tekrar yazılabilir`,async()=>{
 const f=fixture(),initial=(await f.a.read()).tasks,op=make(initial),expected=op(initial);
 f.database.fault=stage=>{if(stage===(point==='after-commit'?'committed':point==='before-read'?'before':'staged'))throw Error('cut '+point)};
 await assert.rejects(f.a.change(op,undefined,{token:name,stored(){}}));f.database.fault=null;
 const actual=(await f.b.read()).tasks;assert.deepEqual(actual,point==='after-commit'?expected:initial);
 await f.b.read();assert.deepEqual(f.tasks,actual);
 if(point==='after-commit'&&name==='add'){
  await f.a.change(op,undefined,{token:name,recover:true,stored(){}});assert.equal(f.tasks.filter(t=>t.id==='new').length,1);
  await f.a.change(deleteTask(f.tasks.find(t=>t.id==='new')));await assert.rejects(f.b.change(op,undefined,{token:name,recover:true,stored(){}}),/daha önce işlendi/);
 }
 await f.a.change(addTask(task('later')));assert.equal(f.tasks.at(-1).id,'later');
});

test('Kilit zaman aşımı görevleri değiştirmez; yetkili okuma/yedekleme kilit gerektirmez',async()=>{
 const f=fixture();await f.a.read();const before=f.tasks;
 const locks={request(name,{signal},run){return new Promise((resolve,reject)=>signal.addEventListener('abort',()=>reject(new DOMException('timeout','AbortError')),{once:true}));}};
 const blocked=createTaskStore({storage:()=>f.storage,key,database:f.database,locks,timeout:20});
 await assert.rejects(blocked.change(addTask(task('blocked'))),/zaman aşımına/);
 assert.deepEqual((await blocked.read()).tasks,before);assert.deepEqual(parseBackup(createBackup(f.tasks)),before);
});
test('Aktarım sonrası legacy okuma izni kaybolursa IDB okunur; boş kaynak sayılmaz ve görev silinmez',async()=>{
 const f=fixture();await f.a.read();const before=f.tasks;
 f.storage.getItem=()=>{throw Error('legacy access denied')};
 const current=await f.b.read();assert(current.legacyChanged);assert.deepEqual(current.tasks,before);
 await f.b.change(completeTask('A',true));assert(f.b.legacyChanged);assert.equal(f.tasks.length,before.length);assert(f.tasks[0].completed);
});

test('Aktarım sırasında eski kaynak değişirse transaction iptal; sonraki doğru kaynak eksiksiz aktarılır',async()=>{
 const f=fixture();let calls=0,raw=f.raw;
 f.storage.getItem=()=>{if(++calls===2)raw=JSON.stringify([task('latest')]);return raw;};
 await assert.rejects(f.a.read(),/aktarım sırasında/);assert.equal(f.database.peek().meta,undefined);
 await f.b.read();assert.deepEqual(f.tasks,[task('latest')]);
});
test('Başarılı aktarım sonrası source eksik veya bozuk olsa bile marker yeniden aktarımı engeller',async()=>{
 const f=fixture();await f.a.read();await f.a.change(deleteTask(task('A')));const expected=f.tasks;
 for(const raw of [null,'[]','broken-json']){f.external(raw);const state=await f.b.read();assert(state.legacyChanged);assert.deepEqual(state.tasks,expected);}
});
