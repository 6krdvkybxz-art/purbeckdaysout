// Loads the built public page in a headless browser and prints the listings it renders
// for the default view (This week, no filters), as JSON {list, count, today}.
// Usage: node tools/prerender.js <site folder>
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const root = path.resolve(process.argv[2] || '.');
const TYPES = { html: 'text/html; charset=utf-8', json: 'application/json', webp: 'image/webp', png: 'image/png', jpg: 'image/jpeg', svg: 'image/svg+xml', txt: 'text/plain', xml: 'application/xml' };
(async () => {
  const browser = await chromium.launch();
  try {
    const ctx = await browser.newContext({ timezoneId: 'Europe/London', locale: 'en-GB', viewport: { width: 800, height: 900 } });
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.route('**/*', r => {
      const u = new URL(r.request().url());
      if (u.hostname !== 'isleofwightdaysout.local') return r.fulfill({ status: 204, body: '' }); // fonts, analytics: not needed
      const rel = decodeURIComponent(u.pathname).replace(/^\/+/, '') || 'index.html';
      const f = path.join(root, rel);
      if (!f.startsWith(root + path.sep) || !fs.existsSync(f)) return r.fulfill({ status: 404, body: '' });
      r.fulfill({ status: 200, body: fs.readFileSync(f), headers: { 'content-type': TYPES[path.extname(f).slice(1)] || 'application/octet-stream' } });
    });
    await page.goto('http://isleofwightdaysout.local/');
    await page.waitForFunction(() => document.querySelector('#list .card, #list .empty'), null, { timeout: 20000 });
    await page.waitForTimeout(300);
    const out = await page.evaluate(() => {
      const d = new Date(), p = n => String(n).padStart(2, '0');
      return { list: document.getElementById('list').innerHTML, count: document.getElementById('sum-count').textContent, today: d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) };
    });
    if (errors.length) out.errors = errors;
    process.stdout.write(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch(e => { console.error(String(e)); process.exit(1); });
