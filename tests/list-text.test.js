import { createTaskStore, addTask } from '../task-store.js';
import { memoryDatabase } from './database-fixture.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeTask, readTasks, storageKey } from '../storage.js';
import { createBackup, parseBackup } from '../backup.js';
import { draftRecovery } from '../drafts.js';

test('Kaydetme son boş madde ayırıcısını korur; normal metnin trim davranışı sürer',()=>{
 const expected='Alışveriş\n• Süt\n• Ekmek\n• ';
 assert.equal(makeTask('2026-11-12',expected,'one').text,expected);
 assert.equal(makeTask('2026-11-12','  '+expected+' \n\t','one').text,expected);
 assert.equal(makeTask('2026-11-12','  Normal metin \n  ','one').text,'Normal metin');
 assert.equal(makeTask('2026-11-12','Normal •   ','one').text,'Normal •');
 assert.equal(makeTask('2026-11-12','• Metin\n•','one').text,'• Metin\n• ');
});

test('Yalnız boş maddeler görev oluşturmaz; gerçek içerik ve düz karakterler korunur',()=>{
 for(const text of ['', '  ', '•', '• ', '• \n• ', '\n\t• \n •\t']) assert.equal(makeTask('2026-11-12',text,'empty'),null,text);
 for(const text of ['• Süt','Başlık\n• ','<b>metin</b>\n• ']) assert.equal(makeTask('2026-11-12',text,'one').text,text);
});

test('Yerel kayıt ve JSON yedeği anlamlı son boşluğu aynen taşır; eski kayıtlar okunurken yeniden yazılmaz',async()=>{
 const values=new Map(), key=storageKey('/haftalik/');let writes=0;
 const store={getItem:k=>values.get(k)??null,setItem:(k,v)=>{writes++;values.set(k,v);}};
 const legacy={id:'legacy',date:'2026-11-12',text:'Alışveriş\n• Süt\n•',completed:true};
 values.set(key,JSON.stringify([legacy]));const raw=values.get(key);
 const authority=createTaskStore({storage:()=>store,key,database:memoryDatabase()});await authority.read();
 assert.deepEqual(readTasks(store,key),[legacy]);assert.equal(values.get(key),raw);assert.equal(writes,0);
 const task=makeTask('2026-11-12','Alışveriş\n• Süt\n• ','new');
 await authority.change(addTask(task));
 assert.equal(values.get(key),raw);assert.equal(writes,0);
 const backup=createBackup((await authority.read()).tasks);assert.equal(JSON.parse(backup).version,1);
 assert.deepEqual(parseBackup(backup),[legacy,task]);assert.equal(parseBackup(backup)[1].text.at(-1),' ');
});

test('Başarılı son-madde kaydı sonrası kurtarma görev çoğaltmaz; boş maddeli yeni taslak görev açmaz',()=>{
 const task=makeTask('2026-11-12','Alışveriş\n• Süt\n• ','one');
 const draft={kind:'add',id:'one',text:'Alışveriş\n• Süt\n• ',date:task.date};
 assert.equal(draftRecovery(draft,[{...task,text:draft.text}]),null);
 assert.equal(draftRecovery(draft,[{...task,text:draft.text.trim()}]),null,'Eski sürümde boşluğu kırpılmış başarılı kayıt da çoğaltılmaz');
 assert.equal(draftRecovery({...draft,text:'• \n• '},[]),null);
 assert.equal(draftRecovery({...draft,kind:'edit',base:task},[{...task,text:draft.text}]),null);
});
