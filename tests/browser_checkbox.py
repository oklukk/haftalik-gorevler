"""Checkbox geometry against pinned main, real layout and native input."""
from datetime import datetime
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zoneinfo import ZoneInfo
import io
import json
import shutil
import subprocess
import tarfile
from playwright.sync_api import sync_playwright, expect
from browser_smoke import ROOT, KEY, QuietHandler

BASELINE = '1472d2443216539fa25bec0b3d3557dd3c484a33'
WIDTHS = [320, 360, 375, 390, 412, 768]
SEED = [dict(id=f'{state}-{lines}', date='2026-11-12',
             text='\n'.join(f'Satır {i+1}' for i in range(lines)), completed=state == 'done')
        for state in ['pending', 'done'] for lines in [1, 2, 3, 4, 10, 20]]
SEED += [dict(id=id, date='2026-11-12', text=text, completed=False) for id, text in [
    ('bullets', 'Alışveriş\n• Süt\n• Ekmek\n• '),
    ('wrap', 'Uzun Türkçe görev metni: İstanbul için hazırlanan belgeleri ve yapılacak işleri dikkatle gözden geçirip toplantıya götür.'),
    ('wrap-long', 'Uzun Türkçe görev, anlamlı boşluklar ve satır kaydırma. ' * 18)]]
SEED += [dict(id='carry', date='2026-11-09', text='Devreden görev', completed=False),
         dict(id='carry-long', date='2026-11-09', text='\n'.join(['Devreden satır']*10), completed=False)]


def load(browser, url, width, monitor=False):
    context = browser.new_context(viewport={'width': width, 'height': 844}, is_mobile=True,
                                  has_touch=True, locale='tr-TR', timezone_id='Europe/Istanbul')
    page = context.new_page()
    if monitor:
        page.add_init_script('''window.observedTexts=new Set();window.textResizeDeliveries=0;
          const NativeResizeObserver=ResizeObserver;
          window.ResizeObserver=class extends NativeResizeObserver {
            constructor(callback){super((entries,observer)=>{if(entries.some(e=>e.target.matches('.task-edit-target')))textResizeDeliveries++;callback(entries,observer);});}
            observe(n,options){if(n.matches('.task-edit-target'))observedTexts.add(n);super.observe(n,options);}
            unobserve(n){observedTexts.delete(n);super.unobserve(n);}
          };''')
    page.clock.install(time=datetime(2026, 11, 12, 12, tzinfo=ZoneInfo('Europe/Istanbul')))
    page.add_init_script('const seedKey="haftalik-gorevler:v1:"+location.pathname; if(!localStorage.getItem(seedKey))localStorage.setItem(seedKey,'+json.dumps(json.dumps(SEED))+');')
    page.goto(url)
    page.evaluate('navigator.serviceWorker.ready')
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    page.wait_for_timeout(80)
    return context, page


def geometry(page):
    return page.locator('.today .task').evaluate_all('''nodes=>nodes.map(n=>{
      const row=n.parentElement.getBoundingClientRect(), edit=n.querySelector('.task-edit-target'),
        toggle=n.querySelector('.task-toggle'), mark=n.querySelector('.task-mark'),more=n.parentElement.querySelector('.task-more');
      const r=e=>{const b=e.getBoundingClientRect();return {x:b.x,y:b.y-row.y,w:b.width,h:b.height};};
      const s=getComputedStyle(edit), height=edit.clientHeight-parseFloat(s.paddingTop)-parseFloat(s.paddingBottom),
        line=parseFloat(s.lineHeight), m=mark.getBoundingClientRect(), icon=mark.querySelector(n.dataset.completed==='true'?'.icon-check':'.icon-circle');
      return {id:n.dataset.taskId, completed:n.dataset.completed, row:{x:row.x,w:row.width,h:row.height},
        edit:r(edit), text:r(n.querySelector('.task-text')), toggle:r(toggle),mark:r(mark),more:r(more),icon:r(icon),
        contentHeight:height,line,font:s.fontSize,offset:m.y+m.height/2-(edit.getBoundingClientRect().top+parseFloat(s.paddingTop)+line/2),
        transform:getComputedStyle(toggle).transform, radius:getComputedStyle(mark).borderRadius};
    })''')


def compare(browser, before, after):
    measurements=[]
    for width in WIDTHS:
        pair=[]
        for name,url in [('before',before),('after',after)]:
            context,page=load(browser,url,width)
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            nav=page.locator('.week-nav').evaluate('''n=>{const s=getComputedStyle(n),r=n.getBoundingClientRect(),
              summary=n.querySelector('.week-summary').getBoundingClientRect();return {px:parseFloat(s.paddingLeft),py:parseFloat(s.paddingTop),gap:parseFloat(s.gap),h:r.height,
              center:r.x+r.width/2,summaryCenter:summary.x+summary.width/2,header:document.querySelector('.page-header').getBoundingClientRect().height,
              brand:document.querySelector('.app-heading').getBoundingClientRect().height,arrows:[...n.querySelectorAll('.week-arrow')].map(e=>[e.offsetWidth,e.offsetHeight])};}''')
            assert nav['px']==(5 if name=='before' else 3) and nav['py']==2 and nav['gap']==6
            assert nav['h']==(56 if name=='before' else 52) and nav['header']==108 and nav['brand']==(48 if name=='before' else 52) and nav['arrows']==[[44,44],[44,44]]
            assert nav['center']==nav['summaryCenter']
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            current=geometry(page)
            for m in current:
                assert m['mark']['w']==m['mark']['h']==(22 if name=='before' else 28),m
                assert m['toggle']['w']==m['toggle']['h']==44 and m['radius']=='50%',m
                assert m['more']['w']==44 and m['font']=='14px' and m['line']==22,m
                assert m['mark']['x']+m['mark']['w']/2==m['toggle']['x']+22,m
                assert m['mark']['y']+m['mark']['h']/2==m['toggle']['y']+22,m
                assert m['icon']==m['mark'],m
                expected=min(22,max(0,(m['contentHeight']-22)/2)) if name=='after' else 0
                assert abs(m['offset']-expected)<.1,(m,expected)
                assert m['toggle']['y']>=0 and m['toggle']['y']+44<=m['row']['h'],m
                assert m['toggle']['x']+44<=m['edit']['x']+1,m
            if name=='after':
                for state in ['pending','done']:
                    for lines in [1,2,3,4,10,20]:
                        m=next(m for m in current if m['id']==f'{state}-{lines}')
                        assert m['contentHeight']==lines*22 and m['offset']==min(22,(lines-1)*11),m
                # Resize existing text in place, without rebuilding rows.
                page.set_viewport_size({'width':320 if width>320 else 768,'height':844})
                page.wait_for_timeout(80)
                for m in geometry(page):
                    assert abs(m['offset']-min(22,max(0,(m['contentHeight']-22)/2)))<.1,m
                page.set_viewport_size({'width':width,'height':844});page.wait_for_timeout(80)
            pair.append(current)
            if width in [320,390]:
                page.locator('.today').evaluate('(n)=>n.scrollIntoView({block:"start",behavior:"instant"})')
                page.screenshot(path=f'/tmp/checkbox-{name}-{width}.png')
                for id in ['pending-2','pending-3','pending-4','pending-20','bullets','wrap','carry']:
                    row=page.locator(f'.today [data-task-id="{id}"]').locator('..')
                    row.evaluate('(n)=>scrollTo(0,n.getBoundingClientRect().top+scrollY-116)')
                    r=row.bounding_box()
                    page.screenshot(path=f'/tmp/checkbox-{name}-{width}-{id}.png',clip={'x':max(0,r['x']-11),'y':r['y'],'width':r['width']+22,'height':r['height']})
            assert not errors,errors
            context.close()
        for a,b in zip(*pair):
            for field in ['id','completed','row','edit','text','more','contentHeight','line','font']:
                assert a[field]==b[field],(width,field,a,b)
            assert a['toggle']['x']==b['toggle']['x'],(width,a,b)
        measurements.append({'width':width,'before':pair[0],'after':pair[1]})
    Path('/tmp/checkbox-measurements.json').write_text(json.dumps(measurements,ensure_ascii=False,indent=2))
    print('PASS: pinned main vs candidate, 6 widths; unchanged text x/width/wrapping/row heights/more and 44px hit x; nav 3px/2px/6px/52px and header 108px',flush=True)
    print('PASS: pending/completed 1/2/3/4/10/20 lines, lists, wrapping, carryover date; exact 0/11/22px capped centers and resize; marks 28px, centered checks/hits, no neighbouring-row overlap',flush=True)


def native_input(browser,url):
    context,page=load(browser,url,390,monitor=True)
    # Native tap on the relocated mark (three lines) completes without moving.
    row=lambda id:page.locator(f'.today [data-task-id="{id}"]')
    row('pending-3').scroll_into_view_if_needed()
    before=page.evaluate('(k)=>localStorage.getItem(k)',KEY)
    order=page.locator('.today .daily-tasks .task').evaluate_all('(ns)=>ns.map(n=>n.dataset.taskId)')
    mark=row('pending-3').locator('.task-mark');r=mark.bounding_box()
    page.touchscreen.tap(r['x']+14,r['y']+14)
    expect(row('pending-3')).to_have_attribute('data-completed','true')
    assert page.locator('.today .daily-tasks .task').evaluate_all('(ns)=>ns.map(n=>n.dataset.taskId)')==order
    assert json.loads(page.evaluate('(k)=>localStorage.getItem(k)',KEY))==[
        {**t,'completed':True} if t['id']=='pending-3' else t for t in json.loads(before)]
    expect(page.locator('.today .day-count')).to_have_text('7/15 tamamlandı')
    expect(page.locator('.day-progress')).to_have_attribute('aria-valuenow',str(7/15*100))
    row('pending-3').locator('.task-toggle').focus();page.keyboard.press('Space')
    expect(row('pending-3')).to_have_attribute('data-completed','false')
    assert json.loads(page.evaluate('(k)=>localStorage.getItem(k)',KEY))==json.loads(before)
    before=page.evaluate('(k)=>localStorage.getItem(k)',KEY)
    # Long press on the actual shifted circle consumes release, without edit/toggle.
    for mode in ['touch','mouse']:
        mark=row('pending-3').locator('.task-mark');mark.scroll_into_view_if_needed();r=mark.bounding_box()
        client=context.new_cdp_session(page)
        if mode=='touch':client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':r['x']+14,'y':r['y']+14,'id':1}]})
        else:page.mouse.move(r['x']+14,r['y']+14);page.mouse.down()
        page.wait_for_timeout(450);expect(row('pending-3').locator('..')).to_have_class('task-row is-dragging')
        if mode=='touch':client.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
        else:page.mouse.up()
        assert page.evaluate('(k)=>localStorage.getItem(k)',KEY)==before
        expect(page.locator('.task-edit')).to_have_count(0)
    # Different row heights and mixed completion slots, from the actual mark.
    row('pending-2').locator('.task-toggle').tap()
    page.evaluate('scrollTo(0,document.querySelector(".today").getBoundingClientRect().top+scrollY-120)')
    page.evaluate('(key)=>{window.taskWrites=0;const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)taskWrites++;return set.call(this,k,v)}}',KEY)
    def point(id):
        r=row(id).locator('.task-mark').bounding_box()
        return {'x':r['x']+14,'y':r['y']+5,'id':1}
    for target,valid in [('pending-2',False),('pending-1',True)]:
        before=page.evaluate('(k)=>localStorage.getItem(k)',KEY)
        source=point('pending-3');destination=point(target)
        client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[source]})
        page.wait_for_timeout(450)
        expect(row('pending-3').locator('..')).to_have_class('task-row is-dragging')
        client.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[destination]})
        page.wait_for_timeout(60)
        assert page.evaluate('taskWrites')==0
        client.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
        if valid:
            assert page.evaluate('taskWrites')==1
            assert page.locator('.today .daily-tasks .task').evaluate_all('(ns)=>ns.slice(0,3).map(n=>n.dataset.taskId)')==['pending-3','pending-2','pending-1']
        else:assert page.evaluate('(k)=>localStorage.getItem(k)',KEY)==before
    page.wait_for_timeout(80)
    assert page.evaluate('observedTexts.size===document.querySelectorAll(".task-edit-target").length && [...observedTexts].every(n=>n.isConnected)')
    deliveries=page.evaluate('textResizeDeliveries')
    for y in [100,300,50]:page.evaluate('(y)=>scrollTo(0,y)',y);page.wait_for_timeout(40)
    assert page.evaluate('textResizeDeliveries')==deliveries
    context.close()
    print('PASS: native touch on shifted circle, keyboard undo, immediate counters/progress/persistence, stable session order, native mouse/touch 450ms no-move release; mixed-height/group drag rejects invalid target and saves valid move once',flush=True)


if __name__=='__main__':
    with TemporaryDirectory(prefix='haftalik-checkbox-') as directory:
        before=Path(directory)/'baseline';before.mkdir()
        archive=subprocess.check_output(['git','archive',BASELINE],cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:tar.extractall(before,filter='data')
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory))
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                origin=f'http://127.0.0.1:{server.server_port}'
                compare(browser,origin+'/baseline/',origin+'/haftalik-gorevler/')
                native_input(browser,origin+'/haftalik-gorevler/')
                browser.close()
        finally:server.shutdown();server.server_close()
