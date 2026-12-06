"""Published Envudo v20 -> Evudo v21, real consent and cross-brand backups.

The old snapshot and old filenames are intentional historical fixtures.
"""
from datetime import datetime
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zoneinfo import ZoneInfo
import io
import json
import os
import shutil
import subprocess
import tarfile
from playwright.sync_api import sync_playwright, expect
from browser_smoke import settle_writes, ROOT, KEY, QuietHandler

PUBLISHED = '97e84b8f1e64ea51ec8666eaaec2dfa9638bc3a5'
SETTINGS_BASELINE = 'd79544f9401aa304c52e0dbf550e3453ab854c25'
SEED = [dict(id=id,date='2026-11-12',text=text,completed=done) for id,text,done in [
    ('C','Üçüncü sıradan taşınmış görev\n• İstanbul\n• ',False),
    ('B','Önceden tamamlanan görev',True),('A','İlk görev',False)]]
SEED += [dict(id='past',date='2026-11-04',text='Eski devreden görev',completed=False),
         dict(id='future',date='2027-01-01',text='Gelecek yıldaki görev',completed=True)]


def layouts(page, brand):
    rows=[]
    for width in [320,360,375,390,412,768,1440]:
        for height in [568,667,844]:
            page.set_viewport_size({'width':width,'height':height})
            page.wait_for_timeout(40)
            m=page.evaluate('''()=>{
              const box=s=>{const r=document.querySelector(s).getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height};};
              return {logo:box('.brand-icon'),brand:box('.app-heading'),nav:box('.week-nav'),header:box('.page-header'),gear:box('.settings-button')};
            }''')
            assert m['logo']['w']==132 and abs(m['logo']['h']-(42 if brand=='envudo' else 35.75))<.1,m
            assert m['brand']['h']==m['nav']['h']==52 and m['header']['h']==108,m
            assert abs(m['logo']['y']+m['logo']['h']/2-m['brand']['y']-26)<.1
            assert m['logo']['x']==m['brand']['x'] and m['logo']['x']+132<m['gear']['x']
            assert m['gear']['w']==m['gear']['h']==(35.75 if brand in ['evudo','evudo-current','evudo-v24'] else 40) and page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            rows.append({'width':width,'height':height,**m})
            if width in [320,390,768] and height==844:page.screenshot(path=f'/tmp/evudo-{brand}-{width}.png')
    return rows


def check(browser,url,target,old_brand='envudo'):
    old_name='Envudo' if old_brand=='envudo' else 'Evudo'
    old_prefix='envudo' if old_brand=='envudo' else 'evudo'
    old_version={'envudo':'1.12.0/v20','evudo-old':'1.13.0/v21','evudo-current':'1.14.1/v23','evudo-v24':'1.14.2/v24','evudo':'1.14.0/v22'}[old_brand]
    context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,
                                locale='tr-TR',timezone_id='Europe/Istanbul',accept_downloads=True)
    page=context.new_page();page.set_default_timeout(15000)
    page.clock.install(time=datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
    raw=json.dumps(SEED,ensure_ascii=False)
    page.add_init_script('if(!localStorage.getItem('+json.dumps(KEY)+')){localStorage.setItem('
                         +json.dumps(KEY)+','+json.dumps(raw)+');localStorage.setItem("audit:sentinel","korunan değer");}')
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(url);page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller!==null')
    expect(page).to_have_title(old_name+' - Haftalık görevler')
    old=layouts(page,old_brand)
    values=page.evaluate('JSON.stringify(localStorage)')
    page.locator('.settings-button').tap()
    with page.expect_download() as event:page.locator('.export-backup').tap()
    backup=Path(event.value.path()).read_bytes()
    assert event.value.suggested_filename==old_prefix+'-haftalik-gorevler-2026-11-12.json'
    data=json.loads(backup);assert data['format']=='haftalik-gorevler' and data['version']==1 and data['tasks']==SEED
    page.keyboard.press('Escape');settle_writes(page);page.wait_for_function('document.body.style.position!=="fixed"')
    # Replace the deployed shell only after the published worker controls this
    # foreground client. Existing local data and the actual worker stay alive.
    shutil.copytree(ROOT,target,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.git','__pycache__'))
    page.evaluate('''()=>{window.activationPosts=0;const post=ServiceWorker.prototype.postMessage;
      ServiceWorker.prototype.postMessage=function(data,...args){if(data?.type==='ACTIVATE_UPDATE')activationPosts++;return post.call(this,data,...args)};}''')
    page.locator('.settings-button').tap();page.locator('.check-updates').tap()
    expect(page.locator('.activate-update')).to_be_visible()
    page.wait_for_function('navigator.serviceWorker.getRegistration().then(r=>r.waiting?.state==="installed")')
    expect(page).to_have_title(old_name+' - Haftalık görevler')
    page.locator('.activate-update').tap()
    expect(page.locator('.update-confirmation')).to_contain_text('yedeklemeyi değerlendirin')
    assert page.evaluate('activationPosts')==0
    with page.expect_download() as event:page.locator('.update-backup').tap()
    assert json.loads(Path(event.value.path()).read_text())['tasks']==SEED
    assert page.evaluate('activationPosts')==0
    page.locator('.update-confirm-later').tap();page.wait_for_function('document.body.style.position!=="fixed"')
    expect(page).to_have_title(old_name+' - Haftalık görevler')
    assert page.evaluate('JSON.stringify(localStorage)')==values
    page.locator('.settings-button').tap();page.locator('.check-updates').tap();page.locator('.activate-update').tap()
    other=context.new_page();other.goto(url)
    page.locator('.update-confirm-continue').tap()
    expect(page.locator('.settings-sheet > .settings-status')).to_contain_text('Diğer uygulama')
    expect(page).to_have_title(old_name+' - Haftalık görevler')
    other.close()
    # The unchanged Evudo title/old controller cannot prove the reload finished.
    with page.expect_navigation(wait_until='domcontentloaded'):
        page.locator('.update-confirm-continue').tap()
    page.wait_for_function('document.querySelector(".app-version")?.textContent === "Evudo · 1.14.3"')
    expect(page).to_have_title('Evudo - Haftalık görevler')
    page.wait_for_function('navigator.serviceWorker.getRegistration().then(r=>!r.waiting && r.active?.state==="activated" && r.active===navigator.serviceWorker.controller)')
    assert page.evaluate('JSON.stringify(localStorage)')==values
    assert page.evaluate('(key)=>localStorage.getItem(key)',KEY)==raw
    assert page.locator('.today .daily-tasks .task').evaluate_all('(ns)=>ns.map(n=>n.dataset.taskId)')==['C','A','B']
    current=layouts(page,'evudo')
    for before,after in zip(old,current):
        for key in ['brand','nav','header']:assert before[key]==after[key],(key,before,after)
        for axis,size in [('x','w'),('y','h')]:assert abs(before['gear'][axis]+before['gear'][size]/2-after['gear'][axis]-after['gear'][size]/2)<.01
    Path('/tmp/evudo-layouts.json').write_text(json.dumps({'before':old,'after':current},ensure_ascii=False,indent=2))
    for control in ['.previous-week','.next-week','.next-week','.previous-week']:
        page.locator(control).tap();expect(page).to_have_title('Evudo - Haftalık görevler')
    page.locator('.settings-button').tap()
    for name in ['help','privacy','terms','about']:
        page.locator('.information-'+name).tap();expect(page).to_have_title('Evudo - Haftalık görevler')
        assert 'Envudo' not in page.locator('.settings-information').inner_text()
        page.locator('.sheet-back').tap()
    with page.expect_download() as event:page.locator('.export-backup').tap()
    assert event.value.suggested_filename=='evudo-haftalik-gorevler-2026-11-12.json'
    exported=json.loads(Path(event.value.path()).read_bytes())
    assert set(exported)==set(data) and exported['format']==data['format'] and exported['version']==data['version']
    assert exported['tasks']==data['tasks']==SEED
    page.locator('.backup-file').set_input_files({'name':'envudo-haftalik-gorevler-2026-11-12.json','mimeType':'application/json','buffer':backup})
    expect(page.locator('.restore-summary')).to_contain_text('Yeni: 0 · Aynı: 5 · Çakışan: 0')
    assert page.evaluate('JSON.stringify(localStorage)')==values
    page.locator('.restore-apply').tap();settle_writes(page)
    assert page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)==SEED
    # User-triggered Web Share metadata is inspected without invoking a real
    # external service or claiming a physical-device share sheet was tested.
    page.evaluate('''()=>{Object.defineProperty(navigator,'canShare',{configurable:true,value:()=>true});
      Object.defineProperty(navigator,'share',{configurable:true,value:async data=>{window.shared={title:data.title,name:data.files[0].name,text:await data.files[0].text()}}});}''')
    page.locator('.export-backup').tap();page.wait_for_function('window.shared')
    shared=page.evaluate('shared');assert shared['title']=='Evudo yedeği'
    assert shared['name']=='evudo-haftalik-gorevler-2026-11-12.json' and json.loads(shared['text'])['tasks']==SEED
    page.keyboard.press('Escape');settle_writes(page);page.wait_for_function('document.body.style.position!=="fixed"')
    context.set_offline(True);page.reload()
    expect(page).to_have_title('Evudo - Haftalık görevler')
    expect(page.locator('.brand-icon')).to_have_attribute('src','./icons/evudo-logo-v16.svg')
    assert page.locator('.brand-icon').evaluate('(n)=>n.complete && n.naturalHeight===325')
    assert page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)==SEED
    cached=page.evaluate('''async()=>{const keys=await caches.keys(),name=keys.find(k=>k.endsWith(':v25'));
      if(!name||keys.some(k=>k.endsWith(':v24')||k.endsWith(':v23')||k.endsWith(':v20')||k.endsWith(':v21')||k.endsWith(':v22')))return null;
      const r=await(await caches.open(name)).match(new URL('icons/evudo-logo-v16.svg',location.href));return [...new Uint8Array(await r.arrayBuffer())]};''')
    assert bytes(cached)==(ROOT/'icons/evudo-logo-v16.svg').read_bytes()
    assert not errors,errors
    context.close()
    print(f'PASS: real published {old_version} -> 1.14.3/v25: waiting, backup reminder, backup-only no activation, defer, multiple-window block, explicit activation, byte-exact localStorage/order/completed preservation, V16 cache and offline',flush=True)
    print(f'PASS: old {old_name} backup download+Evudo merge, unchanged JSON schema/tasks, Evudo download/share metadata, fixed title through week+all information screens; 21 before/after layouts, 132×35.75 logo and unchanged header/gear centre',flush=True)


if __name__=='__main__':
    for commit,brand in [(PUBLISHED,'envudo'),(SETTINGS_BASELINE,'evudo-old'),('11d006142335bc3c2786f4d44c5c6cabb109bd97','evudo'),('f2182b06d1b11a9aea13826604a20abbcb8532e6','evudo-current'),('c1d0c3d79120b54f5dcd8abc1e40ed5b1ebe729d','evudo-v24')]:
        with TemporaryDirectory(prefix='evudo-published-') as directory:
            target=Path(directory)/'haftalik-gorevler';target.mkdir()
            archive=subprocess.check_output(['git','archive',commit],cwd=ROOT)
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:tar.extractall(target,filter='data')
            for file in target.rglob('*'):
                if file.is_file():os.utime(file,(1577836800,1577836800))
            server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory));Thread(target=server.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                    check(browser,f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/',target,brand)
                    browser.close()
            finally:server.shutdown();server.server_close()
