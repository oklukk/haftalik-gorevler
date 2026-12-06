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
SETUP='''async ({key,seed,kind,stage})=>{
 const {createTaskStore,addTask,editTaskText,completeTask,deleteTask,moveTaskDate,reorderTasks,restoreTasks}=await import('./task-store.js');
 const {createWriteGuard}=await import('./write-guard.js');
 if(localStorage.getItem(key)===null)localStorage.setItem(key,JSON.stringify(seed));
 const guard=createWriteGuard();window.guard=guard;
 window.key=key;window.cutReached=false;
 const pause=async()=>{window.cutReached=true;await new Promise(done=>window.release=done)};
 const prepare=guard.prepare.bind(guard),finalize=guard.finalize.bind(guard);
 if(stage==='prepared')guard.prepare=async(...args)=>{await prepare(...args);await pause()};
 if(stage==='written')guard.finalize=async(...args)=>{await pause();await finalize(...args)};
 if(stage==='finalized')guard.finalize=async(...args)=>{await finalize(...args);await pause()};
 const store=createTaskStore({storage:()=>localStorage,key,locks:navigator.locks,guard,timeout:60000});
 const n={id:'new',date:seed[0].date,text:'Kurtarılan görev',completed:false};
 const ops={add:addTask(n),edit:editTaskText(seed[0],'Yeni metin'),complete:completeTask('A',true),reactivate:completeTask('B',false),
 delete:deleteTask(seed[0]),move:moveTaskDate(seed[0],'2026-11-13'),reorder:reorderTasks(seed,seed,'C','A',false),
 merge:restoreTasks([...seed,n],JSON.stringify(seed)),replace:restoreTasks([n],JSON.stringify(seed)),autosave:addTask({...n,text:'Taslak\\n• Süt\\n• '})};
 window.expected=ops[kind](seed);window.store=store;
 window.job=store.change(ops[kind],undefined,{token:'synthetic-receipt',active:()=>true,stored(){window.ack=true}}).catch(e=>window.failure=e.message);
}'''


def harness(context,url):
    p=context.new_page();p.set_default_timeout(12000);p.goto(url+'harness.html');return p

def state(p):return p.evaluate('async()=>({...(await guard.read(key)),receipt:await guard.has("synthetic-receipt"),tasks:JSON.parse(localStorage.getItem(key))})')

def native_transactions(browser,url):
    for fault in ['receipts','pending']:
        c=browser.new_context();p=harness(c,url)
        # Throw inside an actual IDB transaction after head.put has queued. The
        # entire head/receipt/delete transaction must abort atomically.
        p.evaluate('''fault=>{const put=IDBObjectStore.prototype.put,del=IDBObjectStore.prototype.delete;
          IDBObjectStore.prototype.put=function(...args){if(this.name===fault&&fault==='receipts')throw Error('injected receipt failure');return put.apply(this,args)};
          IDBObjectStore.prototype.delete=function(...args){if(this.name===fault&&fault==='pending')throw Error('injected cleanup failure');return del.apply(this,args)};
          window.restoreFault=()=>{IDBObjectStore.prototype.put=put;IDBObjectStore.prototype.delete=del};}''',fault)
        p.evaluate(SETUP,dict(key=KEY,seed=SEED,kind='delete',stage='none'));p.wait_for_function('window.failure')
        s=state(p);assert s['pending'] and s['head']==s['pending']['before'] and not s.get('receipt')
        assert s['tasks']==SEED[1:]
        p.evaluate('restoreFault()');p.evaluate('store.recover()')
        s=state(p);assert not s.get('pending') and s.get('receipt') and s['tasks']==SEED[1:]
        c.close();print('PASS real IDB atomic abort:',fault,'=> pending survives; head/receipt/cleanup all finalize together on retry',flush=True)
    c=browser.new_context();a=harness(c,url)
    a.evaluate(SETUP,dict(key=KEY,seed=SEED,kind='delete',stage='prepared'));a.wait_for_function('cutReached')
    a.close() # no lifecycle-based rescue in the plain harness
    pages=[harness(c,url),harness(c,url)]
    for p in pages:
        p.evaluate('''async(key)=>{const {createTaskStore}=await import('./task-store.js');const {createWriteGuard}=await import('./write-guard.js');window.guard=createWriteGuard();window.key=key;window.store=createTaskStore({storage:()=>localStorage,key,locks:navigator.locks,guard});}''',KEY)
    for p in pages:p.evaluate('window.recovery=store.recover().then(()=>{window.done=true});void 0')
    for p in pages:p.wait_for_function('window.done');assert state(p)['tasks']==SEED[1:] and not state(p).get('pending')
    p=pages[0];p.evaluate('''async()=>{const {addTask}=await import('./task-store.js');await store.change(addTask({id:'later',date:'2026-11-12',text:'Sonraki kayıt',completed:false}))}''')
    assert [t['id'] for t in state(p)['tasks']]==['B','C','later'];c.close()
    print('PASS real tabs: owner closes after prepare; two pages recover one journal serially; delete stays deleted, next write works',flush=True)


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
    for kind,stage in cases or [('add','prepared'),('complete','prepared'),('delete','written'),('replace','written'),('reorder','finalized')]:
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
                expected=p.evaluate('expected');old=state(p)
                assert bool(old.get('pending'))==(stage!='finalized')
                if stage=='finalized':assert old['tasks']==expected and old.get('receipt')
                kill_owned(proc) # actual browser process/group termination, no pagehide/JS catch
                proc,browser=launch_owned(playwright,profile);context=browser.contexts[0]
                p=context.new_page();p.clock.set_fixed_time(datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
                p.goto(url)
                try:expect(p.locator('.day').first).to_be_visible(timeout=12000)
                except Exception:
                    print('RESTART DIAGNOSTIC',kind,stage,p.evaluate('(key)=>({raw:localStorage.getItem(key),notice:document.querySelector("#notice")?.textContent})',KEY),flush=True);raise
                settle_writes(p)
                actual=p.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)
                if actual!=expected:
                    diagnostic=p.evaluate('''async(key)=>{const {createWriteGuard,storageHash}=await import('./write-guard.js');const s=await createWriteGuard().read(key);return {head:s.head,pending:!!s.pending,actualHash:await storageHash(localStorage.getItem(key)),notice:document.querySelector('#notice')?.textContent}}''',KEY)
                    print('CONFIRMED RESTART MISMATCH',json.dumps(dict(kind=kind,stage=stage,expected=expected,actual=actual,metadata=diagnostic),ensure_ascii=False),flush=True)
                assert actual==expected
                snapshot=p.evaluate('''async(key)=>{const {createWriteGuard}=await import('./write-guard.js');const g=createWriteGuard();return {...await g.read(key),receipt:await g.has('synthetic-receipt')}}''',KEY)
                assert not snapshot.get('pending') and snapshot['receipt']
                p.locator('.today .add').click();p.locator('.editor textarea').fill('Yeniden başlatma sonrası');p.locator('.edit-save').click();settle_writes(p)
                actual=p.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)
                assert actual[:-1]==expected and len({t['id'] for t in actual})==len(actual)
                p.evaluate('navigator.serviceWorker.ready');p.wait_for_function('navigator.serviceWorker.controller!==null')
                context.set_offline(True);p.reload();expect(p.locator('.day').first).to_be_visible()
                assert p.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)==actual
                p.locator('.settings-button').click()
                with p.expect_download() as event:p.locator('.export-backup').click()
                assert json.loads(Path(event.value.path()).read_text())['tasks']==actual
                print('PASS actual SIGKILL + persistent-profile restart:',kind,stage,'=> exact result, receipt, no journal, next UI write, offline and backup',flush=True)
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
                native_transactions(browser,url);browser.close();process_termination(p,url)
        finally:server.shutdown();server.server_close()
