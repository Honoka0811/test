// render.html を 1 フレームずつ撮影し、ffmpeg で mp4 にエンコードする
// 使い方:
//   node capture.js [出力mp4]            無音版の動画を書き出す
//   node capture.js --frames 1.5,8.2 dir  指定時刻の静止画(確認用)を dir に書き出す
//   node capture.js --thumb out.png       サムネイル(字幕なしのタイトル画面)を書き出す
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

(async () => {
  const args = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
  await page.goto('file://' + path.join(__dirname, 'render.html'));
  await page.evaluate(() => window.READY);
  const { FPS, DURATION, titleEnd } = await page.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION, titleEnd: window.TIMELINE.scenes[0].dur }));
  const shot = async (t, opt) => {
    const url = await page.evaluate(([t, opt]) => { window.render(t, opt); return document.getElementById('c').toDataURL('image/png'); }, [t, opt || {}]);
    return Buffer.from(url.split(',')[1], 'base64');
  };

  if (args[0] === '--frames') {
    const dir = args[2] || path.join(__dirname, 'output', 'frames');
    fs.mkdirSync(dir, { recursive: true });
    for (const s of args[1].split(',')) fs.writeFileSync(path.join(dir, `f_${Number(s).toFixed(2)}.png`), await shot(Number(s)));
    await browser.close();
    return;
  }
  if (args[0] === '--thumb') {
    const out = args[1] || path.join(__dirname, 'output', 'thumbnail.png');
    fs.writeFileSync(out, await shot(titleEnd - 0.4, { caption: false }));
    await browser.close();
    console.log('wrote', out);
    return;
  }

  const out = args[0] || path.join(__dirname, 'output', 'joshidai_ranking.mp4');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const total = Math.round(FPS * DURATION);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium', '-movflags', '+faststart', out]);
  ff.stderr.on('data', d => process.stderr.write(d));
  const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
  const t0 = Date.now();
  for (let i = 0; i < total; i++) {
    const buf = await shot(i / FPS);
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 300 === 0) console.log(`frame ${i}/${total}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
  ff.stdin.end();
  await done;
  await browser.close();
  console.log('wrote', out);
})().catch(e => { console.error(e); process.exit(1); });
