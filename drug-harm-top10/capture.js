// render.html を 1 フレームずつ撮影して mp4 にし、output/mix.wav(narrate.py が生成)があれば音声を合成する
// 使い方: node capture.js
const { chromium } = require('playwright');
const { spawn, spawnSync } = require('child_process');
const path = require('path');
const fs = require('fs');

(async () => {
  const outDir = path.join(__dirname, 'output');
  const silent = path.join(outDir, 'video_silent.mp4');
  const final = path.join(outDir, 'drug_harm_top10.mp4');
  const mix = path.join(outDir, 'mix.wav');
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'render.html'));
  await page.evaluate(() => document.fonts.load('900 40px "Noto Sans JP"').then(() => document.fonts.ready));
  const { FPS, DURATION } = await page.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const total = Math.round(FPS * DURATION);

  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium', '-movflags', '+faststart', silent]);
  ff.stderr.on('data', d => process.stderr.write(d));
  const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));

  const t0 = Date.now();
  for (let i = 0; i < total; i++) {
    const dataUrl = await page.evaluate((t) => { window.render(t); return document.getElementById('c').toDataURL('image/png'); }, i / FPS);
    const buf = Buffer.from(dataUrl.split(',')[1], 'base64');
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 300 === 0) console.log(`frame ${i}/${total}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
  ff.stdin.end();
  await done;
  // サムネイル用に 1 位発表後のフレームを保存
  const thumbT = await page.evaluate(() => TIMELINE.cues.find(c => c.id === 'intro2').end);
  await page.evaluate((t) => window.render(t), thumbT);
  await page.screenshot({ path: path.join(outDir, 'thumbnail.png') });
  await browser.close();
  console.log('wrote', silent);

  if (fs.existsSync(mix)) {
    const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', silent, '-i', mix, '-c:v', 'copy',
      '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', final], { stdio: 'inherit' });
    if (r.status !== 0) throw new Error('mux failed');
    console.log('wrote', final);
  } else {
    console.log('output/mix.wav が無いため無音版のみ。先に python3 narrate.py を実行してください。');
  }
})().catch(e => { console.error(e); process.exit(1); });
