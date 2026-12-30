// render.html を 1 フレームずつ撮影し、ffmpeg で mp4 にする(並列ワーカーで区間ごとに撮って最後に連結)
// 使い方: node capture.js [出力mp4] [ワーカー数]     単発フレーム: node capture.js --frame <秒> <出力png>
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('child_process');
const path = require('path'), fs = require('fs'), http = require('http');

// file:// だと canvas が汚染扱いになり toDataURL できないため、ローカル HTTP で配信する
function serve(root) {
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.jpg': 'image/jpeg', '.ttf': 'font/ttf', '.json': 'application/json' };
  const srv = http.createServer((req, res) => {
    const p = path.join(root, decodeURIComponent(req.url.split('?')[0]));
    if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(res);
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}
async function open(browser, port) {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exit(1); });
  await page.goto(`http://127.0.0.1:${port}/render.html`);
  await page.evaluate(() => window.ready);
  return page;
}

(async () => {
  const srv = await serve(__dirname), port = srv.address().port;
  const browser = await chromium.launch();
  if (process.argv[2] === '--frame') {
    const page = await open(browser, port);
    for (let i = 3; i + 1 < process.argv.length; i += 2) {
      const url = await page.evaluate(t => { window.render(t); return document.getElementById('c').toDataURL('image/png'); }, parseFloat(process.argv[i]));
      fs.writeFileSync(process.argv[i + 1], Buffer.from(url.split(',')[1], 'base64'));
    }
    await browser.close(); srv.close(); return;
  }
  const out = path.resolve(process.argv[2] || path.join(__dirname, 'build', 'video.mp4'));
  const workers = parseInt(process.argv[3] || '4', 10);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const probe = await open(browser, port);
  const { FPS, DURATION } = await probe.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  await probe.close();
  const total = Math.round(FPS * DURATION), per = Math.ceil(total / workers), t0 = Date.now();
  const parts = [];
  await Promise.all([...Array(workers)].map(async (_, w) => {
    const a = w * per, b = Math.min(total, a + per); if (a >= b) return;
    const part = out.replace(/\.mp4$/, `.part${w}.mp4`); parts[w] = part;
    const page = await open(browser, port);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(FPS), '-i', '-',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23', '-preset', 'slow', '-g', String(FPS), '-color_range', 'tv', '-vf', 'scale=in_range=full:out_range=tv', part]);
    ff.stderr.on('data', d => process.stderr.write(d));
    const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
    for (let i = a; i < b; i++) {
      const url = await page.evaluate(t => { window.render(t); return document.getElementById('c').toDataURL('image/jpeg', 0.97); }, i / FPS);
      if (!ff.stdin.write(Buffer.from(url.split(',')[1], 'base64'))) await new Promise(r => ff.stdin.once('drain', r));
      if (w === 0 && (i - a) % 150 === 0) console.log(`worker0 frame ${i - a}/${b - a}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end(); await done; await page.close();
  }));
  await browser.close(); srv.close();
  const list = out.replace(/\.mp4$/, '.parts.txt');
  fs.writeFileSync(list, parts.filter(Boolean).map(p => `file '${p}'`).join('\n'));
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', out]);
  parts.filter(Boolean).forEach(p => fs.unlinkSync(p)); fs.unlinkSync(list);
  console.log('wrote', out, `(${total} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s)`);
})().catch(e => { console.error(e); process.exit(1); });
