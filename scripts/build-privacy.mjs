import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { INFORMATION, informationDate } from '../information.js';
import { PUBLIC_CONFIG } from '../public-config.js';

const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
export function privacyDocument() {
  const page = INFORMATION.privacy;
  const sections = page.sections.map(([title, paragraphs]) => `    <section>\n      <h2>${escape(title)}</h2>\n${paragraphs.map(text => `      <p>${escape(text)}</p>`).join('\n')}\n    </section>`).join('\n');
  return `<!doctype html>
<!-- Generated from information.js. Update with: node scripts/build-privacy.mjs -->
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#f8f9f6">
  <meta name="description" content="${escape(PUBLIC_CONFIG.appName)} uygulamasının gizlilik ve veri güvenliği bilgileri.">
  <title>${escape(page.title)} · ${escape(PUBLIC_CONFIG.appName)}</title>
  <link rel="icon" href="./icons/icon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="./styles.css">
</head>
<body>
  <main class="policy-page">
    <header><a href="./">${escape(PUBLIC_CONFIG.appName)} uygulamasına dön</a></header>
    <h1>${escape(page.title)}</h1>
    <article class="info-document">
      <p class="info-updated">Son güncelleme: ${escape(informationDate(page.updated))}</p>
${sections}
    </article>
  </main>
</body>
</html>
`;
}
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  writeFileSync(new URL('../privacy.html', import.meta.url), privacyDocument());
}
