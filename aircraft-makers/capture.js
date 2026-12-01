// render.html を 1 フレームずつ撮影し、ffmpeg で mp4 にエンコードする(並列ワーカー対応)
// 使い方: node capture.js [出力mp4]            … 全編を書き出す
//         node capture.js --stills 3,25.5 dir  … 指定秒の静止画(PNG)を dir に書き出す
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');
const os = require('os');

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.jpg': 'image/jpeg', '.png': 'image/png', '.json': 'application/json' };
function serve(root) {   // file:// だと写真を描いた canvas を読み出せないため、ローカル HTTP で配信する
  return new Promise(res => {
    const srv = http.createServer((req, rsp) => {
      const p = path.join(root, decodeURIComponent(req.url.split('?')[0]));
      if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { rsp.writeHead(404); return rsp.end(); }
      rsp.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
      fs.createReadStream(p).pipe(rsp);
    }).listen(0, '127.0.0.1', () => res(srv));
  });
}
async function openPage(browser, url) {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exit(1); });
  await page.goto(url);
  await page.evaluate(() => window.READY);
  return page;
}

(async () => {
  const srv = await serve(__dirname);
  const url = `http://127.0.0.1:${srv.address().port}/render.html`;
  const browser = await chromium.launch();

  if (process.argv[2] === '--stills') {
    const dir = process.argv[4] || path.join(__dirname, 'output', 'stills');
    fs.mkdirSync(dir, { recursive: true });
    const page = await openPage(browser, url);
    if (process.env.NOSUB) await page.evaluate(() => { window.HIDE_SUB = true; });   // サムネイル用に字幕を消す
    for (const t of process.argv[3].split(',').map(Number)) {
      const d = await page.evaluate((t) => { window.render(t); return document.getElementById('c').toDataURL('image/png'); }, t);
      const f = path.join(dir, `t${t.toFixed(1).padStart(6, '0')}.png`);
      fs.writeFileSync(f, Buffer.from(d.split(',')[1], 'base64')); console.log('wrote', f);
    }
    await browser.close(); srv.close(); return;
  }

  const out = process.argv[2] || path.join(__dirname, 'output', 'aircraft_makers_silent.mp4');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const probe = await openPage(browser, url);
  const { FPS, DURATION } = await probe.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  await probe.close();
  const total = Math.round(FPS * DURATION);
  const N = Math.max(1, Math.min(4, os.cpus().length));
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'cap-'));
  const t0 = Date.now(); let doneFrames = 0;
  const timer = setInterval(() => console.log(`frame ${doneFrames}/${total}  ${((Date.now() - t0) / 1000).toFixed(0)}s`), 15000);

  const parts = await Promise.all([...Array(N).keys()].map(async w => {
    const a = Math.floor(total * w / N), b = Math.floor(total * (w + 1) / N);
    const part = path.join(tmp, `part${w}.mp4`);
    const page = await openPage(browser, url);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(FPS), '-i', '-',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '21', '-preset', 'slow', '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
      '-vf', 'scale=in_range=full:out_range=tv:out_color_matrix=bt709', part]);
    ff.stderr.on('data', d => process.stderr.write(d));
    const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
    for (let i = a; i < b; i++) {
      const d = await page.evaluate((t) => { window.render(t); return document.getElementById('c').toDataURL('image/jpeg', 0.97); }, i / FPS);
      const buf = Buffer.from(d.split(',')[1], 'base64');
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      doneFrames++;
    }
    ff.stdin.end(); await done; await page.close();
    return part;
  }));
  clearInterval(timer);
  await browser.close(); srv.close();

  const list = path.join(tmp, 'list.txt');
  fs.writeFileSync(list, parts.map(p => `file '${p}'`).join('\n'));
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', out]);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`wrote ${out}  (${total} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s)`);
})().catch(e => { console.error(e); process.exit(1); });
