// フレームを1枚ずつ決定論的にレンダリングして JPEG 連番で保存する
// 使い方: node render.mjs --w 1080 --h 1920 --start 0 --end 1140 --out frames
//         node render.mjs --stills 3.5,7.8,19.9 --out stills
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.dirname(fileURLToPath(import.meta.url));
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const W = +arg('w', 720), H = +arg('h', 1280), out = path.resolve(root, arg('out', 'frames'));
const stills = arg('stills', null);
fs.mkdirSync(out, { recursive: true });

const mime = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const p = path.join(root, decodeURIComponent(req.url.split('?')[0]));
  if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'content-type': mime[path.extname(p)] || 'application/octet-stream' });
  fs.createReadStream(p).pipe(res);
}).listen(0);
const port = server.address().port;

const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl'] });
const page = await browser.newPage({ viewport: { width: W, height: H } });
page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.log('[page]', m.text()); });
page.on('pageerror', e => console.log('[pageerror]', e.message));
await page.goto(`http://localhost:${port}/index.html?w=${W}&h=${H}`);
await page.waitForFunction('window.READY === true', null, { timeout: 120000 });
const total = await page.evaluate('window.TOTAL_FRAMES');
const fps = 30;

let frames;
if (stills) frames = stills.split(',').map(s => Math.round(+s * fps));
else { const s = +arg('start', 0), e = Math.min(+arg('end', total), total); frames = Array.from({ length: e - s }, (_, i) => s + i); }
const mod = +arg('mod', 1), rem = +arg('rem', 0);
if (!stills) frames = frames.filter(f => f % mod === rem && !(arg('resume', null) && fs.existsSync(path.join(out, `${String(f).padStart(5, '0')}.jpg`))));

const t0 = Date.now();
for (let i = 0; i < frames.length; i++) {
  const f = frames[i];
  const url = await page.evaluate(`window.renderFrame(${f})`);
  const name = stills ? `t${(f / fps).toFixed(2).padStart(5, '0')}.jpg` : `${String(f).padStart(5, '0')}.jpg`;
  fs.writeFileSync(path.join(out, name), Buffer.from(url.split(',')[1], 'base64'));
  if (i % 20 === 0) console.log(`frame ${f} (${i + 1}/${frames.length}) ${((Date.now() - t0) / 1000).toFixed(1)}s`);
}
console.log(`done ${frames.length} frames in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
await browser.close(); server.close();
