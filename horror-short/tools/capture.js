// 決定論的な render(t) を持つ HTML を 1 フレームずつ撮影し、ffmpeg で mp4 にする(並列ワーカー対応)。
//
// ページ側の約束:
//   window.FPS, window.DURATION            … フレームレートと総尺(秒)
//   window.render(t)                        … 時刻 t 秒のフレームを <canvas id="c"> に描く(同期 or Promise)
//   window.ready (任意)                     … 素材読み込み完了を表す Promise
//
// 使い方:
//   node tools/capture.js <page.html> <out.mp4> [--workers 3] [--from 0] [--to 12.5] [--crf 14] [--preset slow] [--tune grain|none|...]
//                         [--x264 "name=value:name=value"]   (x264 への追加指定)
//   node tools/capture.js <page.html> --stills 1.0,2.5,7 --outdir stills/   (PNG 静止画だけ書き出す。確認用)
const { chromium } = require('playwright');
const { spawn, spawnSync } = require('child_process');
const path = require('path');
const fs = require('fs');

function parseArgs(argv) {
  const a = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--')) { a[argv[i].slice(2)] = argv[i + 1]; i++; } else a._.push(argv[i]);
  }
  return a;
}

async function openPage(browser, html, query) {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.error('[pageerror]', e.message));
  page.on('console', m => { if (m.type() === 'error') console.error('[console.error]', m.text()); });
  await page.goto('file://' + path.resolve(html) + (query ? '?' + query : ''));
  await page.evaluate(async () => { await document.fonts.ready; if (window.ready) await window.ready; });
  return page;
}

const GRAB = async (t) => {
  await window.render(t);
  return document.getElementById('c').toDataURL('image/png');
};

(async () => {
  const args = parseArgs(process.argv.slice(2));
  const html = args._[0];
  if (!html) { console.error('usage: node capture.js <page.html> <out.mp4> [--workers N] | --stills t1,t2 --outdir dir'); process.exit(2); }
  const query = args.query || '';

  // ---- 静止画モード ----
  if (args.stills) {
    const outdir = args.outdir || 'stills';
    fs.mkdirSync(outdir, { recursive: true });
    const browser = await chromium.launch();
    const page = await openPage(browser, html, query);
    for (const s of String(args.stills).split(',')) {
      const t = parseFloat(s);
      const dataUrl = await page.evaluate(GRAB, t);
      const f = path.join(outdir, `t${t.toFixed(2).padStart(6, '0')}.png`);
      fs.writeFileSync(f, Buffer.from(dataUrl.split(',')[1], 'base64'));
      console.log('wrote', f);
    }
    await browser.close();
    return;
  }

  // ---- 動画モード ----
  const out = args._[1];
  if (!out) { console.error('missing output path'); process.exit(2); }
  fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
  const workers = parseInt(args.workers || '3', 10);
  const crf = args.crf || '14';
  const preset = args.preset || 'slow';
  const tune = (args.tune || 'grain') === 'none' ? [] : ['-tune', args.tune || 'grain'];   // --tune none で指定なし

  const probe = await chromium.launch();
  const p0 = await openPage(probe, html, query);
  const { FPS, DURATION } = await p0.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  await probe.close();
  const f0 = Math.round(parseFloat(args.from || '0') * FPS);
  const f1 = Math.round(parseFloat(args.to || String(DURATION)) * FPS);
  const total = f1 - f0;
  // 分担の境目はキーフレーム間隔(30 コマ)の倍数にそろえる。そろえないと、つなぎ目だけ GOP が半端になり、
  // 止まっている文字の縁が 1 コマだけ揺れる(そろえても、キーフレームのたびのわずかな揺れは残る。黒地に細い線と文字の画では
  // --x264 "aq-mode=0" を足すと、文字の縁に符号量が回って、ほぼ無くなる)
  const KEYINT = 30;
  const per = Math.ceil(total / workers / KEYINT) * KEYINT;
  const tmp = out + '.parts';
  fs.rmSync(tmp, { recursive: true, force: true });
  fs.mkdirSync(tmp, { recursive: true });
  const t0 = Date.now();
  let done = 0;

  async function runWorker(w) {
    const a = f0 + w * per, b = Math.min(f1, a + per);
    if (a >= b) return null;
    const seg = path.join(tmp, `seg${String(w).padStart(2, '0')}.mp4`);
    const browser = await chromium.launch();
    const page = await openPage(browser, html, query);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
      '-vf', 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
      '-c:v', 'libx264', '-crf', String(crf), '-preset', preset, ...tune,
      '-refs', '4', '-level', '4.2',                 // 1080x1920 で Level 4.2 に収める(preset slow の既定 5 枚だと 5.0 になり、古い端末のデコーダが嫌う)
      '-x264-params', `keyint=${KEYINT}:scenecut=0:open-gop=0${args.x264 ? ':' + args.x264 : ''}`,
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
      '-video_track_timescale', '15360', seg]);
    ff.stderr.on('data', d => process.stderr.write(d));
    const closed = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
    for (let i = a; i < b; i++) {
      const dataUrl = await page.evaluate(GRAB, i / FPS);
      const buf = Buffer.from(dataUrl.split(',')[1], 'base64');
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      done++;
      if (done % 60 === 0) {
        const el = (Date.now() - t0) / 1000;
        console.log(`frame ${done}/${total}  ${el.toFixed(0)}s elapsed  eta ${(el / done * (total - done)).toFixed(0)}s`);
      }
    }
    ff.stdin.end();
    await closed;
    await browser.close();
    return seg;
  }

  const segs = (await Promise.all(Array.from({ length: workers }, (_, w) => runWorker(w)))).filter(Boolean);
  const list = path.join(tmp, 'list.txt');
  fs.writeFileSync(list, segs.map(s => `file '${path.resolve(s)}'`).join('\n') + '\n');
  const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', out], { stdio: 'inherit' });
  if (r.status !== 0) { console.error('concat failed'); process.exit(1); }
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`wrote ${out}  (${total} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s)`);
})().catch(e => { console.error(e); process.exit(1); });
