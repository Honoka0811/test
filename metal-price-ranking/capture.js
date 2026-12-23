// render.html を 1 フレームずつ描画し、ffmpeg で mp4(無音)にエンコードする
// 使い方: node capture.js [出力mp4]            … 全編を書き出す
//         node capture.js --stills 3,10.5,95  … 指定秒の静止画を output/stills/ に書き出す(確認用)
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const http = require('http');

// file:// だと canvas が汚染扱いになり書き出せないので、ローカル HTTP サーバー経由で開く
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.jpg': 'image/jpeg', '.png': 'image/png', '.ttf': 'font/ttf' };
function serve() {
  const srv = http.createServer((req, res) => {
    const p = path.join(__dirname, decodeURIComponent(req.url.split('?')[0]));
    if (!p.startsWith(__dirname) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
    fs.createReadStream(p).pipe(res);
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}

(async () => {
  const args = process.argv.slice(2);
  const srv = await serve();
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.error('pageerror', e.message));
  await page.goto(`http://127.0.0.1:${srv.address().port}/render.html`);
  await page.evaluate(() => window.READY);
  const { FPS, DURATION } = await page.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const grab = (t, type, q) => page.evaluate(([t, type, q]) => { window.render(t); return document.getElementById('c').toDataURL(type, q); }, [t, type, q])
    .then(u => Buffer.from(u.split(',')[1], 'base64'));

  if (args[0] === '--stills') {
    const dir = path.join(__dirname, 'output', 'stills'); fs.mkdirSync(dir, { recursive: true });
    for (const s of args[1].split(',')) {
      const f = path.join(dir, `t${String(s).padStart(6, '0')}.png`);
      fs.writeFileSync(f, await grab(parseFloat(s), 'image/png')); console.log('wrote', f);
    }
    await browser.close(); srv.close(); return;
  }

  const out = args[0] || path.join(__dirname, 'output', 'video_silent.mp4');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const total = Math.round(FPS * DURATION);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(FPS), '-i', '-',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium', '-movflags', '+faststart', out]);
  ff.stderr.on('data', d => process.stderr.write(d));
  const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
  const t0 = Date.now();
  for (let i = 0; i < total; i++) {
    const buf = await grab(i / FPS, 'image/jpeg', 0.97);
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 300 === 0) console.log(`frame ${i}/${total}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
  ff.stdin.end();
  await done;
  await browser.close(); srv.close();
  console.log('wrote', out);
})().catch(e => { console.error(e); process.exit(1); });
