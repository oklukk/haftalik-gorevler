import test from 'node:test';
import assert from 'node:assert/strict';
import { createDraftJournal, draftRecovery } from '../drafts.js';
const base={id:'one',date:'2026-11-12',text:'Asıl metin',completed:false};
const draft={version:1,kind:'edit',id:base.id,date:base.date,text:'Yeni\n• Taslak',start:0,end:0,base};
const store=()=>{const values=new Map();return {values,getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};};

test('Taslak sekmenin ayrı anahtarında korunur; görev deposuna yazmaz; açık iptal temizler',()=>{
 const storage=store(),journal=createDraftJournal(()=>storage,'/haftalik/');
 assert.equal(journal.load(),null);journal.save(draft);
 assert.equal(storage.values.size,1);assert.deepEqual(journal.load(),draft);
 assert(![...storage.values.keys()].some(k=>k.startsWith('haftalik-gorevler:v1:')));
 assert(journal.clear());assert.equal(journal.load(),null);
});
test('Kurtarma yarım kalmış başarılı kaydı çoğaltmaz ve değişmiş/silinmiş görevleri ezmez',()=>{
 assert.deepEqual(draftRecovery(draft,[base]),{kind:'edit',conflict:false,reuseId:false});
 assert.equal(draftRecovery(draft,[{...base,text:draft.text}]),null);
 for(const tasks of [[],[{...base,text:'Başka sekmede değişti'}],[{...base,completed:true}]]){
  assert.equal(draftRecovery(draft,tasks).kind,'add');assert(draftRecovery(draft,tasks).conflict);
 }
 const add={...draft,kind:'add'};delete add.base;
 assert(draftRecovery(add,[]).reuseId);assert.equal(draftRecovery(add,[{...base,text:add.text}]),null);
 assert.equal(draftRecovery(add,[{...base,text:add.text,completed:true,date:'2026-11-13'}]),null);
 assert.equal(draftRecovery({...add,text:''},[]),null);
 assert.equal(draftRecovery({...add,review:true},[]).conflict,true);
});
test('İptalde removeItem hatası olursa emekli taslak işareti eski taslağı geri getirmez',()=>{
 const storage=store(),journal=createDraftJournal(()=>storage,'/haftalik/');journal.save(draft);
 storage.removeItem=()=>{throw new Error('remove denied');};assert(journal.clear());
 assert.equal(createDraftJournal(()=>storage,'/haftalik/').load(),null);
});
test('Bozuk/aşırı büyük taslak, kota ve izin hataları asıl veriyi değiştirmez',()=>{
 const storage=store(),journal=createDraftJournal(()=>storage,'/haftalik/');journal.save(draft);
 const before=[...storage.values];storage.setItem=()=>{throw new Error('QuotaExceededError');};
 assert.throws(()=>journal.save({...draft,text:'Başka'}));assert.deepEqual([...storage.values],before);
 storage.removeItem=()=>{throw new Error('SecurityError');};assert.equal(journal.clear(),false);
 const key=before[0][0];storage.values.set(key,'broken');assert.throws(()=>journal.load());
 storage.values.set(key,'x'.repeat(500001));assert.throws(()=>journal.load());
 for(const value of [{...draft,date:'2026-02-30'},{...draft,start:-1},{...draft,version:2}]){
  storage.values.set(key,JSON.stringify(value));assert.throws(()=>journal.load());
 }
});
