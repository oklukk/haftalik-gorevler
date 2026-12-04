"""Approved identity and compact Settings: source, pixels and real browser QA."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from math import hypot
import argparse
import io
import json
import shutil
import sys
from PIL import Image
from playwright.sync_api import sync_playwright, expect
from browser_smoke import ROOT, QuietHandler, settings_target_size
from browser_interactions import load
sys.path.insert(0, str(ROOT / 'scripts'))
from generate_icons import render, MASKABLE_SCALE

WIDTHS = [320,360,375,390,412,768,1440]
ASSETS = ['evudo-logo-v15.svg','icon.svg','icon-192.png','icon-512.png','apple-touch-icon.png','maskable-512.png']


def check_icons(browser,url):
    context,page=load(browser,url)
    image=page.locator('.brand-icon')
    assert image.evaluate('(n)=>n.tagName==="IMG" && n.complete && n.naturalWidth===1200 && n.naturalHeight===325')
    expect(image).to_have_attribute('alt','Evudo');expect(image).to_have_attribute('src','./icons/evudo-logo-v15.svg')
    expect(page).to_have_title('Evudo - Haftalık görevler')
    page.locator('.previous-week').tap();expect(page).to_have_title('Evudo - Haftalık görevler')
    page.locator('.next-week').tap();expect(page).to_have_title('Evudo - Haftalık görevler')
    assert image.bounding_box()['width']==132 and abs(image.bounding_box()['height']-35.75)<.1
    assert image.evaluate('(n)=>getComputedStyle(n).backgroundColor')=='rgba(0, 0, 0, 0)'
    expect(page.locator('.app-brand .icon-list-checks')).to_have_count(0)
    expect(page.locator('.app-title')).to_have_count(0)
    expect(page.locator('link[rel="icon"]')).to_have_attribute('href','./icons/icon.svg')
    expect(page.locator('link[rel="apple-touch-icon"]')).to_have_attribute('href','./icons/apple-touch-icon.png')
    manifest=context.request.get(url+'manifest.webmanifest').json()
    assert manifest['name']==manifest['short_name']=='Evudo'
    for item in manifest['icons']:
        response=context.request.get(url+item['src'][2:]);assert response.ok
        assert response.body()==(ROOT/item['src'][2:]).read_bytes()
    image.screenshot(path='/tmp/brand-logo-44.png')
    page.screenshot(path='/tmp/brand-stage-a.png')
    before=page.evaluate('JSON.stringify(localStorage)')
    context.set_offline(True);page.reload();expect(image).to_be_visible()
    for name in ASSETS:
        data=page.evaluate('''async name=>{const r=await fetch(new URL('icons/'+name,location.href));return [...new Uint8Array(await r.arrayBuffer())]}''',name)
        assert bytes(data)==(ROOT/'icons'/name).read_bytes(),name
    assert page.evaluate('JSON.stringify(localStorage)')==before
    context.close()
    source=(ROOT/'icons/icon.svg').read_text()
    page=browser.new_page()
    for name,size,mask in [('icon-192.png',192,False),('icon-512.png',512,False),('apple-touch-icon.png',180,False),('maskable-512.png',512,True)]:
        data=(ROOT/'icons'/name).read_bytes()
        assert render(page,source,size,mask)==data,(name,'source reproduction')
        im=Image.open(io.BytesIO(data)).convert('RGBA');assert im.size==(size,size)
        assert im.getextrema()[3]==(255,255),name
        for xy in [(0,0),(size-1,0),(0,size-1),(size-1,size-1)]:assert im.getpixel(xy)==(250,249,244,255)
        if mask:
            # Its only non-cream pixels are the unchanged symbol, including AA.
            radius=max(hypot(x+.5-size/2,y+.5-size/2) for y in range(size) for x in range(size) if im.getpixel((x,y))[:3]!=(250,249,244))
            assert radius<=size*.4,(radius,size*.4)
            print(f'PASS: maskable scale {MASKABLE_SCALE}, all symbol pixels radius {radius:.3f} <= safe radius {size*.4}',flush=True)
    # Artifact only: safe-zone guide is separate from the shipped PNG.
    import base64
    encoded=base64.b64encode((ROOT/'icons/maskable-512.png').read_bytes()).decode()
    page.set_viewport_size({'width':512,'height':512})
    page.set_content('<style>body{margin:0}.preview{position:relative;width:512px;height:512px}.safe{position:absolute;inset:10%;border:2px dashed #293d33;border-radius:50%;box-sizing:border-box}</style><div class="preview"><img width="512" height="512" src="data:image/png;base64,'+encoded+'"><div class="safe"></div></div>')
    page.screenshot(path='/tmp/brand-maskable-safe.png');page.close()
    print('PASS A: exact source-generated opaque PNGs, dimensions/corners, 132px accessible V15 logo, favicon/manifest paths, all icons available offline and unchanged tasks',flush=True)


def check_compact(browser,url):
    measurements=[]
    context,page=load(browser,url)
    for width in WIDTHS:
        for height in [568,667,844]:
            page.set_viewport_size({'width':width,'height':height});page.reload()
            expect(page.locator('.today-button')).to_be_hidden()
            m=page.evaluate('''()=>{
              const r=s=>{const n=document.querySelector(s),b=n.getBoundingClientRect(),c=getComputedStyle(n);return {width:b.width,height:b.height,x:b.x,y:b.y,padding:c.padding,bg:c.backgroundColor,font:c.fontSize};};
              return {brand:r('.app-heading'),logo:r('.brand-icon'),nav:r('.week-nav'),header:r('.page-header'),gear:r('.settings-button')};
            }''')
            assert m['brand']['height']==52 and m['nav']['height']==52 and m['header']['height']==108,m
            assert m['logo']['width']==132 and abs(m['logo']['height']-35.75)<.1,m
            assert abs(m['logo']['y']-m['brand']['y']-(52-35.75)/2)<.1
            assert m['gear']['width']==m['gear']['height']==40
            assert settings_target_size(page)=={'visual':[40,40],'target':[44,44],'hits':True}
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            if width in [320,390] and height==844:page.screenshot(path=f'/tmp/brand-home-{width}.png')
            page.locator('.settings-button').tap()
            sections=page.locator('.settings-section-title').evaluate_all('''ns=>ns.map(n=>{const s=getComputedStyle(n),i=n.querySelector('.icon').getBoundingClientRect();return {font:s.fontSize,weight:s.fontWeight,icon:[i.width,i.height]};})''')
            assert len(sections)==3 and all(s=={'font':'15px','weight':'600','icon':[19,19]} for s in sections),sections
            actions=page.locator('.sheet-action:visible').evaluate_all('''ns=>ns.map(n=>{const s=getComputedStyle(n),icons=[...n.children].filter(n=>n.classList.contains('icon')).map(n=>{const r=n.getBoundingClientRect();return {name:n.getAttribute('class'),w:r.width,h:r.height}});return {font:s.fontSize,min:s.minHeight,padding:[s.paddingTop,s.paddingRight,s.paddingBottom,s.paddingLeft],h:n.getBoundingClientRect().height,icons};})''')
            for a in actions:
                assert a['font']=='13px' and a['min']=='44px' and a['h']>=44,a
                assert a['padding']==['8px','9px','8px','9px'],a
                assert a['icons'][0]['w']==a['icons'][0]['h']==17,a
                if len(a['icons'])>1:assert a['icons'][-1]['w']==a['icons'][-1]['h']==16,a
            # Preserve the existing 20px flex basis and 18px icon height;
            # this version row is deliberately outside the compact icon rules.
            assert page.locator('.app-version .icon').evaluate('(n)=>{const r=n.getBoundingClientRect();return [r.width,r.height]}')==[20,18]
            assert page.locator('.app-version').evaluate('(n)=>getComputedStyle(n).minHeight')=='44px'
            if width==390 and height==844:
                page.screenshot(path='/tmp/brand-settings.png')
                page.locator('.settings-sheet').screenshot(path='/tmp/brand-settings-closeup.png')
            # Long labels wrap naturally; the sheet, buttons and font remain usable.
            page.locator('.information-privacy .setting-copy').evaluate('(n)=>n.textContent="Gizlilik ve Veri Güvenliği hakkında uzun bilgilendirme ve başvuru seçenekleri"')
            assert page.locator('.information-privacy').bounding_box()['height']>=44
            assert page.locator('.settings-sheet').evaluate('(n)=>n.scrollWidth<=n.clientWidth')
            measurements.append({'width':width,'height':height,'main':m,'sections':sections,'actions':actions})
            page.keyboard.press('Escape');page.wait_for_function('document.body.style.position!=="fixed"')
    # No-arrow confirmation action with one icon must stay 17px, not become 16px.
    page.locator('.settings-button').tap()
    page.locator('.activate-update').evaluate('(n)=>n.hidden=false');page.locator('.activate-update').tap()
    only=page.locator('.update-backup > .icon')
    assert only.evaluate('(n)=>n.getBoundingClientRect().width')==17
    assert page.locator('.update-backup > .icon-chevron-right').count()==0
    page.keyboard.press('Escape');page.wait_for_function('document.body.style.position!=="fixed"')
    page.set_viewport_size({'width':390,'height':844})
    page.locator('.today .task').first.locator('..').locator('.task-more').tap()
    for icon in page.locator('.task-menu-action > .icon').all():assert icon.bounding_box()['width']==icon.bounding_box()['height']==19
    for action in page.locator('.task-menu-action').all():
        assert action.evaluate('(n)=>getComputedStyle(n).minHeight')=='48px'
        assert action.evaluate('(n)=>getComputedStyle(n).padding')=='10px 9px'
    page.keyboard.press('Escape');page.wait_for_function('document.body.style.position!=="fixed"')
    page.locator('.today').evaluate('(n)=>scrollTo(0,n.getBoundingClientRect().top+scrollY+80)')
    page.screenshot(path='/tmp/brand-sticky.png')
    assert page.locator('.app-heading').bounding_box()['y']==0
    Path('/tmp/brand-measurements.json').write_text(json.dumps(measurements,ensure_ascii=False,indent=2))
    context.close()
    print('PASS B: all 13 decisions at 7 widths × 3 heights; long labels, 40px visual/44px real hit, no-arrow icon, unchanged task menu/version controls and sticky header',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--icons-only',action='store_true');args=parser.parse_args()
    with TemporaryDirectory(prefix='haftalik-brand-') as directory:
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory));Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                url=f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                check_icons(browser,url)
                if not args.icons_only:check_compact(browser,url)
                browser.close()
        finally:server.shutdown();server.server_close()
