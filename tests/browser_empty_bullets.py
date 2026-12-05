"""Native keyboard/touch checks for exiting and saving empty plain-text bullets."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json
import shutil
from playwright.sync_api import sync_playwright, expect
from browser_smoke import ROOT, KEY, QuietHandler
from browser_interactions import load, edit_task

DRAFT_KEY='haftalik-gorevler:draft:v1:/haftalik-gorevler/'
TEXT='Alışveriş\n• Süt\n• Ekmek\n• '


def check_empty_bullets(browser,url,mobile):
    context,page=load(browser,url,mobile=mobile)
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.evaluate('''key=>{
      window.taskWrites=0;const set=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){if(k===key)taskWrites++;return set.call(this,k,v);};
    }''',KEY)
    def stored():return page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)
    def activate(selector):
        node=page.locator(selector);node.tap() if mobile else node.click()
    def open_form(kind):
        activate('.today .add') if kind=='editor' else edit_task(page,page.locator('.today [data-task-id="A"]'))
        return page.locator(f'.{kind} textarea')
    def expect_caret(field,position):
        assert field.evaluate('(n)=>[n.selectionStart,n.selectionEnd]')==[position,position]
        expect(field).to_be_focused()
    baseline=stored()
    for kind in ['editor','task-edit']:
        field=open_form(kind)
        for action in ['Backspace','Enter','List']:
            field.fill(TEXT)
            expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true')
            activate('.edit-list') if action=='List' else field.press(action)
            expected=TEXT[:-2]
            expect(field).to_have_value(expected);expect_caret(field,len(expected))
            expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','false')
            # Text typed on this line is normal, and native typing Undo/Redo works.
            field.type('normal');expect(field).to_have_value(expected+'normal')
            field.press('ControlOrMeta+z');expect(field).to_have_value(expected)
            field.press('ControlOrMeta+Shift+z');expect(field).to_have_value(expected+'normal')
            field.fill(expected);activate('.edit-list')
            expect(field).to_have_value(TEXT);expect_caret(field,len(TEXT))
            expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true')
            activate('.edit-list');expect(field).to_have_value(expected)
            # Only the second Backspace joins the empty line to the earlier item.
            field.press('Backspace');expect(field).to_have_value(expected[:-1])
            expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true')
            field.press('Enter');expect(field).to_have_value(TEXT)
        for text,start in [('• \n• Son',0),('Önce\n• \nSon',5),('• Önce\n• \n• Son',7),('Normal\n• ',7)]:
            for action in ['Backspace','Delete','Enter','List']:
                field.fill(text);field.evaluate('(n,p)=>n.setSelectionRange(p,p)',start+(0 if action=='Delete' else 2))
                activate('.edit-list') if action=='List' else field.press(action)
                expect(field).to_have_value(text[:start]+text[start+2:]);expect_caret(field,start)
                expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','false')
        # Selected prefix deletion/cut must leave the line break in place.
        for action in ['Delete','ControlOrMeta+x']:
            field.fill('• Önce\n• \nSon');field.evaluate('(n)=>n.setSelectionRange(7,9)');field.press(action)
            expect(field).to_have_value('• Önce\n\nSon')
        # Soft keyboards without a cancellable event: apply their native edit
        # after beforeinput. Physical key paths above remain native browser input.
        for input_type in ['insertLineBreak','deleteContentBackward','deleteContentForward']:
            field.fill('Önce\n• \nSon')
            field.evaluate(r'''(n,type)=>{
              const p=type==='deleteContentForward'?5:7;n.setSelectionRange(p,p);
              n.dispatchEvent(new InputEvent('beforeinput',{inputType:type,bubbles:true,cancelable:false}));
              n.setRangeText(type==='insertLineBreak'?'\n':'',type==='deleteContentBackward'?p-1:p,type==='deleteContentForward'?p+1:p,'end');
              n.dispatchEvent(new InputEvent('input',{inputType:type,bubbles:true}));
            }''',input_type)
            expect(field).to_have_value('Önce\n\nSon');expect_caret(field,5)
        for width in [320,375,390,412]:
            page.set_viewport_size({'width':width,'height':844});field.fill(TEXT)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert field.evaluate('(n)=>getComputedStyle(n).fontSize')=='16px'
            for selector in ['.edit-list','.edit-cancel','.edit-save']:
                box=page.locator(selector).bounding_box();assert box['height']>=44 and box['width']>=44
            if width==390:page.locator(f'.{kind}').screenshot(path=f'/tmp/empty-bullets-{kind}.png')
        activate('.edit-cancel');assert stored()==baseline and page.evaluate('taskWrites')==0
    assert not errors,errors
    context.close()
    print('PASS: empty Backspace/Enter/List, second Backspace join, first/middle/last/normal neighbours, Delete/cut, native typing Undo/Redo, soft input, 4 widths, both forms ('+('touch' if mobile else 'mouse')+')',flush=True)


def check_persistence(browser,url,mobile):
    context,page=load(browser,url,mobile=mobile)
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    def stored():return page.evaluate('(k)=>JSON.parse(localStorage.getItem(k))',KEY)
    def activate(selector):
        node=page.locator(selector);node.tap() if mobile else node.click()
    def add(text):
        activate('.today .add');field=page.locator('.editor textarea');field.fill(text);return field
    def edit(id):
        edit_task(page,page.locator(f'.today [data-task-id="{id}"]'));return page.locator('.task-edit textarea')
    baseline=stored()
    for path in ['save','outside','lifecycle']:
        field=add(TEXT)
        if path=='save':activate('.edit-save')
        elif path=='outside':activate('.week-range')
        else:
            page.evaluate('''()=>{
              Object.defineProperty(document,'hidden',{configurable:true,value:true});
              document.dispatchEvent(new Event('visibilitychange'));window.dispatchEvent(new Event('pagehide'));
              Object.defineProperty(document,'hidden',{configurable:true,value:false});
            }''')
        expect(field).to_have_count(0);records=stored();assert records[-1]['text']==TEXT
        assert len(records)==len(baseline)+1;baseline=records
        task=records[-1];field=edit(task['id']);expect(field).to_have_value(TEXT)
        expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true')
        field.press('ControlOrMeta+End');field.type('peynir');expect(field).to_have_value(TEXT+'Peynir')
        activate('.edit-cancel');assert stored()==records
    task=baseline[-1];field=edit(task['id']);field.fill('Düzenlenen\n• Süt\n• ');activate('.edit-save')
    changed=next(t for t in stored() if t['id']==task['id'])
    assert changed=={**task,'text':'Düzenlenen\n• Süt\n• '}
    for path in ['outside','lifecycle']:
        before=stored()
        text=path+'\n• Süt\n• ';field=edit(task['id']);field.fill(text)
        if path=='outside':activate('.week-range')
        else:
            page.evaluate('''()=>{
              Object.defineProperty(document,'hidden',{configurable:true,value:true});
              document.dispatchEvent(new Event('visibilitychange'));window.dispatchEvent(new Event('pagehide'));
              Object.defineProperty(document,'hidden',{configurable:true,value:false});
            }''')
        expect(field).to_have_count(0)
        assert stored()==[{**t,'text':text} if t['id']==task['id'] else t for t in before]
        field=edit(task['id']);expect(field).to_have_value(text)
        expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true');activate('.edit-cancel')
    baseline=stored()
    # Marker-only content cannot create or overwrite a real task.
    add('• \n• ');activate('.edit-save');expect(page.locator('.editor')).to_have_count(0);assert stored()==baseline
    field=edit(task['id']);field.fill('• \n• ');activate('.edit-save')
    expect(field).to_have_value('• \n• ');expect(page.locator('.edit-error')).to_contain_text('boş olamaz');assert stored()==baseline
    activate('.edit-cancel')
    # Legacy records get a delimiter only in the editor; Cancel keeps the exact
    # old record, then an explicit save can update just that same record.
    legacy={'id':'legacy-bare','date':'2026-11-12','text':'Eski\n• Süt\n•','completed':True}
    page.evaluate('([key,task])=>{const t=JSON.parse(localStorage.getItem(key));localStorage.setItem(key,JSON.stringify([...t,task]));}',[KEY,legacy])
    old_draft={'version':1,'kind':'add','id':legacy['id'],'date':legacy['date'],'text':legacy['text']+' ','start':len(legacy['text'])+1,'end':len(legacy['text'])+1}
    page.evaluate('([key,draft])=>sessionStorage.setItem(key,JSON.stringify(draft))',[DRAFT_KEY,old_draft]);page.reload()
    expect(page.locator('.editor,.task-edit')).to_have_count(0)
    baseline=stored();field=edit(legacy['id'])
    expect(field).to_have_value(legacy['text']+' ');expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true')
    assert stored()==baseline;activate('.edit-cancel');assert stored()==baseline
    field=edit(legacy['id']);field.press('ControlOrMeta+End');field.type('istanbul')
    expect(field).to_have_value(legacy['text']+' İstanbul');activate('.edit-save')
    assert next(t for t in stored() if t['id']==legacy['id'])=={**legacy,'text':legacy['text']+' İstanbul'}
    baseline=stored()
    field=edit(task['id']);field.fill(TEXT)
    page.evaluate('''key=>{const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)throw new DOMException('quota','QuotaExceededError');return set.call(this,k,v);};}''',KEY)
    activate('.edit-save');expect(field).to_have_value(TEXT);assert stored()==baseline
    page.reload();field=page.locator('.task-edit textarea');expect(field).to_have_value(TEXT)
    expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true');activate('.edit-save')
    assert stored()==[{**t,'text':TEXT} if t['id']==task['id'] else t for t in baseline]
    baseline=stored()
    # Quota failure keeps the exact trailing marker in both visible and recovery
    # drafts. Reload recovers it; saving creates a single task with the same text.
    field=add(TEXT)
    page.evaluate('''key=>{const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===key)throw new DOMException('quota','QuotaExceededError');return set.call(this,k,v);};}''',KEY)
    activate('.edit-save');expect(field).to_have_value(TEXT);assert stored()==baseline
    page.reload();field=page.locator('.editor textarea');expect(field).to_have_value(TEXT)
    expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true');activate('.edit-save')
    assert len(stored())==len(baseline)+1 and stored()[-1]['text']==TEXT
    baseline=stored()
    # A crash between task save and journal cleanup must not resurrect/duplicate
    # the successfully saved marker (including its meaningful final space).
    add(TEXT)
    page.evaluate('''key=>{
      const set=Storage.prototype.setItem,remove=Storage.prototype.removeItem;
      Storage.prototype.removeItem=function(k){if(k===key)throw new Error('denied');return remove.call(this,k);};
      Storage.prototype.setItem=function(k,v){if(k===key && JSON.parse(v).discarded)throw new Error('denied');return set.call(this,k,v);};
    }''',DRAFT_KEY)
    activate('.edit-save');assert stored()[-1]['text']==TEXT
    records=stored();assert len(records)==len(baseline)+1
    page.reload();expect(page.locator('.editor,.task-edit')).to_have_count(0);assert stored()==records
    # Legacy recovery caret offsets at the end move past the restored separator.
    draft={'version':1,'kind':'add','id':'legacy-draft','date':'2026-11-12','text':'Taslak\n•','start':8,'end':8}
    assert len(draft['text'])==8
    page.evaluate('([key,draft])=>sessionStorage.setItem(key,JSON.stringify(draft))',[DRAFT_KEY,draft]);page.reload()
    field=page.locator('.editor textarea');expect(field).to_have_value('Taslak\n• ')
    assert field.evaluate('(n)=>n.selectionStart')==9
    expect(page.locator('.edit-list')).to_have_attribute('aria-pressed','true')
    field.press('Enter');expect(field).to_have_value('Taslak\n');activate('.edit-cancel');assert stored()==records
    # Actual local JSON download/import, and offline reload, preserve all bytes.
    context.set_offline(True);page.reload();activate('.settings-button')
    requests=[];page.on('request',lambda request:requests.append(request.url))
    with page.expect_download() as event:activate('.export-backup')
    raw=Path(event.value.path()).read_bytes();backup=json.loads(raw);assert backup['tasks']==records and backup['version']==1
    assert any(t['text']==TEXT for t in backup['tasks'])
    page.locator('.backup-file').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':raw})
    expect(page.locator('.restore-summary')).to_contain_text('Yeni: 0');activate('.restore-apply');assert stored()==records
    assert not requests,requests
    activate('.sheet-close');page.wait_for_function('document.body.style.position!=="fixed"')
    field=edit(records[-1]['id']);expect(field).to_have_value(TEXT);activate('.edit-cancel')
    assert not errors,errors
    context.close()
    print('PASS: save/edit/outside/lifecycle/reopen, marker-only rejection, legacy compatibility/Cancel, quota/recovery/caret/dedup, JSON export/import and offline ('+('touch' if mobile else 'mouse')+')',flush=True)


if __name__=='__main__':
    with TemporaryDirectory(prefix='haftalik-empty-bullets-') as directory:
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory))
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                url=f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                for mobile in [False,True]:
                    check_empty_bullets(browser,url,mobile);check_persistence(browser,url,mobile)
                browser.close()
        finally:server.shutdown();server.server_close()
