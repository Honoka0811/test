// Render thumbnail.html to thumbnail_vertical.png (1080x1920) and thumbnail_youtube.png (1280x720).
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 1920 } });
  await page.goto('file://' + path.join(__dirname, 'thumbnail.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.locator('#v').screenshot({ path: path.join(__dirname, 'thumbnail_vertical.png') });
  await page.locator('#h').screenshot({ path: path.join(__dirname, 'thumbnail_youtube.png') });
  await browser.close();
})();
