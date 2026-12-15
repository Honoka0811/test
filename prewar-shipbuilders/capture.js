// render.html を 1 フレームずつ撮影し、ffmpeg で mp4 にエンコードする(複数ページで並列に撮る)
// 使い方: node capture.js [出力パス] [並列数]
const { chromium } = require('playwright');
const { spawn, spawnSync } = require('child_process');
const path = require('path');
const fs = require('fs');
const { start } = require('./serve');

(async () => {
  const out = process.argv[2] || path.join(__dirname, 'output', 'prewar_shipbuilders_silent.mp4');
  const workers = parseInt(process.argv[3] || '3', 10);
  const tmp = path.join(__dirname, 'output', 'segments');
  fs.mkdirSync(tmp, { recursive: true });
  const server = await start();
  const browser = await chromium.launch();
  const url = server.url + '/render.html?still=1';

  async function open() {
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
    page.on('pageerror', e => { console.error('page error:', e.message); process.exit(1); });
    await page.goto(url);
    await page.evaluate(() => window.ready);
    return page;
  }
  const first = await open();
  const { FPS, DURATION } = await first.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const total = Math.round(FPS * DURATION);
  const per = Math.ceil(total / workers);
  const t0 = Date.now();

  async function run(w, page) {
    const from = w * per, to = Math.min(total, from + per);
    const seg = path.join(tmp, `seg${w}.mp4`);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '19', '-preset', 'medium', '-g', String(FPS * 2), seg]);
    ff.stderr.on('data', d => process.stderr.write(d));
    const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
    for (let i = from; i < to; i++) {
      const dataUrl = await page.evaluate((t) => { window.render(t); return document.getElementById('c').toDataURL('image/png'); }, i / FPS);
      const buf = Buffer.from(dataUrl.split(',')[1], 'base64');
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (w === 0 && (i - from) % 150 === 0) console.log(`frame ${(i - from) * workers}/${total}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end();
    await done;
    return seg;
  }
  const pages = [first];
  for (let w = 1; w < workers; w++) pages.push(await open());
  const segs = await Promise.all(pages.map((p, w) => run(w, p)));
  await browser.close();
  server.close();

  const list = path.join(tmp, 'list.txt');
  fs.writeFileSync(list, segs.map(s => `file '${s}'`).join('\n'));
  const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', out], { stdio: 'inherit' });
  if (r.status !== 0) process.exit(1);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log('wrote', out, `(${total} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s)`);
})().catch(e => { console.error(e); process.exit(1); });
