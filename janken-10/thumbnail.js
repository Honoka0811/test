// thumbnail.html を描画して output/thumbnail.png と output/thumbnail.jpg (アップロード用) を書き出す
// 使い方: node thumbnail.js
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const path = require('path');
const fs = require('fs');

(async () => {
  const out = path.join(__dirname, 'output');
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'thumbnail.html'));
  await page.evaluate(() => window.ready);
  const url = await page.evaluate(() => document.getElementById('c').toDataURL('image/png'));
  await browser.close();
  const png = path.join(out, 'thumbnail.png'), jpg = path.join(out, 'thumbnail.jpg');
  fs.writeFileSync(png, Buffer.from(url.split(',')[1], 'base64'));
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', png, '-q:v', '2', jpg]);
  console.log('wrote', png, jpg);
})().catch(e => { console.error(e); process.exit(1); });
