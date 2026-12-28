// render.html を 1 フレームずつ描画し、ffmpeg で無音の mp4 にエンコードする
// 使い方: node capture.js build/timeline.json build/video.mp4
//         node capture.js build/timeline.json --still 12.3 out.png   (確認用の静止画)
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

const WORKERS = Number(process.env.CAPTURE_WORKERS || 4);

async function openPage(browser, timeline) {
  const page = await browser.newPage({ viewport: { width: timeline.width, height: timeline.height }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('page error:', e); process.exit(1); });
  await page.addInitScript(tl => { window.TIMELINE = tl; }, timeline);
  await page.goto('file://' + path.join(__dirname, 'render.html'));
  await page.evaluate(() => window.ready);
  return page;
}

function frame(page, t) {
  return page.evaluate(t => { window.render(t); return document.getElementById('c').toDataURL('image/png'); }, t)
    .then(url => Buffer.from(url.split(',')[1], 'base64'));
}

(async () => {
  const timeline = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch();

  if (process.argv[3] === '--still') {
    const page = await openPage(browser, timeline);
    fs.writeFileSync(process.argv[5], await frame(page, Number(process.argv[4])));
    await browser.close();
    return;
  }

  const out = process.argv[3];
  const { fps, duration } = timeline;
  const total = Math.round(duration * fps);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium',
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
    '-vf', 'scale=out_color_matrix=bt709:out_range=tv', out]);
  ff.stderr.on('data', d => process.stderr.write(d));
  const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));

  // 複数ページで並列に描画し、フレーム順に ffmpeg へ流す
  const pages = await Promise.all(Array.from({ length: WORKERS }, () => openPage(browser, timeline)));
  const t0 = Date.now();
  for (let i = 0; i < total; i += WORKERS) {
    const batch = [];
    for (let k = 0; k < WORKERS && i + k < total; k++) batch.push(frame(pages[k], (i + k) / fps));
    for (const buf of await Promise.all(batch)) {
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    }
    if (i % 300 < WORKERS) console.log(`  frame ${i}/${total}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
  ff.stdin.end();
  await done;
  await browser.close();
  console.log('  wrote', out);
})().catch(e => { console.error(e); process.exit(1); });
