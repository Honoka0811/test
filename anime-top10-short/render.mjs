// Render frames of index.html with headless Chromium.
//   node render.mjs                -> all frames into build/frames (4 workers)
//   node render.mjs 100 400 900    -> only those frames into build/preview
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
const require = createRequire('/opt/node-tools/node_modules/');
const { chromium } = require('playwright');

const dir = path.dirname(new URL(import.meta.url).pathname);
const tl = JSON.parse(fs.readFileSync(path.join(dir, 'build/timeline.json')));
const scenes = JSON.parse(fs.readFileSync(path.join(dir, 'scenes.json')));
const only = process.argv.slice(2).map(Number);
const out = path.join(dir, only.length ? 'build/preview' : 'build/frames');
fs.mkdirSync(out, { recursive: true });
const frames = only.length ? only : [...Array(tl.frames).keys()];
const WORKERS = only.length ? 1 : 4;

const browser = await chromium.launch();
await Promise.all([...Array(WORKERS).keys()].map(async w => {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('pageerror', e.message); process.exitCode = 1; });
  await page.goto('file://' + path.join(dir, 'index.html'));
  const n = await page.evaluate(([a, b]) => init(a, b), [tl, scenes]);
  if (w === 0) console.log('fonts loaded:', n);
  // contiguous slice per worker so scene state changes rarely
  const per = Math.ceil(frames.length / WORKERS);
  for (const f of frames.slice(w * per, (w + 1) * per)) {
    await page.evaluate(f => renderFrame(f), f);
    await page.screenshot({ path: path.join(out, `f${String(f).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 93 });
    if (w === 0 && f % 150 === 0) console.log('frame', f);
  }
  await page.close();
}));
await browser.close();
