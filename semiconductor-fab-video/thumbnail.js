// サムネイル(1920×1080 JPEG)を書き出す。動画と同じ描画部品(lib.js / scenes)を使う
// 使い方: node thumbnail.js [出力パス]
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
(async () => {
  const out = process.argv[2] || path.join(__dirname, 'upload', 'thumbnail.jpg');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.on('pageerror', e => console.error('PAGE ERROR', e.message));
  await page.goto('file://' + path.join(__dirname, 'render.html') + '?capture');
  await page.evaluate(async () => { await document.fonts.ready; for (const w of [500, 700, 800, 900]) await document.fonts.load(`${w} 20px MPR`, 'あ'); });
  const url = await page.evaluate(() => {
    const t = 2.3;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    backdrop(ctx, t, { grid: 0.1, top: '#0f2f55', bottom: '#040b17' });
    // 右: クリーンルームの断面
    glow(ctx, 1440, 430, 760, C.cyan, 0.55);
    drawCleanroomSection(ctx, 1000, 120, 880, 600, t, { air: 1, oht: 1 });
    // 左下: ウェハーとチップ
    glow(ctx, 300, 960, 520, C.cyan, 0.5);
    drawWafer(ctx, 250, 960, 330, { dies: 1, n: 13, t: 1.2, sheen: 1.5, rot: -0.2 });
    arrow(ctx, 610, 900, 720, 900, { color: C.amber, lw: 14, head: 40 });
    glow(ctx, 880, 890, 260, C.cyan, 0.9);
    drawChip(ctx, 880, 890, 230, { t: 0.2 });
    // 手前: クリーンスーツの作業者
    ctx.fillStyle = lg(ctx, 1100, 0, 1500, 0, ['rgba(4,11,23,0)', 'rgba(4,11,23,0.6)']); ctx.fillRect(1100, 722, 820, 358);
    glow(ctx, 1590, 760, 420, '#ffffff', 0.35);
    drawWorker(ctx, 1590, 1130, 3.1, {});
    // 文字
    const fit = (s, size, maxW) => Math.min(size, size * maxW / tw(ctx, s, size, 900));
    const big = (s, y, size, color, glowC) => {
      const sz = fit(s, size, 900);
      txt(ctx, s, 70, y, { size: sz, w: 900, color: '#04121f', align: 'left', stroke: '#04121f', sw: sz * 0.22 });
      txt(ctx, s, 70, y, { size: sz, w: 900, color, align: 'left', glowC });
    };
    pill(ctx, 'アニメで解説', 70, 120, { size: 58, bg: C.cyan, align: 'left' });
    pill(ctx, '約4分', 70 + tw(ctx, 'アニメで解説', 58, 800) + 58 * 1.4 + 26, 120, { size: 58, bg: C.amber, align: 'left' });
    big('半導体工場の', 320, 150, '#ffffff', hexA(C.cyan, 0.9));
    big('内部を図解!', 530, 190, C.amber, hexA(C.amber, 0.6));
    return document.getElementById('c').toDataURL('image/jpeg', 0.93);
  });
  fs.writeFileSync(out, Buffer.from(url.split(',')[1], 'base64'));
  console.log('wrote', out, fs.statSync(out).size);
  await browser.close();
})();
