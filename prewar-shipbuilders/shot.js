// 指定した時刻の静止画を書き出す(確認用): node shot.js 出力ディレクトリ 秒 [秒 ...]
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const { start } = require('./serve');
(async () => {
  const dir = process.argv[2]; const times = process.argv.slice(3).map(Number);
  fs.mkdirSync(dir, { recursive: true });
  const server = await start();
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.error('page error:', e.message));
  page.on('console', m => { if (m.type() === 'error') console.error('console:', m.text()); });
  await page.goto(server.url + '/render.html?still=1');
  await page.evaluate(() => window.ready);
  for (const t of times) {
    const d = await page.evaluate((t) => { window.render(t); return document.getElementById('c').toDataURL('image/jpeg', 0.9); }, t);
    fs.writeFileSync(path.join(dir, `t${t.toFixed(2).padStart(6, '0')}.jpg`), Buffer.from(d.split(',')[1], 'base64'));
  }
  await browser.close();
  server.close();
})();
