"""Optional browser regression checks: Python Playwright + system Chromium.
Run from the repository root: python3 tests/browser_smoke.py
The temporary HTTP server is confined to the cloud test environment.
"""
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zoneinfo import ZoneInfo
import json
import os
import shutil
import subprocess

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
KEY = 'haftalik-gorevler:v1:/haftalik-gorevler/'
# Pin the original GitHub main snapshot so the upgrade test remains reproducible after merge.
LEGACY_COMMIT = '5c8da0e71bc5575dc9c94d921cb852aa658a4def'
SEED = [
    dict(id='old', date='2026-10-30', text='Eski görev', completed=False),
    dict(id='week', date='2026-11-09', text='Haftadan kalan', completed=False),
    dict(id='done', date='2026-11-04', text='Tamamlanmış görev', completed=True),
    dict(id='today', date='2026-11-12', text='Bugünün görevi\n• Süt\n• Ekmek', completed=False),
    dict(id='future', date='2026-11-20', text='Gelecek görev', completed=False),
]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()



def read_tasks(page,key=KEY):
    return page.evaluate("""async key=>{
      const version=document.querySelector('.app-version')?.textContent??'';
      const n=(version.match(/[0-9]+/g)??[]).map(Number);
      const authoritative=n.length===3&&(n[0]>1||n[0]===1&&(n[1]>14||n[1]===14&&n[2]>=3));
      if(!authoritative)return JSON.parse(localStorage.getItem(key)??'[]');
      const {createTaskStore}=await import(new URL('./task-store.js',location.href));
      return (await createTaskStore({storage:()=>localStorage,key,locks:navigator.locks}).read()).tasks;
    }""",key)

def raw_tasks(page,key=KEY):return json.dumps(read_tasks(page,key),ensure_ascii=False,separators=(',',':'))

def install_probe(page,counter='writes'):
    page.wait_for_selector('.day')
    # Count COMMITTED authoritative list writes, not request dispatches/LS.
    page.evaluate("""counter=>{
      window[counter]=0;window.taskQuota=false;
      if(!window.idbProbe){
        window.idbProbe=true;const put=IDBObjectStore.prototype.put;const counted=new WeakSet();
        IDBObjectStore.prototype.put=function(...args){
          if(this.name==='lists'){
            if(window.taskQuota)throw new DOMException('quota','QuotaExceededError');
            const tx=this.transaction;
            if(!counted.has(tx)){counted.add(tx);tx.addEventListener('complete',()=>{for(const name of window.idbCounters)window[name]++},{once:true});}
          }
          return put.apply(this,args);
        };
      }
      window.idbCounters??=new Set();window.idbCounters.add(counter);
    }""",counter)

def set_quota(page,value):
    page.evaluate("""value=>{window.taskQuota=value;if(!window.quotaProbe){window.quotaProbe=true;const put=IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put=function(...args){if(this.name==='lists'&&window.taskQuota)throw new DOMException('quota','QuotaExceededError');return put.apply(this,args);};}}""",value)


def replace_fixture(page, tasks, key=KEY):
    # Deliberate fixture replacement uses the same transaction/head protocol;
    # real external-corruption tests still bypass it explicitly.
    page.evaluate('''async ([key,tasks]) => {
      const {createTaskStore} = await import(new URL('./task-store.js', location.href));
      await createTaskStore({storage:()=>localStorage,key,locks:navigator.locks}).change(()=>tasks);
      const channel=new BroadcastChannel('evudo:tasks:'+key);channel.postMessage({type:'changed'});channel.close();
    }''', [key,tasks])


def settle_writes(page):
    page.evaluate('''async () => {
      const key = 'haftalik-gorevler:v1:' + new URL('./', location.href).pathname;
      if (navigator.locks?.request) await navigator.locks.request('evudo:write:' + key, {mode:'exclusive'}, () => {});
      await new Promise(requestAnimationFrame);
    }''')
    page.wait_for_function("[...document.querySelectorAll('.edit-save:disabled,.restore-apply:disabled,.task-date-save:disabled,.task-delete-confirm:disabled')].every(n=>n.getClientRects().length===0)")


def settings_target_size(page):
    # The visible 35.75px button keeps a transparent 44px native hit target.
    return page.locator('.settings-button').evaluate('''n=>{
      const r=n.getBoundingClientRect(),s=getComputedStyle(n,'::before');
      return {visual:[r.width,r.height],target:[parseFloat(s.width),parseFloat(s.height)],
        hits:[[-1,r.height/2],[r.width+1,r.height/2],[r.width/2,-1],[r.width/2,r.height+1]].every(([x,y])=>n.contains(document.elementFromPoint(r.left+x,r.top+y)))};
    }''')


def check(browser, url):
    context = browser.new_context(viewport={'width': 390, 'height': 844},
                                  timezone_id='Europe/Istanbul', is_mobile=True, has_touch=True)
    page = context.new_page()
    page.set_default_timeout(10000)
    page.clock.install(time=datetime(2026, 11, 12, 12, tzinfo=ZoneInfo('Europe/Istanbul')))
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script(f"if (!localStorage.getItem({json.dumps(KEY)})) localStorage.setItem({json.dumps(KEY)}, {json.dumps(json.dumps(SEED))});")
    page.goto(url)
    expect(page.locator('.day')).to_have_count(7)
    assert page.locator('.day-title').evaluate_all('(nodes) => nodes.map(n => n.getAttribute("aria-expanded"))') == ['false'] * 3 + ['true'] * 4
    page.wait_for_function('document.querySelector(".today").getBoundingClientRect().top >= document.querySelector(".page-header").getBoundingClientRect().bottom')
    expect(page.locator('.today-button')).to_be_hidden()
    expect(page.locator('.carry-tasks .task')).to_have_count(2)
    expect(page.locator('.carry-tasks .task-date').first).to_have_text('30 Ekim 2026')
    page.locator('.carry-tasks [data-task-id="old"]').locator('.task-toggle').click();settle_writes(page)
    expect(page.locator('.carry-tasks [data-task-id="old"]')).to_have_attribute('data-completed', 'true')
    expect(page.locator('.carry-title')).to_contain_text('(1)')
    expect(page.locator('.completed-toggle, .completed-tasks')).to_have_count(0)
    assert next(t for t in read_tasks(page,KEY) if t['id'] == 'done')['completed'] is True
    page.locator('.today .add').click()
    expect(page.locator('.editor textarea')).to_be_focused()
    page.locator('.editor textarea').fill('Uzun Türkçe görev ' + 'ğ' * 160)
    page.locator('.editor .edit-save').click();settle_writes(page)
    expect(page.locator('.carry-tasks [data-task-id="old"]')).to_have_count(1)
    page.locator('.day-title').nth(4).click()
    expect(page.locator('.day-title').nth(4)).to_have_attribute('aria-expanded', 'false')
    expect(page.locator('.carry-tasks [data-task-id="old"]')).to_have_count(1)
    for width in [320, 360, 375, 390, 412]:
        page.set_viewport_size({'width': width, 'height': 844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
    page.screenshot(path='/tmp/haftalik-weekly-mobile.png', full_page=True)
    # Scroll independently of week selection; return control follows visibility.
    page.locator('.day-title').first.click()
    page.locator('.day-body').first.evaluate('(node) => node.style.minHeight = "1200px"')
    page.evaluate('scrollTo(0, 0)')
    page.wait_for_function('!document.querySelector(".today-button").hidden')
    page.locator('.today-button').click()
    page.wait_for_function('document.querySelector(".today-button").hidden')
    page.locator('.today .day-title').click()
    expect(page.locator('.today-button')).to_be_visible()
    page.locator('.today-button').click()
    expect(page.locator('.today .day-title')).to_have_attribute('aria-expanded', 'true')
    page.locator('.previous-week').click()
    expect(page.locator('h1')).to_have_text('Önceki Hafta')
    expect(page.locator('.carryover')).to_have_count(0)
    assert all(v == 'true' for v in page.locator('.day-title').evaluate_all('(nodes) => nodes.map(n => n.getAttribute("aria-expanded"))'))
    page.locator('.add').first.click()
    page.locator('.editor textarea').fill('Önceki haftaya ekle')
    page.locator('.editor .edit-save').click();settle_writes(page)
    page.locator('.next-week').click()
    page.locator('.next-week').click()
    expect(page.locator('h1')).to_have_text('Gelecek Hafta')
    page.locator('.add').last.click()
    page.locator('.editor textarea').fill('Sonraki haftaya ekle')
    page.locator('.editor .edit-save').click();settle_writes(page)
    page.locator('.today-button').click()
    expect(page.locator('h1')).to_have_text('Bu Hafta')
    records = read_tasks(page,KEY)
    assert len(records) == 8 and len({t['id'] for t in records}) == 8
    assert next(t for t in records if t['id'] == 'old')['date'] == '2026-10-30'
    assert next(t for t in records if t['text'] == 'Önceki haftaya ekle')['date'] == '2026-11-02'
    assert next(t for t in records if t['text'] == 'Sonraki haftaya ekle')['date'] == '2026-11-22'
    page.reload()
    expect(page.locator('.carry-tasks [data-task-id="old"]')).to_have_count(0)
    expect(page.locator('.completed-toggle, .completed-tasks')).to_have_count(0)
    page.locator('.previous-week').click()
    expect(page.locator('#day-2026-11-04 [data-task-id="done"]')).to_have_attribute('data-completed', 'true')
    page.locator('#day-2026-11-04 [data-task-id="done"]').locator('.task-toggle').click();settle_writes(page)
    page.locator('.next-week').click()
    expect(page.locator('.carry-tasks [data-task-id="done"]')).to_have_count(1)
    # Legacy hashes select the relevant week without a separate detail screen.
    page.goto(url + '#gun/2027-01-01')
    expect(page.locator('.day')).to_have_count(7)
    expect(page.locator('.week-range')).to_have_text('28 Aralık 2026 – 3 Ocak 2027')
    assert page.url == url
    page.locator('.today-button').click()
    page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    context.set_offline(True)
    page.reload()
    expect(page.locator('.day')).to_have_count(7)
    expect(page.locator('.carry-tasks [data-task-id="done"]')).to_have_count(1)
    page.locator('.today .add').click()
    page.locator('.editor textarea').fill('Çevrimdışı görev')
    page.locator('.editor .edit-save').click();settle_writes(page)
    page.reload()
    expect(page.locator('.today .tasks').first).to_contain_text('Çevrimdışı görev')
    # Once all earlier tasks are complete, the empty carryover header disappears
    # without deleting or changing the tasks saved in localStorage.
    before = read_tasks(page,KEY)
    replace_fixture(page, [{**task,'completed':True} if task['date']<'2026-11-12' else task for task in before])
    page.reload()
    expect(page.locator('.carryover')).to_be_hidden()
    assert len(read_tasks(page,KEY)) == len(before)
    assert not errors, errors
    context.close()
    print('PASS: mobile UI, collapse, weeks, scrolling, carryover/undo, empty carryover, legacy links, subdirectory, offline persistence')


def upgrade_check(browser, url, target, commit=LEGACY_COMMIT, previous="v1"):
    # Install the published main service worker first, then serve the new shell.
    files=['task-database.js','task-store.js','index.html','app.js','dates.js','styles.css','sw.js','storage.js','settings.js','backup.js','updates.js','version.js','task-order.js','drag-order.js','icons.js','bullet-list.js','drafts.js','information.js','public-config.js','privacy.html','manifest.webmanifest','icons/envudo-logo-v8.svg','icons/evudo-logo-v15.svg','icons/evudo-logo-v16.svg']
    old_files=set(subprocess.check_output(['git','ls-tree','-r','--name-only',commit],cwd=ROOT,text=True).splitlines())
    for name in [name for name in files if name in old_files]:
        content = subprocess.check_output(['git', 'show', f'{commit}:{name}'], cwd=ROOT)
        (target / name).write_bytes(content)
        # Model a genuinely earlier deployment, rather than changing two
        # script versions within one Last-Modified timestamp's resolution.
        os.utime(target / name, (1577836800, 1577836800))
    for logo in ['icons/envudo-logo-v8.svg','icons/evudo-logo-v15.svg','icons/evudo-logo-v16.svg']:
        if logo not in old_files:
            (target/logo).unlink(missing_ok=True)
    context = browser.new_context()
    page = context.new_page()
    upgrade_errors=[]
    console_errors=[]
    page.on('console',lambda message:console_errors.append(message.text) if message.type=='error' else None)
    page.on('pageerror',lambda error:upgrade_errors.append(str(error)))
    page.set_default_timeout(10000)
    page.set_default_navigation_timeout(20000)
    page.goto(url)
    page.evaluate('navigator.serviceWorker.ready')
    # A controller can exist while its first activation is still cleaning
    # caches. Let that fixture finish before publishing the candidate shell.
    page.wait_for_function('navigator.serviceWorker.getRegistration().then(r => r.active?.state === "activated" && r.active === navigator.serviceWorker.controller)')
    page.evaluate(f'localStorage.setItem({json.dumps(KEY)}, {json.dumps(json.dumps(SEED))})')
    page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.getRegistration().then(r => r.active?.state === "activated" && r.active === navigator.serviceWorker.controller)')
    before = page.evaluate('caches.keys()')
    assert any(name.endswith(':'+previous) for name in before), before
    for name in files:
        shutil.copyfile(ROOT / name, target / name)
    page.evaluate('navigator.serviceWorker.getRegistration().then(r => r.update())')
    page.wait_for_function('navigator.serviceWorker.getRegistration().then(r => r.waiting?.state === "installed" && !r.installing)')
    # Observe activation from the same origin, outside the app worker's scope.
    # No controlled client remains open, and no debugger evaluation has to hold
    # a worker alive while Chromium replaces it between navigations.
    (target.parent / 'upgrade-observer.html').write_text('<!doctype html><title>Upgrade observer</title>')
    page.close()
    observer = context.new_page()
    observer.goto(url.split('/haftalik-gorevler/')[0] + '/upgrade-observer.html')
    observer.wait_for_function('scope => navigator.serviceWorker.getRegistration(scope).then(r => r.active?.state === "activated" && !r.waiting && !r.installing)', arg=url)
    assert observer.evaluate('navigator.serviceWorker.controller === null')
    page = context.new_page()
    upgrade_errors=[]
    page.on('console',lambda message:console_errors.append(message.text) if message.type=='error' else None)
    page.on('pageerror',lambda error:upgrade_errors.append(str(error)))
    page.set_default_timeout(10000)
    page.set_default_navigation_timeout(20000)
    page.goto(url)
    observer.close()
    page.wait_for_function('navigator.serviceWorker.getRegistration().then(r => !r.waiting && r.active?.state === "activated" && r.active === navigator.serviceWorker.controller)')
    page.wait_for_function('caches.keys().then(keys => keys.some(k => k.endsWith(":v25")) && !keys.some(k => k.endsWith(":v24")) && !keys.some(k => k.endsWith(":v23")) && !keys.some(k => k.endsWith(":v22")) && !keys.some(k => k.endsWith(":v21")) && !keys.some(k => k.endsWith(":v20")) && !keys.some(k => k.endsWith(":v19")) && !keys.some(k => k.endsWith(":v18")) && !keys.some(k => k.endsWith(":v17")) && !keys.some(k => k.endsWith(":v16")) && !keys.some(k => k.endsWith(":v15")) && !keys.some(k => k.endsWith(":v14")) && !keys.some(k => k.endsWith(":v13")) && !keys.some(k => k.endsWith(":v12")) && !keys.some(k => k.endsWith(":v11")) && !keys.some(k => k.endsWith(":v10")) && !keys.some(k => k.endsWith(":v7")) && !keys.some(k => k.endsWith(":v6")) && !keys.some(k => k.endsWith(":v5")) && !keys.some(k => k.endsWith(":v4")) && !keys.some(k => k.endsWith(":v1")) && !keys.some(k => k.endsWith(":v2")) && !keys.some(k => k.endsWith(":v3")))')
    for name in ['task-database.js','task-store.js','index.html','app.js','styles.css','version.js','dates.js','storage.js','bullet-list.js','drafts.js','task-order.js','drag-order.js','icons.js','settings.js','information.js','public-config.js','privacy.html','manifest.webmanifest','icons/evudo-logo-v16.svg','icons/icon.svg','icons/icon-192.png','icons/icon-512.png','icons/apple-touch-icon.png','icons/maskable-512.png']:
        cached=page.evaluate('''async name=>{
          const key=(await caches.keys()).find(k=>k.endsWith(':v25'));
          const response=await (await caches.open(key)).match(new URL(name,location.href));
          return response ? [...new Uint8Array(await response.arrayBuffer())] : null;
        }''',name)
        if cached is None or bytes(cached)!=(ROOT/name).read_bytes():
            state=page.evaluate('''async()=>({url:location.href,caches:await Promise.all((await caches.keys()).map(async key=>({key,urls:(await(await caches.open(key)).keys()).map(r=>r.url)})))})''')
            raise AssertionError(f'Yeni önbellekte eski/yanlış dosya: {name}; {state}')
    page.reload()
    assert not upgrade_errors,upgrade_errors
    assert not console_errors,console_errors
    expect(page.locator('.week-nav')).to_have_count(1)
    assert read_tasks(page,KEY) == SEED
    page.wait_for_function('caches.keys().then(keys => keys.some(k => k.endsWith(":v25")) && !keys.some(k => k.endsWith(":v24")) && !keys.some(k => k.endsWith(":v23")) && !keys.some(k => k.endsWith(":v22")) && !keys.some(k => k.endsWith(":v21")) && !keys.some(k => k.endsWith(":v20")) && !keys.some(k => k.endsWith(":v19")) && !keys.some(k => k.endsWith(":v18")) && !keys.some(k => k.endsWith(":v17")) && !keys.some(k => k.endsWith(":v16")) && !keys.some(k => k.endsWith(":v15")) && !keys.some(k => k.endsWith(":v14")) && !keys.some(k => k.endsWith(":v13")) && !keys.some(k => k.endsWith(":v12")) && !keys.some(k => k.endsWith(":v11")) && !keys.some(k => k.endsWith(":v10")) && !keys.some(k => k.endsWith(":v7")) && !keys.some(k => k.endsWith(":v6")) && !keys.some(k => k.endsWith(":v5")) && !keys.some(k => k.endsWith(":v4")) && !keys.some(k => k.endsWith(":v1")) && !keys.some(k => k.endsWith(":v2")) && !keys.some(k => k.endsWith(":v3")))')
    context.set_offline(True)
    page.reload()
    expect(page.locator('.week-nav')).to_have_count(1)
    assert read_tasks(page,KEY) == SEED
    assert not upgrade_errors,upgrade_errors
    context.close()
    print(f'PASS: {previous} → v25 PWA upgrade, old cache removal, unchanged existing records, offline updated shell')


def settings_check(browser, url):
    context = browser.new_context(viewport={'width':390,'height':844}, timezone_id='Europe/Istanbul', accept_downloads=True)
    page = context.new_page()
    page.set_default_timeout(10000)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.clock.install(time=datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
    page.goto(url)
    page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    replace_fixture(page, SEED)
    page.reload()
    page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    expect(page.locator('.today .day-count')).to_have_text('0/1 tamamlandı')
    page.locator('.today .task-toggle').first.click();settle_writes(page)
    expect(page.locator('.today .day-count')).to_have_text('1/1 tamamlandı')
    page.locator('.today .task-toggle').first.click();settle_writes(page)
    for width in [320,360,375,390,412]:
        page.set_viewport_size({'width':width,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        sizes=page.evaluate('({day:parseFloat(getComputedStyle(document.querySelector("h2")).fontSize),task:parseFloat(getComputedStyle(document.querySelector(".task")).fontSize),header:document.querySelector(".page-header").offsetHeight})')
        assert sizes['task'] < sizes['day'], sizes
        header=page.locator('.page-header').bounding_box()
        brand=page.locator('.page-header > .app-heading').bounding_box()
        nav=page.locator('.page-header > .week-nav').bounding_box()
        assert brand['height']==52 and nav['height']>=52
        assert abs(header['height']-(brand['height']+nav['height']+4))<=1
        assert header['y']>=-1 and nav['y']+nav['height']<=header['y']+header['height']
    page.locator('html').evaluate('(n)=>n.style.fontSize="125%"')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.locator('html').evaluate('(n)=>n.style.fontSize=""')
    page.locator('.today .add').click()
    page.locator('.editor textarea').fill('Panel açılırken korunan taslak')
    page.locator('.settings-button').scroll_into_view_if_needed()
    y=page.evaluate('scrollY')
    page.locator('.settings-button').click()
    expect(page.locator('.settings-sheet')).to_be_visible()
    expect(page.locator('.sheet-close')).to_be_focused()
    page.locator('.sheet-close').click()
    page.wait_for_function('document.body.style.position!=="fixed"')
    assert abs(page.evaluate('scrollY')-y) <= 1
    expect(page.locator('.editor textarea')).to_have_value('Panel açılırken korunan taslak')
    page.locator('.settings-button').click()
    expect(page.locator('.app-version')).to_have_text('Evudo · 1.14.3')
    # Downloads contain all stored records, and export/import make no network requests.
    requests=[]
    page.on('request',lambda request: requests.append(request.url))
    with page.expect_download() as event:
        page.locator('.export-backup').click()
    download=event.value
    assert download.suggested_filename=='evudo-haftalik-gorevler-2026-11-12.json'
    exported=json.loads(Path(download.path()).read_text())
    assert exported['tasks']==SEED
    expect(page.locator('.settings-sheet .settings-feedback')).to_contain_text('kaydedildiğini kontrol')
    # Cancel the draft deliberately before restore so it is not merged implicitly.
    page.locator('.sheet-close').click()
    # Native dialog focus restoration can precede the asynchronous close event.
    # Wait until the app has also unlocked the page before refocusing its form.
    page.wait_for_function('document.body.style.position !== "fixed"')
    expect(page.locator('.settings-button')).to_be_focused()
    page.locator('.editor textarea').focus()
    page.locator('.editor textarea').press('Escape')
    assert read_tasks(page,KEY)==SEED,'İptal edilen taslak kaydedilmemeli'
    page.locator('.settings-button').click()
    def upload(data):
        page.locator('.backup-file').set_input_files({'name':'yedek.json','mimeType':'application/json','buffer':json.dumps(data).encode()})
    def stored(): return read_tasks(page,KEY)
    incoming={**exported,'tasks':[SEED[0],{**SEED[1],'completed':True},{'id':'new','date':'2026-12-01','text':'Yeni kayıt','completed':False}]}
    upload(incoming)
    expect(page.locator('.restore-summary')).to_contain_text('Yeni: 1 · Aynı: 1 · Çakışan: 1')
    assert stored()==SEED
    page.locator('.restore-apply').click();settle_writes(page)
    assert stored()==SEED+[incoming['tasks'][2]]
    # Identical restore is idempotent.
    upload(incoming);page.locator('.restore-apply').click();settle_writes(page)
    assert len(stored())==6
    # Replacement needs both explicit actions; cancellation must preserve records.
    upload(exported);page.locator('.restore-mode').select_option('replace')
    page.locator('.restore-apply').click();settle_writes(page)
    expect(page.locator('.replace-confirmation')).to_be_visible()
    assert len(stored())==6
    page.locator('.restore-cancel').click();assert len(stored())==6
    upload(exported);page.locator('.restore-mode').select_option('replace');page.locator('.restore-apply').click();settle_writes(page)
    page.locator('.danger-confirm').click();settle_writes(page);assert stored()==SEED
    # Reject invalid files and retain all data on a failed atomic write.
    for invalid in [{**exported,'version':999},{**exported,'tasks':[SEED[0],SEED[0]]},{**exported,'tasks':[{**SEED[0],'date':'2026-02-30'}]}]:
        upload(invalid);expect(page.locator('.restore-preview')).to_be_hidden();assert stored()==SEED
    upload(incoming)
    set_quota(page,True)
    page.locator('.restore-apply').click();settle_writes(page)
    expect(page.locator('.settings-sheet .settings-feedback')).to_contain_text('Önceki görevler korundu')
    assert stored()==SEED
    set_quota(page,False)
    assert not requests,requests
    page.locator('.sheet-close').click()
    page.locator('.settings-button').click()
    page.mouse.click(5,5)
    expect(page.locator('.settings-sheet')).not_to_be_visible()
    page.screenshot(path='/tmp/haftalik-modern-mobile.png',full_page=True)
    assert not errors,errors
    context.close()
    print('PASS: compact typography/counters, settings focus/scroll/draft, local backup, preview/merge/conflict, two-step replacement, validation/quota, no data network requests')


def live_update_check(browser,url,target):
    context=browser.new_context(viewport={'width':390,'height':844})
    page=context.new_page();page.set_default_timeout(10000)
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(url)
    page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    replace_fixture(page, SEED)
    page.reload();page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    (target/'sw.js').write_text((ROOT/'sw.js').read_text().replace("const VERSION = 'v25'","const VERSION = 'v26'"))
    (target/'version.js').write_text((ROOT/'version.js').read_text().replace('1.14.3','1.14.4'))
    page.locator('.settings-button').click();page.locator('.check-updates').click()
    expect(page.locator('.activate-update')).to_be_visible()
    expect(page.locator('.settings-sheet .settings-feedback')).to_have_text('Güncelleme Hazır')
    page.evaluate('() => {window.updatePosts=0;const original=ServiceWorker.prototype.postMessage;ServiceWorker.prototype.postMessage=function(data,...args){if(data?.type==="ACTIVATE_UPDATE")updatePosts++;return original.call(this,data,...args);};}')
    navigations=[];page.on('framenavigated',lambda f:navigations.append(f.url) if f==page.main_frame else None)
    page.locator('.activate-update').click()
    expect(page.locator('.update-confirmation')).to_be_visible()
    expect(page.locator('.update-confirmation')).to_contain_text('yedeklemeyi değerlendirin')
    assert page.evaluate('updatePosts')==0 and not navigations
    with page.expect_download() as event:page.locator('.update-backup').click()
    assert json.loads(Path(event.value.path()).read_text())['tasks']==SEED
    expect(page.locator('.settings-sheet .settings-feedback')).to_contain_text('kaydedildiğini kontrol')
    assert page.evaluate('updatePosts')==0 and not navigations
    page.locator('.update-confirm-later').click()
    expect(page.locator('.settings-sheet')).not_to_be_visible()
    page.locator('.settings-button').click();page.locator('.check-updates').click()
    expect(page.locator('.activate-update')).to_be_visible()
    page.locator('.sheet-close').click();page.locator('.update-now').click()
    expect(page.locator('.update-confirmation')).to_be_visible()
    assert page.evaluate('updatePosts')==0 and not navigations
    page.screenshot(path='/tmp/haftalik-update-confirmation.png')
    page.locator('.update-confirm-later').click()
    expect(page.locator('.update-banner')).to_be_hidden()
    page.locator('.today .add').click();page.locator('.editor textarea').fill('Güncellemeden önce koru')
    page.locator('.settings-button').click();page.locator('.check-updates').click()
    expect(page.locator('.activate-update')).to_be_visible()
    # Failed draft save prevents activation and keeps the input intact.
    set_quota(page,True)
    page.locator('.activate-update').click();page.locator('.update-confirm-continue').click()
    expect(page.locator('.settings-sheet .settings-feedback')).to_contain_text('Taslak kaydedilemedi')
    assert page.evaluate('updatePosts')==0 and not navigations
    expect(page.locator('.editor textarea')).to_have_value('Güncellemeden önce koru')
    set_quota(page,False)
    other=context.new_page();other.goto(url)
    page.locator('.update-confirm-continue').click()
    expect(page.locator('.settings-sheet .settings-feedback')).to_contain_text('Diğer uygulama')
    expect(page.locator('.app-version')).to_have_text('Evudo · 1.14.3')
    other.close()
    # Wait for the actual update reload, then assert the next version. The old
    # footer is already present before activation and cannot prove completion.
    with page.expect_navigation(wait_until='domcontentloaded'):
        page.locator('.update-confirm-continue').click()
    page.wait_for_function('document.querySelector(".settings-sheet .app-version")?.textContent === "Evudo · 1.14.4"')
    records=read_tasks(page,KEY)
    assert len(records)==6 and records[:5]==SEED and records[-1]['text']=='Güncellemeden önce koru'
    context.set_offline(True)
    page.locator('.settings-button').click();page.locator('.check-updates').click()
    expect(page.locator('.settings-sheet .settings-feedback')).to_contain_text('kontrol edilemedi')
    page.locator('.sheet-close').click();page.reload()
    expect(page.locator('.day')).to_have_count(7)
    assert not errors,errors
    context.close()
    shutil.copyfile(ROOT/'sw.js',target/'sw.js');shutil.copyfile(ROOT/'version.js',target/'version.js')
    print('PASS: real waiting worker, later, draft quota protection, multiple windows, consent activation/reload, preserved data, offline check')


def task_actions_check(browser,url):
    context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,locale='tr-TR',timezone_id='Europe/Istanbul',accept_downloads=True)
    page=context.new_page();page.set_default_timeout(10000)
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.clock.install(time=datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
    demo=[SEED[0],SEED[1]]+[
        dict(id=f't{i}',date='2026-11-12',text=text,completed=i<2)
        for i,text in enumerate(['Haftalık planı gözden geçir','Evrakları hazırla','Toplantı notlarını düzenle','Kitap okumaya zaman ayır','Uzun Türkçe görev: '+ 'ğ'*90])
    ]
    page.add_init_script(f'if(!localStorage.getItem({json.dumps(KEY)}))localStorage.setItem({json.dumps(KEY)},{json.dumps(json.dumps(demo))});')
    page.goto(url);page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    def stored():return read_tasks(page,KEY)
    def row(id,area='.today'):return page.locator(f'{area} [data-task-id="{id}"]').locator('..')
    def menu(id,area='.today'):
        control=row(id,area).locator('.task');before=control.get_attribute('data-completed')
        row(id,area).locator('.task-more').click()
        expect(control).to_have_attribute('data-completed',before)
        expect(page.locator('.task-sheet')).to_be_visible()
    expect(page.locator('.day-progress')).to_have_attribute('aria-valuenow','40')
    for width in [320,360,375,390,412,900]:
        page.set_viewport_size({'width':width,'height':844})
        page.evaluate('scrollTo(0,0)')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
        expect(page.locator('.today-label')).to_be_visible()
        for selector in ['.task-more','.task','.add','.week-arrow']:
            assert page.locator(selector+':visible').first.evaluate('(n)=>n.getBoundingClientRect().height >= 44'),selector
        assert settings_target_size(page)=={'visual':[35.75,35.75],'target':[44,44],'hits':True}
        assert page.locator('.task-mark:visible').first.evaluate('(n)=>n.getBoundingClientRect().width')==22
        if width in [320,375,390]:page.screenshot(path=f'/tmp/haftalik-soft-v2-{width}.png',full_page=True)
    page.set_viewport_size({'width':320,'height':844})
    page.locator('html').evaluate('(n)=>n.style.fontSize="150%"')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.locator('html').evaluate('(n)=>n.style.fontSize=""')
    page.set_viewport_size({'width':390,'height':844})
    # Menu opens without completing; escape and backdrop restore safely.
    menu('t2');page.screenshot(path='/tmp/haftalik-soft-v2-task-menu.png');page.keyboard.press('Escape');settle_writes(page);expect(page.locator('.task-sheet')).not_to_be_visible()
    menu('t2');page.mouse.click(5,5);expect(page.locator('.task-sheet')).not_to_be_visible()
    menu('t2');page.locator('.task-edit-action').click()
    expect(page.locator('.task-edit textarea')).to_be_focused()
    page.screenshot(path='/tmp/haftalik-soft-v2-task-edit.png')
    assert page.locator('.task-edit textarea').evaluate('(n)=>parseFloat(getComputedStyle(n).fontSize)')>=16
    page.locator('.task-edit textarea').fill('   ');page.locator('.edit-save').click();settle_writes(page)
    expect(page.locator('.edit-error')).to_contain_text('boş olamaz')
    page.locator('.task-edit textarea').fill('İptal taslağı');page.locator('.edit-cancel').click()
    assert next(t for t in stored() if t['id']=='t2')['text']=='Toplantı notlarını düzenle'
    menu('t2');page.locator('.task-edit-action').click()
    page.locator('.task-edit textarea').fill('Düzenlenen görev');page.locator('.edit-save').click();settle_writes(page)
    assert next(t for t in stored() if t['id']=='t2')==dict(id='t2',date='2026-11-12',text='Düzenlenen görev',completed=False)
    # Preserve an edited completed task's identity/status during date moves.
    menu('t0');page.locator('.task-date-action').click();settle_writes(page);page.locator('.task-date-input').fill('2026-11-20');page.locator('.task-date-save').click();settle_writes(page)
    assert next(t for t in stored() if t['id']=='t0')['completed'] is True
    expect(page.locator('.day-progress')).to_have_attribute('aria-valuenow','25')
    menu('old','.carry-tasks');page.locator('.task-date-action').click()
    page.locator('.task-date-input').fill('');page.locator('.task-date-save').click();settle_writes(page)
    expect(page.locator('.task-menu-status')).to_contain_text('Geçerli')
    page.locator('.task-date-input').fill('2026-11-12');page.locator('.task-date-save').click();settle_writes(page)
    expect(page.locator('.carry-tasks [data-task-id="old"]')).to_have_count(0)
    expect(page.locator('.today [data-task-id="old"]')).to_have_count(1)
    expect(page.locator('.day-progress')).to_have_attribute('aria-valuenow','20')
    menu('old');page.locator('.task-date-action').click();settle_writes(page);page.locator('.task-date-input').fill('2026-10-30');page.locator('.task-date-save').click();settle_writes(page)
    expect(page.locator('.carry-tasks [data-task-id="old"]')).to_have_count(1)
    # All new actions work with the application offline.
    context.set_offline(True)
    menu('week','.carry-tasks');page.locator('.task-edit-action').click()
    page.locator('.task-edit textarea').fill('Çevrimdışı düzenlendi');page.locator('.edit-save').click();settle_writes(page)
    menu('week','.carry-tasks');page.locator('.task-delete-action').click();page.locator('.task-delete-cancel').click()
    assert any(t['id']=='week' for t in stored())
    menu('week','.carry-tasks');page.locator('.task-delete-action').click();settle_writes(page);page.locator('.task-delete-confirm').click();settle_writes(page)
    assert not any(t['id']=='week' for t in stored())
    # A quota failure retains both the original record and visible editing draft.
    menu('t2');page.locator('.task-edit-action').click();page.locator('.task-edit textarea').fill('Kaydedilemeyen taslak')
    set_quota(page,True)
    page.locator('.edit-save').click();settle_writes(page);expect(page.locator('.task-edit textarea')).to_have_value('Kaydedilemeyen taslak')
    assert next(t for t in stored() if t['id']=='t2')['text']=='Düzenlenen görev'
    set_quota(page,False);page.locator('.edit-cancel').click()
    page.locator('.settings-button').click()
    page.screenshot(path='/tmp/haftalik-soft-v2-settings.png')
    with page.expect_download() as event:page.locator('.export-backup').click()
    backup=json.loads(Path(event.value.path()).read_text())
    assert backup['tasks']==stored()
    assert not any(t['id']=='week' for t in backup['tasks'])
    assert next(t for t in backup['tasks'] if t['id']=='t0')['date']=='2026-11-20'
    page.locator('.sheet-close').click();page.reload()
    expect(page.locator('.today [data-task-id="t2"] .task-text')).to_have_text('Düzenlenen görev')
    assert len(stored())==len(demo)-1
    assert not errors,errors
    context.close()
    print('PASS: SVG controls/visual screenshots, six widths, touch targets, progress, edit/cancel/blank/quota, local date moves, confirmed deletion, offline and backup compatibility')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='haftalik-browser-') as directory:
        target = Path(directory) / 'haftalik-gorevler'
        shutil.copytree(ROOT, target, ignore=shutil.ignore_patterns('.git'))
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=directory))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path='/usr/bin/chromium', headless=True, args=['--no-sandbox'])
                url = f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                check(browser, url)
                settings_check(browser, url)
                task_actions_check(browser,url)
                browser.close()
                # Old worker lifetimes must not spill into another upgrade case.
                for commit, previous in [
                    (LEGACY_COMMIT,'v1'),('22be840e17311adb1b943a8f0e75b0b72133bac1','v2'),
                    ('564fe3fe0b7273d6b9d68bf9c761c326b61bd5e5','v3'),('bff3e391d14d86ba517106eb1f3082b48f3ba85a','v5'),
                    ('9558a078a6b146d83d3284311ec19c2e720677fa','v7'),('8a3ccda468c1022ce9ba7cac4585816050264173','v10'),
                    ('d4d262a31caf69faf9964f42048a27b646ea8379','v11'),('d3c8689','v12'),('13c9f6f','v13'),('c03198e','v14'),('a0c052e','v15'),('5ae4217','v16'),('1472d24','v17'),('06cbd426','v18'),('fc6d68430a6213f317c12eeba8f0254b6e1c3641','v19'),('97e84b8f1e64ea51ec8666eaaec2dfa9638bc3a5','v20'),('d79544f9401aa304c52e0dbf550e3453ab854c25','v21'),('11d006142335bc3c2786f4d44c5c6cabb109bd97','v22')
                ]:
                    # Isolate both origin and deployment files: another server
                    # must not observe a fixture while its shell is replaced.
                    with TemporaryDirectory(prefix='haftalik-upgrade-') as upgrade_directory:
                        upgrade_target=Path(upgrade_directory)/'haftalik-gorevler'
                        shutil.copytree(ROOT,upgrade_target,ignore=shutil.ignore_patterns('.git','__pycache__'))
                        upgrade_server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=upgrade_directory))
                        Thread(target=upgrade_server.serve_forever,daemon=True).start()
                        browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                        try:
                            upgrade_check(browser,f'http://127.0.0.1:{upgrade_server.server_port}/haftalik-gorevler/',upgrade_target,commit,previous)
                        finally:
                            browser.close();upgrade_server.shutdown();upgrade_server.server_close()
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                live_update_check(browser,url,target)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
