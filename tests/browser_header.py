"""Two-row sticky header: native geometry, scrolling, layering and drag limits."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json
import shutil
from playwright.sync_api import sync_playwright, expect
from browser_smoke import replace_fixture, settle_writes, ROOT, KEY, QuietHandler, settings_target_size
from browser_interactions import load, edit_task

WIDTHS=[320,360,375,390,412,768,1440]


def metrics(page):
    return page.evaluate('''()=>{
      const rect=s=>{const r=document.querySelector(s).getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom};};
      const header=document.querySelector('.page-header'),style=getComputedStyle(header);
      return {header:rect('.page-header'),brand:rect('.app-heading'),logo:rect('.brand-icon'),gear:rect('.settings-button'),nav:rect('.week-nav'),
        arrows:[rect('.previous-week'),rect('.next-week')],
        padding:[parseFloat(style.paddingTop),parseFloat(style.paddingBottom)],measured:parseFloat(document.documentElement.style.getPropertyValue('--header-height')),
        opaque:style.backgroundColor,sticky:style.position};
    }''')


def check_metrics(page):
    m=metrics(page);h,b,n=m['header'],m['brand'],m['nav']
    assert m['logo']['width']==132 and abs(m['logo']['height']-35.75)<.1
    assert m['gear']['width']==m['gear']['height']==35.75
    assert settings_target_size(page)=={'visual':[35.75,35.75],'target':[44,44],'hits':True}
    assert b['height']==52 and n['height']>=52
    for arrow in m['arrows']:assert arrow['width']==arrow['height']==44
    assert b['x']==n['x'] and b['right']==n['right']
    assert m['logo']['x']==n['x'] and abs(m['gear']['right']+2.125-n['right'])<.1
    assert abs(m['logo']['y']+m['logo']['height']/2-b['y']-b['height']/2)<.1
    assert abs(m['gear']['y']+m['gear']['height']/2-b['y']-b['height']/2)<.1
    assert abs(b['y']-h['y']-m['padding'][0])<.1
    assert abs(n['y']-b['bottom'])<.1
    assert abs(h['height']-b['height']-n['height']-sum(m['padding']))<.1
    assert abs(m['measured']-h['height'])<.1
    assert m['sticky']=='sticky' and m['opaque']=='rgb(248, 249, 245)'
    assert abs(h['y'])<1
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    return m


def layout_scrolling(browser,url):
    context,page=load(browser,url,mobile=True)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    extra=page.evaluate('''key=>{const tasks=JSON.parse(localStorage.getItem(key));
      for(let i=0;i<10;i++)tasks.push({id:'long-'+i,date:'2026-11-13',text:'Uzun listede görev '+i,completed:false});
      return tasks;}''',KEY)
    replace_fixture(page,extra)
    rows=[]
    for width in WIDTHS:
        for height in [568,667,844]:
            page.set_viewport_size({'width':width,'height':height});page.reload()
            page.wait_for_function('document.querySelector(".today") && document.querySelector(".page-header") && document.querySelector(".today").getBoundingClientRect().top >= document.querySelector(".page-header").getBoundingClientRect().bottom')
            expect(page.locator('.today-button')).to_be_hidden()
            initial=check_metrics(page)
            assert initial['header']['height']==108
            rows.append({'width':width,'height':height,**initial})
            if width==390 and height==844:page.screenshot(path='/tmp/header-initial-390.png')
            if width==768 and height==844:page.screenshot(path='/tmp/header-768.png')
            # Scroll beyond Today: the entire combined header stays the same size.
            page.locator('#day-2026-11-13').evaluate('(n)=>n.scrollIntoView({block:"start",behavior:"instant"})')
            page.evaluate('scrollBy(0,24)')  # Hide even Today's last border below the scroll margin.
            page.wait_for_timeout(60);scrolled=check_metrics(page)
            assert page.locator('.today').bounding_box()['y']+page.locator('.today').bounding_box()['height']<=scrolled['header']['bottom']
            assert scrolled['header']['height']==initial['header']['height']
            assert scrolled['brand']['y']==initial['brand']['y']
            expect(page.locator('.today-button')).to_be_visible()
            if width==390 and height==844:page.screenshot(path='/tmp/header-scrolled-390.png')
            if width==320 and height==568:page.screenshot(path='/tmp/header-scrolled-320.png')
            page.locator('.today-button').tap()
            page.wait_for_function('document.querySelector(".today-button").hidden')
            assert page.locator('.today .day-title').bounding_box()['y']>=metrics(page)['header']['bottom']
            # Upward scrolling never switches to a different header mode.
            page.evaluate('scrollTo(0,0)');check_metrics(page)
    # Width/height swaps exercise orientation-style viewport changes as well.
    for width,height in [(844,390),(667,375),(390,844)]:
        page.set_viewport_size({'width':width,'height':height});page.reload();page.wait_for_timeout(80);check_metrics(page)
    page.set_viewport_size({'width':320,'height':667})
    page.goto(url+'#gun/2027-01-01')
    expect(page.locator('.week-range')).to_have_text('28 Aralık 2026 – 3 Ocak 2027')
    assert page.locator('#day-2027-01-01').bounding_box()['y']>=metrics(page)['header']['bottom']
    check_metrics(page)
    page.locator('.today-button').tap();expect(page.locator('h1')).to_have_text('Bu Hafta')
    page.locator('.previous-week').tap();expect(page.locator('h1')).to_have_text('Önceki Hafta')
    assert page.evaluate('scrollY')==0;check_metrics(page)
    page.locator('.next-week').tap();expect(page.locator('h1')).to_have_text('Bu Hafta')
    page.locator('.today .day-title').tap();expect(page.locator('.today-button')).to_be_visible()
    page.locator('.today-button').tap();expect(page.locator('.today .day-title')).to_have_attribute('aria-expanded','true')
    # Font scaling can expand the unchanged week box: measure its real height.
    page.locator('html').evaluate('(n)=>n.style.fontSize="150%"')
    page.wait_for_function('Math.abs(parseFloat(document.documentElement.style.getPropertyValue("--header-height"))-document.querySelector(".page-header").getBoundingClientRect().height)<.1')
    check_metrics(page);page.locator('html').evaluate('(n)=>n.style.fontSize=""')
    # DevTools safe-area emulation changes CSS env(), not production code.
    client=context.new_cdp_session(page);safe='CDP CSS env() emulation';fallback=None
    try:client.send('Emulation.setSafeAreaInsets',{'insets':{'top':28,'left':0,'right':0,'bottom':0}})
    except Exception:
        # This Chromium has no safe-area override. Exercise equivalent geometry
        # with test-only padding, and report that actual env() emulation was unavailable.
        fallback=page.add_style_tag(content='.page-header {padding-top:28px !important}')
        safe='CDP env() unavailable; test-only 28px CSS padding geometry'
    page.wait_for_function('getComputedStyle(document.querySelector(".page-header")).paddingTop==="28px"')
    page.wait_for_function('parseFloat(document.documentElement.style.getPropertyValue("--header-height"))===136')
    m=check_metrics(page);assert m['brand']['height']==52 and m['header']['height']==136
    assert m['brand']['y']==28
    if fallback:fallback.evaluate('(n)=>n.remove()')
    else:client.send('Emulation.setSafeAreaInsets',{'insets':{'top':0,'left':0,'right':0,'bottom':0}})
    Path('/tmp/header-measurements.json').write_text(json.dumps({'viewports':rows,'safeArea':safe},ensure_ascii=False,indent=2))
    assert not errors,errors;context.close()
    print('PASS: 7 widths × 3 heights, dimensions/alignment/35.75px visual+44px native hit area, initial Today/sticky scroll/return/weeks/legacy/orientation/text scale; safe area: '+safe,flush=True)


def forms_layers(browser,url):
    context,page=load(browser,url,mobile=True)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    for height in [568,667,844,360]:
        page.set_viewport_size({'width':390,'height':height})
        page.locator('.today .add').tap();field=page.locator('.editor textarea')
        expect(field).to_be_focused()
        assert field.bounding_box()['y']>=metrics(page)['header']['bottom']
        assert field.evaluate('(n)=>parseFloat(getComputedStyle(n).scrollMarginTop)')>=metrics(page)['header']['height']+12
        field.fill('Başlık altında korunan taslak')
        # A tap in the transparent extension is a real Settings tap.
        gear=page.locator('.settings-button').bounding_box();y=page.evaluate('scrollY')
        page.touchscreen.tap(gear['x']-1,gear['y']+20)
        expect(page.locator('.settings-sheet')).to_be_visible()
        assert page.locator('.settings-sheet').evaluate('(n)=>n.matches(":modal")')
        assert page.locator('.sheet-close').bounding_box()['width']==44
        box=page.locator('.settings-sheet').bounding_box()
        assert page.evaluate('([x,y])=>!!document.elementFromPoint(x,y).closest(".settings-sheet")',[box['x']+box['width']/2,box['y']+20])
        if height==568:page.screenshot(path='/tmp/header-settings-layer.png')
        page.locator('.sheet-close').tap();page.wait_for_function('document.body.style.position!=="fixed"')
        expect(page.locator('.settings-button')).to_be_focused();assert abs(page.evaluate('scrollY')-y)<1
        expect(field).to_have_value('Başlık altında korunan taslak');field.press('Escape')
        # Open a row via its visible portion while its top lies near the header.
        control=page.locator('.today [data-task-id="A"] .task-toggle')
        control.evaluate('(n)=>{scrollTo(0,n.getBoundingClientRect().top+scrollY-document.querySelector(".page-header").getBoundingClientRect().bottom+6)}')
        r=control.bounding_box();page.touchscreen.tap(r['x']+35,r['y']+24)
        expect(page.locator('.task-edit')).to_have_count(0)
        edit_task(page,page.locator('.today [data-task-id="A"]'))
        field=page.locator('.task-edit textarea');expect(field).to_be_focused()
        assert field.bounding_box()['y']>=metrics(page)['header']['bottom']
        assert field.evaluate('(n)=>parseFloat(getComputedStyle(n).scrollMarginTop)')>=metrics(page)['header']['height']+12
        field.press('Escape')
    page.set_viewport_size({'width':390,'height':568})
    page.locator('.today [data-task-id="A"]').locator('..').locator('.task-more').tap()
    expect(page.locator('.task-sheet')).to_be_visible();assert page.locator('.task-sheet').evaluate('(n)=>n.matches(":modal")')
    page.keyboard.press('Escape');settle_writes(page)
    page.wait_for_function('document.body.style.position!=="fixed"')
    page.locator('.settings-button').focus();page.keyboard.press('Tab')
    assert page.evaluate('document.activeElement===document.querySelector(".previous-week")')
    assert not errors,errors;context.close()
    print('PASS: form focus and margins at short/keyboard-sized viewports; 44px transparent tap opens Settings; native dialog layer/focus/scroll/draft preserved; task menu and Tab',flush=True)


def drag_limits(browser,url):
    context,page=load(browser,url,mobile=True)
    page.locator('.today [data-task-id="C"] .task-toggle').tap();settle_writes(page)
    raw=page.evaluate('(k)=>localStorage.getItem(k)',KEY)
    initial=page.locator('.today .task').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.taskId)')
    client=context.new_cdp_session(page)
    def point(id):
        r=page.locator(f'.today [data-task-id="{id}"]').bounding_box()
        return {'x':r['x']+55,'y':r['y']+r['height']/2,'id':1}
    for mode in ['touch','mouse']:
        for band in ['brand','week','auto']:
            page.locator('.today').evaluate('(n)=>n.scrollIntoView({block:"start",behavior:"instant"})');page.wait_for_timeout(80)
            p=point('E');start_y=page.evaluate('scrollY')
            if mode=='touch':client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[p]})
            else:page.mouse.move(p['x'],p['y']);page.mouse.down()
            page.wait_for_timeout(450);expect(page.locator('.is-dragging')).to_have_count(1)
            m=metrics(page);target={**p,'y':m['brand']['y']+24 if band=='brand' else m['nav']['y']+20 if band=='week' else m['header']['bottom']+12}
            if mode=='touch':client.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[target]})
            else:page.mouse.move(target['x'],target['y'])
            page.wait_for_timeout(160)
            assert page.evaluate('scrollY')<start_y  # upper autoscroll starts below the combined header
            if band=='brand':page.screenshot(path='/tmp/header-drag-upper-bound.png')
            if mode=='touch':client.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});settle_writes(page)
            else:page.mouse.up();settle_writes(page)
            page.wait_for_timeout(80)
            assert page.evaluate('(k)=>localStorage.getItem(k)',KEY)==raw
            assert page.locator('.today .task').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.taskId)')==initial
            expect(page.locator('h1')).to_have_text('Bu Hafta');expect(page.locator('.task-edit')).to_have_count(0)
    context.close();print('PASS: native touch+mouse 400ms mixed-group drag rejects brand/week header bands, upper autoscroll uses combined bottom, no write/toggle/navigation',flush=True)


if __name__=='__main__':
    with TemporaryDirectory(prefix='haftalik-header-') as directory:
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory));Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                url=f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                layout_scrolling(browser,url);forms_layers(browser,url);drag_limits(browser,url)
                browser.close()
        finally:server.shutdown();server.server_close()
