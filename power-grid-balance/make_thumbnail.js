// thumbnail.html からサムネイルを書き出す
// 出力: upload/thumbnail.jpg(縦 1080×1920)、upload/thumbnail_16x9.jpg(横 1280×720)、output/thumbnail.png(縦・PNG)
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const path = require('path');
const fs = require('fs');

(async () => {
  const up = path.join(__dirname, 'upload'), out = path.join(__dirname, 'output');
  fs.mkdirSync(up, { recursive: true }); fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('PAGE ERROR:', e.message); process.exitCode = 1; });
  await page.goto('file://' + path.join(__dirname, 'thumbnail.html'));
  await page.evaluate(() => window.READY);
  for (const [kind, png, jpg] of [['v', path.join(out, 'thumbnail.png'), path.join(up, 'thumbnail.jpg')],
                                  ['h', path.join(out, 'thumbnail_16x9.png'), path.join(up, 'thumbnail_16x9.jpg')]]) {
    const url = await page.evaluate(k => { window.draw(k); return document.getElementById('c').toDataURL('image/png'); }, kind);
    fs.writeFileSync(png, Buffer.from(url.split(',')[1], 'base64'));
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', png, '-q:v', '2', jpg]);
    console.log('wrote', jpg);
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
