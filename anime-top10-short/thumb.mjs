// Render thumbnails (vertical 1080x1920 and horizontal 1280x720) reusing the video's original motifs.
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
const require = createRequire('/opt/node-tools/node_modules/');
const { chromium } = require('playwright');
const dir = path.dirname(new URL(import.meta.url).pathname);
const tl = JSON.parse(fs.readFileSync(path.join(dir, 'build/timeline.json')));
const scenes = JSON.parse(fs.readFileSync(path.join(dir, 'scenes.json')));

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 1920 } });
page.on('pageerror', e => { console.error('pageerror', e.message); process.exitCode = 1; });
await page.goto('file://' + path.join(dir, 'index.html'));
await page.evaluate(([a, b]) => init(a, b), [tl, scenes]);

const draw = layout => page.evaluate(({ layout, scenes }) => {
  const vertical = layout === 'v', w = vertical ? 1080 : 1280, h = vertical ? 1920 : 720;
  cv.width = w; cv.height = h;
  const sc = name => scenes.find(s => s.motif === name);
  // background
  const gr = g.createLinearGradient(0, 0, w, h); gr.addColorStop(0, '#12082e'); gr.addColorStop(0.5, '#2c1470'); gr.addColorStop(1, '#0a0620');
  g.fillStyle = gr; g.fillRect(0, 0, w, h);
  const cx0 = vertical ? 540 : 400, cy0 = vertical ? 960 : 360;
  glow(cx0, cy0, vertical ? 900 : 620, '#8a5cff', 0.35);
  for (let k = 0; k < 5; k++) { const R = (vertical ? 420 : 300) + k * 130, n = 14 + k * 8; for (let i = 0; i < n; i++) { const a = i / n * TAU + k * 0.4; g.fillStyle = `rgba(255,255,255,${0.22 - k * 0.035})`; g.save(); g.translate(cx0 + Math.cos(a) * R, cy0 + Math.sin(a) * R); g.rotate(a); g.fillRect(-16, -3, 32, 6); g.restore(); } }
  // circular medallions, each showing one of the video's abstract motifs
  const medal = (name, x, y, R, t) => {
    const s = sc(name);
    g.save(); g.beginPath(); g.arc(x, y, R, 0, TAU); g.clip();
    const b = g.createLinearGradient(0, y - R, 0, y + R); b.addColorStop(0, s.bg[0]); b.addColorStop(1, s.bg[1]); g.fillStyle = b; g.fillRect(x - R, y - R, R * 2, R * 2);
    const k = R / 400; g.translate(x, y); g.scale(k, k); g.translate(-CX, -CY); M[name](t, s); g.restore();
    g.lineWidth = R * 0.07; g.strokeStyle = s.accent; g.beginPath(); g.arc(x, y, R, 0, TAU); g.stroke();
    g.lineWidth = 3; g.strokeStyle = 'rgba(255,255,255,.55)'; g.beginPath(); g.arc(x, y, R + R * 0.075, 0, TAU); g.stroke();
  };
  const text = (str, x, y, font, fill, stroke, sw, align = 'center') => {
    g.font = font; g.textAlign = align; g.textBaseline = 'alphabetic'; g.lineJoin = 'round';
    if (stroke) { g.strokeStyle = stroke; g.lineWidth = sw; g.strokeText(str, x, y); }
    g.fillStyle = fill; g.fillText(str, x, y);
  };
  const badge = (str, x, y, size, rot) => {
    g.save(); g.translate(x, y); g.rotate(rot); g.font = `900 ${size}px 'Noto Sans JP'`;
    const tw = g.measureText(str).width, pw = tw + size * 1.1, ph = size * 1.75;
    g.fillStyle = 'rgba(0,0,0,.45)'; g.beginPath(); g.roundRect(-pw / 2 + 8, -ph / 2 + 10, pw, ph, ph * 0.28); g.fill();
    g.fillStyle = '#ff3d5a'; g.beginPath(); g.roundRect(-pw / 2, -ph / 2, pw, ph, ph * 0.28); g.fill();
    g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(str, 0, size * 0.04); g.restore();
  };
  const YEL = '#ffd84a', DK = '#0b0620';
  if (vertical) {
    medal('orbit', 205, 330, 150, 2.0); medal('clocks', 540, 270, 170, 2.6); medal('pair', 875, 330, 150, 1.9);
    medal('scale', 205, 1560, 150, 4.2); medal('network', 540, 1620, 170, 3.0); medal('radar', 875, 1560, 150, 3.4);
    text('観ると', 540, 690, "900 96px 'Noto Sans JP'", '#fff', DK, 22);
    text('価値観が変わる', 540, 850, "900 142px 'Noto Sans JP'", '#fff', DK, 28);
    text('アニメ', 540, 985, "900 110px 'Noto Sans JP'", '#fff', DK, 24);
    text('TOP10', 540, 1235, "400 270px 'Dela Gothic One'", YEL, DK, 34);
    badge('人生観、揺らぎます。', 540, 1345, 62, -0.035);
  } else {
    medal('clocks', 945, 178, 142, 2.6); medal('pair', 1158, 372, 100, 1.9);
    medal('orbit', 915, 520, 118, 2.0); medal('network', 1150, 596, 96, 3.0);
    text('観ると', 60, 120, "900 60px 'Noto Sans JP'", '#fff', DK, 16, 'left');
    text('価値観が変わる', 56, 232, "900 98px 'Noto Sans JP'", '#fff', DK, 22, 'left');
    text('アニメ', 60, 330, "900 78px 'Noto Sans JP'", '#fff', DK, 18, 'left');
    text('TOP10', 50, 525, "400 172px 'Dela Gothic One'", YEL, DK, 26, 'left');
    badge('人生観、揺らぎます。', 320, 628, 48, -0.03);
  }
  return cv.toDataURL('image/jpeg', 0.93);
}, { layout, scenes });

for (const [layout, name] of [['v', 'thumbnail-vertical.jpg'], ['h', 'thumbnail-horizontal.jpg']]) {
  const url = await draw(layout);
  fs.writeFileSync(path.join(dir, name), Buffer.from(url.split(',')[1], 'base64'));
  console.log(name, fs.statSync(path.join(dir, name)).size);
}
await browser.close();
