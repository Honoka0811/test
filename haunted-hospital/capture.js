// render.html を 1 フレームずつ撮影し、ffmpeg で mp4(無音)にエンコードする
// 使い方:
//   node capture.js                 … output/haunted_hospital_silent.mp4 と output/thumbnail.png、output/events.json を書き出す
//   node capture.js --preview 10 45 … 指定秒のフレームだけ output/preview_*.png に書き出す(確認用)
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

const OUT_DIR = path.join(__dirname, 'output');

(async () => {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exit(1); });
  await page.goto('file://' + path.join(__dirname, 'render.html'));
  await page.evaluate(() => document.fonts.ready);

  // 字幕(narrate.py が書き出した発話タイミング)
  const cuesPath = path.join(OUT_DIR, 'cues.json');
  if (fs.existsSync(cuesPath)) {
    const cues = JSON.parse(fs.readFileSync(cuesPath, 'utf8'));
    await page.evaluate(c => { window.CUES = c; }, cues);
  } else console.warn('cues.json がありません(字幕なしで描画します)');

  const shot = async (fn, arg) => {
    const url = await page.evaluate(([fn, arg]) => { window[fn](arg); return document.getElementById('c').toDataURL('image/png'); }, [fn, arg]);
    return Buffer.from(url.split(',')[1], 'base64');
  };

  const pi = process.argv.indexOf('--preview');
  if (pi >= 0) {
    for (const s of process.argv.slice(pi + 1)) {
      const f = path.join(OUT_DIR, `preview_${s}.png`);
      fs.writeFileSync(f, await shot('render', parseFloat(s)));
      console.log('wrote', f);
    }
    await browser.close();
    return;
  }

  const events = await page.evaluate(() => window.EVENTS);
  fs.writeFileSync(path.join(OUT_DIR, 'events.json'), JSON.stringify(events, null, 1));
  fs.writeFileSync(path.join(OUT_DIR, 'thumbnail.png'), await shot('renderThumb'));

  const out = path.join(OUT_DIR, 'haunted_hospital_silent.mp4');
  const { FPS, DURATION } = await page.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const total = Math.round(FPS * DURATION);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(FPS), '-i', '-',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '28', '-preset', 'slow', '-movflags', '+faststart', out]);
  ff.stderr.on('data', d => process.stderr.write(d));
  const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
  const t0 = Date.now();
  for (let i = 0; i < total; i++) {
    const url = await page.evaluate(t => { window.render(t); return document.getElementById('c').toDataURL('image/jpeg', 0.93); }, i / FPS);
    const b = Buffer.from(url.split(',')[1], 'base64');
    if (!ff.stdin.write(b)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 300 === 0) console.log(`frame ${i}/${total}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
  ff.stdin.end();
  await done;
  await browser.close();
  console.log('wrote', out);
})().catch(e => { console.error(e); process.exit(1); });
