// サムネイルだけを書き出す: node thumbnail.js → output/thumbnail.png
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  p.on('pageerror', e => { console.error(e); process.exit(1); });
  await p.goto('file://' + path.join(__dirname, 'render.html') + '?thumb');
  await p.evaluate(() => document.fonts.load('900 40px "Noto Sans JP"').then(() => document.fonts.ready));
  await p.evaluate(() => window.renderThumb());
  await p.screenshot({ path: path.join(__dirname, 'output', 'thumbnail.png') });
  await b.close();
  console.log('wrote output/thumbnail.png');
})();
