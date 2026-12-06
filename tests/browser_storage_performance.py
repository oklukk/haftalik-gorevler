"""Small reproducible storage/startup measurements; not a general benchmark."""
from browser_smoke import ROOT,QuietHandler
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from datetime import datetime
from zoneinfo import ZoneInfo
import io,json,shutil,statistics,subprocess,tarfile
from playwright.sync_api import sync_playwright,expect

OBSERVE='''()=>{
 window.readyTime=null;window.eventTimes=[];let pending;
 const observer=new MutationObserver(()=>{
   if(window.readyTime===null && document.querySelector('.day'))window.readyTime=performance.now();
   if(pending){const b=document.querySelector('[data-task-id="p0"] .task-toggle');
     if(b?.getAttribute('aria-pressed')===pending.expected){eventTimes.push(performance.now()-pending.start);pending=null;}}
 });observer.observe(document,{childList:true,subtree:true,attributes:true});
 document.addEventListener('click',e=>{const b=e.target.closest?.('[data-task-id="p0"] .task-toggle');if(b)pending={start:performance.now(),expected:b.getAttribute('aria-pressed')==='true'?'false':'true'}},true);
}'''
def stats(values):return dict(median_ms=round(statistics.median(values),2),max_ms=round(max(values),2),samples=len(values))
def measure(browser,url,candidate):
 context=browser.new_context(viewport={'width':390,'height':844},timezone_id='Europe/Istanbul')
 seed=[dict(id='p'+str(i),date=datetime.now(ZoneInfo('Europe/Istanbul')).strftime('%Y-%m-%d'),text='Sentetik görev '+str(i),completed=False) for i in range(100)]
 key='haftalik-gorevler:v1:/'+url.split('/',3)[3]
 context.add_init_script('if(localStorage.getItem('+json.dumps(key)+')===null)localStorage.setItem('+json.dumps(key)+','+json.dumps(json.dumps(seed))+');')
 context.add_init_script('('+OBSERVE+')()')
 page=context.new_page()
 loads=[]
 for i in range(6):
  page.goto(url);page.wait_for_function('window.readyTime!==null');loads.append(page.evaluate('readyTime'))
 for i in range(10):
  page.locator('[data-task-id="p0"] .task-toggle').click();page.wait_for_function('(n)=>eventTimes.length===n',arg=i+1)
 times=page.evaluate('eventTimes')
 if candidate:
  storage=page.evaluate('''async key=>{const {createTaskStore,completeTask}=await import('./task-store.js');const store=createTaskStore({storage:()=>localStorage,key,locks:navigator.locks});const values=[];
    for(let i=0;i<20;i++){const t=performance.now();await store.change(completeTask('p0',i%2===0));values.push(performance.now()-t);}return values;}''',key)
 else:
  storage=page.evaluate('''key=>{const values=[];for(let i=0;i<20;i++){const t=performance.now();const tasks=JSON.parse(localStorage.getItem(key));tasks[0].completed=i%2===0;localStorage.setItem(key,JSON.stringify(tasks));values.push(performance.now()-t);}return values;}''',key)
 result=dict(first_local_load_ms=round(loads[0],2),warm_startup=stats(loads[1:]),native_completion_event_to_dom=stats(times),storage_only=stats(storage),tasks=100,width=390)
 context.close();return result
if __name__=='__main__':
 with TemporaryDirectory(prefix='evudo-storage-perf-') as directory:
  base=Path(directory)/'baseline';base.mkdir()
  archive=subprocess.check_output(['git','archive','c1d0c3d79120b54f5dcd8abc1e40ed5b1ebe729d'],cwd=ROOT)
  with tarfile.open(fileobj=io.BytesIO(archive)) as tar:tar.extractall(base,filter='data')
  shutil.copytree(ROOT,Path(directory)/'candidate',ignore=shutil.ignore_patterns('.git','__pycache__'))
  server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=directory));Thread(target=server.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    origin=f'http://127.0.0.1:{server.server_port}/'
    result={name:measure(browser,origin+name+'/',name=='candidate') for name in ['baseline','candidate']}
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True);browser.close()
  finally:server.shutdown();server.server_close()
