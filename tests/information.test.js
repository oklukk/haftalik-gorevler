import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { INFORMATION, informationDate, renderInformation } from '../information.js';
import { PUBLIC_CONFIG } from '../public-config.js';
import { APP_VERSION } from '../version.js';
import { privacyDocument } from '../scripts/build-privacy.mjs';

class Node {
 constructor(tag){this.tagName=tag;this.children=[];this.ownText='';}
 set textContent(text){this.ownText=text;this.children=[];}
 get textContent(){return this.ownText+this.children.map(n=>n.textContent).join('');}
 append(...nodes){this.children.push(...nodes);}
}
const doc={createElement:tag=>new Node(tag)};
const all=(node,tag)=>[...(node.tagName===tag?[node]:[]),...node.children.flatMap(child=>all(child,tag))];

test('Yalnız Liste yardım yanıtı güncel boş madde davranışını Türkçe açıklar',()=>{
 const [question,answer]=INFORMATION.help.questions[2];
 assert.equal(question,'Liste özelliği nasıl kullanılır?');
 assert.equal(answer,"Görev eklerken veya düzenlerken • Liste butonuyla bulunduğunuz satırı maddeli listeye dönüştürebilirsiniz. Maddeli satırda Enter'a basarak yeni madde oluşturabilirsiniz. Boş bir maddede Enter'a, silme tuşuna veya Liste butonuna bastığınızda madde işareti kaldırılır; imleç aynı satırda kalır. Liste butonuna tekrar basarak maddelendirmeyi yeniden açabilirsiniz. Normal satırlarda Enter yalnızca yeni satır oluşturur.");
 assert(!answer.includes('Backspace'));
});

test('Statik gizlilik HTML’i ortak içerikten üretilir; JS veya görev deposu gerekmez',()=>{
 const html=fs.readFileSync(new URL('../privacy.html',import.meta.url),'utf8');
 assert.equal(html,privacyDocument(),'information.js değiştiyse node scripts/build-privacy.mjs çalıştırın');
 assert(!/<script\b|<iframe\b|<form\b|localStorage|sessionStorage|src="https?:/i.test(html));
 assert(html.includes('href="./styles.css"'));assert(html.includes('<html lang="tr">'));
 assert(html.includes('Son güncelleme: 6 Aralık 2026'));
 const view=renderInformation('privacy',doc);
 for(const [title,paragraphs] of INFORMATION.privacy.sections){
  assert(view.textContent.includes(title));for(const text of paragraphs)assert(view.textContent.includes(text));
 }
 assert.equal(all(view,'section').length,INFORMATION.privacy.sections.length);
});

test('Dört ekranın içeriği, yerleşik FAQ ve sabit metin tarihleri düzenlidir',()=>{
 assert.deepEqual(Object.keys(INFORMATION),['help','privacy','terms','about']);
 assert.equal(all(renderInformation('help',doc),'details').length,8);
 for(const name of ['privacy','terms']){
  const date=name==='privacy'?'2026-12-06':'2026-12-03',label=name==='privacy'?'6 Aralık 2026':'3 Aralık 2026';
  assert.equal(INFORMATION[name].updated,date);
  assert.equal(informationDate(INFORMATION[name].updated),label);
  assert(renderInformation(name,doc).textContent.includes('Son güncelleme: '+label));
 }
 const help=renderInformation('help',doc).textContent;
 assert(help.includes('Görev metnine veya başındaki yuvarlak işarete dokunarak görevi tamamlayabilir'));
 assert(help.includes('Sağdaki üç nokta menüsünden görevi düzenleyebilir, kopyalayabilir, tarihini değiştirebilir veya silebilirsiniz.'));
});

test('Merkezi yapılandırma boş iletişimleri gizler; gerçek değerler ve sürüm kendiliğinden görünür',()=>{
 const empty={...PUBLIC_CONFIG,publisher:'',supportEmail:'',privacyEmail:''};
 const view=renderInformation('about',doc,empty);
 assert.deepEqual(all(view,'dt').map(n=>n.textContent),['Uygulama adı','Uygulama sürümü','Proje sayfası']);
 assert(view.textContent.includes(APP_VERSION));assert(!view.textContent.includes('undefined'));
 const configured=renderInformation('about',doc,{...empty,publisher:'Örnek yayımcı',supportEmail:'destek@example.invalid',privacyEmail:'gizlilik@example.invalid'});
 assert.equal(all(configured,'dt').length,6);
 assert(all(configured,'a').some(n=>n.href==='mailto:destek@example.invalid'));
 assert(all(configured,'a').some(n=>n.href===PUBLIC_CONFIG.projectUrl));
});

test('Yapılandırma metni HTML olarak çalışmaz; tehlikeli veya bozuk bağlantılar gösterilmez',()=>{
 const view=renderInformation('about',doc,{...PUBLIC_CONFIG,publisher:'<img src=x onerror=alert(1)>',supportEmail:'javascript:alert(1)',privacyEmail:'<bad>@example.invalid',projectUrl:'javascript:alert(1)'});
 assert(view.textContent.includes('<img src=x onerror=alert(1)>'));
 assert.equal(all(view,'img').length,0);assert.equal(all(view,'a').length,0);
});
