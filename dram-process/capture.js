// render.html を 1 フレームずつ撮影し、ffmpeg で mp4 にエンコードする
// 使い方: node capture.js [出力mp4]            … 全フレームを動画化(無音)
//         node capture.js --frames 1.5,12 dir  … 指定秒の静止画を dir に書き出す(確認用)
//         node capture.js --thumb 出力.jpg     … サムネイルを書き出す(縦長と、横長の 出力_wide.jpg)
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.ttf': 'font/ttf' };
function serve() {   // フォントを確実に読み込むため file:// ではなく http で配信する
  const srv = http.createServer((req, res) => {
    const f = path.join(__dirname, path.normalize(decodeURIComponent(req.url.split('?')[0])).replace(/^([/\\]|\.\.)+/, ''));
    if (!f.startsWith(__dirname) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(res);
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}

(async () => {
  const args = process.argv.slice(2);
  const srv = await serve();
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
  await page.goto(`http://127.0.0.1:${srv.address().port}/render.html?capture`);
  await page.evaluate(() => window.ready);
  const { FPS, DURATION } = await page.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const grab = async (t, opts) => Buffer.from((await page.evaluate(([t, o]) => {
    window.render(t, o || {}); return document.getElementById('c').toDataURL('image/png');
  }, [t, opts])).split(',')[1], 'base64');

  if (args[0] === '--frames') {
    const dir = args[2] || path.join(__dirname, 'output', 'frames');
    fs.mkdirSync(dir, { recursive: true });
    for (const t of args[1].split(',').map(Number)) fs.writeFileSync(path.join(dir, `f_${t.toFixed(2).padStart(6, '0')}.png`), await grab(t));
    console.log('wrote frames to', dir);
  } else if (args[0] === '--thumb') {
    // 縦長(ショート用)と横長(_wide。SNS やブログ用)の 2 枚を書き出す
    for (const [kind, out] of [['tall', args[1]], ['wide', args[1].replace(/(\.jpe?g)$/, '_wide$1')]]) {
      const png = out.replace(/\.jpe?g$/, '.png');
      fs.writeFileSync(png, Buffer.from((await page.evaluate(k => window.thumb(k), kind)).split(',')[1], 'base64'));
      execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', png, '-q:v', '2', out]); fs.unlinkSync(png);
      console.log('wrote', out);
    }
  } else {
    const out = args[0] || path.join(__dirname, 'output', 'dram_process_silent.mp4');
    fs.mkdirSync(path.dirname(out), { recursive: true });
    const total = Math.round(FPS * DURATION);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-movflags', '+faststart', out]);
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
    console.log('wrote', out);
  }
  await browser.close(); srv.close();
})().catch(e => { console.error(e); process.exit(1); });
