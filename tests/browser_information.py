"""Settings information, static privacy, accessibility and no-task-access checks."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json
import shutil
from playwright.sync_api import sync_playwright, expect
from browser_smoke import settle_writes, ROOT, KEY, QuietHandler
from browser_interactions import load

PAGES={'help':'Yardım','privacy':'Gizlilik ve Veri Güvenliği','terms':'Kullanım Koşulları','about':'Hakkında ve İletişim'}


def check_information(browser,url):
    context,page=load(browser,url,mobile=True)
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    # Monitor only the durable task key, after initial application loading.
    page.evaluate('''key=>{
      window.infoReads=0;window.infoWrites=0;
      const get=Storage.prototype.getItem,set=Storage.prototype.setItem;
      Storage.prototype.getItem=function(k){if(k===key)infoReads++;return get.call(this,k);};
      Storage.prototype.setItem=function(k,v){if(k===key)infoWrites++;return set.call(this,k,v);};
    }''',KEY)
    page.locator('.today .add').tap();page.locator('.editor textarea').fill('Bilgi ekranlarında korunan taslak')
    page.locator('.settings-button').scroll_into_view_if_needed();y=page.evaluate('scrollY')
    page.locator('.settings-button').tap()
    expect(page.locator('.settings-section-title').last).to_have_text('Yardım ve bilgi')
    old_controls=['.export-backup','.import-backup','.check-updates','.app-version']
    for selector in old_controls:expect(page.locator(selector)).to_be_visible()
    privacy_sections=None
    for width in [320,375,390,412,768]:
        page.set_viewport_size({'width':width,'height':844})
        for name,title in PAGES.items():
            entry=page.locator(f'.information-{name}')
            entry.scroll_into_view_if_needed()
            menu_y=page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop')
            entry.tap()
            expect(page).to_have_title('Evudo - Haftalık görevler')
            expect(page.locator('#settings-title')).to_have_text(title)
            expect(page.locator('#settings-title')).to_be_focused()
            expect(page.locator('.settings-content')).to_be_hidden()
            expect(page.locator('.settings-information')).to_be_visible()
            expect(page.locator('.sheet-back')).to_be_visible()
            assert page.locator('dialog[open]').count()==1
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert page.locator('.settings-sheet').evaluate('(n)=>n.scrollWidth<=n.clientWidth')
            if name=='help':
                expect(page.locator('.info-document details')).to_have_count(8)
                summary=page.locator('.info-document summary').first
                summary.tap();expect(summary.locator('..')).to_have_attribute('open','')
                expect(summary.locator('..')).to_contain_text('Görev metnine veya başındaki yuvarlak işarete dokunarak görevi tamamlayabilir')
                summary.tap();assert summary.locator('..').get_attribute('open') is None
                summary.focus();page.keyboard.press('Enter');settle_writes(page);expect(summary.locator('..')).to_have_attribute('open','')
            elif name in ['privacy','terms']:
                expect(page.locator('.info-updated')).to_have_text('Son güncelleme: '+('6 Aralık 2026' if name=='privacy' else '3 Aralık 2026'))
                if name=='privacy':
                    privacy_sections=page.locator('.info-document section').evaluate_all('(nodes)=>nodes.map(n=>({title:n.querySelector("h2,h3").textContent,paragraphs:[...n.querySelectorAll("p")].map(p=>p.textContent)}))')
                    expect(page.locator('.info-document')).to_contain_text('sekme')
                    expect(page.locator('.info-document')).to_contain_text('IP adresi')
            else:
                expect(page.locator('.info-document')).to_contain_text('1.14.3')
                expect(page.locator('.info-document')).to_contain_text('Haftalık görevlerinizi kolayca ekleyin, tamamlayın ve kişisel alanınıza saygı duyan, bildirimlerle sizi bölmeyen bir uygulamada tek ekranda takip edin.')
                expect(page).to_have_title('Evudo - Haftalık görevler')
                assert page.locator('.info-document dt').all_text_contents()==['Uygulama adı','Uygulama sürümü','Proje sayfası']
                expect(page.locator('.info-document a')).to_have_attribute('href','https://github.com/oklukk/haftalik-gorevler')
                assert page.locator('a[href^="mailto:"]').count()==0
            if width in [390,768]:
                page.evaluate('window.getSelection()?.removeAllRanges()')
                page.screenshot(path=f'/tmp/information-{name}-{width}.png')
            page.locator('.sheet-back').click()
            expect(page.locator('#settings-title')).to_have_text('Ayarlar')
            expect(entry).to_be_focused()
            assert abs(page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop')-menu_y)<=1
            expect(page.locator('.settings-information')).to_be_hidden()
    assert page.evaluate('infoReads')==0 and page.evaluate('infoWrites')==0
    page.locator('.information-help').tap();page.keyboard.press('Escape');settle_writes(page)
    expect(page.locator('.settings-sheet')).not_to_be_visible()
    page.wait_for_function('document.body.style.position!=="fixed"')
    expect(page.locator('.settings-button')).to_be_focused()
    assert abs(page.evaluate('scrollY')-y)<=1,{'saved':y,'actual':page.evaluate('scrollY')}
    expect(page.locator('.editor textarea')).to_have_value('Bilgi ekranlarında korunan taslak')
    page.locator('.settings-button').tap();page.locator('.information-terms').tap();page.locator('.sheet-close').tap()
    expect(page.locator('.settings-sheet')).not_to_be_visible()
    page.locator('.settings-button').tap();expect(page.locator('#settings-title')).to_have_text('Ayarlar')
    # Back cancels the separate restore screen; information cannot revive it.
    with page.expect_download() as event:page.locator('.export-backup').click()
    backup=json.loads(Path(event.value.path()).read_text())
    page.locator('.backup-file').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':json.dumps(backup).encode()})
    expect(page.locator('.restore-preview')).to_be_visible()
    page.locator('.restore-mode').select_option('replace')
    page.locator('.sheet-back').click()
    expect(page.locator('.restore-preview')).to_be_hidden();expect(page.locator('.restore-mode')).to_have_value('merge')
    expect(page.locator('.import-backup')).to_be_focused()
    page.locator('.information-privacy').click();page.locator('.sheet-back').click()
    expect(page.locator('.restore-preview')).to_be_hidden()
    page.locator('.backup-file').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':json.dumps(backup).encode()})
    page.locator('.restore-cancel').click();page.locator('.sheet-close').click()
    page.locator('.editor textarea').focus();page.keyboard.press('Escape');settle_writes(page)
    # A shorter viewport forces a real menu scroll; verify nonzero scroll
    # positions, not only the all-visible menu at the default viewport height.
    page.set_viewport_size({'width':375,'height':480})
    page.evaluate('scrollTo(0,120)')
    page.locator('.settings-button').evaluate('(n)=>n.focus({preventScroll:true})')
    app_y=page.evaluate('scrollY');assert app_y>0
    page.keyboard.press('Enter');settle_writes(page)
    page.locator('.app-version').scroll_into_view_if_needed()
    entry=page.locator('.information-about');entry.scroll_into_view_if_needed()
    menu_y=page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop');assert menu_y>0
    entry.click();page.locator('.sheet-back').click()
    assert abs(page.locator('.settings-sheet').evaluate('(n)=>n.scrollTop')-menu_y)<=1
    page.locator('.sheet-close').click();expect(page.locator('.settings-button')).to_be_focused()
    page.wait_for_function('(y)=>Math.abs(scrollY-y)<=1',arg=app_y)
    page.set_viewport_size({'width':390,'height':844})
    # Cached information is still available with the original app offline.
    context.set_offline(True)
    page.locator('.settings-button').click()
    for name in PAGES:
        page.locator(f'.information-{name}').click();expect(page.locator('.info-document')).to_be_visible();page.locator('.sheet-back').click()
    page.locator('.sheet-close').click();page.goto(url+'privacy.html?source=information')
    expect(page.locator('h1')).to_have_text(PAGES['privacy'])
    actual=page.locator('.info-document section').evaluate_all('(nodes)=>nodes.map(n=>({title:n.querySelector("h2,h3").textContent,paragraphs:[...n.querySelectorAll("p")].map(p=>p.textContent)}))')
    assert actual==privacy_sections
    assert not errors,errors
    context.close()
    print('PASS: four screens, 5 widths, FAQ/keyboard, back/focus/panel+app scroll, no task access, draft/restore state, same privacy and offline/query route',flush=True)


def standalone_privacy(browser,url):
    context=browser.new_context(java_script_enabled=False,viewport={'width':320,'height':844})
    page=context.new_page();requests=[];page.on('request',lambda request:requests.append(request.url))
    for width in [320,375,390,412,768]:
        page.set_viewport_size({'width':width,'height':844});page.goto(url+'privacy.html')
        expect(page.locator('h1')).to_have_text(PAGES['privacy'])
        expect(page.locator('.info-document section')).to_have_count(9)
        expect(page.locator('.info-updated')).to_have_text('Son güncelleme: 6 Aralık 2026')
        assert page.locator('script').count()==0
        # Layout assertions remain possible via the automation protocol when page JS is disabled.
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        if width==390:page.screenshot(path='/tmp/information-privacy-standalone.png',full_page=True)
    assert not any('app.js' in request or 'storage.js' in request for request in requests)
    assert all(request.startswith(url) for request in requests)
    context.close()
    context=browser.new_context();page=context.new_page()
    page.add_init_script('''Storage.prototype.getItem=Storage.prototype.setItem=()=>{throw new Error('storage forbidden');};''')
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(url+'privacy.html');expect(page.locator('h1')).to_have_text(PAGES['privacy']);assert not errors,errors
    assert page.evaluate('()=>{try{localStorage.getItem("probe");return false;}catch{return true;}}')
    context.close();print('PASS: standalone privacy is static/readable with JS disabled or storage denied; only same-origin HTML/CSS/icon requests',flush=True)


if __name__=='__main__':
    with TemporaryDirectory(prefix='haftalik-information-') as directory:
        shutil.copytree(ROOT,Path(directory)/'haftalik-gorevler',ignore=shutil.ignore_patterns('.git','__pycache__'))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory))
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
                url=f'http://127.0.0.1:{server.server_port}/haftalik-gorevler/'
                check_information(browser,url);standalone_privacy(browser,url)
                browser.close()
        finally:server.shutdown();server.server_close()
