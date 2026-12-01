// 指定した時刻の静止画を書き出す(確認用): node still.js 出力dir t1 t2 ... [--w=540]
const { chromium } = require('playwright'); const http = require('http'); const fs = require('fs'); const path = require('path');
const root = __dirname;
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.woff': 'font/woff', '.json': 'application/json' };
exports.serve = () => new Promise(res => { const srv = http.createServer((q, s) => { const p = path.join(root, decodeURIComponent(q.url.split('?')[0])); fs.readFile(p, (e, d) => { if (e) { s.writeHead(404); s.end(); return; } s.writeHead(200, { 'Content-Type': mime[path.extname(p)] || 'application/octet-stream' }); s.end(d); }); }).listen(0, () => res(srv)); });
exports.open = async (srv) => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 540, height: 960 } });
  p.on('console', m => { const t = m.text(); if (!/GPU stall|will no longer repeat/.test(t)) console.log('[page]', t); }); p.on('pageerror', e => console.log('[pageerror]', e.message));
  await p.goto(`http://localhost:${srv.address().port}/render.html`); await p.waitForFunction('window.ready', null, { timeout: 120000 });
  return { b, p };
};
if (require.main === module) (async () => {
  const args = process.argv.slice(2); const out = args.shift(); fs.mkdirSync(out, { recursive: true });
  const w = +((args.find(a => a.startsWith('--w=')) || '--w=540').slice(4));
  const times = args.filter(a => !a.startsWith('--')).map(Number);
  const srv = await exports.serve(); const { b, p } = await exports.open(srv);
  for (const t of times) {
    const t0 = Date.now();
    const url = await p.evaluate(([t, w]) => { window.renderFrame(t); const s = document.getElementById('out'); const c = document.createElement('canvas'); c.width = w; c.height = w * 16 / 9; c.getContext('2d').drawImage(s, 0, 0, c.width, c.height); return c.toDataURL('image/jpeg', 0.85); }, [t, w]);
    const f = path.join(out, `t${t.toFixed(2).padStart(6, '0')}.jpg`); fs.writeFileSync(f, Buffer.from(url.split(',')[1], 'base64'));
    console.log(f, (Date.now() - t0) + 'ms');
  }
  await b.close(); srv.close();
})();
