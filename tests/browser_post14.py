"""PR #14 follow-up regressions using native Chromium pointer/keyboard events."""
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


def interactions(browser,url,mobile):
    context,page=load(browser,url,mobile=mobile)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    def stored():return page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)
    def task(id):return page.locator(f'{".carry-tasks" if id=="past" else ".today"} [data-task-id="{id}"]')
    def activate(n):n.tap() if mobile else n.click();settle_writes(page)
    before=stored()
    page.evaluate('(key)=>{window.taskWrites=0;const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)taskWrites++;return set.call(this,k,v)}}',KEY)
    for id in ['A','past']:
        expect(task(id).locator('button')).to_have_count(1)
        assert task(id).locator('.task-toggle').bounding_box()['height']>=44
        count=page.evaluate('taskWrites')
        activate(task(id).locator('.task-text'))
        assert page.evaluate('taskWrites')==count+1
        expect(task(id).locator('.task-toggle')).to_have_attribute('aria-pressed','true')
        expect(page.locator('.task-edit')).to_have_count(0)
        activate(task(id).locator('.task-mark'));assert stored()==before
        assert page.evaluate('taskWrites')==count+2
        activate(task(id).locator('..').locator('.task-more'))
        for selector,label in [('.task-edit-action','Görevi Düzenle'),('.task-copy-action','Görevi Kopyala'),('.task-date-action','Tarihini Değiştir'),('.task-delete-action','Görevi Sil')]:
            expect(page.locator(selector)).to_have_text(label)
        assert stored()==before
        activate(page.locator('.task-edit-action'))
        expect(page.locator('.task-edit textarea')).to_have_value('Devreden görev' if id=='past' else 'Görev A')
        page.locator('.edit-cancel').click()
    task('A').locator('.task-toggle').focus();page.keyboard.press('Space');settle_writes(page)
    expect(task('A').locator('.task-toggle')).to_have_attribute('aria-pressed','true')
    page.keyboard.press('Enter');settle_writes(page);assert stored()==before
    expect(task('A').locator('.task-toggle')).to_be_focused()
    client=context.new_cdp_session(page)
    for id in ['A','past']:
        for selector in ['.task-text','.task-mark']:
            task(id).scroll_into_view_if_needed()
            box=task(id).locator(selector).bounding_box()
            point={'x':box['x']+box['width']/2,'y':box['y']+box['height']/2,'id':1}
            if mobile:client.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[point]})
            else:page.mouse.move(point['x'],point['y']);page.mouse.down()
            page.wait_for_timeout(450);expect(page.locator('.is-dragging')).to_have_count(1 if id=='A' else 0)
            if mobile:client.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});settle_writes(page)
            else:page.mouse.up();settle_writes(page)
            expect(page.locator('.task-edit')).to_have_count(0);assert stored()==before
            activate(task(id).locator('.task-text'));activate(task(id).locator('.task-mark'));assert stored()==before
    page.locator('.today .add').click();page.locator('.editor textarea').fill('Geçişte kaydedilen taslak')
    activate(task('A').locator('.task-text'));expect(page.locator('.task-edit')).to_have_count(0)
    assert stored()[-1]['text']=='Geçişte kaydedilen taslak'
    edit_task(page,task('A'));page.locator('.task-edit textarea').fill('A düzenlendi')
    activate(task('C').locator('.task-text'));expect(page.locator('.task-edit')).to_have_count(0)
    assert next(t for t in stored() if t['id']=='A')['text']=='A düzenlendi'
    assert next(t for t in stored() if t['id']=='C')['completed']
    assert not errors,errors
    context.close();print('PASS: unified text/circle completion, carryover, menu editing, keyboard, 450ms consumed holds and open-form autosave ('+('touch' if mobile else 'mouse')+')',flush=True)


def text_context(browser,url,mobile):
    context,page=load(browser,url,mobile=mobile)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    def open_form(kind):
        if kind=='editor':page.locator('.today .add').click()
        else:edit_task(page,page.locator('.today [data-task-id="A"]'))
        field=page.locator(f'.{kind} textarea');field.fill('');return field
    def list_click():
        page.locator('.edit-list').tap() if mobile else page.locator('.edit-list').click()
    for kind in ['editor','task-edit']:
        field=open_form(kind)
        expect(field).to_have_attribute('autocapitalize','sentences')
        if kind=='editor':expect(page.locator('.editor .task-mark')).to_have_count(0)
        list_click()
        field.type('süt');field.press('Enter');field.type('ekmek');field.press('Enter');field.type('istanbul');field.press('Enter');field.type('ıhlamur')
        expect(field).to_have_value('• Süt\n• Ekmek\n• İstanbul\n• Ihlamur')
        for width in [320,375,390,412]:
            page.set_viewport_size({'width':width,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert field.evaluate('(n)=>getComputedStyle(n).fontSize')=='16px'
            if width==390:page.locator(f'.{kind}').screenshot(path=f'/tmp/post14-{kind}.png')
        page.locator('.edit-cancel').click()
        # Native Undo/Redo must include the inserted capital, then allow an
        # intentional lowercase edit by deletion/retyping or selected replacement.
        field=open_form(kind);list_click();field.type('i');expect(field).to_have_value('• İ')
        field.press('ControlOrMeta+z');expect(field).to_have_value('• ')
        field.press('ControlOrMeta+Shift+z');expect(field).to_have_value('• İ')
        field.press('Backspace');field.type('i');expect(field).to_have_value('• i')
        page.locator('.edit-cancel').click()
        field=open_form(kind);list_click();field.type('süt');field.press('Home');field.press('ArrowRight');field.press('ArrowRight');field.press('Shift+ArrowRight');field.type('s')
        expect(field).to_have_value('• süt');page.locator('.edit-cancel').click()
        field=open_form(kind);field.fill('Başlık\n• eski\nNormal')
        field.press('ArrowUp');field.press('End');expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true')
        field.press('Enter');expect(field).to_have_value('Başlık\n• eski\n• \nNormal')
        field.press('Backspace');expect(field).to_have_value('Başlık\n• eski\n\nNormal')
        expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','false')
        field.press('Backspace');expect(field).to_have_value('Başlık\n• eski\nNormal')
        expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true')
        field.press('ControlOrMeta+End');expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','false')
        field.press('Enter');expect(field).to_have_value('Başlık\n• eski\nNormal\n')
        page.locator('.edit-cancel').click()
        field=open_form(kind);list_click();client=context.new_cdp_session(page)
        client.send('Input.insertText',{'text':'istanbul\n• eski'})
        expect(field).to_have_value('• istanbul\n• eski');page.locator('.edit-cancel').click()
        field=open_form(kind);list_click();field.dispatch_event('compositionstart');field.type('i');field.dispatch_event('compositionend')
        expect(field).to_have_value('• i');page.locator('.edit-cancel').click()
    assert not errors,errors
    context.close();print('PASS: matching form alignment, 4 widths, caret-based list mode, Turkish initial caps, native Undo/Redo/lowercase override/paste/IME ('+('touch' if mobile else 'desktop')+')',flush=True)


def lifecycle(browser,url):
    context,page=load(browser,url,mobile=False)
    draft_key='haftalik-gorevler:draft:v1:/haftalik-gorevler/'
    def stored():return page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)
    def hide():
        page.evaluate('''() => {
          Object.defineProperty(document,'hidden',{configurable:true,value:true});
          document.dispatchEvent(new Event('visibilitychange'));
          dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}));
          Object.defineProperty(document,'hidden',{configurable:true,value:false});
          document.dispatchEvent(new Event('visibilitychange'));
        }''')
    before=stored();page.locator('.today .add').click();page.locator('.editor textarea').fill('Ayrılış\n• Taslak')
    page.evaluate('''(key)=>{window.writes=0;window.nativeSet=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){if(k===key)writes++;return nativeSet.call(this,k,v);};}''',KEY)
    hide();expect(page.locator('.editor')).to_have_count(0)
    assert len(stored())==len(before)+1 and page.evaluate('writes')==1
    new=stored()[-1];assert new['text']=='Ayrılış\n• Taslak'
    edit_task(page,page.locator(f'[data-task-id="{new["id"]}"]'))
    page.locator('.task-edit textarea').fill('Düzenlenen ayrılış');hide()
    expect(page.locator('.task-edit')).to_have_count(0);assert page.evaluate('writes')==2
    assert stored()[-1]=={**new,'text':'Düzenlenen ayrılış'}
    page.locator('.today .add').click();hide();assert page.evaluate('writes')==2
    # Quota blocks only durable writes, leaving a tab-local recovery journal.
    edit_task(page,page.locator(f'[data-task-id="{new["id"]}"]'))
    page.locator('.task-edit textarea').fill('Kurtarılan\n• Metin')
    snapshot=stored()
    page.evaluate('''(key)=>{Storage.prototype.setItem=function(k,v){if(k===key)throw new DOMException('quota','QuotaExceededError');return nativeSet.call(this,k,v);};}''',KEY)
    hide();expect(page.locator('.task-edit textarea')).to_have_value('Kurtarılan\n• Metin');assert stored()==snapshot
    page.reload();expect(page.locator('.task-edit textarea')).to_have_value('Kurtarılan\n• Metin')
    assert stored()==snapshot
    page.locator('.edit-cancel').click();assert page.evaluate('(k)=>sessionStorage.getItem(k)',draft_key) is None
    page.reload();expect(page.locator('.task-edit,.editor')).to_have_count(0);assert stored()==snapshot
    # A changed original is never overwritten by a recovered edit.
    edit_task(page,page.locator(f'[data-task-id="{new["id"]}"]'))
    page.locator('.task-edit textarea').fill('Çakışan taslak')
    changed=[{**t,'text':'Başka sekmede değişen görev'} if t['id']==new['id'] else t for t in snapshot]
    replace_fixture(page,changed)
    page.evaluate('''({key,tasks})=>{const set=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){if(k===key)throw new Error('quota');return set.call(this,k,v);};}''',{'key':KEY,'tasks':changed})
    page.reload();expect(page.locator('.editor textarea')).to_have_value('Çakışan taslak');assert stored()==changed
    expect(page.locator('#notice')).to_contain_text('Asıl görev değişti')
    hide();assert stored()==changed
    page.reload();expect(page.locator('.editor textarea')).to_have_value('Çakışan taslak');hide();assert stored()==changed
    page.locator('.edit-cancel').click();page.reload();expect(page.locator('.editor,.task-edit')).to_have_count(0)
    assert stored()==changed
    reviewed={'version':1,'kind':'add','id':'reviewed-new','date':'2026-11-12','text':'Açık onaylı kurtarma','start':0,'end':0,'review':True}
    page.evaluate('({key,draft})=>sessionStorage.setItem(key,JSON.stringify(draft))',{'key':draft_key,'draft':reviewed})
    page.reload();expect(page.locator('.editor textarea')).to_have_value(reviewed['text']);hide();assert stored()==changed
    page.locator('.edit-save').click();settle_writes(page);assert stored()[:-1]==changed
    assert stored()[-1]=={'id':'reviewed-new','date':reviewed['date'],'text':reviewed['text'],'completed':False}
    # Native tab close/pagehide persists the current visible value as well.
    page.locator('.today .add').click();page.locator('.editor textarea').fill('Sekme kapanırken kaydedilen')
    page.close();page=context.new_page();page.goto(url)
    expect(page.locator('.day').first).to_be_visible();settle_writes(page)
    expect(page.locator('.editor,.task-edit')).to_have_count(0)
    assert stored()[-1]['text']=='Sekme kapanırken kaydedilen'
    context.close();print('PASS: hidden/pagehide journal + single serialized write, empty/quota safety, draft recovery/cancel/conflict, native tab close',flush=True)


if __name__=='__main__':
    with TemporaryDirectory(prefix='haftalik-post14-') as directory:
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory))
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                url=f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                for mobile in [False,True]:interactions(browser,url,mobile)
                lifecycle(browser,url)
                for mobile in [False,True]:text_context(browser,url,mobile)
                browser.close()
        finally:server.shutdown();server.server_close()
