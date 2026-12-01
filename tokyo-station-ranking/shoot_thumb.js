// thumbnail.html を縦・横の PNG で書き出す: node shoot_thumb.js [出力ディレクトリ]
const { chromium } = require('playwright'); const path = require('path');
(async () => { const out = process.argv[2] || path.join(__dirname, 'upload'); const b = await chromium.launch();
 for (const [v, w, h] of [['v', 1080, 1920], ['h', 1280, 720]]) {
  const p = await b.newPage({ viewport: { width: w, height: h } });
  await p.goto('file://' + path.join(__dirname, 'thumbnail.html') + '?v=' + v);
  await p.evaluate(() => document.fonts.ready); await p.waitForFunction(() => window.ready);
  await p.locator('#c').screenshot({ path: path.join(out, `thumbnail_${v === 'v' ? 'vertical' : 'horizontal'}.png`) }); }
 await b.close(); })();
