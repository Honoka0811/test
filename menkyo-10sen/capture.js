// render.html を Playwright(Chromium)で 1 フレームずつ撮影して output/frames/ に書き出し、ffmpeg で無音 mp4 にする。
// 使い方: node capture.js            全フレーム → output/video_silent.mp4
//         node capture.js 1.5 12 40  指定秒の静止画だけ output/still_*.png に書き出す(確認用)
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs'), path = require('path');

const HERE = __dirname, OUT = path.join(HERE, 'output'), FR = path.join(OUT, 'frames');
const URL_ = 'file://' + path.join(HERE, 'web', 'render.html') + '?capture=1';
const WORKERS = 4;

async function open(browser) {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('pageerror', e.message); process.exitCode = 1; });
  await page.goto(URL_);
  await page.waitForFunction('window.READY === true', null, { timeout: 120000 });
  return page;
}

(async () => {
  const browser = await chromium.launch({ args: ['--allow-file-access-from-files', '--font-render-hinting=none'] });
  const stills = process.argv.slice(2).map(Number);
  if (stills.length) {
    const page = await open(browser);
    for (const t of stills) {
      await page.evaluate(t => window.setTime(t), t);
      await page.screenshot({ path: path.join(OUT, `still_${t.toFixed(2).padStart(5, '0')}.png`) });
    }
    await browser.close(); return;
  }
  fs.rmSync(FR, { recursive: true, force: true }); fs.mkdirSync(FR, { recursive: true });
  const first = await open(browser);
  const { total, fps } = await first.evaluate('({ total: DATA.total, fps: DATA.fps })');
  const N = Math.round(total * fps);
  const pages = [first]; for (let i = 1; i < WORKERS; i++) pages.push(await open(browser));
  let done = 0; const t0 = Date.now();
  await Promise.all(pages.map(async (page, w) => {
    for (let f = w; f < N; f += WORKERS) {
      await page.evaluate(t => window.setTime(t), f / fps);
      await page.screenshot({ path: path.join(FR, String(f).padStart(5, '0') + '.jpg'), type: 'jpeg', quality: 96 });
      if (++done % 300 === 0) console.log(`${done}/${N} frames  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
  }));
  await browser.close();
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(fps), '-i', path.join(FR, '%05d.jpg'),
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '21', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
    path.join(OUT, 'video_silent.mp4')], { stdio: 'inherit' });
  fs.rmSync(FR, { recursive: true, force: true });
  console.log('wrote output/video_silent.mp4', N, 'frames');
})();
