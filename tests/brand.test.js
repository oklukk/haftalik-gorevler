import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createHash } from 'node:crypto';

test('Onaylı V2-C SVG geometrisi, gradyanı ve dönüşümleri değişmez', () => {
  const svg = fs.readFileSync(new URL('../icons/icon.svg', import.meta.url), 'utf8');
  for (const value of ['width="44" height="44" viewBox="0 0 44 44"',
    '<rect width="44" height="44" rx="10" fill="#FAF9F4" />',
    'id="v2cSoftGradient" gradientUnits="userSpaceOnUse" x1="6" y1="5" x2="37" y2="37"',
    '<stop offset="0%" stop-color="#75A67A" />', '<stop offset="100%" stop-color="#4F8659" />',
    'transform="translate(1.81 0.42) translate(22 22) scale(1.08) translate(-22 -22)"',
    'transform="translate(-1.54 -1.54) scale(1.07)" fill="none" stroke="url(#v2cSoftGradient)" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"']) assert(svg.includes(value), value);
  assert.deepEqual([...svg.matchAll(/<path d="([^"]+)"/g)].map(match => match[1]), [
    'M 7.7 9.7 C 14.0 9.55, 23.0 9.8, 29.4 9.65 C 30.1 9.63, 30.85 9.63, 31.55225 9.65 C 32.1 9.665, 32.67 9.673, 33.23449 9.672',
    'M 7.7 18.85 C 12.1 18.65, 17.7 18.9, 22.0 18.8',
    'M 7.7 28.2 C 10.7 28.2, 14.2 28.0, 16.2 28.15 C 17.3 28.25, 18.15 29.2, 19.35 30.25 L 22.65 33.3 C 23.25 33.85 23.8 33.8 24.35 33.1 C 26.285 29.14, 28.9895 22.507, 31.55225 16.846'
  ]);
  assert.equal((svg.match(/<path /g) ?? []).length, 3);
  assert.equal((svg.match(/<rect /g) ?? []).length, 1);
});

test('PWA ve Apple PNG boyutları, manifest/favikon yolları doğru', () => {
  for (const [name, size] of [['icon-192.png',192],['icon-512.png',512],['apple-touch-icon.png',180],['maskable-512.png',512]]) {
    const png = fs.readFileSync(new URL(`../icons/${name}`, import.meta.url));
    assert.equal(png.subarray(1,4).toString(), 'PNG');
    assert.equal(png.readUInt32BE(16), size); assert.equal(png.readUInt32BE(20), size);
  }
  const manifest = JSON.parse(fs.readFileSync(new URL('../manifest.webmanifest', import.meta.url)));
  assert.deepEqual(manifest.icons.map(({src,purpose}) => [src,purpose]), [
    ['./icons/icon-192.png','any'], ['./icons/icon-512.png','any'], ['./icons/maskable-512.png','maskable']]);
  const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
  assert(html.includes('rel="icon" href="./icons/icon.svg"'));
  assert(html.includes('rel="apple-touch-icon" href="./icons/apple-touch-icon.png"'));
});

test('Envudo V8 onaylı dosya, sabit sekme başlığı, PWA kimliği ve açıklaması', () => {
  const read = file => fs.readFileSync(new URL('../' + file, import.meta.url), 'utf8');
  const title = 'Envudo - Haftalık görevler';
  const description = 'Haftalık görevlerinizi kolayca ekleyin, tamamlayın ve kişisel alanınıza saygı duyan, bildirimlerle sizi bölmeyen bir uygulamada tek ekranda takip edin.';
  for (const file of ['index.html','privacy.html']) assert(read(file).includes('<title>' + title + '</title>'));
  assert(!read('app.js').includes('document.title'));
  assert(read('index.html').includes('content="' + description + '"'));
  assert(read('index.html').includes('name="apple-mobile-web-app-title" content="Envudo"'));
  const m = JSON.parse(read('manifest.webmanifest'));
  assert.equal(m.name,'Envudo'); assert.equal(m.short_name,'Envudo');
  assert.equal(m.description,description);
  for (const key of ['id','scope','start_url']) assert.equal(m[key],'./');
  assert(read('information.js').includes(description));
  assert(read('settings.js').includes('envudo-haftalik-gorevler-'));
  assert(read('sw.js').includes('./icons/envudo-logo-v8.svg'));
  assert.equal(createHash('sha256').update(read('icons/envudo-logo-v8.svg')).digest('hex'), '828bf784157b03bfb5989f7dd7c2ca65afa5019fd68b85562863c599856744d5');
});
