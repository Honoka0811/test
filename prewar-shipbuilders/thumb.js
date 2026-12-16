// サムネイルを書き出す: node thumb.js [出力ファイル]
const { chromium } = require('playwright');
const { start } = require('./serve');
(async () => {
  const out = process.argv[2] || 'output/thumbnail.jpg';
  const server = await start();
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto(server.url + '/thumb.html');
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(300);
  await page.locator('#t').screenshot({ path: out, type: 'jpeg', quality: 92 });
  await browser.close();
  server.close();
  console.log('wrote', out);
})();
