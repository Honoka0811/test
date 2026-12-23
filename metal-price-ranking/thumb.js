// thumb.html を撮影してサムネイル(縦 1080×1920 と 横 1280×720)を書き出す
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const browser = await chromium.launch();
  for (const [v, w, h, name] of [['tall', 1080, 1920, 'thumbnail.jpg'], ['wide', 1280, 720, 'thumbnail_wide.jpg']]) {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    await page.goto('file://' + path.join(__dirname, 'thumb.html') + '?v=' + v);
    await page.evaluate(() => document.fonts.ready);
    const out = path.join(__dirname, 'output', name);
    await page.locator('#t').screenshot({ path: out, type: 'jpeg', quality: 92 });
    console.log('wrote', out);
    await page.close();
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
