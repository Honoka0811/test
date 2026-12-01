// 確認用: 指定した時刻のフレームを画像に書き出す
// 使い方: node shot.js <出力dir> <秒|シーンID+秒>...   例: node shot.js /tmp/s 12.5 clean+3 --full
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
(async () => {
  const args = process.argv.slice(2), full = args.includes('--full');
  const [dir, ...times] = args.filter(a => a !== '--full');
  fs.mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.on('pageerror', e => console.error('PAGE ERROR', e.message));
  page.on('console', m => { if (m.type() === 'error') console.error('CONSOLE', m.text()); });
  await page.goto('file://' + path.join(__dirname, 'render.html') + '?capture');
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(async () => { for (const w of [500, 700, 800, 900]) await document.fonts.load(`${w} 20px MPR`, 'あ'); });
  for (const spec of times) {
    const url = await page.evaluate(({ spec, full }) => {
      let t;
      if (spec.includes('+')) { const [id, off] = spec.split('+'); t = TIMELINE.scenes.find(s => s.id === id).start + parseFloat(off); }
      else t = parseFloat(spec);
      try { window.render(t); } catch (e) { return 'ERR ' + e.stack; }
      const c = document.getElementById('c');
      if (full) return c.toDataURL('image/png');
      const d = document.createElement('canvas'); d.width = 960; d.height = 540;
      d.getContext('2d').drawImage(c, 0, 0, 960, 540); return d.toDataURL('image/jpeg', 0.9);
    }, { spec, full });
    if (url.startsWith('ERR')) { console.error(spec, url); continue; }
    const f = path.join(dir, spec.replace(/[^\w.+-]/g, '_') + (full ? '.png' : '.jpg'));
    fs.writeFileSync(f, Buffer.from(url.split(',')[1], 'base64'));
    console.log(f);
  }
  await browser.close();
})();
