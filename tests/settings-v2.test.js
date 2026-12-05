import test from 'node:test';
import assert from 'node:assert/strict';
import { icon } from '../icons.js';
import { INFORMATION } from '../information.js';

test('Soft Sliders A onaylı path ve üç gerçek daire geometrisini korur', () => {
  const doc = {
    createElementNS(_,tag) {
      return {tag,attrs:{},children:[],setAttribute(k,v){this.attrs[k]=v;},append(n){this.children.push(n);}};
    }
  };
  const svg = icon('settings',doc);
  assert.equal(svg.attrs.viewBox,'0 0 24 24');
  assert.equal(svg.attrs['stroke-width'],'1.8');
  assert.equal(svg.attrs.width,'30'); assert.equal(svg.attrs.height,'30');
  for (const key of ['stroke-linecap','stroke-linejoin']) assert.equal(svg.attrs[key],'round');
  assert.equal(svg.attrs['aria-hidden'],'true'); assert.equal(svg.attrs.focusable,'false');
  assert.equal(svg.children[0].attrs.d,'M3.5 5h3 M11 5h9.5 M3.5 12h10 M18 12h2.5 M3.5 19h5 M13 19h7.5');
  assert.deepEqual(svg.children.slice(1).map(n=>[n.tag,n.attrs.cx,n.attrs.cy,n.attrs.r]),[
    ['circle','8.75','5','2.25'],['circle','15.75','12','2.25'],['circle','10.75','19','2.25']
  ]);
  assert.equal(icon('refresh',doc).attrs['stroke-width'],'1.7');
});

test('Yardım soru işareti Hakkında bilgi simgesinden ayrıdır', () => {
  const doc = {
    createElementNS(_,tag) {
      return {tag,attrs:{},children:[],setAttribute(k,v){this.attrs[k]=v;},append(n){this.children.push(n);}};
    }
  };
  assert.equal(INFORMATION.help.icon,'help');
  assert.equal(INFORMATION.about.icon,'info');
  const help = icon(INFORMATION.help.icon,doc);
  const about = icon(INFORMATION.about.icon,doc);
  assert.equal(help.attrs['stroke-width'],'1.7');
  assert.equal(help.attrs['aria-hidden'],'true');
  assert.equal(help.children[0].attrs.d,about.children[0].attrs.d);
  assert.notDeepEqual(help.children.map(n=>n.attrs.d),about.children.map(n=>n.attrs.d));
  assert.equal(help.children[2].attrs.d,'M12 17h.01');
});
