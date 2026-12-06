"""Native two-page Web Locks regressions; no production test hooks or real data."""
from datetime import datetime
from zoneinfo import ZoneInfo
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json,shutil
from playwright.sync_api import sync_playwright,expect
from browser_smoke import ROOT,KEY,QuietHandler,settle_writes

BASE=dict(id='base',date='2026-11-12',text='Sentetik temel görev',completed=False)
LOCK='evudo:write:'+KEY

def new_context(browser,url,seed=None,unsupported=False,no_guard=False):
    c=browser.new_context(locale='tr-TR',timezone_id='Europe/Istanbul',viewport={'width':390,'height':844},has_touch=True,is_mobile=True,accept_downloads=True)
    c.add_init_script('if(localStorage.getItem('+json.dumps(KEY)+')===null)localStorage.setItem('+json.dumps(KEY)+','+json.dumps(json.dumps(seed if seed is not None else [BASE]))+');')
    if unsupported:c.add_init_script("Object.defineProperty(navigator,'locks',{value:undefined,configurable:true});")
    if no_guard:c.add_init_script("Object.defineProperty(window,'indexedDB',{value:undefined,configurable:true});")
    return c

def load(c,url):
    p=c.new_page();p.set_default_timeout(12000)
    p.clock.set_fixed_time(datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
    p.goto(url);p.evaluate('navigator.serviceWorker.ready');p.wait_for_function('navigator.serviceWorker.controller!==null')
    p.evaluate('(key)=>{window.writes=0;const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)writes++;return set.call(this,k,v)}}',KEY)
    return p

def data(p):return p.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)
def task(p,id='base'):return p.locator(f'.daily-tasks [data-task-id="{id}"]')
def add_form(p,text):p.locator('.today .add').tap();p.locator('.editor textarea').fill(text)
def save(p):p.locator('.edit-save').tap();settle_writes(p)
def add(p,text):add_form(p,text);save(p);expect(p.locator('.editor')).to_have_count(0)
def edit(p,id='base'):
    task(p,id).locator('..').locator('.task-more').tap();p.locator('.task-edit-action').tap();return p.locator('.task-edit textarea')
def date_menu(p):task(p).locator('..').locator('.task-more').tap();p.locator('.task-date-action').tap()
def delete_menu(p):task(p).locator('..').locator('.task-more').tap();p.locator('.task-delete-action').tap()
def hold(p):
    p.evaluate('''name=>{window.lockHeld=false;window.owner=navigator.locks.request(name,()=>{lockHeld=true;return new Promise(done=>window.releaseLock=done)});}''',LOCK)
    p.wait_for_function('window.lockHeld')
def release(p):p.evaluate('window.releaseLock()')
def queued(p,count):p.wait_for_function('(arg)=>navigator.locks.query().then(s=>s.pending.filter(l=>l.name===arg[0]).length>=arg[1])',arg=[LOCK,count])

def multiple_pages(browser,url):
    c=new_context(browser,url);a=load(c,url);b=load(c,url)
    add(a,'A sekmesinin görevi');task(b).locator('.task-text').tap();settle_writes(b)
    assert len(data(b))==2 and data(b)[0]['completed']
    add(b,'B sekmesinin görevi');assert len(data(a))==3 and data(a)[0]['completed']
    expect(a.locator('.today .task-text')).to_have_count(3)
    c.close();print('PASS EV-01: A add survives B completion; A completion survives B add; external records appear',flush=True)

    c=new_context(browser,url);a=load(c,url);b=load(c,url)
    field=edit(b);field.fill('Silinen görevin korunacak taslağı')
    delete_menu(a);a.locator('.task-delete-confirm').tap();settle_writes(a)
    expect(field).to_have_value('Silinen görevin korunacak taslağı')
    save(b);expect(b.locator('.edit-error')).to_contain_text('silindi');assert data(b)==[]
    expect(field).to_have_value('Silinen görevin korunacak taslağı');b.locator('.edit-cancel').tap();settle_writes(b)
    assert b.evaluate('sessionStorage.length')==0
    c.close();print('PASS EV-01: deleted task cannot resurrect; external deletion retains live draft until explicit cancel',flush=True)

    c=new_context(browser,url);a=load(c,url);b=load(c,url)
    add_form(a,'Eşzamanlı A');add_form(b,'Eşzamanlı B');hold(a)
    a.locator('.edit-save').tap();b.locator('.edit-save').tap();queued(a,2);release(a)
    expect(a.locator('.editor')).to_have_count(0);expect(b.locator('.editor')).to_have_count(0)
    assert len(data(a))==3 and len({t['id']for t in data(a)})==3
    assert a.evaluate('writes')==b.evaluate('writes')==1
    c.close();print('PASS EV-01: real shared Web Lock queues two simultaneous new tasks, one write each',flush=True)

    c=new_context(browser,url);a=load(c,url);b=load(c,url)
    edit(a).fill('A güncel metni');field=edit(b);field.fill('B çakışan taslağı');save(a);save(b)
    expect(b.locator('.edit-error')).to_contain_text('başka bir sekmede');expect(field).to_have_value('B çakışan taslağı')
    assert data(b)[0]['text']=='A güncel metni'
    b.locator('.edit-cancel').tap();settle_writes(b)
    field=edit(b);field.fill('Tarih değişirken korunmuş düzenleme')
    date_menu(a);a.locator('.task-date-input').fill('2026-11-13');a.locator('.task-date-save').tap();settle_writes(a)
    expect(field).to_have_value('Tarih değişirken korunmuş düzenleme');save(b)
    assert data(b)[0]['date']=='2026-11-13' and data(b)[0]['text']=='Tarih değişirken korunmuş düzenleme'
    date_menu(a);date_menu(b)
    a.locator('.task-date-input').fill('2026-11-14');a.locator('.task-date-save').tap();settle_writes(a)
    b.locator('.task-date-input').fill('2026-11-15');b.locator('.task-date-save').tap();settle_writes(b)
    expect(b.locator('.task-menu-status')).to_contain_text('başka bir sekmede');assert data(b)[0]['date']=='2026-11-14'
    b.keyboard.press('Escape');delete_menu(b)
    edit(a).fill('Silme onayından sonra değişen metin');save(a)
    b.locator('.task-delete-confirm').tap();settle_writes(b)
    expect(b.locator('.task-menu-status')).to_contain_text('başka bir sekmede');assert data(b)[0]['text']=='Silme onayından sonra değişen metin'
    c.close();print('PASS EV-01: same-text/date/delete conflicts reject; independent date+text merge; moved editor stays intact',flush=True)


def order_restore(browser,url):
    for same_group in [False,True]:
        seed=[BASE,dict(BASE,id='second',text='İkinci görev')]
        c=new_context(browser,url,seed);a=load(c,url);b=load(c,url);hold(a)
        if same_group:add_form(b,'Aynı gruba eklenen')
        else:
            b.locator('.next-week').tap();b.locator('.add').first.tap();b.locator('.editor textarea').fill('Başka güne eklenen')
        b.locator('.edit-save').tap();queued(a,1)
        task(a).locator('.task-toggle').focus();a.keyboard.press('Alt+ArrowDown');queued(a,2);release(a);settle_writes(a);settle_writes(b)
        expect(b.locator('.editor')).to_have_count(0)
        records=data(a);assert len(records)==3,{'same_group':same_group,'records':records,'A_notice':a.locator('#notice').text_content(),'B_notice':b.locator('#notice').text_content(),'B_form':b.locator('.editor').count(),'A_writes':a.evaluate('writes'),'B_writes':b.evaluate('writes')}
        if same_group:
            assert [t['id']for t in records[:2]]==['base','second'];expect(a.locator('#notice')).to_contain_text('grubu başka')
        else:assert [t['id']for t in records[:2]]==['second','base']
        c.close()
    print('PASS EV-01: queued reorder preserves unrelated day; changed same-group snapshot is rejected',flush=True)
    for mode in ['merge','replace']:
        c=new_context(browser,url);a=load(c,url);b=load(c,url)
        incoming=dict(BASE,id='import',text='Yedekten gelen')
        payload=json.dumps({'format':'haftalik-gorevler','version':1,'createdAt':'2026-11-12T12:00:00.000Z','tasks':[incoming]}).encode()
        a.locator('.settings-button').tap();a.locator('.backup-file').set_input_files({'name':'evudo.json','mimeType':'application/json','buffer':payload})
        expect(a.locator('.restore-preview')).to_be_visible()
        if mode=='replace':a.locator('.restore-mode').select_option('replace');a.locator('.restore-apply').tap()
        hold(b);add_form(b,'Önizleme onayından önce sıraya giren B');b.locator('.edit-save').tap();queued(b,1)
        a.locator('.danger-confirm' if mode=='replace' else '.restore-apply').tap();queued(b,2);release(b);settle_writes(a);settle_writes(b)
        assert len(data(a))==2 and not any(t['id']=='import'for t in data(a))
        expect(a.locator('.settings-feedback')).to_contain_text('önizlemeyi');expect(a.locator('.replace-confirmation')).to_be_hidden()
        c.close()
    print('PASS EV-01: actual lock-time merge/replace snapshot race cannot overwrite remote task; second approval resets',flush=True)
    # Closing an approved restore while its native lock request is queued must
    # invalidate it, including after the asynchronous metadata preparation.
    c=new_context(browser,url);a=load(c,url);b=load(c,url)
    a.locator('.settings-button').tap();a.locator('.backup-file').set_input_files({'name':'cancel.json','mimeType':'application/json','buffer':payload})
    expect(a.locator('.restore-preview')).to_be_visible();hold(b)
    a.locator('.restore-apply').tap();queued(b,1);a.locator('.sheet-back').tap()
    release(b);settle_writes(a);assert data(a)==[BASE]
    expect(a.locator('.restore-preview')).to_be_hidden();c.close()
    print('PASS EV-01: closing queued restore cancels it without a task write',flush=True)



def failures(browser,url):
    c=new_context(browser,url);a=load(c,url);owner=load(c,url);hold(owner);add_form(a,'Kilit zaman aşımı taslağı')
    a.locator('.edit-save').tap();queued(owner,1)
    expect(a.locator('.edit-error')).to_contain_text('kilidi alınamadı',timeout=8000)
    assert len(data(a))==1 and a.evaluate('sessionStorage.length')==1
    expect(a.locator('.editor textarea')).to_have_value('Kilit zaman aşımı taslağı')
    release(owner);save(a);assert len(data(a))==2
    hold(owner);add_form(a,'Kapanan kilit sahibinden sonra kaydet');a.locator('.edit-save').tap();queued(owner,1);owner.close()
    expect(a.locator('.editor')).to_have_count(0);assert len(data(a))==3
    owner=load(c,url);hold(owner);add_form(a,'Kuyruktaki iptal edilecek taslak');a.locator('.edit-save').tap();queued(owner,1)
    a.locator('.edit-cancel').tap();expect(a.locator('.editor')).to_have_count(0);release(owner);settle_writes(a)
    assert len(data(a))==3 and a.evaluate('sessionStorage.length')==0;owner.close()
    # A queued page reload aborts its old request; its synchronous journal recovers.
    owner=load(c,url);hold(owner);add_form(a,'Yenilemede korunan bekleyen taslak');a.locator('.edit-save').tap();queued(owner,1)
    a.reload();expect(a.locator('.editor textarea')).to_have_value('Yenilemede korunan bekleyen taslak')
    release(owner);save(a);assert len(data(a))==4
    # Quota affects only the task key, not the recovery journal.
    a.evaluate('(key)=>{window.nativeSet=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)throw new DOMException("quota","QuotaExceededError");return nativeSet.call(this,k,v);}}',KEY)
    add_form(a,'Kota taslağı');save(a);expect(a.locator('.edit-error')).to_contain_text('kaydedilemedi')
    assert len(data(a))==4;expect(a.locator('.editor textarea')).to_have_value('Kota taslağı')
    a.evaluate('() => {Storage.prototype.setItem=window.nativeSet;}');a.locator('.edit-cancel').tap();settle_writes(a)
    c.close();print('PASS EV-01: lock timeout, owner close, queued reload/journal recovery, quota failure all preserve records/drafts',flush=True)
    c=new_context(browser,url,unsupported=True);a=load(c,url);add_form(a,'Desteksiz tarayıcı taslağı');a.locator('.edit-save').tap()
    expect(a.locator('.edit-error')).to_contain_text('Güvenli kayıt');assert data(a)==[BASE]
    expect(a.locator('.editor textarea')).to_have_value('Desteksiz tarayıcı taslağı')
    a.locator('.settings-button').tap()
    with a.expect_download() as event:a.locator('.export-backup').tap()
    assert json.loads(Path(event.value.path()).read_text())['tasks']==[BASE]
    c.close();print('PASS EV-01: no Web Locks => no unsafe write, retained draft and working export fallback',flush=True)
    c=new_context(browser,url,no_guard=True);a=load(c,url);add_form(a,'Güncellik desteği olmayan taslak');a.locator('.edit-save').tap()
    expect(a.locator('.edit-error')).to_contain_text('Güvenli kayıt');assert data(a)==[BASE]
    expect(a.locator('.editor textarea')).to_have_value('Güncellik desteği olmayan taslak');c.close()
    print('PASS EV-01: unavailable IndexedDB guard fails closed without changing task data',flush=True)
    c=new_context(browser,url);a=load(c,url);b=load(c,url);add_form(a,'Bozuk veride korunan taslak')
    b.evaluate('(k)=>localStorage.setItem(k,"broken-json")',KEY);expect(a.locator('#notice')).to_contain_text('okunamadı')
    a.locator('.edit-save').tap();assert a.evaluate('(k)=>localStorage.getItem(k)',KEY)=='broken-json'
    expect(a.locator('.editor textarea')).to_have_value('Bozuk veride korunan taslak')
    c.close();print('PASS EV-01: corrupt external store is never replaced with an empty/stale list',flush=True)



def closing_handoffs(browser,url):
    c=new_context(browser,url);owner=load(c,url);a=load(c,url);hold(owner)
    add_form(a,'Gerçek kapanışta güvenle devredilen');a.close()
    prefix='haftalik-gorevler:pending:v1:/haftalik-gorevler/:'
    owner.wait_for_function('(prefix)=>Object.keys(localStorage).some(k=>k.startsWith(prefix))',arg=prefix)
    journal=owner.evaluate('(prefix)=>{const key=Object.keys(localStorage).find(k=>k.startsWith(prefix));return {key,raw:localStorage.getItem(key)}}',prefix)
    reopened=c.new_page();reopened.clock.set_fixed_time(datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
    reopened.goto(url);queued(owner,1);release(owner)
    expect(reopened.locator('.day').first).to_be_visible();settle_writes(reopened)
    assert len(data(reopened))==2 and data(reopened)[-1]['text']=='Gerçek kapanışta güvenle devredilen'
    expect(reopened.locator('.editor,.task-edit')).to_have_count(0)
    id=data(reopened)[-1]['id']
    row=task(reopened,id);row.locator('..').locator('.task-more').tap();reopened.locator('.task-delete-action').tap()
    reopened.locator('.task-delete-confirm').tap();settle_writes(reopened);assert data(reopened)==[BASE]
    # Simulate a remaining journal after interrupted removal. Its genuine receipt
    # must prevent automatic recreation even though that id no longer exists.
    reopened.evaluate('(journal)=>localStorage.setItem(journal.key,journal.raw)',journal)
    reopened.close();check=load(c,url)
    expect(check.locator('.editor textarea')).to_have_value('Gerçek kapanışta güvenle devredilen')
    assert data(check)==[BASE];expect(check.locator('#notice')).to_contain_text('gözden geçirin')
    check.locator('.edit-cancel').tap();settle_writes(check)
    assert check.evaluate('(k)=>localStorage.getItem(k)',journal['key']) is None
    assert data(check)==[BASE];c.close()
    print('PASS EV-01: actual queued tab close hands off once; opaque receipt prevents stale journal resurrecting a subsequently deleted task; explicit cancel clears it',flush=True)


def limits(browser,url):
    c=new_context(browser,url,[]);p=load(c,url)
    for n in [19999,20000]:
        add_form(p,'x'*n);expect(p.locator('.edit-error')).to_be_hidden();save(p)
        assert len(data(p)[-1]['text'])==n
    add_form(p,'x'*20001);expect(p.locator('.edit-error')).to_have_text('Görev metni 20.000 karakteri aşamaz.')
    p.locator('.edit-save').tap();assert len(data(p))==2;assert len(p.locator('.editor textarea').input_value())==20001
    p.locator('#app').focus();p.wait_for_timeout(30);assert len(data(p))==2
    p.evaluate('''()=>{Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));dispatchEvent(new Event('pagehide'));}''')
    assert len(data(p))==2;p.reload();expect(p.locator('.editor textarea')).to_have_value('x'*20001)
    p.locator('.editor textarea').fill('x'*20000);expect(p.locator('.edit-error')).to_be_hidden()
    p.locator('.edit-cancel').tap();settle_writes(p);assert len(data(p))==2 and p.evaluate('sessionStorage.length')==0
    first=data(p)[0]['id'];field=edit(p,first);field.fill('y'*20001)
    expect(p.locator('.edit-error')).to_have_text('Görev metni 20.000 karakteri aşamaz.');p.locator('.edit-save').tap()
    assert data(p)[0]['text']=='x'*19999;assert len(field.input_value())==20001
    p.reload();expect(p.locator('.task-edit textarea')).to_have_value('y'*20001)
    p.locator('.task-edit textarea').fill('y'*20000);expect(p.locator('.edit-error')).to_be_hidden();save(p)
    assert data(p)[0]['text']=='y'*20000
    p.locator('.settings-button').tap()
    with p.expect_download() as event:p.locator('.export-backup').tap()
    backup=Path(event.value.path()).read_bytes();assert json.loads(backup)['tasks']==data(p)
    p.locator('.backup-file').set_input_files({'name':'evudo.json','mimeType':'application/json','buffer':backup})
    expect(p.locator('.restore-summary')).to_contain_text('Aynı: 2');p.locator('.restore-apply').tap();settle_writes(p)
    assert data(p)==json.loads(backup)['tasks']
    c.close();print('PASS EV-02: 19999/20000 accepted silently; 20001 never saved/cut; add/edit/autosave/recovery; error clears; exact backup round-trip',flush=True)

if __name__=='__main__':
    with TemporaryDirectory(prefix='evudo-integrity-') as directory:
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory));Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                url=f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                multiple_pages(browser,url);order_restore(browser,url);failures(browser,url);closing_handoffs(browser,url);limits(browser,url);browser.close()
        finally:server.shutdown();server.server_close()
