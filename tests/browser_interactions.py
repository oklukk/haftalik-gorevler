"""Focused regression: unchanged normal UI, input modality and consumed holds."""
from datetime import datetime
from functools import partial
from http.server import ThreadingHTTPServer
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Thread
from zoneinfo import ZoneInfo
import io
import json
import shutil
import subprocess
import tarfile
from playwright.sync_api import sync_playwright, expect
from browser_smoke import ROOT, QuietHandler

BASELINE = '06cbd426'
SEED = [dict(id=id,date='2026-11-12',text=f'Görev {id}',completed=id in ['B','D']) for id in ['A','B','C','D','E']]
SEED += [dict(id='past',date='2026-11-09',text='Devreden görev',completed=False)]


def load(browser,url,width=390,mobile=True):
    context=browser.new_context(viewport={'width':width,'height':844},is_mobile=mobile,has_touch=mobile,locale='tr-TR',timezone_id='Europe/Istanbul')
    page=context.new_page();page.set_default_timeout(10000)
    page.clock.install(time=datetime(2026,11,12,12,tzinfo=ZoneInfo('Europe/Istanbul')))
    page.add_init_script('if(!localStorage.getItem("haftalik-gorevler:v1:"+location.pathname))localStorage.setItem("haftalik-gorevler:v1:"+location.pathname,'+json.dumps(json.dumps(SEED))+');')
    page.goto(url);page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    return context,page


def compare_normal(browser,before,after):
    for width in [320,375,390,412]:
        pictures=[];panels=[];settings_pictures=[];day_layouts=[]
        for name,url in [('before',before),('after',after)]:
            context,page=load(browser,url,width)
            page.evaluate('scrollTo(0,0)');page.wait_for_timeout(80)
            page.screenshot(path=f'/tmp/haftalik-normal-{name}-{width}.png')
            day_layouts.append(page.locator('.day').evaluate_all('''nodes=>{
              const top=nodes[0].getBoundingClientRect().top;
              return nodes.map(n=>{const r=n.getBoundingClientRect();return {x:r.x,y:r.y-top,w:r.width,h:r.height};});
            }'''))
            # Compare every remaining day/task pixel independently of the intentional
            # header offset. Hide only fixed overlays while capturing sections.
            overlays=page.locator('.page-header,.app-heading,.today-button')
            overlays.evaluate_all('(nodes)=>nodes.forEach(n=>n.style.visibility="hidden")')
            # Normalize only the intentionally changed header's flow offset.
            # Matching document coordinates avoids SVG raster-rounding noise;
            # all day geometry above was recorded before this capture adjustment.
            page.locator('.day').first.evaluate('''first=>{
              const n=document.createElement('div');n.id='capture-origin';
              n.style.height=(512-first.getBoundingClientRect().top-scrollY)+'px';
              first.before(n);
            }''')
            # Equal screen coordinates also avoid fractional SVG raster phases.
            # A test-only spacer lets the last section reach the same coordinate.
            page.evaluate('''()=>{const n=document.createElement('div');n.id='capture-spacer';n.style.height=innerHeight+'px';document.body.append(n);}''')
            sections=[]
            for index,day in enumerate(page.locator('.day').all()):
                day.evaluate('(n)=>scrollTo({top:n.getBoundingClientRect().top+scrollY,behavior:"instant"})')
                page.wait_for_timeout(50)
                sections.append(day.screenshot(path=f'/tmp/header-day-{name}-{width}-{index}.png'))
            pictures.append(sections)
            page.locator('#capture-spacer').evaluate('(n)=>n.remove()')
            page.locator('#capture-origin').evaluate('(n)=>n.remove()')
            overlays.evaluate_all('(nodes)=>nodes.forEach(n=>n.style.visibility="")')
            page.locator('.settings-button').tap()
            # Capture the actual panel before normalizing only approved sizing.
            page.screenshot(path=f'/tmp/haftalik-settings-{name}-{width}.png')
            if name=='after':
                # Only these approved Settings sizes differ. The independent
                # browser_brand.py measures their actual values, including arrows.
                page.add_style_tag(content='''.settings-section-title .icon {width:17px;height:17px;flex-basis:17px}
                  .sheet-action {min-height:48px;padding:10px 9px;font-size:var(--font-control)}
                  .sheet-action > .icon:first-child {width:19px;height:19px;flex-basis:19px}
                  .sheet-action > .icon-chevron-right {width:16px;height:16px;flex-basis:20px}
                  .sheet-action > .icon:last-child {width:16px;height:16px}''')
            page.locator('#app').evaluate('(n)=>n.style.visibility="hidden"')
            settings_pictures.append(page.locator('.settings-sheet').screenshot(mask=[page.locator('.app-version')]))
            page.locator('#app').evaluate('(n)=>n.style.visibility=""')
            panels.append(page.evaluate("""() => {
              const box=document.querySelector('.settings-sheet').getBoundingClientRect();
              return ['.export-backup','.import-backup','.check-updates'].map(selector=>{
                const node=document.querySelector(selector),r=node.getBoundingClientRect(),s=getComputedStyle(node);
                return {x:r.x-box.x,y:r.y-box.y,w:r.width,h:r.height,font:s.fontSize,line:s.lineHeight};
              });
            }"""))
            context.close()
        assert pictures[0]==pictures[1],f'Gün/görev görünümü değişti: {width}'
        assert day_layouts[0]==day_layouts[1],f'Günlerin ölçü/boşluk/hizalaması değişti: {width}'
        assert panels[0]==panels[1],f'Mevcut Ayarlar kontrolleri değişti: {width}'
        assert settings_pictures[0]==settings_pictures[1],f'Ayarlar paneli değişti: {width}'
    print('PASS: all day/task pixels including marks equal; Settings equal after only approved sizing normalization at 320/375/390/412 px (version masked); intentional main header evaluated separately')


def interactions(browser,url):
    context,page=load(browser,url)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    key='haftalik-gorevler:v1:'+page.evaluate('location.pathname')
    page.evaluate('(key)=>{window.writes=0;const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)writes++;return set.call(this,k,v);}}',key)
    def stored():return page.evaluate('(k)=>localStorage.getItem(k)',key)
    def writes():return page.evaluate('writes')
    def control(id):return page.locator(f'.today .daily-tasks [data-task-id="{id}"]')
    def row(id):return control(id).locator('..')
    def point(target):
        rect=target.bounding_box();return {'x':rect['x']+min(60,rect['width']/2),'y':rect['y']+rect['height']/2,'id':1}
    def align():
        page.locator('.today').evaluate('(n)=>n.scrollIntoView({block:"start",behavior:"instant"})');page.wait_for_timeout(80)
    client=context.new_cdp_session(page)
    for mode in ['touch','mouse']:
        for id in ['A','D']:
            for hold in [450,600]:
                align();source=point(control(id));before=stored();count=writes()
                if mode=='touch':client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[source]})
                else:page.mouse.move(source['x'],source['y']);page.mouse.down()
                page.wait_for_timeout(hold)
                expect(row(id)).to_have_class('task-row is-dragging')
                control(id).locator('.task-edit-target').dispatch_event('click',{'detail':0})
                assert stored()==before and writes()==count
                if mode=='touch':client.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                else:page.mouse.up()
                # Legacy MouseEvents and mismatched IDs/detail=0 all belong to the
                # consumed gesture, and repeated compatibility events stay blocked.
                control(id).locator('.task-edit-target').evaluate('(n)=>{n.dispatchEvent(new MouseEvent("click",{bubbles:true,detail:0}));n.dispatchEvent(new PointerEvent("click",{bubbles:true,pointerId:999,detail:1}));n.dispatchEvent(new MouseEvent("click",{bubbles:true,detail:1}));}')
                assert stored()==before and writes()==count,(mode,id,hold)
                expect(page.locator('.is-dragging,.drag-peer')).to_have_count(0)
                assert row(id).evaluate('(n)=>n.style.transform')==''
                expected=not next(t['completed'] for t in json.loads(before) if t['id']==id)
                if mode=='touch':control(id).locator('.task-toggle').tap()
                else:control(id).locator('.task-toggle').click()
                assert next(t['completed'] for t in json.loads(stored()) if t['id']==id)==expected
                if mode=='touch':control(id).locator('.task-toggle').tap()
                else:control(id).locator('.task-toggle').click()
                assert json.loads(stored())==json.loads(before)
    # Cancellation before the hold threshold must also reject trailing clicks.
    align();source=point(control('A'));before=stored();count=writes()
    client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[source]});page.wait_for_timeout(40)
    client.send('Input.dispatchTouchEvent',{'type':'touchCancel','touchPoints':[]})
    control('A').dispatch_event('click',{'detail':0})
    assert stored()==before and writes()==count
    # Simulate a main-thread-delayed hold timer: elapsed input timestamps still
    # classify the release as a long hold, without relying on the timer flag.
    page.evaluate('() => {window.nativeTimeout=window.setTimeout;window.setTimeout=(fn,ms,...args)=>nativeTimeout(fn,ms===400?1000:ms,...args);}')
    align();source=point(control('A'));before=stored();count=writes()
    page.mouse.move(source['x'],source['y']);page.mouse.down();page.wait_for_timeout(500);page.mouse.up()
    assert stored()==before and writes()==count
    page.evaluate('() => {window.setTimeout=window.nativeTimeout;}')
    # Explicit keyboard activation remains valid even after a consumed hold.
    align();source=point(control('A'))
    page.mouse.move(source['x'],source['y']);page.mouse.down();page.wait_for_timeout(450);page.mouse.up()
    control('A').locator('.task-toggle').press('Enter');expect(control('A')).to_have_attribute('data-completed','true')
    control('A').locator('.task-toggle').press('Space');expect(control('A')).to_have_attribute('data-completed','false')
    # Pointer focus never carries the previous keyboard outline to replacements.
    for target in [control('A').locator('.task-toggle'),page.locator('.today .day-title')]:
        target.tap();assert target.evaluate('(n)=>getComputedStyle(n).outlineStyle')=='none'
    page.locator('.today .day-title').tap()
    control('A').locator('.task-toggle').tap()  # Restore the completion changed by the pointer-focus check.
    expect(control('A')).to_have_attribute('data-completed','false')
    control('A').locator('..').locator('.task-more').tap()
    assert page.locator('.task-sheet-close').evaluate('(n)=>getComputedStyle(n).outlineStyle')=='none'
    page.locator('.task-sheet-close').tap()
    for selector in ['.next-week','.previous-week','.settings-button','.sheet-close']:
        target=page.locator(selector);target.tap()
        assert target.evaluate('(n)=>getComputedStyle(n).outlineStyle')=='none',selector
    page.keyboard.press('Tab')
    assert page.evaluate('document.activeElement.matches(":focus-visible") && getComputedStyle(document.activeElement).outlineStyle !== "none"')
    page.locator('.today .add').tap()
    value=page.locator('.editor textarea').evaluate('(n)=>({outline:getComputedStyle(n).outlineStyle,shadow:getComputedStyle(n).boxShadow,font:getComputedStyle(n).fontSize})')
    assert value=={'outline':'none','shadow':'none','font':'16px'},value
    page.locator('.editor textarea').fill('Yeni taslak');page.locator('.editor .edit-save').click()
    assert page.locator('.today .add').evaluate('(n)=>getComputedStyle(n).outlineStyle')=='none'
    # Moving preview: source follows the pointer; peers fill space, not a line.
    align();source=point(control('E'));target=point(control('A'));target['y']-=12
    normal_width=row('E').bounding_box()['width']
    client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[source]});page.wait_for_timeout(450)
    initial=row('E').bounding_box()
    assert abs(initial['width']-normal_width-2)<.7
    client.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[target]});page.wait_for_timeout(180)
    moving=row('E').bounding_box()
    assert abs(moving['y']-initial['y']-(target['y']-source['y']))<3
    assert abs(moving['width']/initial['width']-1)<.001 # Both measurements include the 1.006 scale.
    assert control('A').locator('..').evaluate('(n)=>getComputedStyle(n).transform')!='none'
    assert page.locator('.drop-before,.drop-after').count()==0
    assert row('E').evaluate('(n)=>getComputedStyle(n,"::before").content')=='none'
    assert row('E').evaluate('(n)=>getComputedStyle(n).boxShadow')!='none'
    page.screenshot(path='/tmp/haftalik-interaction-drag.png')
    before=stored();client.send('Input.dispatchTouchEvent',{'type':'touchCancel','touchPoints':[]})
    assert stored()==before and row('E').evaluate('(n)=>n.style.transform')==''
    page.emulate_media(reduced_motion='reduce')
    align();source=point(control('E'));client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[source]});page.wait_for_timeout(450)
    assert page.locator('.drag-peer').first.evaluate('(n)=>getComputedStyle(n).transitionDuration')=='0s'
    client.send('Input.dispatchTouchEvent',{'type':'touchCancel','touchPoints':[]})
    assert not errors,errors
    context.close()
    print('PASS: 450/600 ms no-move holds on pending/completed tasks, native touch+mouse, compatibility clicks, next tap, keyboard, focus, moving preview and reduced motion')


if __name__=='__main__':
    with TemporaryDirectory(prefix='haftalik-interactions-') as directory:
        before=Path(directory)/'baseline';before.mkdir()
        archive=subprocess.check_output(['git','archive',BASELINE],cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:tar.extractall(before,filter='data')
        shutil.copytree(ROOT,Path(directory)/'current',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory))
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                origin=f'http://127.0.0.1:{server.server_port}'
                compare_normal(browser,origin+'/baseline/',origin+'/current/')
                interactions(browser,origin+'/current/')
                browser.close()
        finally:server.shutdown();server.server_close()
