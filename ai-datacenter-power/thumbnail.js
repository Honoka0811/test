// render.html の renderThumb() を撮影して output/thumbnail.png と .jpg を書き出す
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const path = require('path');
const fs = require('fs');

(async () => {
  const out = path.join(__dirname, 'output');
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'render.html'));
  await page.evaluate(() => document.fonts.ready);
  const dataUrl = await page.evaluate(() => { window.renderThumb(); return document.getElementById('c').toDataURL('image/png'); });
  fs.writeFileSync(path.join(out, 'thumbnail.png'), Buffer.from(dataUrl.split(',')[1], 'base64'));
  await browser.close();
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', path.join(out, 'thumbnail.png'), '-q:v', '2', path.join(out, 'thumbnail.jpg')]);
  console.log('wrote', path.join(out, 'thumbnail.jpg'));
})().catch(e => { console.error(e); process.exit(1); });
