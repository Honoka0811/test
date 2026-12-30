// YouTube 用サムネイルを書き出す: node tools/thumbnail.js → output/thumbnail_vertical.jpg (1080x1920), output/thumbnail_16x9.jpg (1280x720)
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const browser = await chromium.launch();
  for (const [m, w, h, name] of [['v', 1080, 1920, 'thumbnail_vertical.jpg'], ['h', 1280, 720, 'thumbnail_16x9.jpg']]) {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    await page.goto('file://' + path.join(__dirname, 'thumbnail.html') + '?m=' + m, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(__dirname, '..', 'output', name), type: 'jpeg', quality: 90 });
    await page.close();
  }
  await browser.close();
})();
