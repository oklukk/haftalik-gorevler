import test from 'node:test';
import assert from 'node:assert/strict';
import { setupBulletList } from '../bullet-list.js';

class Field {
  constructor(value='') {
    this.value=value; this.selectionStart=this.selectionEnd=value.length;
    this.handlers={};this.attributes={};this.onbeforeinput=null;
  }
  addEventListener(type, fn) { (this.handlers[type]??=[]).push(fn); }
  setAttribute(name,value) { this.attributes[name]=value; }
  setSelectionRange(start,end=start) { this.selectionStart=start;this.selectionEnd=end; }
  setRangeText(text,start,end) { this.value=this.value.slice(0,start)+text+this.value.slice(end);this.setSelectionRange(start+text.length); }
  focus() { this.focused=true; }
  fire(type, extra={}) {
    const event={cancelable:true,defaultPrevented:false,preventDefault(){this.defaultPrevented=true;},...extra};
    for (const fn of this.handlers[type]??[]) fn(event);
    return event;
  }
  edit(inputType,data='',extra={}) {
    const event=this.fire('beforeinput',{inputType,data,...extra});
    if (event.defaultPrevented) return event;
    let start=this.selectionStart,end=this.selectionEnd;
    if (inputType==='deleteContentBackward' && start===end) start=Math.max(0,start-1);
    if (inputType==='deleteContentForward' && start===end) end=Math.min(this.value.length,end+1);
    const text=['insertLineBreak','insertParagraph'].includes(inputType)?'\n':inputType.startsWith('delete')?'':data;
    this.setRangeText(text,start,end);this.fire('input',{inputType,...extra});
    return event;
  }
}
function session(text='') {
  const input=new Field(text),button=new Field();let resized=0;
  setupBulletList(input,button,()=>resized++);
  const click=()=>button.fire('click');
  const pressed=()=>button.attributes['aria-pressed']==='true';
  return {input,button,click,pressed,resized:()=>resized};
}

test('Liste satır başına tek işaret ekler; seçim/imleç ve diğer satırlar korunur', () => {
  const {input,click,pressed}=session('Başlık\nSüt\nSon');
  input.setSelectionRange(9,10);click();
  assert.equal(input.value,'Başlık\n• Süt\nSon');
  assert.deepEqual([input.selectionStart,input.selectionEnd],[11,12]);
  assert(pressed());assert(input.focused);
  click();assert.equal(input.value,'Başlık\nSüt\nSon');assert(!pressed());
  click();assert.equal(input.value,'Başlık\n• Süt\nSon');
});

test('Tek Enter tek madde oluşturur, satır ortasını böler ve seçimi değiştirir', () => {
  const {input,click}=session('Alışveriş\n');click();
  input.edit('insertText','Süt');input.edit('insertLineBreak');input.edit('insertText','Ekmek');
  input.edit('insertLineBreak');input.edit('insertText','Yumurta');
  assert.equal(input.value,'Alışveriş\n• Süt\n• Ekmek\n• Yumurta');
  input.setSelectionRange(input.value.indexOf('kmek'));
  input.edit('insertLineBreak');
  assert.equal(input.value,'Alışveriş\n• Süt\n• E\n• kmek\n• Yumurta');
  input.setSelectionRange(input.value.indexOf('kmek'),input.value.indexOf('kmek')+2);
  input.edit('insertLineBreak');assert(input.value.includes('• E\n• \n• ek'));
  for (const position of [0,1,2]) {
    const row=session('• Süt');row.input.setSelectionRange(position);row.input.edit('insertLineBreak');
    assert.equal(row.input.value,'• \n• Süt');assert.equal(row.input.selectionStart,5);
  }
});

test('Boş son madde Backspace, Delete, Enter veya butonla satırı koruyarak kapanır', () => {
  for (const action of ['deleteContentBackward','deleteContentForward','insertLineBreak','button']) {
    const {input,click,pressed}=session('Başlık\n• Süt\n• ');
    if(action==='deleteContentForward')input.setSelectionRange(input.value.length-2);
    if(action==='button')click();else input.edit(action);
    assert.equal(input.value,'Başlık\n• Süt\n',action);assert(!pressed());
    assert.equal(input.selectionStart,input.value.length);
    click();assert.equal(input.value,'Başlık\n• Süt\n• ');assert(pressed());
    click();input.edit('deleteContentBackward');assert.equal(input.value,'Başlık\n• Süt');assert(pressed());
    input.edit('insertLineBreak');assert.equal(input.value,'Başlık\n• Süt\n• ');
  }
  const {input}=session('• \nSon');input.setSelectionRange(2);input.edit('deleteContentBackward');assert.equal(input.value,'\nSon');
});

test('Dolu maddede işareti kaldırmak yalnız o satırı etkiler; başka maddeli satıra dönünce liste yeniden algılanır', () => {
  const {input,click,pressed}=session('• Süt\n• Ekmek');
  click();assert.equal(input.value,'• Süt\nEkmek');assert(!pressed());
  input.setSelectionRange(5);input.fire('select');assert(pressed());
  input.edit('insertLineBreak');assert.equal(input.value,'• Süt\n• \nEkmek');
  click();assert(!pressed());assert.equal(input.value,'• Süt\n\nEkmek');
  input.setSelectionRange(5);input.fire('select');assert(pressed());
});

test('İlk/orta/son boş madde ve normal komşular: yalnız işaret kalkar, imleç satır başında kalır',()=>{
 for(const [text,start] of [['• ',0],['• \n• Son',0],['Önce\n• \nSon',5],['• Önce\n• \n• Son',7],['Önce\n• ',5],['• Önce\n• ',7]]){
  for(const action of ['deleteContentBackward','deleteContentForward','insertLineBreak','insertParagraph','button']){
   const {input,click,pressed}=session(text);input.setSelectionRange(start+(action==='deleteContentForward'?0:2));
   if(action==='button')click();else input.edit(action);
   assert.equal(input.value,text.slice(0,start)+text.slice(start+2),`${action}: ${text}`);
   assert.equal(input.selectionStart,start);assert.equal(input.selectionEnd,start);assert(!pressed());
  }
 }
});

test('Yumuşak klavyenin iptal edilemeyen boş madde olayları da satırı korur; kesilen işaret satırları birleştirmez',()=>{
 for(const type of ['deleteContentBackward','deleteContentForward','insertLineBreak','insertParagraph']){
  const {input,pressed}=session('• Önce\n• \nSon');input.setSelectionRange(type==='deleteContentForward'?7:9);
  input.edit(type,'',{cancelable:false});assert.equal(input.value,'• Önce\n\nSon',type);
  assert.equal(input.selectionStart,7);assert(!pressed());
 }
 const {input,pressed}=session('• Önce\n• \nSon');input.setSelectionRange(7,9);input.edit('deleteByCut');
 assert.equal(input.value,'• Önce\n\nSon');assert(!pressed());
});

test('Boş maddeye IME veya yapıştırma girişi mevcut metni kendiliğinden silmez',()=>{
 const {input,pressed}=session('Önce\n• ');input.fire('compositionstart');
 input.edit('insertLineBreak','',{isComposing:true,cancelable:false});
 assert.equal(input.value,'Önce\n• \n');input.fire('compositionend');assert(!pressed());
 const flagged=session('• ');flagged.input.composing=true;flagged.input.edit('insertLineBreak');
 assert.equal(flagged.input.value,'• \n');
 const pasted=session('Önce\n• ');pasted.input.edit('insertFromPaste','istanbul\n•');
 assert.equal(pasted.input.value,'Önce\n• istanbul\n•');assert(pasted.pressed());
 const bare=session('Önce\n•');bare.input.edit('insertLineBreak');
 assert.equal(bare.input.value,'Önce\n');assert(!bare.pressed());
});

test('İşareti seçimle silmek/kesmek listeyi kapatır; diğer işaretler kalır', () => {
  for (const type of ['deleteContentBackward','deleteByCut']) {
    const {input,pressed}=session('• Süt\n• Ekmek');
    input.setSelectionRange(6,8);input.edit(type);
    assert.equal(input.value,'• Süt\nEkmek');assert(!pressed());
    input.setSelectionRange(5);input.fire('select');assert(pressed());
  }
  const {input,pressed}=session('• Süt\n• ');
  input.setSelectionRange(5,8);input.edit('deleteByCut');
  assert.equal(input.value,'• Süt');assert(pressed());
});

test('Yapıştırma metni aynen korur; normal satıra gelince Enter normal satır açar', () => {
  const {input,click,pressed}=session();click();
  input.edit('insertFromPaste','Süt\nEkmek <b>metin</b>');
  assert.equal(input.value,'• Süt\nEkmek <b>metin</b>');assert(!pressed());
  input.edit('insertParagraph');assert.equal(input.value,'• Süt\nEkmek <b>metin</b>\n');
  input.edit('insertText','Peynir');
});

test('IME Enter veya iptal edilemeyen beforeinput metnine müdahale etmez', () => {
  const {input,click}=session();click();input.edit('insertText','Süt');
  input.fire('compositionstart');
  const event=input.edit('insertLineBreak','',{isComposing:true});
  assert(!event.defaultPrevented);assert.equal(input.value,'• Süt\n');
  click();assert.equal(input.value,'• Süt\n');
  input.fire('compositionend');
  input.edit('insertLineBreak','',{cancelable:false});assert.equal(input.value,'• Süt\n\n');
});

test('Dokunma öncesi seçim korunur; mevcut tek işaret yinelenmez; eski klavye yolu bir kez işler', () => {
  const {input,button,click}=session('Başlık\nMetin');
  input.setSelectionRange(8);
  assert(button.fire('pointerdown',{button:0,isPrimary:true}).defaultPrevented);
  input.setSelectionRange(input.value.length);click();
  assert.equal(input.value,'Başlık\n• Metin');assert.equal(input.selectionStart,10);
  const old=session('• Süt');old.click();assert.equal(old.input.value,'Süt');
  old.click();assert.equal(old.input.value,'• Süt');assert(old.pressed());
  const field=new Field(),control=new Field();delete field.onbeforeinput;
  setupBulletList(field,control,()=>{});control.fire('click');field.edit('insertText','Süt');
  assert(field.fire('keydown',{key:'Enter'}).defaultPrevented);
  assert.equal(field.value,'• Süt\n• ');
});

test('Yalnız yeni ilk harf tr-TR ile büyür; yeniden yazma, seçim, IME ve yapıştırma korunur',()=>{
 const prepare=()=>{
  const row=session();
  row.input.ownerDocument={execCommand(command,_,text){assert.equal(command,'insertText');row.input.setRangeText(text,row.input.selectionStart,row.input.selectionEnd);row.input.fire('input',{inputType:'insertText',data:text});return true;}};
  row.click();return row;
 };
 for(const [lower,upper] of [['i','İ'],['ı','I'],['s','S'],['ç','Ç']]){
  const {input}=prepare();input.edit('insertText',lower);assert.equal(input.value,'• '+upper);
  input.edit('deleteContentBackward');input.edit('insertText',lower);assert.equal(input.value,'• '+lower);
 }
 const {input}=prepare();input.edit('insertText','s');input.edit('insertText','üt');
 input.setSelectionRange(2,3);input.edit('insertText','s');assert.equal(input.value,'• süt');
 const paste=prepare();paste.input.edit('insertFromPaste','istanbul');assert.equal(paste.input.value,'• istanbul');
 const singlePaste=prepare();singlePaste.input.edit('insertFromPaste','i');assert.equal(singlePaste.input.value,'• i');
 const ime=prepare();ime.input.fire('compositionstart');ime.input.edit('insertText','i',{isComposing:true});ime.input.fire('compositionend');assert.equal(ime.input.value,'• i');
 const unsupported=prepare();unsupported.input.ownerDocument.execCommand=()=>{throw new Error('unsupported');};unsupported.input.edit('insertText','i');assert.equal(unsupported.input.value,'• i');
});
