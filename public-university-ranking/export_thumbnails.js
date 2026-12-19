// thumbnails.html の3案を PNG/JPG に書き出す: node export_thumbnails.js
const { chromium } = require('playwright');
const path = require('path');
const { execFileSync } = require('child_process');
(async () => {
  const browser = await chromium.launch({ args: ['--allow-file-access-from-files'] });
  const page = await browser.newPage();
  await page.goto('file://' + path.join(__dirname, 'thumbnails.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(() => window.ready);
  const out = path.join(__dirname, 'upload', 'thumbnails');
  for (const [id, name] of [['a', 'thumb_A_vertical_photo'], ['b', 'thumb_B_vertical_grid'], ['c', 'thumb_C_landscape']]) {
    const url = await page.evaluate(id => document.getElementById(id).toDataURL('image/png'), id);
    const png = path.join(out, name + '.png');
    require('fs').writeFileSync(png, Buffer.from(url.split(',')[1], 'base64'));
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', png, '-q:v', '2', path.join(out, name + '.jpg')]);
    require('fs').unlinkSync(png);
    console.log('wrote', name + '.jpg');
  }
  await browser.close();
})();
