// web/thumb.html を撮影して output/thumbnail.jpg(1080×1920)を書き出す。使い方: node thumb.js
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const browser = await chromium.launch({ args: ['--allow-file-access-from-files', '--font-render-hinting=none'] });
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'web', 'thumb.html'));
  await page.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(i => i.decode())); });
  await page.screenshot({ path: path.join(__dirname, 'output', 'thumbnail.jpg'), type: 'jpeg', quality: 92 });
  await browser.close();
  console.log('wrote output/thumbnail.jpg');
})();
