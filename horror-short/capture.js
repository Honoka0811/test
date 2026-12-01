// render.html を 1 フレームずつ描画して frames/ に JPEG で保存する(範囲を分けて並列実行できる)
// 使い方: node capture.js [開始フレーム] [終了フレーム(含まない)] [--half]
const fs = require('fs'); const path = require('path'); const st = require('./still.js');
(async () => {
  const a = process.argv.slice(2).filter(x => !x.startsWith('--')); const half = process.argv.includes('--half');
  const dir = path.join(__dirname, half ? 'frames_half' : 'frames'); fs.mkdirSync(dir, { recursive: true });
  const srv = await st.serve(); const { b, p } = await st.open(srv);
  const { FPS, DURATION } = await p.evaluate(() => ({ FPS: window.FPS, DURATION: window.DURATION }));
  const f0 = +(a[0] || 0), f1 = Math.min(+(a[1] || FPS * DURATION), FPS * DURATION);
  const t0 = Date.now();
  for (let i = f0; i < f1; i++) {
    const url = await p.evaluate(([t, half]) => {
      window.renderFrame(t); const s = document.getElementById('out');
      if (!half) return s.toDataURL('image/jpeg', 0.96);
      const c = window.__h || (window.__h = Object.assign(document.createElement('canvas'), { width: 360, height: 640 })); c.getContext('2d').drawImage(s, 0, 0, 360, 640); return c.toDataURL('image/jpeg', 0.85);
    }, [i / FPS, half]);
    fs.writeFileSync(path.join(dir, String(i).padStart(5, '0') + '.jpg'), Buffer.from(url.split(',')[1], 'base64'));
    if ((i - f0) % 100 === 0) console.log(`frame ${i} (${f0}-${f1})  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  await b.close(); srv.close(); console.log('done', f0, f1);
})().catch(e => { console.error(e); process.exit(1); });
