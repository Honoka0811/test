// render.html を 1 フレームずつ描画し、ffmpeg(libx264)で mp4 にする。WORKERS 本のブラウザで並列に撮って最後に連結する
// 使い方: node capture.js [出力パス]     環境変数 WORKERS(既定 4)
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('child_process');
const path = require('path'), fs = require('fs');

const out = process.argv[2] || path.join(__dirname, 'output', 'fab_tour_silent.mp4');
const WORKERS = +(process.env.WORKERS || 4);
const tmp = path.join(path.dirname(out), '.parts');

async function worker(id, from, to, fps) {
  const part = path.join(tmp, `part${String(id).padStart(2, '0')}.mp4`);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exitCode = 1; });
  await page.goto('file://' + path.join(__dirname, 'render.html') + '?capture');
  await page.evaluate(async () => { await document.fonts.ready; for (const w of [500, 700, 800, 900]) await document.fonts.load(`${w} 20px MPR`, 'あ'); await document.fonts.load('700 20px NSJ', 'あ'); });
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(fps), '-i', '-',
    '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-g', String(fps * 2),
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', part]);
  ff.stderr.on('data', d => process.stderr.write(d));
  const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
  const t0 = Date.now();
  for (let i = from; i < to; i++) {
    const url = await page.evaluate(t => { window.render(t); return document.getElementById('c').toDataURL('image/jpeg', 0.96); }, i / fps);
    if (!ff.stdin.write(Buffer.from(url.slice(url.indexOf(',') + 1), 'base64'))) await new Promise(r => ff.stdin.once('drain', r));
    if (id === 0 && (i - from) % 300 === 0) console.log(`worker0 frame ${i - from}/${to - from}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end(); await done; await browser.close();
  return part;
}

(async () => {
  fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp, { recursive: true });
  const tl = JSON.parse(fs.readFileSync(path.join(__dirname, 'output', 'timeline.json'), 'utf8'));
  const fps = tl.fps, total = Math.round(tl.duration * fps), per = Math.ceil(total / WORKERS);
  console.log(`${total} frames, ${WORKERS} workers`);
  const parts = await Promise.all(Array.from({ length: WORKERS }, (_, k) => worker(k, k * per, Math.min(total, (k + 1) * per), fps)));
  const list = path.join(tmp, 'list.txt');
  fs.writeFileSync(list, parts.map(p => `file '${p}'`).join('\n'));
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', out]);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log('wrote', out);
})().catch(e => { console.error(e); process.exit(1); });
