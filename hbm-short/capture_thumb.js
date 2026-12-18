// thumbnail.html を撮影して、完全版のサムネイル(縦・横)を書き出す
// 使い方: node capture_thumb.js   → output/hbm_full_thumb_vertical.jpg / output/hbm_full_thumb_16x9.jpg
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const path = require('path');
const fs = require('fs');

(async () => {
  const browser = await chromium.launch();
  for (const [mode, w, h, name] of [['v', 1080, 1920, 'hbm_full_thumb_vertical'], ['h', 1280, 720, 'hbm_full_thumb_16x9']]) {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
    await page.goto('file://' + path.join(__dirname, 'thumbnail.html') + '?mode=' + mode);
    const png = await page.evaluate(async () => {
      window.drawThumb();   // 1回描いて使う文字を集め、フォントを読み込んでから描き直す
      await Promise.all([...window.USED_TEXT].map(s => { const k = s.indexOf('|'); return document.fonts.load(`${s.slice(0, k)} 40px "M PLUS Rounded 1c"`, s.slice(k + 1)); }));
      await document.fonts.ready;
      window.drawThumb();
      return document.getElementById('c').toDataURL('image/png');
    });
    const tmp = path.join(__dirname, 'output', name + '.png'), out = path.join(__dirname, 'output', name + '.jpg');
    fs.writeFileSync(tmp, Buffer.from(png.split(',')[1], 'base64'));
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', tmp, '-q:v', '2', out]);
    fs.unlinkSync(tmp);
    console.log('wrote', out);
    await page.close();
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
