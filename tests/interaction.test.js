// These tests exercise the real app handlers in a minimal DOM double.
// They do not replace real Safari/Chrome layout, keyboard or offline browser QA.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import * as dates from '../dates.js';
import * as storage from '../storage.js';
import * as icons from '../icons.js';
import * as ordering from '../task-order.js';
import { setupBulletList } from '../bullet-list.js';
import { createDraftJournal, draftRecovery } from '../drafts.js';

class Node {
  constructor(tag, document) { this.tagName=tag; this.document=document; this.children=[]; this.handlers={}; this.attributes={}; this.hidden=false; this.selectionStart=0; this.selectionEnd=0; this.onbeforeinput=null; this.value=''; this.ownText=''; this.style={}; }
  set textContent(value) { this.ownText=value; this.children=[]; }
  get textContent() { return this.ownText + this.children.map(child=>child.textContent).join(''); }
  append(...nodes) { for (const node of nodes) { node.parent=this; this.children.push(node); } }
  prepend(node) { node.parent=this; this.children.unshift(node); }
  setSelectionRange(start,end) { this.selectionStart=start; this.selectionEnd=end; }
  setRangeText(text,start,end) { this.value=this.value.slice(0,start)+text+this.value.slice(end); }
  replaceChildren(...nodes) { this.children=[]; this.append(...nodes); }
  remove() { if(this.parent) this.parent.children=this.parent.children.filter(child=>child!==this); }
  setAttribute(name,value) { this.attributes[name]=value; if(name==='class')this.className=value; }
  get parentElement() { return this.parent; }
  contains(node) { return node === this || this.children.some(child=>child.contains(node)); }
  showModal() { this.open=true; }
  close() { this.open=false; this.fire('close'); }
  querySelector(selector) {
    const match = node => selector.startsWith('.') ? node.className?.split(' ').includes(selector.slice(1)) : node.attributes['data-task-id'] === selector.match(/data-task-id="(.*)"/)[1];
    for (const child of this.children) { if (match(child)) return child; const found=child.querySelector(selector); if(found) return found; }
    return null;
  }
  getBoundingClientRect() { return this.rect ?? (this.tagName === 'header' ? {top:0,bottom:100,height:100} : {top:120,bottom:220,height:100}); }
  scrollIntoView() { this.document.scrolledTo=this.id; }

  addEventListener(name,fn) { (this.handlers[name]??=[]).push(fn); }
  fire(name,extra={}) {
    const event={currentTarget:this,preventDefault(){},...extra};
    for (const fn of this.handlers[name]??[]) fn(event);
    if (['keydown','focusout'].includes(name)) this.parent?.fire(name,event);
  }
  focus() {
    const old=this.document.activeElement;
    this.document.activeElement=this;
    if(old && old!==this) { old.fire('blur'); old.fire('focusout',{relatedTarget:this}); }
  }
}

function boot(values=new Map(), hash='', navigator={}) {
  const document={hidden:false, documentElement:{style:{setProperty(){}}}, handlers:{}, addEventListener(name,fn){this.handlers[name]=fn;}};
  document.createElement=tag=>new Node(tag,document);
  document.createElementNS=(_,tag)=>new Node(tag,document);
  document.body=document.createElement('body');
  document.createTextNode=text=>{ const node=new Node('#text',document); node.textContent=text; return node; };
  const app=document.createElement('main'), notice=document.createElement('p');
  document.body.append(app,notice);
  document.querySelector=selector=>selector==='#app'?app:notice;
  const listeners={};
  const location={pathname:'/haftalik/',search:'',hash};
  const history={state:null,pushState(state,_,url){this.state=state;location.hash=url;},replaceState(state){this.state=state;location.hash='';},back(){location.hash='';this.state=null;listeners.popstate();}};
  const localStorage={getItem:key=>values.get(key)??null,setItem:(key,value)=>values.set(key,value)};
  let now=new Date(2026,10,12,12);
  class Clock extends Date { constructor(...args) { super(...(args.length ? args : [now])); } }
  const frames=[], timers=[];
  // Imported functions run outside the VM: supply the same fixed clock to
  // their default arguments, rather than depending on the machine's date.
  const temporary=new Map();
  const sessionStorage={getItem:k=>temporary.get(k)??null,setItem:(k,v)=>temporary.set(k,v),removeItem:k=>temporary.delete(k)};
  const sandbox={createDraftJournal,draftRecovery,sessionStorage,setupBulletList,setupTaskDrag:()=>({cancel(){}}),setupSettings:()=>({isOpen:()=>false}),...dates,weekDays:(date=new Clock())=>dates.weekDays(date),weekTitle:(date,today=new Clock())=>dates.weekTitle(date,today),...storage,...icons,...ordering,document,clearTimeout(){},setTimeout:fn=>timers.push(fn),location,history,localStorage,URL,crypto,Date:Clock,Intl,CSS:{escape:value=>value},navigator,requestAnimationFrame:fn=>frames.push(fn),setInterval(fn){listeners.tick=fn;},window:{scrollY:80,innerHeight:844,scrollTo(value){this.scrollY=value.top;document.scrollCalls=(document.scrollCalls??0)+1;},addEventListener(name,fn){listeners[name]=fn;}}};
  const source=fs.readFileSync(new URL('../app.js',import.meta.url),'utf8')
    .replace(/^import .*;\n/gm,'')
    .replace('import.meta.url',JSON.stringify('https://example.test/haftalik/app.js'));
  vm.runInNewContext(source,sandbox);
  const all=(predicate,node=document.body)=>[...(predicate(node)?[node]:[]),...node.children.flatMap(child=>all(predicate,child))];
  const byClass=name=>all(node=>node.className?.split(' ').includes(name));
  const add=(button,text)=>{button.fire('click'); const input=byClass('editor')[0].children[0]; assert.equal(document.activeElement,input); input.value=text; byClass('edit-save')[0].fire('click');};
  const flush=()=>{while(timers.length)timers.shift()();while(frames.length)frames.shift()();};
  flush();
  return {app,notice,location,history,values,byClass,add,document,listeners,flush,setNow(value){now=new Date(value);listeners.tick();flush();}};
}

const stored = tasks => new Map([[storage.storageKey('/haftalik/'),JSON.stringify(tasks)]]);
const task = (id,date,completed=false) => ({id,date,text:id,completed});
const saved = ui => JSON.parse(ui.values.get(storage.storageKey('/haftalik/')));
const rows = (ui,name) => ui.byClass(name)[0]?.children ?? [];
const clickTask = (ui,id,within='carry-tasks') => {
  const list=ui.byClass(within)[0];
  const control=list.querySelector(`[data-task-id="${id}"]`);
  assert(control, `Görev bulunamadı: ${id}`);
  control.querySelector('.task-toggle').fire('click');
};

test('Ortak başlık marka satırı ve hafta gezinmesini aynı header içinde tutar',()=>{
 const ui=boot(),header=ui.byClass('page-header')[0];
 assert.deepEqual(header.children.map(node=>node.className),['app-heading','week-nav']);
 assert.equal(ui.byClass('app-heading')[0].parentElement,header);
 assert.equal(ui.byClass('app-title').length,0);
 assert.equal(ui.byClass('settings-button')[0].attributes['aria-haspopup'],'dialog');
 assert.equal(ui.byClass('brand-icon')[0].tagName,'img');
 assert.equal(ui.byClass('brand-icon')[0].attributes.src,'./icons/evudo-logo-v16.svg');
 assert.equal(ui.byClass('brand-icon')[0].attributes.alt,'Evudo');
});

test('Tek ekran: bağımsız günler, ilk durumlar, ekleme, boş girdi ve kalıcılık', () => {
  const ui=boot();
  assert.equal(ui.byClass('day').length,7);
  assert.deepEqual(ui.byClass('day-body').map(node=>node.hidden),[true,true,true,false,false,false,false]);
  assert.equal(ui.document.scrolledTo,'day-2026-11-12');
  const scrolls=ui.document.scrollCalls;
  ui.byClass('day-title')[0].fire('click');
  ui.byClass('day-title')[1].fire('click');
  assert.equal(ui.byClass('day-body')[0].hidden,false);
  assert.equal(ui.byClass('day-body')[1].hidden,false);
  assert.equal(ui.location.hash,'');
  ui.add(ui.byClass('add')[3],'   ');
  assert.equal(ui.byClass('task').length,0);
  ui.add(ui.byClass('add')[3],'  Çalışmayı gözden geçir  ');
  assert.equal(ui.byClass('task-text')[0].textContent,'Çalışmayı gözden geçir');
  ui.byClass('task-toggle')[0].fire('click');
  assert.equal(ui.byClass('task')[0].attributes['data-completed'],'true');
  assert.equal(boot(ui.values).byClass('task')[0].attributes['data-completed'],'true');
  ui.byClass('task-toggle')[0].fire('click');
  assert.equal(ui.byClass('task')[0].attributes['data-completed'],'false');
  ui.flush();
  assert.equal(ui.document.scrollCalls,scrolls);
  assert.equal(ui.byClass('day-body')[0].hidden,false);
  assert.equal(saved(ui).length,1);
});

test('Hafta gezinmesi, geçmiş/gelecek görevleri ve bugüne dönüş', () => {
  const ui=boot();
  ui.byClass('previous-week')[0].fire('click'); ui.flush();
  assert.equal(ui.byClass('week-range')[0].textContent,'2 – 8 Kasım 2026');
  assert(ui.byClass('day-body').every(node=>!node.hidden));
  assert.equal(ui.byClass('carryover').length,0);
  assert.equal(ui.byClass('today-button')[0].hidden,false);
  ui.add(ui.byClass('add')[0],'Geçmiş görev');
  assert.equal(saved(ui)[0].date,'2026-11-02');
  ui.byClass('next-week')[0].fire('click'); ui.flush();
  assert.equal(ui.document.scrolledTo,'day-2026-11-12');
  ui.byClass('next-week')[0].fire('click'); ui.flush();
  ui.add(ui.byClass('add')[6],'Gelecek görev');
  assert.equal(saved(ui)[1].date,'2026-11-22');
  assert(ui.byClass('day-body').every(node=>!node.hidden));
  ui.byClass('today-button')[0].fire('click'); ui.flush();
  assert.equal(ui.document.scrolledTo,'day-2026-11-12');
  assert.equal(ui.byClass('today').length,1);
  assert.equal(saved(ui).length,2);
});

test('Bugüne Dön görünürlüğü görünür alanı ve kapalı bugünü izler', () => {
  const ui=boot();
  assert.equal(ui.byClass('today-button')[0].hidden,true);
  ui.byClass('today')[0].rect={top:-300,bottom:80};
  ui.listeners.scroll();ui.flush();
  assert.equal(ui.byClass('today-button')[0].hidden,false);
  ui.byClass('today')[0].rect={top:120,bottom:220};
  ui.listeners.scroll();ui.flush();
  assert.equal(ui.byClass('today-button')[0].hidden,true);
  ui.byClass('day-title')[3].fire('click');ui.flush();
  assert.equal(ui.byClass('today-button')[0].hidden,false);
  ui.byClass('today-button')[0].fire('click');ui.flush();
  assert.equal(ui.byClass('day-body')[3].hidden,false);
  assert.equal(ui.byClass('today-button')[0].hidden,true);
});

test('Devredenler: tarih sırası, tek kayıt, geçici tamamlama ve geri alma', () => {
  const ui=boot(stored([task('same-week','2026-11-09'),task('old','2026-10-30'),task('done','2026-11-04',true),task('future','2026-11-20'),task('today','2026-11-12')]));
  assert.deepEqual(rows(ui,'carry-tasks').map(node=>node.children[0].attributes['data-task-id']),['old','same-week']);
  assert.match(ui.byClass('carry-title')[0].textContent,/Devreden Görevler \(2\)/);
  clickTask(ui,'old');
  assert.equal(saved(ui).find(t=>t.id==='old').completed,true);
  assert.equal(rows(ui,'carry-tasks').length,2);
  assert.match(ui.byClass('carry-title')[0].textContent,/Devreden Görevler \(1\)/);
  ui.add(ui.byClass('add')[3],'Yeni görev');
  ui.byClass('day-title')[1].fire('click');
  assert.equal(rows(ui,'carry-tasks').length,2);
  ui.byClass('carry-title')[0].fire('click');
  assert.equal(ui.byClass('carry-title')[0].attributes['aria-expanded'],'false');
  ui.byClass('carry-title')[0].fire('click');
  assert.equal(ui.byClass('completed-toggle').length,0);
  assert.equal(ui.byClass('completed-tasks').length,0);
  assert.equal(saved(ui).find(t=>t.id==='done').completed,true);
  clickTask(ui,'old');
  assert.equal(saved(ui).find(t=>t.id==='old').completed,false);
  clickTask(ui,'old');
  assert.equal(saved(ui).find(t=>t.id==='old').completed,true);
  const reopened=boot(ui.values);
  assert.deepEqual(rows(reopened,'carry-tasks').map(node=>node.children[0].attributes['data-task-id']),['same-week']);
  assert.equal(saved(ui).length,6);
  assert.equal(saved(ui).find(t=>t.id==='old').date,'2026-10-30');
  assert.equal(new Set(saved(ui).map(t=>t.id)).size,6);
  // Completing from the original day also updates the same record/view.
  ui.byClass('daily-tasks')[0].querySelector('[data-task-id="same-week"]').querySelector('.task-toggle').fire('click');
  assert(!rows(ui,'carry-tasks').some(node=>node.children[0].attributes['data-task-id']==='same-week'));
  // Historical completed tasks are still accessible on their original date.
  ui.byClass('previous-week')[0].fire('click'); ui.flush();
  const done=ui.byClass('daily-tasks')[2].querySelector('[data-task-id="done"]');
  assert(done);
  assert.equal(done.attributes['data-completed'],'true');
  done.querySelector('.task-toggle').fire('click');
  assert.equal(saved(ui).find(t=>t.id==='done').completed,false);
  ui.byClass('next-week')[0].fire('click'); ui.flush();
  assert(rows(ui,'carry-tasks').some(node=>node.children[0].attributes['data-task-id']==='done'));
});

test('Yalnız tamamlanmış geçmiş görevler varsa kayıt kendi gününde kalır', () => {
  const ui=boot(stored([task('done','2026-11-01',true)]));
  assert.equal(ui.byClass('carryover')[0].hidden,true);
  assert.equal(rows(ui,'carry-tasks').length,0);
  assert.equal(ui.byClass('completed-tasks').length,0);
  assert.equal(ui.byClass('completed-toggle').length,0);
  assert.equal(saved(ui)[0].completed,true);
  ui.byClass('previous-week')[0].fire('click'); ui.flush();
  ui.byClass('previous-week')[0].fire('click'); ui.flush();
  const done=ui.byClass('daily-tasks')[6].querySelector('[data-task-id="done"]');
  assert(done);
  assert.equal(done.attributes['data-completed'],'true');
  done.querySelector('.task-toggle').fire('click');
  assert.equal(saved(ui)[0].completed,false);
  ui.byClass('next-week')[0].fire('click'); ui.flush();
  ui.byClass('next-week')[0].fire('click'); ui.flush();
  assert.deepEqual(rows(ui,'carry-tasks').map(node=>node.children[0].attributes['data-task-id']),['done']);
});

test('Devreden son görev tamamlanırsa oturumda geri alınabilir, yeniden açılınca boş bölüm gizlenir', () => {
  const ui=boot(stored([task('last','2026-11-09')]));
  assert.equal(ui.byClass('carryover')[0].hidden,false);
  clickTask(ui,'last');
  assert.equal(saved(ui)[0].completed,true);
  assert.equal(ui.byClass('carryover')[0].hidden,false);
  assert.equal(rows(ui,'carry-tasks').length,1);
  assert.match(ui.byClass('carry-title')[0].textContent,/Devreden Görevler \(0\)/);
  clickTask(ui,'last');
  assert.equal(saved(ui)[0].completed,false);
  assert.equal(ui.byClass('carryover')[0].hidden,false);
  clickTask(ui,'last');
  const reopened=boot(ui.values);
  assert.equal(reopened.byClass('carryover')[0].hidden,true);
  assert.equal(rows(reopened,'carry-tasks').length,0);
  assert.equal(saved(reopened)[0].completed,true);
});

test('Eski gün bağlantısı ilgili haftayı açar; hatalı bağlantı uygulamayı bozmaz', () => {
  const ui=boot(new Map(),'#gun/2027-01-01');
  assert.equal(ui.byClass('day').length,7);
  assert.equal(ui.byClass('day')[4].id,'day-2027-01-01');
  assert.equal(ui.document.scrolledTo,'day-2027-01-01');
  assert.equal(ui.location.hash,'');
  assert.equal(boot(new Map(),'#gun/bozuk').byClass('today').length,1);
});

test('Gün/hafta değişimi tarihleri yeniler, incelenen başka haftayı değiştirmez', () => {
  const ui=boot();
  ui.byClass('day-title')[0].fire('click');
  ui.setNow('2026-11-13T12:00:00');
  assert.equal(ui.byClass('today')[0].id,'day-2026-11-13');
  assert.equal(ui.byClass('day-body')[0].hidden,false);
  ui.setNow('2026-11-16T12:00:00');
  assert.equal(ui.byClass('today')[0].id,'day-2026-11-16');
  ui.byClass('previous-week')[0].fire('click');
  const before=ui.byClass('week-range')[0].textContent;
  ui.setNow('2026-11-23T12:00:00');
  assert.equal(ui.byClass('week-range')[0].textContent,before);
});

test('Kaydetme hatasında taslak ve eski görevler kaybolmaz', () => {
  const values=new Map();
  const ui=boot(values);
  ui.add(ui.byClass('add')[3],'Önceki görev');
  values.set=()=>{throw new Error('QuotaExceededError');};
  ui.add(ui.byClass('add')[3],'Kaydedilemeyen taslak');
  assert.equal(ui.byClass('task').length,1);
  assert.equal(ui.byClass('editor')[0].children[0].value,'Kaydedilemeyen taslak');
  assert.equal(ui.notice.hidden,false);
});

test('Girdi metni HTML olarak yorumlanmaz', () => {
  const ui=boot();
  ui.add(ui.byClass('add')[3],'<img src=x onerror=alert(1)>');
  assert.equal(ui.byClass('task-text')[0].textContent,'<img src=x onerror=alert(1)>');
  assert.equal(ui.byClass('task-text')[0].children.length,0);
});

test('Bozuk veya okunamayan eski kayıtlar korunur; boş veri ile üzerlerine yazılmaz', () => {
  const key=storage.storageKey('/haftalik/');
  for (const raw of ['broken','{"tasks":[]}','[{"id":"missing-fields"}]']) {
    const values=new Map([[key,raw]]);
    const ui=boot(values);
    assert.equal(ui.notice.hidden,false);
    assert(ui.byClass('add').every(node=>node.disabled));
    assert.equal(values.get(key),raw);
  }
});

test('Başarısız tamamlama depodaki veriyi ve devreden sayacını değiştirmez', () => {
  const values=stored([task('old','2026-11-01')]);
  const ui=boot(values);
  const before=values.get(storage.storageKey('/haftalik/'));
  values.set=()=>{throw new Error('QuotaExceededError');};
  clickTask(ui,'old');
  assert.equal(values.get(storage.storageKey('/haftalik/')),before);
  assert.equal(rows(ui,'carry-tasks')[0].children[0].attributes['data-completed'],'false');
  assert.match(ui.byClass('carry-title')[0].textContent,/\(1\)/);
  assert.equal(ui.notice.hidden,false);
});

test('IME, Escape ve odak kaybı mevcut yerinde yazma davranışını korur', () => {
  const ui=boot();
  ui.byClass('add')[3].fire('click');
  let input=ui.byClass('editor')[0].children[0];
  input.value='Türkçe taslak';
  input.fire('compositionstart');
  input.parent.fire('submit');
  assert.equal(ui.byClass('editor').length,1);
  assert.equal(ui.values.size,0);
  input.fire('compositionend');
  input.fire('keydown',{key:'Escape'});
  assert.equal(ui.byClass('editor').length,0);
  assert.equal(ui.values.size,0);
  ui.byClass('add')[3].fire('click');
  input=ui.byClass('editor')[0].children[0];input.value='Odak kaybında kaydet';
  ui.app.focus();ui.flush();
  assert.equal(saved(ui).length,1);
  assert.equal(saved(ui)[0].text,'Odak kaybında kaydet');
});

test('Ortak formdaki Liste düğmesi kaydetmez; iki formda da aynı kayıt/iptal korumasını kullanır', () => {
  const ui=boot();ui.byClass('add')[3].fire('click');
  const input=ui.byClass('editor')[0].children[0];
  ui.byClass('edit-list')[0].fire('click');ui.flush();
  assert.equal(input.value,'• ');assert.equal(ui.values.size,0);
  input.value='• Süt';input.setSelectionRange(5,5);
  input.fire('beforeinput',{inputType:'insertLineBreak',cancelable:true});
  assert.equal(input.value,'• Süt\n• ');assert.equal(ui.values.size,0);
  input.value+='Ekmek';ui.byClass('edit-save')[0].fire('click');
  const original=saved(ui)[0];assert.equal(original.text,'• Süt\n• Ekmek');
  editTask(ui,original.id,original.text);ui.byClass('edit-list')[0].fire('click');ui.flush();
  assert.deepEqual(saved(ui)[0],original);
  ui.byClass('edit-cancel')[0].fire('click');assert.deepEqual(saved(ui)[0],original);
});

test('Ayrılış iki formu eşzamanlı kaydedip kapatır; visibility/pagehide ikinci kayıt oluşturmaz', () => {
  const ui=boot();ui.byClass('add')[3].fire('click');
  ui.byClass('editor')[0].children[0].value='Ayrılırken\nkorunan metin';
  let writes=0;const set=ui.values.set.bind(ui.values);ui.values.set=(k,v)=>{writes++;return set(k,v);};
  ui.document.hidden=true;ui.document.handlers.visibilitychange();ui.listeners.pagehide();
  assert.equal(saved(ui).length,1);assert.equal(writes,1);assert.equal(ui.byClass('editor').length,0);
  const original=saved(ui)[0];editTask(ui,original.id,'Düzenlenen metin');
  ui.listeners.pagehide();ui.document.handlers.visibilitychange();
  assert.equal(writes,2);assert.equal(ui.byClass('task-edit').length,0);
  assert.deepEqual(saved(ui)[0],{...original,text:'Düzenlenen metin'});
});

test('Ayrılışta boş yeni görev kapanır; boş düzenleme veya kota hatası eski veriyi korur', () => {
  const ui=boot(stored([task('today','2026-11-12')]));
  ui.byClass('add')[3].fire('click');ui.listeners.pagehide();
  assert.equal(saved(ui).length,1);assert.equal(ui.byClass('editor').length,0);
  editTask(ui,'today','   ');ui.listeners.pagehide();
  assert.equal(saved(ui)[0].text,'today');assert.equal(ui.byClass('task-edit').length,1);
  ui.byClass('task-edit')[0].children[0].value='Kota taslağı';
  ui.values.set=()=>{throw new Error('QuotaExceededError');};ui.listeners.pagehide();
  assert.equal(saved(ui)[0].text,'today');assert.equal(ui.byClass('task-edit')[0].children[0].value,'Kota taslağı');
  assert.equal(ui.notice.hidden,false);
});

test('Gün sayaçları asıl tarihe göre anında güncellenir, devredenler bugüne eklenmez', () => {
  const ui=boot(stored([task('old','2026-11-09'),task('today','2026-11-12')]));
  assert.equal(ui.byClass('day-count')[0].textContent,'0/1 tamamlandı');
  assert.equal(ui.byClass('day-count')[3].textContent,'0/1 tamamlandı');
  clickTask(ui,'old');
  assert.equal(ui.byClass('day-count')[0].textContent,'1/1 tamamlandı');
  assert.equal(ui.byClass('day-count')[3].textContent,'0/1 tamamlandı');
  assert.equal(ui.byClass('day-body')[0].hidden,true);
  ui.add(ui.byClass('add')[3],'Yeni');
  assert.equal(ui.byClass('day-count')[3].textContent,'0/2 tamamlandı');
  assert.equal(ui.byClass('day-count')[4].textContent,'Görev yok');
});

test('Çok satırlı yeni görev: Enter/submit kaydetmez, Kaydet tek kayıt oluşturur', () => {
  const ui=boot();
  ui.byClass('add')[3].fire('click');
  const form=ui.byClass('editor')[0], input=form.children[0];
  assert.equal(input.tagName,'textarea');
  input.value='Alışveriş yapılacak\nSüt\nEkmek\nYumurta';
  input.fire('keydown',{key:'Enter'});form.fire('submit');ui.flush();
  assert.equal(ui.values.size,0);
  const save=ui.byClass('edit-save')[0];
  save.focus();ui.flush();assert.equal(ui.values.size,0);
  save.fire('click');save.fire('click');ui.flush();
  assert.equal(saved(ui).length,1);
  assert.equal(saved(ui)[0].text,input.value);
  assert.equal(boot(ui.values).byClass('task-text')[0].textContent,input.value);
});

test('Form içindeki İptal odağı veya Safari pointer odağı taslağı kaydetmez', () => {
  for (const pointer of [false,true]) {
    const ui=boot();ui.byClass('add')[3].fire('click');
    const form=ui.byClass('editor')[0], input=form.children[0];
    input.value='Kaydedilmeyecek\ntaslak';
    const cancel=ui.byClass('edit-cancel')[0];
    if (pointer) {
      form.fire('pointerdown');
      ui.document.activeElement=ui.document.body;
      input.fire('focusout',{relatedTarget:null});
    } else cancel.focus();
    ui.flush();assert.equal(ui.values.size,0);
    cancel.fire('click');ui.flush();
    assert.equal(ui.values.size,0);assert.equal(ui.byClass('editor').length,0);
  }
});

test('Yeni görev ve düzenleme yalnız form dışına çıkınca otomatik kaydedilir', () => {
  const ui=boot();ui.byClass('add')[3].fire('click');
  ui.byClass('editor')[0].children[0].value='Bir\nİki';
  ui.app.focus();ui.flush();
  const original=saved(ui)[0];
  editTask(ui,original.id);
  const input=ui.byClass('task-edit')[0].children[0];
  assert.equal(input.tagName,'textarea');
  input.value='Yeni\nmetin';input.fire('keydown',{key:'Enter'});
  input.parent.fire('submit');ui.byClass('edit-cancel')[0].focus();ui.flush();
  assert.equal(saved(ui)[0].text,original.text);
  ui.app.focus();ui.flush();
  assert.deepEqual(saved(ui)[0],{...original,text:'Yeni\nmetin'});
  assert.equal(ui.document.activeElement,ui.app);
});

test('Otomatik kayıt hatası taslağı korur; İptal eski veriyi korur; IME bitişi güvenlidir', () => {
  const values=stored([task('today','2026-11-12')]), ui=boot(values);
  editTask(ui,'today');
  let input=ui.byClass('task-edit')[0].children[0];input.value='Değişiklik\ntaslağı';
  const set=values.set.bind(values);values.set=()=>{throw new Error('QuotaExceededError');};
  ui.app.focus();ui.flush();
  assert.equal(ui.document.activeElement,input);
  assert.equal(input.value,'Değişiklik\ntaslağı');assert.equal(saved(ui)[0].text,'today');
  ui.byClass('edit-cancel')[0].focus();ui.flush();ui.byClass('edit-cancel')[0].fire('click');
  assert.equal(saved(ui)[0].text,'today');
  values.set=set;
  ui.byClass('add')[3].fire('click');input=ui.byClass('editor')[0].children[0];
  input.value='IME\nmetni';input.fire('compositionstart');ui.app.focus();ui.flush();
  assert.equal(saved(ui).length,1);
  input.fire('compositionend');ui.flush();
  assert.equal(saved(ui).length,2);assert.equal(saved(ui)[1].text,'IME\nmetni');
});

function openMenu(ui,id,within='tasks') {
  const control=ui.byClass(within).map(list=>list.querySelector(`[data-task-id="${id}"]`)).find(Boolean);
  assert(control);control.parentElement.children[1].fire('click');
}
function editTask(ui,id,text,within='tasks') {
  openMenu(ui,id,within);ui.byClass('task-edit-action')[0].fire('click');
  const input=ui.byClass('task-edit')[0].children[0];input.value=text;return input;
}

test('Üç nokta tamamlamaz; yerinde düzenleme kimlik, tarih ve tamamlanmayı korur',()=>{
  const ui=boot(stored([task('today','2026-11-12',true),task('other','2026-11-13')]));
  openMenu(ui,'today');assert.equal(saved(ui)[0].completed,true);
  ui.byClass('task-edit-action')[0].fire('click');
  const input=ui.byClass('task-edit')[0].children[0];input.value='  Güncellenmiş metin  ';
  ui.byClass('edit-save')[0].fire('click');
  assert.deepEqual(saved(ui)[0],{id:'today',date:'2026-11-12',text:'Güncellenmiş metin',completed:true});
  assert.equal(saved(ui).length,2);
  editTask(ui,'today','İptal edilecek');ui.byClass('edit-cancel')[0].fire('click');
  assert.equal(saved(ui)[0].text,'Güncellenmiş metin');
});

test('Boş veya kaydedilemeyen düzenleme taslağı korunur; gezinme taslağı sessizce kaybetmez',()=>{
  const values=stored([task('today','2026-11-12')]);const ui=boot(values);
  editTask(ui,'today','   ');ui.byClass('edit-save')[0].fire('click');
  assert.equal(ui.byClass('task-edit').length,1);assert.equal(saved(ui)[0].text,'today');
  ui.byClass('previous-week')[0].fire('click');assert.equal(ui.byClass('today').length,1);
  ui.byClass('task-edit')[0].children[0].value='Kaydedilemeyen metin';
  values.set=()=>{throw Error('quota');};
  ui.byClass('edit-save')[0].fire('click');
  assert.equal(ui.byClass('task-edit')[0].children[0].value,'Kaydedilemeyen metin');
  assert.equal(saved(ui)[0].text,'today');
});

test('Tarih taşıma tek kaydı günceller, devredenleri ve sayaçları yeniden hesaplar',()=>{
  const ui=boot(stored([task('old','2026-11-09'),task('done','2026-10-01',true)]));
  openMenu(ui,'old','carry-tasks');ui.byClass('task-date-action')[0].fire('click');
  ui.byClass('task-date-input')[0].value='2026-11-12';ui.byClass('task-date-save')[0].fire('click');
  assert.deepEqual(saved(ui)[0],task('old','2026-11-12'));
  assert.equal(ui.byClass('day-count')[0].textContent,'Görev yok');
  assert.equal(ui.byClass('day-count')[3].textContent,'0/1 tamamlandı');
  assert.equal(rows(ui,'carry-tasks').length,0);
  openMenu(ui,'old');ui.byClass('task-date-action')[0].fire('click');
  ui.byClass('task-date-input')[0].value='2026-10-30';ui.byClass('task-date-save')[0].fire('click');
  assert.equal(rows(ui,'carry-tasks').length,1);assert.equal(saved(ui).length,2);
  openMenu(ui,'old','carry-tasks');ui.byClass('task-date-action')[0].fire('click');
  ui.byClass('task-date-input')[0].value='2026-02-30';ui.byClass('task-date-save')[0].fire('click');
  assert.equal(saved(ui)[0].date,'2026-10-30');
  ui.byClass('task-date-cancel')[0].fire('click');
  assert.equal(saved(ui)[1].completed,true);
});

test('Silme açık onay ister; iptal ve kaydetme hatası verileri korur',()=>{
  const values=stored([task('old','2026-11-09'),task('keep','2026-11-12')]);const ui=boot(values);
  openMenu(ui,'old','carry-tasks');ui.byClass('task-delete-action')[0].fire('click');
  assert.equal(saved(ui).length,2);ui.byClass('task-delete-cancel')[0].fire('click');
  assert.equal(saved(ui).length,2);
  openMenu(ui,'old','carry-tasks');ui.byClass('task-delete-action')[0].fire('click');
  const original=values.set.bind(values);values.set=()=>{throw Error('quota');};
  ui.byClass('task-delete-confirm')[0].fire('click');assert.equal(saved(ui).length,2);
  values.set=original;ui.byClass('task-delete-confirm')[0].fire('click');
  assert.deepEqual(saved(ui),[task('keep','2026-11-12')]);assert.equal(rows(ui,'carry-tasks').length,0);
});

test('Bugün ilerlemesi yalnız kendi kayıtlarını sayar; boş veya kapalı gün çubuğu göstermez',()=>{
  const ui=boot(stored([task('a','2026-11-12',true),task('b','2026-11-12',true),...['c','d','e'].map(id=>task(id,'2026-11-12')),task('old','2026-11-09')]));
  assert.equal(ui.byClass('day-progress').length,1);
  assert.equal(ui.byClass('progress-fill')[0].style.width,'40%');
  ui.byClass('day-title')[3].fire('click');assert.equal(ui.byClass('day-body')[3].hidden,true);
  assert.equal(boot().byClass('day-progress')[0].hidden,true);
  assert.equal(ui.byClass('day-count')[3].textContent,'2/5 tamamlandı');
  ui.byClass('day-title')[3].fire('click');
  openMenu(ui,'a');ui.byClass('task-delete-action')[0].fire('click');ui.byClass('task-delete-confirm')[0].fire('click');
  assert.equal(ui.byClass('progress-fill')[0].style.width,'25%');
  assert.equal(ui.byClass('day-count')[3].textContent,'1/4 tamamlandı');
});

test('Devreden görev düzenlemesini kaydedip bölümü kapatmak açık/kapalı durumunu doğru uygular',()=>{
  const ui=boot(stored([task('old','2026-11-09')]));
  editTask(ui,'old','Yeni metin','carry-tasks');
  ui.byClass('carry-title')[0].fire('click');
  assert.equal(saved(ui)[0].text,'Yeni metin');
  assert.equal(ui.byClass('carry-title')[0].attributes['aria-expanded'],'false');
  assert.equal(ui.byClass('carry-tasks')[0].parent.hidden,true);
});

test('Günlük görünüm kararlı gruplar; tamamlama/geri alma kalıcı sırayı, sayaç ve devredenleri korur',()=>{
  const records=[task('A','2026-11-12'),task('B','2026-11-12',true),task('C','2026-11-12'),task('D','2026-11-12',true),task('past','2026-11-09')];
  const ui=boot(stored(records));
  const visible=()=>ui.byClass('daily-tasks')[3].children.map(row=>row.children[0].attributes['data-task-id']);
  assert.deepEqual(visible(),['A','C','B','D']);
  ui.byClass('daily-tasks')[3].querySelector('[data-task-id="A"]').querySelector('.task-toggle').fire('click');
  assert.deepEqual(visible(),['A','C','B','D']);
  assert.deepEqual(saved(ui).map(t=>t.id),records.map(t=>t.id));
  ui.byClass('daily-tasks')[3].querySelector('[data-task-id="B"]').querySelector('.task-toggle').fire('click');
  assert.deepEqual(visible(),['A','C','B','D']);
  assert.equal(ui.byClass('day-count')[3].textContent,'2/4 tamamlandı');
  assert.equal(ui.byClass('progress-fill')[0].style.width,'50%');
  assert.equal(rows(ui,'carry-tasks').length,1);
  const reopened=boot(ui.values);
  assert.deepEqual(reopened.byClass('daily-tasks')[3].children.map(row=>row.children[0].attributes['data-task-id']),['B','C','A','D']);
});

test('Gizlenip dönmek normal sıralamayı uygular; geçersiz açık düzenleme taslağını silmez',()=>{
 const ui=boot(stored([task('A','2026-11-12'),task('B','2026-11-12'),task('C','2026-11-12')]));
 const list=()=>ui.byClass('daily-tasks')[3];
 const visible=()=>list().children.map(row=>row.querySelector('.task')?.attributes['data-task-id']??'editing');
 list().querySelector('[data-task-id="A"]').querySelector('.task-toggle').fire('click');
 assert.deepEqual(visible(),['A','B','C']);assert.equal(saved(ui)[0].completed,true);
 ui.byClass('next-week')[0].fire('click');ui.byClass('previous-week')[0].fire('click');
 assert.deepEqual(visible(),['A','B','C']);
 editTask(ui,'B');
 const field=ui.byClass('task-edit')[0].children[0];field.value='• ';
 ui.document.hidden=true;ui.document.handlers.visibilitychange();
 ui.document.hidden=false;ui.document.handlers.visibilitychange();
 assert.equal(ui.byClass('task-edit')[0].children[0],field);assert.equal(field.value,'• ');
 assert.deepEqual(visible(),['editing','C','A']);assert.equal(saved(ui)[0].completed,true);
 ui.byClass('edit-cancel')[0].fire('click');
 assert.deepEqual(visible(),['B','C','A']);
});

test('Kopyalama birebir metni kullanıcı eylemiyle gönderir; yalnız başarılı API yanıtında kapanır',async()=>{
 const text='İstanbul\n  • Süt\n• ';const original={...task('A','2026-11-12'),text};
 let copied,resolve;
 const ui=boot(stored([original]),'',{clipboard:{writeText(value){copied=value;return new Promise(done=>resolve=done);}}});
 const before=JSON.stringify(saved(ui));ui.byClass('task-more')[0].fire('click');
 ui.byClass('task-copy-action')[0].fire('click');assert.equal(copied,text);
 assert(ui.byClass('task-sheet')[0].open);assert(ui.byClass('copy-notice')[0].hidden);
 resolve();await new Promise(setImmediate);
 assert(!ui.byClass('task-sheet')[0].open);assert.equal(ui.byClass('copy-notice')[0].textContent,'Görev metni kopyalandı.');
  assert.equal(ui.byClass('copy-announcement')[0].textContent,'Görev metni kopyalandı.');
 assert.equal(JSON.stringify(saved(ui)),before);
 const denied=boot(stored([original]),'',{clipboard:{writeText(){return Promise.reject(new Error('denied'));}}});
 denied.byClass('task-more')[0].fire('click');denied.byClass('task-copy-action')[0].fire('click');await new Promise(setImmediate);
 assert(denied.byClass('task-sheet')[0].open);assert(denied.byClass('copy-notice')[0].hidden);
 assert.equal(denied.byClass('task-copy-text')[0].value,text);assert(denied.byClass('task-copy-text')[0].readOnly);
 denied.byClass('task-copy-back')[0].fire('click');assert.equal(denied.byClass('task-menu-action').length,4);
 assert.deepEqual(saved(denied),[original]);
});


test('Metin ve simge tek erişilebilir tamamlama butonundadır; bir tıklama bir kayıt yazar',()=>{
 const values=stored([task('A','2026-11-12'),task('past','2026-11-09')]);
 const set=values.set.bind(values);let writes=0;
 values.set=(key,value)=>{writes++;return set(key,value);};
 const ui=boot(values);
 assert.equal(ui.byClass('task-edit-target').length,0);
 for(const within of ['daily-tasks','carry-tasks']) {
  const list=within==='daily-tasks'?ui.byClass(within)[3]:ui.byClass(within)[0];
  const control=list.querySelector('.task'),toggle=control.querySelector('.task-toggle');
  assert.equal(toggle.tagName,'button');assert.equal(control.children.length,1);
  assert(toggle.querySelector('.task-mark'));assert(toggle.querySelector('.task-text'));
  assert.equal(toggle.attributes['aria-pressed'],'false');
  const count=writes;toggle.fire('click');assert.equal(writes,count+1);
  assert.equal(ui.byClass('task-edit').length,0);
  assert.equal(saved(ui).find(t=>t.id===(within==='daily-tasks'?'A':'past')).completed,true);
 }
});
