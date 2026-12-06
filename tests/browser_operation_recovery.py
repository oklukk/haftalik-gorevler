"""Real IDB/Web Locks with labelled fault injection and owned browser SIGKILL.
No production hooks, user profiles, or real tasks. SIGKILL at deterministic gates
is a process-termination test, not a physical power-loss or Safari guarantee.
"""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from datetime import datetime
from zoneinfo import ZoneInfo
import json, os, shutil, signal, subprocess, time
from playwright.sync_api import sync_playwright, expect
from browser_smoke import ROOT, KEY, QuietHandler, settle_writes

SEED=[dict(id=id,date='2026-11-12',text='Sentetik '+id,completed=id=='B') for id in ['A','B','C']]
SETUP="""async ({key,seed,kind,stage})=>{
 const {createTaskStore,addTask,editTaskText,completeTask,deleteTask,moveTaskDate,reorderTasks,restoreTasks}=await import('./task-store.js');
 const {createTaskDatabase}=await import('./task-database.js');
 if(localStorage.getItem(key)===null)localStorage.setItem(key,JSON.stringify(seed));
 const transaction=IDBDatabase.prototype.transaction;
 IDBDatabase.prototype.transaction=function(...args){const tx=transaction.apply(this,args);window.observedDurability=tx.durability;return tx;};
 const database=createTaskDatabase();window.database=database;window.key=key;window.cutReached=false;
 if(kind!=='migration'&&stage!=='none')await createTaskStore({storage:()=>localStorage,key,database}).read();
 if(stage==='transaction'){
   const put=IDBObjectStore.prototype.put;
   IDBObjectStore.prototype.put=function(...args){const r=put.apply(this,args);if(this.name==='lists'){
     window.cutReached=true;const store=this;const keep=()=>{const q=store.get('synthetic-keepalive');q.onsuccess=keep};keep();
   }return r;};
 }
 const transact=database.transact.bind(database);
 database.transact=async(...args)=>{
   const result=await transact(...args);
   if(stage!=='transaction'){window.cutReached=true;await new Promise(done=>window.release=done);}return result;
 };
 const store=createTaskStore({storage:()=>localStorage,key,locks:navigator.locks,database,timeout:60000});
 const n={id:'new',date:seed[0].date,text:'Kurtarılan görev',completed:false};
 const ops={add:addTask(n),edit:editTaskText(seed[0],'Yeni metin'),complete:completeTask('A',true),reactivate:completeTask('B',false),
 delete:deleteTask(seed[0]),move:moveTaskDate(seed[0],'2026-11-13'),reorder:reorderTasks(seed,seed,'C','A',false),
 merge:restoreTasks([...seed,n],JSON.stringify(seed)),replace:restoreTasks([n],JSON.stringify(seed)),autosave:addTask({...n,text:'Taslak\\n• Süt\\n• '})};
 window.expected=stage==='transaction'?seed:ops[kind](seed);window.store=store;
 if(kind==='migration'){window.job=store.read();return;}
 window.job=store.change(ops[kind],undefined,{token:'synthetic-receipt',recover:true,stored(){window.ack=true}}).catch(e=>window.failure=e.message);
}"""


def harness(context,url):
    p=context.new_page();p.set_default_timeout(12000);p.goto(url+'harness.html');return p

def state(p):
    return p.evaluate("async()=>{const {createTaskDatabase}=await import('./task-database.js');return createTaskDatabase().transact(key,'synthetic-receipt',s=>({...s,write:false}))}")

def native_transactions(browser,url):
    for fault in ['lists','meta','receipts']:
        c=browser.new_context();p=harness(c,url)
        p.evaluate("""fault=>{const put=IDBObjectStore.prototype.put;
          IDBObjectStore.prototype.put=function(...args){if(this.name===fault)throw new DOMException('injected quota','QuotaExceededError');return put.apply(this,args)};
          window.restoreFault=()=>{IDBObjectStore.prototype.put=put};}""",fault)
        # A fault in any request rolls back list + migration marker + receipt.
        p.evaluate(SETUP,dict(key=KEY,seed=SEED,kind='delete',stage='none'));p.wait_for_function('window.failure')
        s=state(p);assert s.get('tasks') is None and s.get('meta') is None and not s.get('receipt')
        assert p.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',KEY)==SEED
        p.evaluate('restoreFault()');p.evaluate('release()') if p.evaluate('!!window.release') else None
        p.evaluate("""async()=>{const {createTaskStore,deleteTask}=await import('./task-store.js');const {createTaskDatabase}=await import('./task-database.js');window.database=createTaskDatabase();window.store=createTaskStore({storage:()=>localStorage,key,database});await store.change(deleteTask({id:'A',date:'2026-11-12',text:'Sentetik A',completed:false}),undefined,{token:'synthetic-receipt',stored(){}})}""")
        s=state(p);assert s['tasks']==SEED[1:] and s['meta']['migrated'] and s['receipt'];c.close()
        print('PASS real IDB atomic abort:',fault,'=> no partial list/migration/receipt; retry commits all',flush=True)
    c=browser.new_context();pages=[harness(c,url),harness(c,url)]
    pages[0].evaluate('(arg)=>localStorage.setItem(arg.key,JSON.stringify(arg.seed))',dict(key=KEY,seed=SEED))
    for p in pages:
        p.evaluate("""async(key)=>{const {createTaskStore}=await import('./task-store.js');const {createTaskDatabase}=await import('./task-database.js');window.key=key;window.database=createTaskDatabase();window.store=createTaskStore({storage:()=>localStorage,key,database});window.initialization=store.read().then(s=>window.initial=s.tasks)}""",KEY)
    for p in pages:p.wait_for_function('!!window.initial');assert p.evaluate('initial')==SEED
    pages[0].evaluate("async()=>{const {deleteTask}=await import('./task-store.js');await store.change(deleteTask((await store.read()).tasks[0]));}")
    for p in pages:assert p.evaluate('store.read().then(s=>s.tasks)')==SEED[1:]
    assert pages[0].evaluate('(key)=>JSON.parse(localStorage.getItem(key))',KEY)==SEED
    c.close();print('PASS real tabs: simultaneous atomic migration, no duplicates, no reimport after delete, unchanged legacy copy',flush=True)



def legacy_window(browser,url,target):
    import io,tarfile
    archive=subprocess.check_output(['git','archive','c1d0c3d79120b54f5dcd8abc1e40ed5b1ebe729d'],cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:tar.extractall(target,filter='data')
    # Ensure SimpleHTTPServer's mtime-based 304 handling cannot serve old
    # archived modules as the new shell. Existing upgrade tests do the same.
    for file in target.rglob('*'):
        if file.is_file():os.utime(file,(1577836800,1577836800))
    c=browser.new_context(viewport={'width':390,'height':844},timezone_id='Europe/Istanbul',accept_downloads=True)
    c.add_init_script('if(localStorage.getItem('+json.dumps(KEY)+')===null)localStorage.setItem('+json.dumps(KEY)+','+json.dumps(json.dumps(SEED))+');')
    old=c.new_page()
    # Inject only the unavailable-SW condition into the old document. Its v24
    # modules and task handlers remain real; the new document has normal SW.
    old.add_init_script("Object.defineProperty(navigator,'serviceWorker',{value:undefined,configurable:true})")
    old.clock.set_fixed_time(datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
    old.goto(url);expect(old.locator('.today .task').first).to_be_visible()
    expect(old.locator('.app-version')).to_contain_text('1.14.2')
    # Freeze real legacy JS while the new application migrates and writes.
    client=c.new_cdp_session(old);client.send('Page.setWebLifecycleState',{'state':'frozen'})
    shutil.copytree(ROOT,target,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.git','__pycache__'))
    current=c.new_page();current.clock.set_fixed_time(datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
    current.goto(url);expect(current.locator('.today .task').first).to_be_visible();current.evaluate('navigator.serviceWorker.ready');current.wait_for_function('navigator.serviceWorker.controller!==null')
    current.locator('.today .add').click();current.locator('.editor textarea').fill('Yeni yetkili kayıt');current.locator('.edit-save').click();settle_writes(current)
    current.locator('[data-task-id="B"]').locator('..').locator('.task-more').click();current.locator('.task-delete-action').click();current.locator('.task-delete-confirm').click();settle_writes(current)
    client.send('Page.setWebLifecycleState',{'state':'active'})
    expect(old.locator('.app-version')).to_contain_text('1.14.2')
    old.locator('.today [data-task-id="A"] .task-text').click()
    expect(current.locator('#notice')).to_contain_text('Eski uygulama')
    from browser_smoke import read_tasks
    data=read_tasks(current);assert data[0]['completed'] is False and not any(t['id']=='B' for t in data)
    assert data[-1]['text']=='Yeni yetkili kayıt'
    legacy=old.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',KEY)
    assert legacy[0]['completed'] and any(t['id']=='B' for t in legacy)
    old.close()
    current.reload();expect(current.locator('.today .task').first).to_be_visible();expect(current.locator('.app-version')).to_contain_text('1.14.3');assert read_tasks(current)==data
    current.locator('.settings-button').click()
    with current.expect_download() as event:current.locator('.export-backup').click()
    assert json.loads(Path(event.value.path()).read_text())['tasks']==data
    c.close();print('PASS real frozen v24 JS (SW-unavailable condition injected) -> v25 migration; resumed old JS writes legacy only; warning, no reimport/resurrection, authoritative backup',flush=True)


def launch_owned(playwright,profile):
    port_file=profile/'DevToolsActivePort';port_file.unlink(missing_ok=True)
    proc=subprocess.Popen(['/usr/bin/chromium','--headless','--no-sandbox','--disable-dev-shm-usage','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+str(profile),'about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    for _ in range(500):
        if port_file.exists():break
        if proc.poll() is not None:raise RuntimeError('Chromium exited before CDP ready')
        time.sleep(.02)
    else:raise RuntimeError('Chromium CDP startup timed out')
    port=port_file.read_text().splitlines()[0]
    return proc,playwright.chromium.connect_over_cdp('http://127.0.0.1:'+port)

def kill_owned(proc):
    if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL)
    proc.wait(timeout=10)

def process_termination(playwright,url,cases=None):
    for kind,stage in cases or [('migration','transaction'),('complete','transaction'),('add','prepared'),('complete','prepared'),('delete','written'),('replace','written'),('complete','finalized'),('reorder','finalized'),('edit','finalized'),('reactivate','finalized'),('move','finalized'),('merge','finalized'),('autosave','finalized')]:
        with TemporaryDirectory(prefix='evudo-crash-profile-') as directory:
            profile=Path(directory);proc,browser=launch_owned(playwright,profile)
            try:
                # Start with previously durable user data, rather than killing
                # an initial seed before Chromium has persisted it at all.
                seed_page=harness(browser.contexts[0],url)
                seed_page.evaluate('({key,seed})=>localStorage.setItem(key,JSON.stringify(seed))',dict(key=KEY,seed=SEED))
                browser.new_browser_cdp_session().send('Browser.close');proc.wait(timeout=10)
                proc,browser=launch_owned(playwright,profile)
                p=harness(browser.contexts[0],url);p.evaluate(SETUP,dict(key=KEY,seed=SEED,kind=kind,stage=stage));p.wait_for_function('cutReached')
                expected=p.evaluate('expected')
                assert p.evaluate('observedDurability')=='strict'
                if stage!='transaction':
                    old=state(p);assert old['tasks']==expected and old.get('receipt') and old['meta']['migrated']
                legacy=p.evaluate('(key)=>localStorage.getItem(key)',KEY)
                kill_owned(proc) # actual browser process/group termination, no pagehide/JS catch
                proc,browser=launch_owned(playwright,profile);context=browser.contexts[0]
                p=harness(context,url)
                if kind=='migration':
                    before=p.evaluate("async(key)=>{const {createTaskDatabase}=await import('./task-database.js');return createTaskDatabase().transact(key,null,s=>({...s,write:false}))}",KEY)
                    assert before.get('tasks') is None and before.get('meta') is None
                p.clock.set_fixed_time(datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
                p.goto(url)
                try:expect(p.locator('.day').first).to_be_visible(timeout=12000)
                except Exception:
                    print('RESTART DIAGNOSTIC',kind,stage,p.evaluate('(key)=>({raw:localStorage.getItem(key),notice:document.querySelector("#notice")?.textContent})',KEY),flush=True);raise
                settle_writes(p)
                actual=p.evaluate("async(key)=>{const {createTaskStore}=await import('./task-store.js');return(await createTaskStore({storage:()=>localStorage,key}).read()).tasks}",KEY)
                assert actual==expected
                snapshot=p.evaluate("""async(key)=>{const {createTaskDatabase}=await import('./task-database.js');return createTaskDatabase().transact(key,'synthetic-receipt',s=>({...s,write:false}))}""",KEY)
                assert snapshot['meta']['migrated'] and bool(snapshot.get('receipt'))==(stage!='transaction')
                assert p.evaluate('(key)=>localStorage.getItem(key)',KEY)==legacy
                p.locator('.today .add').click();p.locator('.editor textarea').fill('Yeniden başlatma sonrası');p.locator('.edit-save').click();settle_writes(p)
                actual=p.evaluate("async(key)=>{const {createTaskStore}=await import('./task-store.js');return(await createTaskStore({storage:()=>localStorage,key}).read()).tasks}",KEY)
                assert actual[:-1]==expected and len({t['id'] for t in actual})==len(actual)
                p.evaluate('navigator.serviceWorker.ready');p.wait_for_function('navigator.serviceWorker.controller!==null')
                context.set_offline(True);p.reload();expect(p.locator('.day').first).to_be_visible()
                assert p.evaluate("async(key)=>{const {createTaskStore}=await import('./task-store.js');return(await createTaskStore({storage:()=>localStorage,key}).read()).tasks}",KEY)==actual
                p.locator('.settings-button').click()
                with p.expect_download() as event:p.locator('.export-backup').click()
                assert json.loads(Path(event.value.path()).read_text())['tasks']==actual
                print('PASS actual SIGKILL + persistent-profile restart:',kind,stage,'=> exact authoritative result, atomic migration/receipt, unchanged legacy, next UI write, offline and backup',flush=True)
            finally:
                kill_owned(proc)

if __name__=='__main__':
    with TemporaryDirectory(prefix='evudo-recovery-server-') as directory:
        target=Path(directory)/'haftalik-gorevler';shutil.copytree(ROOT,target,ignore=shutil.ignore_patterns('.git','__pycache__'))
        (target/'harness.html').write_text('<!doctype html><html lang="tr"><meta charset="utf-8"><title>Sentetik işlem testi</title></html>')
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory));Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                url=f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                native_transactions(browser,url);legacy_window(browser,url,target);browser.close();process_termination(p,url)
        finally:server.shutdown();server.server_close()
