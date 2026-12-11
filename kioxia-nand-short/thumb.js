// thumbnail.html を撮影して output/thumbnail.png / .jpg を書き出す
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('file://' + path.join(__dirname, 'thumbnail.html'));
  await p.evaluate(() => document.fonts.ready);
  const png = path.join(__dirname, 'output', 'thumbnail.png');
  await p.screenshot({ path: png });
  await b.close();
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', png, '-q:v', '2', path.join(__dirname, 'output', 'thumbnail.jpg')]);
  console.log('wrote', png);
})();
