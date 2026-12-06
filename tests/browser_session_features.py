"""Foreground ordering, mixed-group native drag, sticky settings and clipboard."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json
import shutil
from playwright.sync_api import sync_playwright, expect
from browser_smoke import replace_fixture, settle_writes, ROOT, KEY, QuietHandler
from browser_interactions import load, edit_task

WIDTHS=[320,360,375,390,412,768]
TITLES={'help':'Yardım','privacy':'Gizlilik ve Veri Güvenliği','terms':'Kullanım Koşulları','about':'Hakkında ve İletişim'}


def settings_checks(browser,url):
    context,page=load(browser,url)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.locator('.today .add').tap();page.locator('.editor textarea').fill('Ayarlar sırasında korunan taslak')
    page.locator('.settings-button').scroll_into_view_if_needed();app_y=page.evaluate('scrollY')
    page.locator('.settings-button').tap()
    def heading_visible():
        sheet=page.locator('.settings-sheet').bounding_box();heading=page.locator('.settings-sheet > .sheet-heading').bounding_box()
        assert abs(heading['y']-sheet['y']-1)<=2,(sheet,heading)
        for selector in ['.sheet-close','.sheet-back']:
            node=page.locator(selector)
            if node.is_visible():
                box=node.bounding_box();assert box['width']>=44 and box['height']>=44
                assert box['y']>=heading['y'] and box['y']+box['height']<=heading['y']+heading['height']+1
        assert page.locator('.sheet-heading h2').bounding_box()['width']>40
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert page.locator('.settings-sheet').evaluate('(n)=>n.scrollWidth<=n.clientWidth')
        assert page.locator('.settings-sheet > .sheet-heading').evaluate('(n)=>getComputedStyle(n).backgroundColor')=='rgb(248, 249, 245)'
    for width in WIDTHS:
        for height in [568,667]:
            page.set_viewport_size({'width':width,'height':height})
            assert page.locator('.settings-content').evaluate('(n)=>n.lastElementChild.matches(".app-version")')
            for selector in ['.settings-section-title']:
                assert page.locator(selector).evaluate_all('(nodes)=>nodes.every(n=>getComputedStyle(n).fontSize==="13px"&&getComputedStyle(n).fontWeight==="500")')
            page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop=n.scrollHeight')
            heading_visible()
            version=page.locator('.app-version').bounding_box();sheet=page.locator('.settings-sheet').bounding_box()
            assert abs(version['x']+version['width']/2-sheet['x']-sheet['width']/2)<=1
            if width==320 and height==568:page.screenshot(path='/tmp/session-settings-320.png')
            for name,title in TITLES.items():
                entry=page.locator(f'.information-{name}');entry.scroll_into_view_if_needed()
                menu_y=page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop')
                entry.tap();expect(page.locator('#settings-title')).to_have_text(title)
                expect(page.locator('#settings-title')).to_be_focused()
                assert page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop')==0
                if name=='help':
                    for summary in page.locator('summary').all():summary.click()
                    expect(page.locator('details').nth(2)).to_contain_text('silme tuşuna')
                page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop=n.scrollHeight');heading_visible()
                if name=='privacy' and width in [320,390] and height==568:page.screenshot(path=f'/tmp/session-privacy-{width}.png')
                page.locator('.sheet-back').tap();expect(entry).to_be_focused()
                assert abs(page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop')-menu_y)<=1
    # Leaving the operation screen cancels its pending import before Help.
    with page.expect_download() as event:page.locator('.export-backup').click()
    raw=Path(event.value.path()).read_bytes()
    page.locator('.backup-file').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':raw})
    page.locator('.restore-mode').select_option('replace')
    page.locator('.sheet-back').click();expect(page.locator('.import-backup')).to_be_focused()
    page.locator('.information-help').click();page.locator('.sheet-back').click()
    expect(page.locator('.restore-mode')).to_have_value('merge');expect(page.locator('.restore-preview')).to_be_hidden()
    page.keyboard.press('Escape');settle_writes(page);page.wait_for_function('document.body.style.position!=="fixed"')
    expect(page.locator('.settings-button')).to_be_focused()
    # Viewport resizes can clamp the original scroll; closing must still avoid a jump.
    expect(page.locator('.editor textarea')).to_have_value('Ayarlar sırasında korunan taslak')
    page.locator('.editor .edit-cancel').click()
    assert not errors,errors;context.close()
    print('PASS: sticky Settings+4 screens at 6 widths/568+667 heights, opaque/wrapping header, 44px controls, 13px/500 sections, last centered version, scroll/focus, draft and restore preview',flush=True)


def session_checks(browser,url,mobile):
    context,page=load(browser,url,mobile=mobile)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    seed=page.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',KEY)
    seed[0]['text']='Uzun görev A\n• Süt\n• Ekmek'
    seed.append({'id':'friday','date':'2026-11-13','text':'Cuma','completed':False})
    replace_fixture(page,seed);page.reload()
    page.evaluate('''key=>{window.writes=0;window.originalSet=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){if(k===key)writes++;return originalSet.call(this,k,v);};}''',KEY)
    def stored():return page.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',KEY)
    def visible():return page.locator('.today .daily-tasks .task').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.taskId)')
    def task(id):return page.locator(f'.daily-tasks [data-task-id="{id}"]')
    def activate(node):node.tap() if mobile else node.click();settle_writes(page)
    def toggle(id):
        node=task(id).locator('.task-toggle');node.scroll_into_view_if_needed();y=page.evaluate('scrollY')
        activate(node);expect(task(id).locator('.task-toggle')).to_be_focused()
        assert abs(page.evaluate('scrollY')-y)<=1
    initial=visible();assert initial==['A','C','E','B','D']
    for id in ['A','C','E']:
        toggle(id);assert visible()==initial;assert next(t for t in stored() if t['id']==id)['completed']
    expect(page.locator('.today .day-count')).to_have_text('5/5 tamamlandı')
    expect(page.locator('.day-progress')).to_have_attribute('aria-valuenow','100')
    for id in ['A','E']:toggle(id)
    assert visible()==initial
    expect(page.locator('.today .day-count')).to_have_text('3/5 tamamlandı')
    expect(page.locator('.day-progress')).to_have_attribute('aria-valuenow','60')
    task('D').locator('.task-toggle').focus();page.keyboard.press('Alt+ArrowUp');settle_writes(page)
    assert visible()==['A','C','E','D','B']
    assert [t['id'] for t in stored() if t['date']=='2026-11-12' and t['completed']]==['C','D','B']
    task('C').locator('.task-toggle').focus();page.keyboard.press('Alt+ArrowDown');settle_writes(page)
    assert visible()==['A','D','E','C','B']
    client=context.new_cdp_session(page)
    def point(node,f=.5):
        box=node.bounding_box();return {'x':box['x']+min(60,box['width']/2),'y':box['y']+box['height']*f,'id':1}
    def start(id):
        page.locator('.today').evaluate('(n)=>n.scrollIntoView({block:"start",behavior:"instant"})');page.wait_for_timeout(80)
        p=point(task(id));
        if mobile:client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[p]})
        else:page.mouse.move(p['x'],p['y']);page.mouse.down()
        page.wait_for_timeout(450);expect(page.locator('.is-dragging')).to_have_count(1)
    def move(id,f=.15):
        p=point(task(id),f)
        if mobile:client.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[p]})
        else:page.mouse.move(p['x'],p['y'])
        page.wait_for_timeout(50)
    def end(cancel=False):
        if mobile:client.send('Input.dispatchTouchEvent',{'type':'touchCancel' if cancel else 'touchEnd','touchPoints':[]})
        else:
            if cancel:page.keyboard.press('Escape');settle_writes(page)
            page.mouse.up();settle_writes(page)
        page.wait_for_timeout(80)
    # Mixed groups with unequal row heights: other-group rows never transform.
    before=stored();count=page.evaluate('writes');start('E')
    frozen={id:task(id).bounding_box()['y'] for id in ['D','C','B']}
    move('A')
    for id,y in frozen.items():assert abs(task(id).bounding_box()['y']-y)<=1
    page.screenshot(path='/tmp/session-mixed-drag.png')
    end();assert visible()==['E','D','A','C','B'];assert page.evaluate('writes')==count+1
    assert all(t['text']==next(old['text'] for old in before if old['id']==t['id']) for t in stored())
    assert page.locator('.daily-tasks .task-row').evaluate_all('(rows)=>rows.every(n=>!n.style.clipPath&&!n.style.transform)')
    start('B');frozen={id:task(id).bounding_box()['y'] for id in ['E','A']};move('D')
    for id,y in frozen.items():assert abs(task(id).bounding_box()['y']-y)<=1
    end();assert visible()==['E','B','A','D','C']
    before=stored();count=page.evaluate('writes');start('E');move('D');end()
    assert stored()==before and page.evaluate('writes')==count
    start('E');move('friday');end();assert stored()==before
    start('A');move('E');end(cancel=True);assert stored()==before
    start('A');move('E');page.evaluate('dispatchEvent(new Event("blur"))');end();assert stored()==before
    page.evaluate('''key=>{window.quotaSet=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)throw new DOMException('quota','QuotaExceededError');return quotaSet.call(this,k,v);};}''',KEY)
    old_view=visible();start('A');move('E');end();assert stored()==before and visible()==old_view
    page.evaluate('()=>{Storage.prototype.setItem=window.quotaSet;}')
    # The visual order survives CRUD, navigation, and both kinds of dialogs.
    activate(page.locator('.today .add'));page.locator('.editor textarea').fill('Yeni görev');activate(page.locator('.edit-save'))
    new=stored()[-1];assert visible()==['E','B','A',new['id'],'D','C']
    edit_task(page,task('A'));page.locator('.task-edit textarea').fill('Düzenlenen A');activate(page.locator('.edit-save'))
    assert visible()==['E','B','A',new['id'],'D','C']
    def menu(id):activate(task(id).locator('..').locator('.task-more'))
    menu(new['id']);activate(page.locator('.task-delete-action'));activate(page.locator('.task-delete-confirm'))
    assert visible()==old_view
    menu('A');activate(page.locator('.task-date-action'));page.locator('.task-date-input').fill('2026-11-13');activate(page.locator('.task-date-save'))
    assert visible()==[id for id in old_view if id!='A']
    assert page.locator('#day-2026-11-13 .daily-tasks .task').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.taskId)')==['friday','A']
    activate(page.locator('#day-2026-11-13 [data-task-id="A"]').locator('..').locator('.task-more'))
    activate(page.locator('.task-date-action'));page.locator('.task-date-input').fill('2026-11-12');activate(page.locator('.task-date-save'))
    held=visible()
    activate(page.locator('.previous-week'));activate(page.locator('.next-week'));assert visible()==held
    activate(page.locator('.today .day-title'));activate(page.locator('.today-button'));assert visible()==held
    activate(page.locator('.settings-button'));activate(page.locator('.information-help'));activate(page.locator('.sheet-back'));activate(page.locator('.sheet-close'))
    assert visible()==held
    menu('A');activate(page.locator('.task-sheet-close'));assert visible()==held
    page.evaluate('Object.defineProperty(navigator,"clipboard",{configurable:true,value:{writeText:text=>{window.copiedText=text;return Promise.resolve();}}})')
    before=stored();menu('A');activate(page.locator('.task-copy-action'))
    expect(page.locator('.task-sheet')).not_to_be_visible();assert visible()==held and stored()==before
    assert page.evaluate('window.copiedText')==next(t['text'] for t in before if t['id']=='A')
    carry=page.locator('.carry-tasks [data-task-id="past"] .task-toggle');activate(carry)
    expect(page.locator('.carry-tasks [data-task-id="past"]')).to_have_attribute('data-completed','true')
    activate(page.locator('.settings-button'));activate(page.locator('.sheet-close'))
    expect(page.locator('.carry-tasks [data-task-id="past"]')).to_have_count(1)
    records=stored();normal=[t['id'] for status in [False,True] for t in records if t['date']=='2026-11-12' and t['completed']==status]
    page.evaluate('''()=>{Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));window.dispatchEvent(new Event('pagehide'));
      Object.defineProperty(document,'hidden',{value:false,configurable:true});document.dispatchEvent(new Event('visibilitychange'));}''')
    assert visible()==normal and stored()==records
    expect(page.locator('.carry-tasks [data-task-id="past"]')).to_have_count(0)
    page.reload();assert visible()==normal and stored()==records
    # An invalid/quota-blocked editor is the same live DOM node on return, even
    # when normal grouping moves its row. Its unsaved text/focus must survive.
    toggle('E');records=stored();edit_task(page,task('A'))
    field=page.locator('.task-edit textarea');field.fill('• ')
    def background():
        page.evaluate('''()=>{Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));
          Object.defineProperty(document,'hidden',{value:false,configurable:true});document.dispatchEvent(new Event('visibilitychange'));}''')
    background();expect(field).to_have_value('• ');expect(field).to_be_focused();assert stored()==records
    activate(page.locator('.edit-cancel'))
    edit_task(page,task('A'));field=page.locator('.task-edit textarea');field.fill('Kota taslağı\n• ')
    page.evaluate('''key=>{window.resumeSet=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)throw new DOMException('quota','QuotaExceededError');return resumeSet.call(this,k,v);};}''',KEY)
    background();expect(field).to_have_value('Kota taslağı\n• ');expect(field).to_be_focused();assert stored()==records
    page.evaluate('()=>{Storage.prototype.setItem=window.resumeSet;}');activate(page.locator('.edit-cancel'))
    assert page.evaluate('Object.keys(localStorage)')==[KEY]
    assert not errors,errors;context.close()
    print('PASS: foreground completion/undo/counters/progress, mixed keyboard+native drag/other-slot geometry/cancel/quota, CRUD/date/weeks/dialogs, carryover, hidden/reload normal order, durable data ('+('touch' if mobile else 'mouse')+')',flush=True)


def clipboard_checks(browser,url,mobile):
    context,page=load(browser,url,mobile=mobile)
    context.grant_permissions(['clipboard-read','clipboard-write'])
    texts=['İstanbul — tek satır','Birinci\nİkinci','Alışveriş\n  • Süt\n• Ekmek\n• ']
    seed=[{'id':f'copy{i}','date':'2026-11-12','text':text,'completed':i==1} for i,text in enumerate(texts)]
    seed.append({'id':'carry-copy','date':'2026-11-01','text':texts[2],'completed':False})
    replace_fixture(page,seed);page.reload()
    page.evaluate('''key=>{window.copyWrites=0;const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)copyWrites++;return set.call(this,k,v);};}''',KEY)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    def raw():return page.evaluate('(k)=>localStorage.getItem(k)',KEY)
    before=raw();order=page.locator('.today .task').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.taskId)')
    def activate(node):node.tap() if mobile else node.click();settle_writes(page)
    def menu(id):
        more=page.locator(f'[data-task-id="{id}"]').locator('..').locator('.task-more');more.scroll_into_view_if_needed()
        y=page.evaluate('scrollY');activate(more)
        expect(page.locator('.task-menu-action')).to_have_text(['Görevi Düzenle','Görevi Kopyala','Tarihini Değiştir','Görevi Sil'])
        return y
    for task in seed:
        y=menu(task['id']);copy=page.locator('.task-copy-action')
        if mobile:copy.tap()
        else:copy.focus();page.keyboard.press('Enter');settle_writes(page)
        expect(page.locator('.task-sheet')).not_to_be_visible();page.wait_for_function('document.body.style.position!=="fixed"')
        expect(page.locator('.copy-notice')).to_have_text('Görev metni kopyalandı.')
        assert page.evaluate('navigator.clipboard.readText()')==task['text']
        assert abs(page.evaluate('scrollY')-y)<=1 and raw()==before
        assert page.locator('.today .task').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.taskId)')==order
    assert page.locator('.copy-announcement').get_attribute('role')=='status'
    expect(page.locator('.copy-announcement')).to_have_text('Görev metni kopyalandı.')
    page.clock.fast_forward(3600);expect(page.locator('.copy-notice')).to_be_hidden()
    # A denial keeps the menu open and exposes an exact, read-only fallback.
    page.evaluate('Object.defineProperty(navigator,"clipboard",{configurable:true,value:{writeText:()=>Promise.reject(new Error("denied"))}})')
    menu('copy2');activate(page.locator('.task-copy-action'))
    expect(page.locator('.task-sheet')).to_be_visible();expect(page.locator('.copy-notice')).to_be_hidden()
    expect(page.locator('.task-menu-status')).to_contain_text('Panoya kopyalanamadı')
    field=page.locator('.task-copy-text');expect(field).to_have_value(texts[2]);assert field.evaluate('(n)=>n.readOnly')
    expect(field).to_have_attribute('aria-describedby','task-copy-status')
    expect(page.locator('#task-copy-status')).to_have_attribute('role','alert')
    for width in WIDTHS:
        page.set_viewport_size({'width':width,'height':568})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert field.bounding_box()['height']<=568*.35+1
    page.screenshot(path='/tmp/session-copy-fallback.png')
    activate(page.locator('.task-copy-back'));expect(page.locator('.task-copy-action')).to_be_focused();assert raw()==before
    activate(page.locator('.task-sheet-close'))
    page.evaluate('Object.defineProperty(navigator,"clipboard",{configurable:true,value:undefined})')
    menu('copy2');activate(page.locator('.task-copy-action'))
    expect(page.locator('.task-copy-text')).to_have_value(texts[2]);expect(page.locator('.copy-notice')).to_be_hidden()
    activate(page.locator('.task-copy-back'));activate(page.locator('.task-sheet-close'))
    # Resolving an old request must never close a subsequently opened menu.
    page.evaluate('Object.defineProperty(navigator,"clipboard",{configurable:true,value:{writeText:()=>new Promise(resolve=>window.finishCopy=resolve)}})')
    menu('copy0');activate(page.locator('.task-copy-action'));expect(page.locator('.task-copy-action')).to_be_disabled()
    expect(page.locator('.copy-notice')).to_be_hidden();activate(page.locator('.task-sheet-close'));menu('copy1')
    page.evaluate('window.finishCopy()');expect(page.locator('.task-sheet')).to_be_visible();expect(page.locator('.copy-notice')).to_be_hidden()
    page.keyboard.press('Escape');settle_writes(page);assert raw()==before
    assert page.evaluate('copyWrites')==0
    assert not errors,errors;context.close()
    print('PASS: real Clipboard API exact single/multiline/indents/trailing bullet/completed/carryover, keyboard+touch, success/denial/read-only fallback/stale async, no task/order writes ('+('touch' if mobile else 'mouse')+')',flush=True)


if __name__=='__main__':
    with TemporaryDirectory(prefix='haftalik-session-') as directory:
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory));Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                url=f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                settings_checks(browser,url)
                for mobile in [False,True]:session_checks(browser,url,mobile);clipboard_checks(browser,url,mobile)
                browser.close()
        finally:server.shutdown();server.server_close()
