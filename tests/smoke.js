// Browser-Test der fertigen Seite: node tests/smoke.js [Wurzelordner mit index.html und data/]
// Öffnet jede Seite (Tab) auf Handy und Desktop und prüft: keine Skriptfehler, kein „NaN/undefined/null“ im sichtbaren
// Text, kein seitliches Scrollen; dazu die neuen Teile (Kipp-Schwellen, Drawdown/12M-Charts,
// Kursabgleich), sobald ihre Daten da sind. Exit-Code 1 bei einem Fehler.
const {chromium} = require('playwright');
const fs = require('fs');
const http = require('http');
const path = require('path');

const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
const has = (f) => fs.existsSync(path.join(root, 'data', f));
const riskCols = has('risk.csv') ? fs.readFileSync(path.join(root, 'data', 'risk.csv'), 'utf8').split('\n')[0] : '';
const nRisk = riskCols.includes('vol_') ? 2 : 1;          // Vola-Spalten kommen mit dem ersten Lauf des neuen Codes
const types = {'.html': 'text/html', '.json': 'application/json', '.js': 'text/javascript', '.css': 'text/css', '.csv': 'text/csv',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.webmanifest': 'application/manifest+json'};
const srv = http.createServer((q, res) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  const f = path.join(root, path.normalize(u).replace(/^(\.\.[/\\])+/, '').replace(/\/$/, '/index.html'));
  fs.readFile(f, (e, d) => {
    if (e) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, {'content-type': types[path.extname(f)] || 'application/octet-stream'}); res.end(d);
  });
});

const bad = [];
const fail = (s) => { bad.push(s); console.log('FEHLER ' + s); };

(async () => {
  await new Promise((r) => srv.listen(0, r));
  const url = `http://localhost:${srv.address().port}/index.html`;
  const b = await chromium.launch();
  for (const [lab, o] of [['Handy', {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}],
                          ['Desktop', {viewport: {width: 1440, height: 900}}]]) {
    const ctx = await b.newContext({...o, serviceWorkers: 'block'});
    const p = await ctx.newPage();
    const errs = [], missing = [];
    p.on('pageerror', (e) => errs.push(e.message));
    p.on('response', (r) => { if (r.status() >= 400) missing.push(r.url().replace(/^https?:\/\/localhost:\d+\//, '')); });
    p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errs.push(m.text()); });
    await p.goto(url, {waitUntil: 'networkidle'});
    await p.waitForTimeout(1000);
    const tabs = await p.$$eval('[data-tab]', (xs) => [...new Set(xs.map((x) => x.getAttribute('data-tab')))]);
    if (tabs.length < 4) fail(`${lab}: nur ${tabs.length} Seiten gefunden`);
    for (const t of tabs) {
      await p.click(`[data-tab="${t}"]`);
      await p.waitForTimeout(900);
      await p.evaluate(() => document.querySelectorAll('details').forEach((x) => { x.open = true; }));
      await p.waitForTimeout(400);
      const r = await p.evaluate(() => {
        const shown = (e) => e.offsetParent !== null;
        const leaves = [...document.querySelectorAll('body *')].filter((e) => shown(e) && e.children.length === 0 && !/^(SCRIPT|STYLE)$/.test(e.tagName));
        const text = leaves.map((e) => e.textContent.trim()).filter((s) => /\bNaN\b|\bundefined\b|\bnull\b|Infinity|\[object/.test(s)).slice(0, 5);
        return {text, over: document.documentElement.scrollWidth - innerWidth,
          svg: [...document.querySelectorAll('svg')].filter(shown).length,
          kipp: [...document.querySelectorAll('.sd-kipp')].filter(shown).map((e) => [e.getAttribute('data-key'), e.querySelectorAll('li').length, e.textContent.trim().length]),
          risk: [...document.querySelectorAll('[data-draw="riskchart"]')].filter(shown).map((e) => [e.getAttribute('data-metric'), !!e.querySelector('svg path')]),
          pc: [...document.querySelectorAll('[data-draw="pricecheck"] tr')].filter(shown).length,
          // Karten, die ohne seitliches Scrollen lesbar sein müssen (breite Herleitungstabellen dürfen scrollen)
          rt: [...document.querySelectorAll('[data-draw="risktable"]')].filter(shown).map((e) => e.querySelectorAll('tbody tr').length),
          yg: document.querySelectorAll('[data-draw="yeargrid"] tr').length,
          clip: [...document.querySelectorAll('#kursabgleich .sd-tw, .sd-kipp, #risk-card, #risk-card .sd-tw, #vol-card, #vol-card .sd-tw')].filter(shown)
            .filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.id || e.className)};
      });
      console.log(`${lab} | ${t}: ${r.svg} Grafiken` + (r.kipp.length ? `, Kipp ${JSON.stringify(r.kipp)}` : '') +
                  (r.risk.length ? `, Risiko ${JSON.stringify(r.risk)}` : '') + (r.pc ? `, Kursabgleich ${r.pc} Zeilen` : ''));
      if (r.text.length) fail(`${lab} ${t}: verdächtiger Text ${JSON.stringify(r.text)}`);
      if (r.over > 1) fail(`${lab} ${t}: seitliches Scrollen (${r.over} px)`);
      if (r.clip.length) fail(`${lab} ${t}: zu breit, nur mit seitlichem Scrollen lesbar: ${r.clip.join(', ')}`);
      if (t === 'signale') {
        if (r.kipp.length !== 4 || r.kipp.some(([, , n]) => n === 0)) fail(`${lab}: Kipp-Schwellen nicht für alle vier Strategien gezeichnet`);
        if (has('price_check.json') && r.pc < 15) fail(`${lab}: Kursabgleich-Tabelle hat nur ${r.pc} Zeilen`);
      }
      if (t === 'performance' && has('risk.csv') && (r.risk.filter(([, ok]) => ok).length !== nRisk))
        fail(`${lab}: Drawdown- oder Vola-Chart fehlt ${JSON.stringify(r.risk)}`);
      if (t === 'performance' && has('risk.csv') && (r.rt.filter((n) => n > 0).length !== nRisk))
        fail(`${lab}: Tabelle unter Drawdown- oder Vola-Chart fehlt ${JSON.stringify(r.rt)}`);
      if (t === 'performance' && r.yg < 3) fail(`${lab}: Rendite je Kalenderjahr fehlt (${r.yg} Zeilen)`);
      // Tooltips: Antippen (Handy) bzw. Maus (Desktop) zeigt die Werte, sie bleiben stehen; Tippen außerhalb schließt sie
      for (const c of await p.$$('.sd-chart')) {
        if (!(await c.isVisible()) || !(await c.$('.sd-tip'))) continue;
        await c.scrollIntoViewIfNeeded();
        const bb = await c.boundingBox();
        const name = await c.evaluate((e) => e.dataset.draw + (e.dataset.metric ? ':' + e.dataset.metric : ''));
        if (o.hasTouch) await p.touchscreen.tap(bb.x + bb.width * 0.6, bb.y + bb.height * 0.5);
        else await p.mouse.move(bb.x + bb.width * 0.6, bb.y + bb.height * 0.5);
        await p.waitForTimeout(700);
        const vis = await c.evaluate((e) => { const x = e.querySelector('.sd-tip'); return !x.hidden && x.innerText.trim().length > 0; });
        if (!vis) fail(`${lab} ${t}: Tooltip von ${name} nicht sichtbar oder sofort wieder weg`);
        if (o.hasTouch) {
          const h = await (await p.$(`[data-tab="${t}"]`)).boundingBox();
          await p.touchscreen.tap(h.x + h.width / 2, h.y + h.height / 2);   // außerhalb des Charts tippen
          await p.waitForTimeout(400);
          const gone = await c.evaluate((e) => e.querySelector('.sd-tip').hidden);
          if (!gone) fail(`${lab} ${t}: Tooltip von ${name} schließt nicht beim Tippen außerhalb`);
        } else await p.mouse.move(2, 2);
      }
    }
    const need = missing.filter((m) => !/favicon|risk\.csv|price_check\.json|execution\.json/.test(m) || has(path.basename(m)));
    if (need.length) fail(`${lab}: nicht geladen ${JSON.stringify([...new Set(need)].slice(0, 5))}`);
    if (errs.length) fail(`${lab}: Skriptfehler ${JSON.stringify(errs.slice(0, 5))}`);
    await ctx.close();
  }
  await b.close();
  srv.close();
  console.log(bad.length ? `\n${bad.length} Fehler` : '\nBrowser-Test: alles in Ordnung');
  process.exit(bad.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
