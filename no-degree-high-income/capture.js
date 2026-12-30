// render.html を 1 フレームずつ描画して ffmpeg で mp4(無音)にエンコードする
// 使い方: node capture.js [出力mp4]
//         node capture.js --stills 1.5,10,80.5   … 指定秒の静止画を output/stills/ に書き出す(確認用)
//         node capture.js --thumb [出力jpg]      … サムネイル(1080×1920)を書き出す
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.jpg': 'image/jpeg', '.png': 'image/png', '.woff2': 'font/woff2' };

// 写真を canvas から書き出せるよう、同一オリジンのローカルサーバで配信する
function serve(root) {
  return new Promise(resolve => {
    const srv = http.createServer((req, res) => {
      const p = path.normalize(path.join(root, decodeURIComponent(req.url.split('?')[0])));
      if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); res.end(); return; }
      res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
      fs.createReadStream(p).pipe(res);
    }).listen(0, '127.0.0.1', () => resolve(srv));
  });
}

(async () => {
  const args = process.argv.slice(2);
  const stillsAt = args[0] === '--stills' ? args[1].split(',').map(Number) : null;
  const out = (!stillsAt && args[0] && !args[0].startsWith('--') && args[0]) || path.join(__dirname, 'output', 'video_silent.mp4');
  fs.mkdirSync(path.join(__dirname, 'output', stillsAt ? 'stills' : ''), { recursive: true });

  const srv = await serve(__dirname);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
  await page.goto(`http://127.0.0.1:${srv.address().port}/render.html`);
  await page.evaluate(() => window.ready);
  const { FPS, DURATION } = await page.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const grab = (t, type, q) => page.evaluate(([t, type, q]) => {
    window.render(t); return document.getElementById('c').toDataURL(type, q).split(',')[1];
  }, [t, type, q]);

  if (args[0] === '--thumb') {
    const f = args[1] || path.join(__dirname, 'output', 'thumbnail.jpg');
    const b64 = await page.evaluate(() => { window.renderThumbnail(); return document.getElementById('c').toDataURL('image/jpeg', 0.93).split(',')[1]; });
    fs.writeFileSync(f, Buffer.from(b64, 'base64'));
    console.log('wrote', f);
  } else if (stillsAt) {
    for (const t of stillsAt) {
      const f = path.join(__dirname, 'output', 'stills', `t${t.toFixed(2).padStart(6, '0')}.jpg`);
      fs.writeFileSync(f, Buffer.from(await grab(t, 'image/jpeg', 0.9), 'base64'));
      console.log('wrote', f);
    }
  } else {
    const total = Math.round(FPS * DURATION);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(FPS), '-i', '-',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '22', '-preset', 'slow', '-movflags', '+faststart', out]);
    ff.stderr.on('data', d => process.stderr.write(d));
    const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
    const t0 = Date.now();
    for (let i = 0; i < total; i++) {
      const buf = Buffer.from(await grab(i / FPS, 'image/jpeg', 0.96), 'base64');
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (i % 300 === 0) console.log(`frame ${i}/${total}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
    }
    ff.stdin.end();
    await done;
    console.log('wrote', out);
  }
  await browser.close();
  srv.close();
})().catch(e => { console.error(e); process.exit(1); });
