// thumbnail.html を撮影して upload/ にサムネイルを書き出す
// 使い方: node make_thumbnail.js   → upload/thumbnail.jpg(縦 1080×1920)と upload/thumbnail_16x9.jpg(横 1280×720)
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'thumbnail.html'));
  await page.evaluate(() => document.fonts.ready);
  for (const [id, name] of [['#v', 'thumbnail.jpg'], ['#w', 'thumbnail_16x9.jpg']]) {
    const out = path.join(__dirname, 'upload', name);
    await page.locator(id).screenshot({ path: out, type: 'jpeg', quality: 92 });
    console.log('wrote', out);
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
