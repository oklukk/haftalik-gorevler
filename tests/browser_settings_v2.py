from browser_smoke import raw_tasks
"""Settings V2: approved geometry, native input, safe operation screens."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import io
import json
import shutil
import subprocess
import tarfile
from playwright.sync_api import sync_playwright, expect
from browser_smoke import settle_writes, ROOT, QuietHandler, settings_target_size
from browser_interactions import load

BASELINE='d79544f9401aa304c52e0dbf550e3453ab854c25'
WIDTHS=[320,390,430,768,1440]


def layout(page):
    m=page.evaluate('''()=>{
      const r=s=>{const n=document.querySelector(s),b=n.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height};};
      const button=document.querySelector('.settings-button'),s=getComputedStyle(button),i=button.querySelector('svg');
      return {logo:r('.brand-icon'),gear:r('.settings-button'),icon:r('.settings-button > .icon'),brand:r('.app-heading'),header:r('.page-header'),
        color:s.color,bg:s.backgroundColor,radius:s.borderRadius,border:s.borderWidth,shadow:s.boxShadow,transform:s.transform,
        property:s.transitionProperty,duration:s.transitionDuration,stroke:i.getAttribute('stroke-width')};
    }''')
    assert m['gear']['w']==m['gear']['h']==35.75 and m['icon']['w']==m['icon']['h']==30,m
    assert m['logo']['w']==132 and m['logo']['h']==35.75 and m['brand']['h']==52 and m['header']['h']==108,m
    assert m['gear']['y']==m['logo']['y'] and m['gear']['y']+35.75==m['logo']['y']+m['logo']['h'],m
    for axis in ['x','y']:assert abs(m['icon'][axis]+15-m['gear'][axis]-17.875)<.01,m
    assert m['color']=='rgb(80, 118, 91)' and m['radius']=='10px' and m['border']=='0px'
    assert m['shadow']==m['transform']=='none' and m['stroke']=='1.8',m
    if page.evaluate('matchMedia("(prefers-reduced-motion:reduce)").matches'):assert m['duration']=='0s',m
    else:assert m['property']=='background-color',m
    assert settings_target_size(page)=={'visual':[35.75,35.75],'target':[44,44],'hits':True}
    return m


def menu(page):
    expect(page.locator('.settings-section-title')).to_have_text(['Veriler ve güncelleme','Yardım ve bilgi'])
    expect(page.locator('.settings-section-title .icon')).to_have_count(0)
    expect(page.locator('.app-version')).to_have_text('Evudo · 1.14.3')
    expect(page.locator('.app-version .icon')).to_have_count(0)
    assert page.locator('#settings-title').evaluate('(n)=>{const s=getComputedStyle(n);return [s.fontSize,s.fontWeight]}')==['16px','600']
    assert page.locator('.settings-section-title').evaluate_all('(ns)=>ns.every(n=>{const s=getComputedStyle(n);return s.fontSize==="13px"&&s.fontWeight==="500"})')
    m=page.locator('.settings-sheet').evaluate('''n=>{const s=getComputedStyle(n);return {bg:s.backgroundColor,pad:[s.paddingLeft,s.paddingRight],radius:s.borderTopLeftRadius,overflow:n.scrollWidth<=n.clientWidth};}''')
    assert m=={'bg':'rgb(248, 249, 245)','pad':['18px','18px'],'radius':'18px','overflow':True},m
    assert page.locator('.settings-group').nth(1).evaluate('(n)=>getComputedStyle(n).marginTop')=='16px'
    assert page.locator('.settings-group').nth(1).evaluate('(n)=>getComputedStyle(n,"::before").borderTopWidth')=='1px'
    for action in page.locator('.settings-content .sheet-action:visible').all():
        s=action.evaluate('''n=>{const s=getComputedStyle(n),r=n.getBoundingClientRect();return {font:s.fontSize,weight:s.fontWeight,gap:s.gap,h:r.height,min:s.minHeight,border:s.borderWidth};}''')
        assert s['font']=='14px' and s['weight']=='400' and s['gap']=='10px' and s['min']=='44px' and s['h']>=44 and s['border']=='0px',s
        left=action.locator(':scope > .icon').first.bounding_box();assert left['width']==left['height']==18
        disclosure='information-' in action.get_attribute('class')
        expect(action.locator(':scope > .icon-chevron-right')).to_have_count(1 if disclosure else 0)
        if disclosure:
            arrow=action.locator(':scope > .icon-chevron-right').bounding_box();assert arrow['width']==arrow['height']==16
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')


def interactions(browser,before,url):
    # Real desktop hover/press, with no synthetic :hover CSS overrides.
    context,page=load(browser,url,mobile=False)
    page.mouse.move(0,200);m=layout(page);assert m['bg']=='rgba(0, 0, 0, 0)' and m['duration']=='0.12s'
    page.locator('.app-heading').screenshot(path='/tmp/settings-v2-normal.png')
    gear=page.locator('.settings-button');r=gear.bounding_box()
    page.mouse.move(r['x']+17.875,r['y']+17.875);page.wait_for_timeout(150)
    assert layout(page)['bg']=='rgb(237, 242, 233)'
    page.locator('.app-heading').screenshot(path='/tmp/settings-v2-hover.png')
    page.mouse.down();page.wait_for_timeout(150);assert layout(page)['bg']=='rgb(221, 228, 217)'
    page.locator('.app-heading').screenshot(path='/tmp/settings-v2-pressed.png')
    page.mouse.up();settle_writes(page);expect(page.locator('.settings-sheet')).to_be_visible()
    page.keyboard.press('Escape');settle_writes(page);page.wait_for_function('document.body.style.position!=="fixed"')
    page.mouse.move(0,200);page.wait_for_timeout(150);assert layout(page)['bg']=='rgba(0, 0, 0, 0)'
    page.locator('#app').focus();page.keyboard.press('Tab');expect(gear).to_be_focused()
    assert gear.evaluate('(n)=>getComputedStyle(n).outlineStyle')=='solid'
    page.keyboard.press('Enter');settle_writes(page);expect(page.locator('.settings-sheet')).to_be_visible();page.keyboard.press('Escape');settle_writes(page)
    page.wait_for_function('document.body.style.position!=="fixed"')
    page.emulate_media(reduced_motion='reduce');assert layout(page)['duration']=='0s'
    context.close()
    # Before/after gear uses the same centre and real 44px hit slot.
    a,p=load(browser,before);old=p.locator('.settings-button').bounding_box()
    p.locator('.app-heading').screenshot(path='/tmp/settings-v2-before.png');a.close()
    context,page=load(browser,url)
    r=page.locator('.settings-button').bounding_box()
    assert abs(old['x']+old['width']/2-r['x']-r['width']/2)<.01
    assert abs(old['y']+old['height']/2-r['y']-r['height']/2)<.01
    assert page.evaluate('matchMedia("(hover:hover)").matches') is False
    for dx,dy in [(-3.5,17.875),(39.25,17.875),(17.875,-3.5),(17.875,39.25)]:
        page.touchscreen.tap(r['x']+dx,r['y']+dy);expect(page.locator('.settings-sheet')).to_be_visible()
        assert page.locator('.settings-sheet').evaluate('(n)=>n.matches(":modal")')
        page.locator('.sheet-close').tap();page.wait_for_function('document.body.style.position!=="fixed"')
        page.wait_for_timeout(150);assert layout(page)['bg']=='rgba(0, 0, 0, 0)'
        assert page.locator('.settings-button').evaluate('(n)=>getComputedStyle(n).outlineStyle')=='none'
    context.close()
    print('PASS: Soft Sliders geometry/30px icon/35.75px visible/44px native edge taps; old centre preserved; real hover/press/release, mobile no sticky hover, keyboard focus and reduced motion',flush=True)


def screens(browser,url):
    context,page=load(browser,url)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    metrics=[]
    for width in WIDTHS:
        for height in [568,667,844]:
            page.set_viewport_size({'width':width,'height':height});page.reload();expect(page.locator('.page-header')).to_be_visible()
            m=layout(page);metrics.append({'width':width,'height':height,**m})
            if width==390 and height==844:page.screenshot(path='/tmp/settings-v2-header.png')
            page.locator('.settings-button').tap();menu(page)
            page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop=n.scrollHeight')
            sheet=page.locator('.settings-sheet').bounding_box();heading=page.locator('.settings-sheet > .sheet-heading').bounding_box()
            assert abs(sheet['y']-heading['y'])<1
            if width in [320,390,430] and height==844:page.screenshot(path=f'/tmp/settings-v2-menu-{width}.png')
            page.locator('.information-privacy .setting-copy').evaluate('(n)=>n.textContent="Gizlilik ve Veri Güvenliği için uzun Türkçe bilgilendirme ve iletişim seçenekleri"')
            assert page.locator('.settings-sheet').evaluate('(n)=>n.scrollWidth<=n.clientWidth')
            page.keyboard.press('Escape');settle_writes(page);page.wait_for_function('document.body.style.position!=="fixed"')
    page.set_viewport_size({'width':390,'height':844});page.reload()
    key='haftalik-gorevler:v1:'+page.evaluate('location.pathname')
    stored=lambda:raw_tasks(page,key)
    before=stored();page.locator('.settings-button').tap()
    requests=[];page.on('request',lambda r:requests.append(r.url) if r.url.startswith('http') else None)
    with page.expect_download() as event:page.locator('.export-backup').tap()
    assert event.value.suggested_filename=='evudo-haftalik-gorevler-2026-11-12.json'
    backup=Path(event.value.path()).read_bytes();data=json.loads(backup)
    assert stored()==before and not requests
    assert page.locator('.export-backup').evaluate('(n)=>n.nextElementSibling.matches(".settings-feedback")')
    expect(page.locator('.settings-feedback')).to_contain_text('kaydedildiğini kontrol')
    page.screenshot(path='/tmp/settings-v2-export.png')
    def upload(raw=backup):page.locator('.backup-file').set_input_files({'name':'eski-envudo.json','mimeType':'application/json','buffer':raw})
    upload();expect(page.locator('.restore-preview')).to_be_visible()
    expect(page.locator('.settings-content')).to_be_hidden();expect(page.locator('.restore-mode')).to_have_value('merge')
    expect(page.locator('#settings-title')).to_have_text('Yedeği Geri Yükle')
    assert stored()==before
    def operation_geometry():
        for width in WIDTHS:
            page.set_viewport_size({'width':width,'height':568})
            assert page.locator('.settings-sheet').evaluate('(n)=>n.scrollWidth<=n.clientWidth')
            # Native selects cannot wrap; both concise method labels must fit.
            assert page.locator('.restore-mode').evaluate('''n=>{const c=document.createElement('canvas').getContext('2d');c.font=getComputedStyle(n).font;return c.measureText(n.selectedOptions[0].text).width<=n.clientWidth-30}''')
            sheet=page.locator('.settings-sheet').bounding_box();heading=page.locator('.settings-sheet > .sheet-heading').bounding_box()
            assert abs(sheet['y']-heading['y'])<1
        page.set_viewport_size({'width':390,'height':844})
    operation_geometry()
    page.screenshot(path='/tmp/settings-v2-restore.png')
    page.locator('.restore-mode').select_option('replace');expect(page.locator('.replace-warning')).to_be_visible()
    operation_geometry()
    page.screenshot(path='/tmp/settings-v2-replace.png')
    page.locator('.restore-apply').tap();settle_writes(page);expect(page.locator('.replace-confirmation')).to_be_visible();assert stored()==before
    page.screenshot(path='/tmp/settings-v2-replace-confirm.png')
    page.locator('.sheet-back').tap();expect(page.locator('.import-backup')).to_be_focused()
    expect(page.locator('.restore-preview')).to_be_hidden();expect(page.locator('.restore-mode')).to_have_value('merge')
    page.locator('.danger-confirm').dispatch_event('click');assert stored()==before
    # Back/close cancel a pending file read; a late result cannot reopen a view.
    page.evaluate('''()=>{window.originalFileText=File.prototype.text;File.prototype.text=function(){return new Promise(resolve=>window.releaseRead=()=>originalFileText.call(this).then(resolve))}}''')
    upload();page.wait_for_function('typeof window.releaseRead==="function"')
    expect(page.locator('.settings-content')).to_be_visible()
    page.locator('.information-help').tap();page.evaluate('releaseRead()')
    expect(page.locator('.settings-information')).to_be_visible();expect(page.locator('.restore-preview')).to_be_hidden();assert stored()==before
    page.locator('.sheet-back').tap();upload();page.wait_for_function('typeof window.releaseRead==="function"')
    page.keyboard.press('Escape');settle_writes(page);page.wait_for_function('document.body.style.position!=="fixed"');page.evaluate('releaseRead()')
    page.locator('.settings-button').tap();expect(page.locator('.settings-content')).to_be_visible();expect(page.locator('.restore-preview')).to_be_hidden()
    page.evaluate('()=>{File.prototype.text=originalFileText}')
    upload();page.locator('.restore-apply').tap();settle_writes(page)
    assert json.loads(stored())==data['tasks']
    expect(page.locator('.settings-content')).to_be_visible();expect(page.locator('.settings-feedback')).to_contain_text('Geri yükleme tamamlandı')
    assert page.locator('.import-backup').evaluate('(n)=>n.nextElementSibling.matches(".settings-feedback")')
    assert not requests,requests
    for name in ['help','privacy','terms','about']:
        entry=page.locator('.information-'+name);entry.scroll_into_view_if_needed();y=page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop')
        entry.tap();expect(page.locator('.sheet-back')).to_be_visible()
        if name=='help':
            page.locator('summary').first.tap()
            assert page.locator('summary').first.evaluate('(n)=>getComputedStyle(n).webkitTapHighlightColor')=='rgba(0, 0, 0, 0)'
        if name=='about':expect(page.locator('.settings-about-logo')).to_have_attribute('src','./icons/evudo-logo-v16.svg')
        page.evaluate('window.getSelection()?.removeAllRanges()');page.wait_for_timeout(250)
        page.screenshot(path='/tmp/settings-v2-'+name+'.png')
        page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop=n.scrollHeight')
        sheet=page.locator('.settings-sheet').bounding_box();heading=page.locator('.settings-sheet > .sheet-heading').bounding_box()
        assert abs(sheet['y']-heading['y'])<1
        page.locator('.sheet-back').tap();expect(entry).to_be_focused()
        assert abs(page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop')-y)<1
    # Exercise the update screen layout without faking an available worker:
    # actual check/consent/activation is covered by the real SW regression.
    page.locator('.activate-update').evaluate('(n)=>n.hidden=false');page.locator('.activate-update').tap()
    expect(page.locator('.update-confirmation')).to_be_visible();expect(page.locator('.sheet-back')).to_be_visible()
    page.screenshot(path='/tmp/settings-v2-update.png')
    page.locator('.sheet-back').tap();expect(page.locator('.activate-update')).to_be_focused()
    # A genuine check can finish while an information view is open. Keep its
    # result for the menu without overwriting the current document/operation.
    page.locator('.activate-update').evaluate('(n)=>n.hidden=true')
    page.evaluate('''()=>{window.originalUpdate=ServiceWorkerRegistration.prototype.update;
      ServiceWorkerRegistration.prototype.update=function(){return originalUpdate.call(this).then(()=>new Promise(resolve=>window.finishCheck=resolve))}}''')
    page.locator('.check-updates').tap();page.wait_for_function('typeof window.finishCheck==="function"')
    page.locator('.information-help').tap();page.evaluate('()=>window.finishCheck()')
    page.wait_for_timeout(30);expect(page.locator('.settings-information')).to_be_visible()
    page.locator('.sheet-back').tap();expect(page.locator('.settings-feedback')).to_contain_text('Kontrol tamamlandı')
    page.evaluate('()=>{ServiceWorkerRegistration.prototype.update=originalUpdate}')
    # A newer file wins even when the first file completes after confirmation.
    page.evaluate('''()=>{File.prototype.text=function(){if(this.name==='slow.json')return new Promise(resolve=>window.releaseSlow=()=>originalFileText.call(this).then(resolve));return originalFileText.call(this)}}''')
    slow={**data,'tasks':[{'id':'slow','date':'2026-11-12','text':'Eski gecikmiş dosya','completed':False}]}
    fast={**data,'tasks':[{'id':'fast','date':'2026-11-12','text':'Son seçilen dosya','completed':False}]}
    page.locator('.backup-file').set_input_files({'name':'slow.json','mimeType':'application/json','buffer':json.dumps(slow).encode()})
    page.wait_for_function('typeof window.releaseSlow==="function"')
    page.locator('.backup-file').set_input_files({'name':'fast.json','mimeType':'application/json','buffer':json.dumps(fast).encode()})
    expect(page.locator('.restore-preview')).to_be_visible();page.locator('.restore-apply').tap();settle_writes(page)
    page.evaluate('releaseSlow()')
    assert json.loads(stored())==data['tasks']+fast['tasks']
    expect(page.locator('.settings-content')).to_be_visible();expect(page.locator('.restore-preview')).to_be_hidden()
    assert not errors,errors
    Path('/tmp/settings-v2-measurements.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
    context.close()
    print('PASS: 5 widths × 3 heights, minimal 2-section menu/spec typography/icons/spacing, sticky controls/long text, separate restore+update views, old backup merge and 2-step replacement cancel, stale hidden action/read protection, contextual accessible feedback, information/back/focus/scroll and real app screenshots',flush=True)


if __name__=='__main__':
    with TemporaryDirectory(prefix='evudo-settings-v2-') as directory:
        old=Path(directory)/'baseline';old.mkdir()
        archive=subprocess.check_output(['git','archive',BASELINE],cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:tar.extractall(old,filter='data')
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory));Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                origin=f'http://127.0.0.1:{server.server_port}'
                interactions(browser,origin+'/baseline/',origin+'/haftalik-gorevler/');screens(browser,origin+'/haftalik-gorevler/')
                browser.close()
        finally:server.shutdown();server.server_close()
