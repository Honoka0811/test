// Retimes each scene to fit its narration, then renders frames.
// usage: node capture.js stills t1,t2,...   |  node capture.js video out_silent.mp4
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const FPS = 30, LEAD = 0.6, TAIL = 0.9, END = 2.5;
// scene key, old window [os, oe] as authored in index.html (--s / --e)
const ORDER = [['s1', 0, 5], ['s2', 5, 14], ['s3', 14, 22], ['s4', 22, 26], ['s5', 26, 33], ['s6a', 33, 40],
  ['s6c', 70, 80], ['s6b', 40, 47], ['s7', 47, 53], ['s8', 53, 59], ['s9', 59, 65]];
const dur = JSON.parse(fs.readFileSync(path.join(__dirname, 'narr/durations.json'))).dur;
let t0 = 0;
const TL = ORDER.map(([key, os, oe], i) => {
  const oldLen = oe - os, speech = LEAD + dur[key];
  const len = Math.max(oldLen, speech + (i === ORDER.length - 1 ? END : TAIL));
  const k = Math.max(1, Math.min(len, speech + 0.3) / oldLen); // stretch reveals across the speech
  const sc = { key, os, oe, ns: t0, ne: t0 + len, k, voice: t0 + LEAD };
  t0 += len; return sc;
});
const TOTAL = t0;
fs.writeFileSync(path.join(__dirname, 'timeline.json'), JSON.stringify({ total: TOTAL, scenes: TL }, null, 1));

(async () => {
  const [mode, arg] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'index.html'));
  await page.evaluate(async ({ TL, TOTAL }) => {
    const scenes = [...document.querySelectorAll('.scene')];
    const byS = s => scenes.find(e => parseFloat(e.style.getPropertyValue('--s')) === s);
    const prog = document.getElementById('prog');
    prog.getAnimations().forEach(a => a.cancel());
    const all = [];
    TL.forEach(sc => {
      const el = byS(sc.os); sc.el = el;
      el.getAnimations().forEach(a => a.cancel());
      el.getAnimations({ subtree: true }).filter(a => a.effect.target !== el).forEach(a => {
        const d = a.effect.getTiming().delay / 1000;
        a.effect.updateTiming({ delay: (sc.ns + (d - sc.os) * sc.k) * 1000 });
        a.pause(); all.push(a);
      });
    });
    window.seek = t => {
      prog.style.transform = `scaleX(${Math.min(1, t / TOTAL)})`;
      TL.forEach((sc, i) => {
        const fin = Math.min(1, (t - sc.ns) / .35), fout = i === TL.length - 1 ? 1 : Math.min(1, (sc.ne - t) / .35);
        sc.el.style.opacity = Math.max(0, Math.min(fin, fout));
        sc.el.style.visibility = (t < sc.ns - .01 || t > sc.ne + .01) ? 'hidden' : 'visible';
      });
      all.forEach(a => { a.currentTime = t * 1000; });
    };
    for (let t = 0; t < TOTAL; t += 1) { window.seek(t); document.body.offsetHeight; }
    await document.fonts.ready;
  }, { TL, TOTAL });
  await page.waitForTimeout(500);
  if (mode === 'stills') {
    for (const t of arg.split(',').map(Number)) {
      await page.evaluate(t => window.seek(t), t);
      await page.screenshot({ path: path.join(__dirname, `still_${t}.png`) });
    }
  } else {
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '20', arg], { stdio: ['pipe', 'ignore', 'inherit'] });
    const N = Math.ceil(FPS * TOTAL);
    for (let i = 0; i < N; i++) {
      await page.evaluate(t => window.seek(t), i / FPS);
      const buf = await page.screenshot({ type: 'jpeg', quality: 92 });
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    }
    ff.stdin.end();
    await new Promise(r => ff.on('close', r));
  }
  await browser.close();
  console.log('total', TOTAL.toFixed(2));
})();
