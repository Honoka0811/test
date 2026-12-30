// 確認用: 指定した時刻のフレームを PNG で書き出す。 使い方: node snap.js 出力ディレクトリ 秒 [秒 ...]
// 秒の代わりに thumb と書くと、サムネイル(thumbnail.png)を書き出す。
const { chromium } = require('playwright');
const path = require('path'); const fs = require('fs');
(async () => {
  const [dir, ...ts] = process.argv.slice(2);
  fs.mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.error('PAGE ERROR', e.message));
  page.on('console', m => { if (m.type() === 'error') console.error('CONSOLE', m.text()); });
  await page.goto('file://' + path.resolve(process.env.RENDER_HTML || path.join(__dirname, 'render.html')));
  await page.evaluate(() => document.fonts.ready);
  for (const t of ts) {
    if (t === 'thumb') {   // サムネイル
      const url = await page.evaluate(() => { window.renderThumb(); return document.getElementById('c').toDataURL('image/png'); });
      fs.writeFileSync(path.join(dir, 'thumbnail.png'), Buffer.from(url.split(',')[1], 'base64'));
      continue;
    }
    const url = await page.evaluate(t => { window.render(t); return document.getElementById('c').toDataURL('image/png'); }, +t);
    fs.writeFileSync(path.join(dir, `f_${(+t).toFixed(2).padStart(6, '0')}.png`), Buffer.from(url.split(',')[1], 'base64'));
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
