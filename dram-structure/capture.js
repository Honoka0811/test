// scene.html を 1 フレームずつ撮影し、ffmpeg で mp4 にエンコードする
// 使い方: node capture.js [出力mp4]            … 全フレームを動画化(無音)。CPU の数だけ並列に撮って最後につなぐ
//         node capture.js --frames 1.5,12 dir  … 指定秒の静止画を dir に書き出す(確認用)
//         node capture.js --thumb 出力.jpg     … サムネイルを書き出す(縦長と、横長の 出力_wide.jpg)
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('child_process');
const http = require('http');
const os = require('os');
const path = require('path');
const fs = require('fs');

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.ttf': 'font/ttf' };
function serve() {   // フォントとモジュールを確実に読み込むため file:// ではなく http で配信する
  const srv = http.createServer((req, res) => {
    const f = path.join(__dirname, path.normalize(decodeURIComponent(req.url.split('?')[0])).replace(/^([/\\]|\.\.)+/, ''));
    if (!f.startsWith(__dirname) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(res);
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}
const run = (cmd, args) => new Promise((res, rej) => { const p = spawn(cmd, args, { stdio: 'inherit' }); p.on('close', c => c === 0 ? res() : rej(new Error(`${cmd} exit ${c}`))); });

(async () => {
  const args = process.argv.slice(2);
  if (args[0] !== '--frames' && args[0] !== '--thumb' && args[0] !== '--part') {
    // 親: 区間ごとに子プロセスで撮影し、無劣化でつなぐ
    const out = args[0] || path.join(__dirname, 'output', 'dram_structure_silent.mp4');
    fs.mkdirSync(path.dirname(out), { recursive: true });
    const n = Math.max(1, Math.min(4, os.cpus().length)), parts = [...Array(n)].map((_, i) => out.replace(/\.mp4$/, `.part${i}.mp4`));
    await Promise.all(parts.map((p, i) => run(process.execPath, [__filename, '--part', String(i), String(n), p])));
    const list = out.replace(/\.mp4$/, '.txt');
    fs.writeFileSync(list, parts.map(p => `file '${p}'\n`).join(''));
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', out]);
    [...parts, list].forEach(f => fs.unlinkSync(f));
    console.log('wrote', out);
    return;
  }
  const srv = await serve();
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
  page.on('console', m => { if (m.type() === 'error') console.error('console:', m.text()); });
  await page.goto(`http://127.0.0.1:${srv.address().port}/scene.html?capture`);
  await page.waitForFunction(() => window.ready && window.render);
  await page.evaluate(() => window.ready);
  const { FPS, DURATION } = await page.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const grab = async (t, opts) => Buffer.from((await page.evaluate(([t, o]) => {
    window.render(t, o || {}); return document.getElementById('c').toDataURL('image/png');
  }, [t, opts])).split(',')[1], 'base64');

  if (args[0] === '--frames') {
    const dir = args[2] || path.join(__dirname, 'output', 'frames');
    fs.mkdirSync(dir, { recursive: true });
    const t0 = Date.now(), ts = args[1].split(',').map(Number);
    for (const t of ts) fs.writeFileSync(path.join(dir, `f_${t.toFixed(2).padStart(6, '0')}.png`), await grab(t));
    console.log('wrote frames to', dir, `(${((Date.now() - t0) / ts.length).toFixed(0)} ms/frame)`);
  } else if (args[0] === '--thumb') {
    for (const [kind, out] of [['tall', args[1]], ['wide', args[1].replace(/(\.jpe?g)$/, '_wide$1')]]) {
      const png = out.replace(/\.jpe?g$/, '.png');
      fs.writeFileSync(png, Buffer.from((await page.evaluate(k => window.thumb(k), kind)).split(',')[1], 'base64'));
      execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', png, '-q:v', '2', out]); fs.unlinkSync(png);
      console.log('wrote', out);
    }
  } else {
    const i = Number(args[1]), n = Number(args[2]), out = args[3], total = Math.round(FPS * DURATION);
    const f0 = Math.floor(total * i / n), f1 = Math.floor(total * (i + 1) / n);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', out]);
    ff.stderr.on('data', d => process.stderr.write(d));
    const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
    const t0 = Date.now();
    for (let f = f0; f < f1; f++) {
      const buf = await grab(f / FPS);
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if ((f - f0) % 200 === 0) console.log(`part ${i}: frame ${f - f0}/${f1 - f0}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
    }
    ff.stdin.end();
    await done;
  }
  await browser.close(); srv.close();
})().catch(e => { console.error(e); process.exit(1); });
