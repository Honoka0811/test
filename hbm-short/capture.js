// render.html を 1 フレームずつ撮影し、ffmpeg で mp4 にエンコードする
// 使い方: node capture.js [--ep 名前] 出力mp4            … 全フレームを書き出す
//         node capture.js [--ep 名前] --still 秒 出力png … 1 フレームだけ PNG で保存(確認用)
// --ep は process(既定) / stacking / full
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

(async () => {
  const args = process.argv.slice(2);
  const ep = args[0] === '--ep' ? args.splice(0, 2)[1] : 'process';
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
  await page.goto('file://' + path.join(__dirname, 'render.html') + '?capture=1&ep=' + ep);
  const { FPS, DURATION } = await page.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const total = Math.round(FPS * DURATION);

  // 予備パス: 全フレームを一度描いて使う文字を集め、必要なフォント(サブセット)を読み込む
  await page.evaluate(async ({ total, FPS }) => {
    for (let i = 0; i < total; i++) window.render(i / FPS);
    await Promise.all([...window.USED_TEXT].map(s => { const k = s.indexOf('|'); return document.fonts.load(`${s.slice(0, k)} 40px "M PLUS Rounded 1c"`, s.slice(k + 1)); }));
    await document.fonts.ready;
  }, { total, FPS });
  const grab = async t => Buffer.from((await page.evaluate(t => { window.render(t); return document.getElementById('c').toDataURL('image/png'); }, t)).split(',')[1], 'base64');

  if (args[0] === '--still') {
    const times = args[1].split(',').map(Number);
    for (const t of times) {
      const out = times.length > 1 ? args[2].replace(/\.png$/, `_${t.toFixed(2)}.png`) : args[2];
      fs.writeFileSync(out, await grab(t)); console.log('wrote', out);
    }
    await browser.close(); return;
  }

  const out = args[0];
  if (!out) throw new Error('出力ファイルを指定してください');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium', '-movflags', '+faststart', out]);
  ff.stderr.on('data', d => process.stderr.write(d));
  const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
  const t0 = Date.now();
  for (let i = 0; i < total; i++) {
    const buf = await grab(i / FPS);
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 300 === 0) console.log(`frame ${i}/${total}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
  ff.stdin.end();
  await done;
  await browser.close();
  console.log('wrote', out);
})().catch(e => { console.error(e); process.exit(1); });
