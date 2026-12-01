// すべてのテクスチャを Canvas 2D で手続き的に生成する(外部画像なし)
import * as THREE from 'three';

export function rng(seed) {
  let a = seed >>> 0;
  return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
export function cv(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }

function tex(canvas, { srgb = true, repeat = null, aniso = 8 } = {}) {
  const t = new THREE.CanvasTexture(canvas);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat[0], repeat[1]); }
  t.anisotropy = aniso;
  return t;
}
// 左右(と上下)がつながるように 9 回描く
function wrapDraw(g, w, h, fn, wrapY = false) {
  for (const ox of [-w, 0, w]) for (const oy of wrapY ? [-h, 0, h] : [0]) { g.save(); g.translate(ox, oy); fn(); g.restore(); }
}
function blotches(g, R, w, h, n, rmin, rmax, color, alpha, wrapY = false) {
  for (let i = 0; i < n; i++) {
    const x = R() * w, y = R() * h, r = rmin + R() * (rmax - rmin), a = alpha * (0.4 + 0.6 * R());
    wrapDraw(g, w, h, () => {
      const gr = g.createRadialGradient(x, y, 0, x, y, r);
      gr.addColorStop(0, `rgba(${color},${a})`); gr.addColorStop(1, `rgba(${color},0)`);
      g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
    }, wrapY);
  }
}
function speckle(g, R, w, h, n, alpha) {
  for (let i = 0; i < n; i++) { const v = R() < 0.5 ? 0 : 255; g.fillStyle = `rgba(${v},${v},${v},${alpha * R()})`; g.fillRect(R() * w, R() * h, 1 + R() * 2, 1 + R() * 2); }
}
// 高さマップ(グレースケール canvas)→ 法線マップ
function heightToNormal(hc, strength, wrapY = true) {
  const w = hc.width, h = hc.height;
  const src = hc.getContext('2d').getImageData(0, 0, w, h).data;
  const out = cv(w, h), g = out.getContext('2d'), img = g.createImageData(w, h), d = img.data;
  const H = (x, y) => src[(((y + h) % h) * w + ((x + w) % w)) * 4] / 255;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const dx = (H(x + 1, y) - H(x - 1, y)) * strength, dy = (H(x, y + 1) - H(x, y - 1)) * strength;
    const l = Math.hypot(dx, dy, 1), i = (y * w + x) * 4;
    d[i] = (-dx / l * 0.5 + 0.5) * 255; d[i + 1] = (dy / l * 0.5 + 0.5) * 255; d[i + 2] = (1 / l * 0.5 + 0.5) * 255; d[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  return out;
}

// ---------- 壁(下半分タイル + 上は汚れた塗装)----------
export function wallTextures(seed, repeatX) {
  const R = rng(seed), W = 1024, H = 1024;
  const c = cv(W, H), g = c.getContext('2d');        // 色
  const hc = cv(W, H), hg = hc.getContext('2d');     // 高さ
  const rc = cv(W, H), rg = rc.getContext('2d');     // 粗さ
  const tileTop = 572, band = 40;                    // 下から 1.45m がタイル
  const y0 = H - tileTop;
  // 上部の塗装
  g.fillStyle = '#a4a595'; g.fillRect(0, 0, W, y0);
  hg.fillStyle = '#808080'; hg.fillRect(0, 0, W, H);
  rg.fillStyle = '#d8d8d8'; rg.fillRect(0, 0, W, H);
  blotches(g, R, W, y0, 60, 30, 160, '60,66,52', 0.22);
  blotches(g, R, W, y0, 30, 20, 90, '30,34,28', 0.3);
  // 天井からの雨だれ
  for (let i = 0; i < 46; i++) {
    const x = R() * W, len = 60 + R() * (y0 - 60), wd = 3 + R() * 16, a = 0.12 + R() * 0.3;
    wrapDraw(g, W, H, () => {
      const gr = g.createLinearGradient(0, 0, 0, len);
      gr.addColorStop(0, `rgba(38,36,26,${a})`); gr.addColorStop(1, 'rgba(38,36,26,0)');
      g.fillStyle = gr; g.fillRect(x - wd / 2, 0, wd, len);
    });
  }
  // 帯
  g.fillStyle = '#22392f'; g.fillRect(0, y0 - band, W, band);
  rg.fillStyle = '#909090'; rg.fillRect(0, y0 - band, W, band);
  hg.fillStyle = '#909090'; hg.fillRect(0, y0 - band, W, band);
  // タイル
  const tw = W / 20, th = tileTop / 10;
  g.fillStyle = '#4b4a41'; g.fillRect(0, y0, W, tileTop);
  hg.fillStyle = '#404040'; hg.fillRect(0, y0, W, tileTop);
  rg.fillStyle = '#e6e6e6'; rg.fillRect(0, y0, W, tileTop);
  for (let j = 0; j < 10; j++) for (let i = 0; i < 20; i++) {
    const x = i * tw, y = y0 + j * th, r = R();
    if (r < 0.018) continue;                         // 剥がれ落ちたタイル
    const v = 0.82 + R() * 0.2, yel = R() * 14;
    const base = [182 * v, 180 * v - yel * 0.3, 160 * v - yel];
    g.fillStyle = `rgb(${base[0] | 0},${base[1] | 0},${base[2] | 0})`;
    g.fillRect(x + 2, y + 2, tw - 4, th - 4);
    hg.fillStyle = '#c8c8c8'; hg.fillRect(x + 3, y + 3, tw - 6, th - 6);
    const rv = 60 + R() * 40; rg.fillStyle = `rgb(${rv},${rv},${rv})`; rg.fillRect(x + 2, y + 2, tw - 4, th - 4);
    if (r > 0.95) {                                   // ひび
      g.strokeStyle = 'rgba(30,28,22,0.7)'; g.lineWidth = 1.2; g.beginPath();
      let px = x + R() * tw, py = y + 2; g.moveTo(px, py);
      for (let k = 0; k < 5; k++) { px += (R() - 0.5) * 18; py += th / 5; g.lineTo(px, py); } g.stroke();
    }
  }
  // 汚れ: 床に近いほど黒ずむ + 帯の下の垂れ
  const gr = g.createLinearGradient(0, H - 260, 0, H);
  gr.addColorStop(0, 'rgba(20,18,12,0)'); gr.addColorStop(1, 'rgba(20,18,12,0.78)');
  g.fillStyle = gr; g.fillRect(0, H - 260, W, 260);
  for (let i = 0; i < 40; i++) {
    const x = R() * W, len = 80 + R() * 420, wd = 4 + R() * 22, a = 0.1 + R() * 0.28;
    wrapDraw(g, W, H, () => {
      const g2 = g.createLinearGradient(0, y0 - band, 0, y0 - band + len);
      g2.addColorStop(0, `rgba(30,26,16,${a})`); g2.addColorStop(1, 'rgba(30,26,16,0)');
      g.fillStyle = g2; g.fillRect(x - wd / 2, y0 - band, wd, len);
    });
  }
  blotches(g, R, W, H, 50, 20, 120, '25,28,20', 0.2);
  blotches(g, R, W, H, 14, 40, 140, '70,40,20', 0.12);
  speckle(g, R, W, H, 5000, 0.12);
  blotches(rg, R, W, H, 40, 30, 120, '255,255,255', 0.35);
  return {
    map: tex(c, { repeat: [repeatX, 1] }),
    normalMap: tex(heightToNormal(hc, 3.0), { srgb: false, repeat: [repeatX, 1] }),
    roughnessMap: tex(rc, { srgb: false, repeat: [repeatX, 1] }),
  };
}

// ---------- 床(濡れたコンクリート)----------
export function floorTextures(seed, repeatY) {
  const R = rng(seed), W = 1024, H = 1024;
  const c = cv(W, H), g = c.getContext('2d'), rc = cv(W, H), rg = rc.getContext('2d'), hc = cv(W, H), hg = hc.getContext('2d');
  g.fillStyle = '#7f8078'; g.fillRect(0, 0, W, H);
  rg.fillStyle = '#9a9a9a'; rg.fillRect(0, 0, W, H);
  hg.fillStyle = '#808080'; hg.fillRect(0, 0, W, H);
  blotches(g, R, W, H, 120, 20, 140, '20,22,18', 0.25, true);
  blotches(g, R, W, H, 60, 20, 100, '120,118,104', 0.12, true);
  speckle(g, R, W, H, 14000, 0.16);
  // 目地
  g.strokeStyle = 'rgba(15,15,12,0.8)'; g.lineWidth = 4;
  hg.strokeStyle = '#303030'; hg.lineWidth = 5;
  for (const y of [0, H / 2]) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); hg.beginPath(); hg.moveTo(0, y); hg.lineTo(W, y); hg.stroke(); }
  // ひび
  for (let i = 0; i < 7; i++) {
    g.strokeStyle = 'rgba(12,12,10,0.6)'; g.lineWidth = 1 + R() * 1.5; g.beginPath();
    let x = R() * W, y = R() * H; g.moveTo(x, y);
    for (let k = 0; k < 12; k++) { x += (R() - 0.5) * 90; y += (R() - 0.3) * 60; g.lineTo(x, y); } g.stroke();
  }
  // 水たまり: 暗く、つるつる
  for (let i = 0; i < 11; i++) {
    const x = R() * W, y = R() * H, n = 5 + (R() * 7 | 0);
    for (let k = 0; k < n; k++) {
      const px = x + (R() - 0.5) * 240, py = y + (R() - 0.5) * 120, r = 24 + R() * 60;
      wrapDraw(g, W, H, () => {
        let gr = g.createRadialGradient(px, py, r * 0.5, px, py, r);
        gr.addColorStop(0, 'rgba(14,16,14,0.16)'); gr.addColorStop(1, 'rgba(14,16,14,0)');
        g.fillStyle = gr; g.fillRect(px - r, py - r, r * 2, r * 2);
      }, true);
      wrapDraw(rg, W, H, () => {
        const gr = rg.createRadialGradient(px, py, r * 0.3, px, py, r * 0.95);
        gr.addColorStop(0, 'rgba(20,20,20,0.75)'); gr.addColorStop(1, 'rgba(20,20,20,0)');
        rg.fillStyle = gr; rg.fillRect(px - r, py - r, r * 2, r * 2);
      }, true);
    }
  }
  speckle(hg, R, W, H, 30000, 0.25);
  return {
    map: tex(c, { repeat: [1, repeatY] }),
    roughnessMap: tex(rc, { srgb: false, repeat: [1, repeatY] }),
    normalMap: tex(heightToNormal(hc, 1.2), { srgb: false, repeat: [1, repeatY] }),
  };
}

export function concreteTexture(seed, rx, ry, base = '#6a6b63') {
  const R = rng(seed), W = 512, H = 512, c = cv(W, H), g = c.getContext('2d');
  g.fillStyle = base; g.fillRect(0, 0, W, H);
  blotches(g, R, W, H, 70, 20, 110, '25,27,22', 0.3, true);
  blotches(g, R, W, H, 30, 20, 80, '130,128,115', 0.12, true);
  blotches(g, R, W, H, 8, 30, 90, '80,50,25', 0.14, true);
  speckle(g, R, W, H, 6000, 0.15);
  return tex(c, { repeat: [rx, ry] });
}

// 点字ブロック(黄色・すり減り)
export function tactileTexture(repeatY) {
  const R = rng(77), W = 128, H = 128, c = cv(W, H), g = c.getContext('2d');
  g.fillStyle = '#a8891c'; g.fillRect(0, 0, W, H);
  for (let i = 0; i < 4; i++) { g.fillStyle = '#c7a428'; g.fillRect(10 + i * 30, 0, 14, H); g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(24 + i * 30, 0, 3, H); }
  blotches(g, R, W, H, 30, 8, 40, '30,26,14', 0.45, true);
  g.strokeStyle = 'rgba(20,18,10,0.7)'; g.lineWidth = 2; g.strokeRect(0, 0, W, H);
  return tex(c, { repeat: [1, repeatY] });
}

// ---------- シャッター ----------
export function shutterTextures(seed) {
  const R = rng(seed), W = 512, H = 512, c = cv(W, H), g = c.getContext('2d'), hc = cv(W, H), hg = hc.getContext('2d');
  g.fillStyle = '#7d8284'; g.fillRect(0, 0, W, H);
  const n = 8, sh = H / n;
  for (let i = 0; i < n; i++) {
    const gr = g.createLinearGradient(0, i * sh, 0, (i + 1) * sh);
    gr.addColorStop(0, 'rgba(255,255,255,0.10)'); gr.addColorStop(0.5, 'rgba(0,0,0,0)'); gr.addColorStop(0.92, 'rgba(0,0,0,0.35)'); gr.addColorStop(1, 'rgba(0,0,0,0.6)');
    g.fillStyle = gr; g.fillRect(0, i * sh, W, sh);
    const hgr = hg.createLinearGradient(0, i * sh, 0, (i + 1) * sh);
    hgr.addColorStop(0, '#404040'); hgr.addColorStop(0.45, '#e0e0e0'); hgr.addColorStop(0.9, '#606060'); hgr.addColorStop(1, '#101010');
    hg.fillStyle = hgr; hg.fillRect(0, i * sh, W, sh);
  }
  for (let i = 0; i < 26; i++) {                     // さびの垂れ
    const x = R() * W, y = R() * H, len = 60 + R() * 300, wd = 3 + R() * 14, a = 0.15 + R() * 0.35;
    wrapDraw(g, W, H, () => {
      const gr = g.createLinearGradient(0, y, 0, y + len);
      gr.addColorStop(0, `rgba(84,44,18,${a})`); gr.addColorStop(1, 'rgba(84,44,18,0)');
      g.fillStyle = gr; g.fillRect(x - wd / 2, y, wd, len);
    }, true);
  }
  blotches(g, R, W, H, 40, 10, 70, '25,25,22', 0.3, true);
  speckle(g, R, W, H, 4000, 0.15);
  return { map: tex(c, { repeat: [3, 4.5] }), normalMap: tex(heightToNormal(hc, 2.2), { srgb: false, repeat: [3, 4.5] }) };
}

// ---------- 貼り紙 ----------
function paperBase(g, R, W, H) {
  g.fillStyle = '#d9d2b8'; g.fillRect(0, 0, W, H);
  blotches(g, R, W, H, 30, 30, 200, '120,96,50', 0.18);
  blotches(g, R, W, H, 10, 60, 220, '60,50,30', 0.16);
  // 折り目
  g.strokeStyle = 'rgba(70,60,40,0.25)'; g.lineWidth = 2;
  g.beginPath(); g.moveTo(0, H / 2 + 6); g.lineTo(W, H / 2 - 4); g.stroke();
  g.beginPath(); g.moveTo(W / 2 - 3, 0); g.lineTo(W / 2 + 5, H); g.stroke();
  // 端の黒ずみ
  const e = g.createRadialGradient(W / 2, H / 2, H * 0.3, W / 2, H / 2, H * 0.72);
  e.addColorStop(0, 'rgba(40,30,10,0)'); e.addColorStop(1, 'rgba(40,30,10,0.5)');
  g.fillStyle = e; g.fillRect(0, 0, W, H);
  speckle(g, R, W, H, 3000, 0.1);
}
function tape(g, W, H) {
  g.fillStyle = 'rgba(205,190,130,0.75)';
  for (const [x, y, a] of [[40, 22, -0.5], [W - 40, 24, 0.55], [38, H - 22, 0.45], [W - 42, H - 26, -0.5]]) {
    g.save(); g.translate(x, y); g.rotate(a); g.fillRect(-48, -17, 96, 34); g.restore();
  }
}
function vtext(g, R, str, x, y0, size, step, jit, color, font) {
  g.fillStyle = color; g.textAlign = 'center'; g.textBaseline = 'middle';
  [...str].forEach((ch, i) => {
    g.save();
    g.translate(x + (R() - 0.5) * jit, y0 + i * step + (R() - 0.5) * jit);
    g.rotate((R() - 0.5) * jit * 0.012);
    const s = size * (1 + (R() - 0.5) * jit * 0.012);
    g.font = `${s}px ${font}`;
    g.fillText(ch, 0, 0); g.fillText(ch, 0.8, 0.6);          // 二度書きで太く
    g.restore();
  });
}
export function paperSign1() {
  const R = rng(5), W = 512, H = 720, c = cv(W, H), g = c.getContext('2d');
  paperBase(g, R, W, H);
  vtext(g, R, '振り返らないで', 345, 96, 80, 84, 9, '#16130f', '"Yomogi","Shippori Mincho"');
  vtext(g, R, 'ください', 170, 240, 80, 88, 9, '#16130f', '"Yomogi","Shippori Mincho"');
  tape(g, W, H);
  return tex(c);
}
export function paperSign2() {
  const R = rng(9), W = 512, H = 720, c = cv(W, H), g = c.getContext('2d');
  paperBase(g, R, W, H);
  const col = '#6e0b0b';
  vtext(g, R, 'うしろに', 350, 150, 118, 128, 22, col, '"Yomogi","Shippori Mincho"');
  vtext(g, R, 'います', 160, 250, 118, 132, 22, col, '"Yomogi","Shippori Mincho"');
  // 垂れ
  for (let i = 0; i < 26; i++) {
    const x = (R() < 0.5 ? 350 : 160) + (R() - 0.5) * 90, y = 120 + R() * 470, len = 30 + R() * 190, wd = 2 + R() * 5;
    const gr = g.createLinearGradient(0, y, 0, y + len); gr.addColorStop(0, 'rgba(110,11,11,0.85)'); gr.addColorStop(1, 'rgba(110,11,11,0)');
    g.fillStyle = gr; g.fillRect(x, y, wd, len);
  }
  // 手形のようなかすれ
  g.globalAlpha = 0.5; g.fillStyle = col;
  for (let i = 0; i < 5; i++) { g.save(); g.translate(120 + i * 22, 640 - Math.sin(i * 0.8) * 16); g.rotate(-0.3 + i * 0.12); g.fillRect(-6, -40, 12, 50); g.restore(); }
  g.globalAlpha = 1;
  tape(g, W, H);
  return tex(c);
}
export function poster(kind) {
  const R = rng(kind * 31 + 3), W = 384, H = 512, c = cv(W, H), g = c.getContext('2d');
  g.textAlign = 'center'; g.textBaseline = 'middle';
  if (kind === 0) {
    g.fillStyle = '#c9c7b6'; g.fillRect(0, 0, W, H); g.fillStyle = '#1e3a66'; g.fillRect(0, 0, W, 150);
    g.fillStyle = '#e8e4d0'; g.font = '700 64px "Shippori Mincho"'; g.fillText('防犯カメラ', W / 2, 78);
    g.fillStyle = '#8a1a14'; g.font = '800 92px "Shippori Mincho"'; g.fillText('作動中', W / 2, 250);
    g.fillStyle = '#222'; g.font = '500 30px "Shippori Mincho"'; g.fillText('この通路は24時間', W / 2, 370); g.fillText('録画されています', W / 2, 415);
  } else {
    g.fillStyle = '#bfb98f'; g.fillRect(0, 0, W, H);
    g.fillStyle = '#7a1510'; g.font = '800 70px "Shippori Mincho"'; g.fillText('夜間の', W / 2, 110); g.fillText('ひとり歩き', W / 2, 200);
    g.fillStyle = '#1a1a1a'; g.font = '800 96px "Shippori Mincho"'; g.fillText('注意', W / 2, 340);
    g.font = '500 28px "Shippori Mincho"'; g.fillText('不審な人影を見たら110番', W / 2, 450);
  }
  blotches(g, R, W, H, 40, 30, 160, '50,44,26', 0.3);
  const gr = g.createLinearGradient(0, 0, 0, H); gr.addColorStop(0.5, 'rgba(30,26,16,0)'); gr.addColorStop(1, 'rgba(30,26,16,0.6)');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  speckle(g, R, W, H, 2500, 0.15);
  return tex(c);
}
export function exitSignTexture() {
  const W = 256, H = 96, c = cv(W, H), g = c.getContext('2d');
  g.fillStyle = '#0b6b3a'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#e8fff0'; g.font = '800 60px "Shippori Mincho"'; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText('出口', 100, 50);
  g.beginPath(); g.moveTo(180, 48); g.lineTo(215, 48); g.moveTo(200, 30); g.lineTo(220, 48); g.lineTo(200, 66); g.strokeStyle = '#e8fff0'; g.lineWidth = 9; g.stroke();
  return tex(c);
}
export function glowTexture() {
  const W = 128, c = cv(W, W), g = c.getContext('2d');
  const gr = g.createRadialGradient(W / 2, W / 2, 0, W / 2, W / 2, W / 2);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.25, 'rgba(255,255,255,0.35)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, W, W);
  return tex(c);
}
export function skyTexture() {
  const R = rng(3), W = 512, H = 512, c = cv(W, H), g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, H);
  gr.addColorStop(0, '#02030a'); gr.addColorStop(0.6, '#070a16'); gr.addColorStop(1, '#2a1c14');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  // 遠くのビルと窓
  for (let i = 0; i < 14; i++) {
    const x = R() * W, w = 30 + R() * 60, h = 60 + R() * 200;
    g.fillStyle = '#04050a'; g.fillRect(x, H - h, w, h);
    for (let k = 0; k < 10; k++) if (R() < 0.35) { g.fillStyle = R() < 0.7 ? 'rgba(255,200,120,0.55)' : 'rgba(180,220,255,0.5)'; g.fillRect(x + 4 + R() * (w - 10), H - h + 6 + R() * (h - 14), 4, 5); }
  }
  return tex(c);
}

// ---------- 怪異 ----------
export function dressTexture() {
  const R = rng(21), W = 256, H = 512, c = cv(W, H), g = c.getContext('2d');
  g.fillStyle = '#bfc0b4'; g.fillRect(0, 0, W, H);
  const gr = g.createLinearGradient(0, 0, 0, H);           // 裾ほど汚れている(v=0 が下)
  gr.addColorStop(0, 'rgba(40,34,22,0)'); gr.addColorStop(0.55, 'rgba(40,34,22,0.25)'); gr.addColorStop(1, 'rgba(22,18,10,0.92)');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  blotches(g, R, W, H, 50, 10, 60, '50,46,34', 0.3);
  blotches(g, R, W, 200, 16, 10, 46, '60,10,8', 0.5);      // 胸元の染み
  for (let i = 0; i < 60; i++) {                           // 縦じわ
    const x = R() * W; g.fillStyle = `rgba(20,20,16,${0.05 + R() * 0.12})`; g.fillRect(x, 0, 1 + R() * 3, H);
  }
  return tex(c);
}
export function hairTexture() {
  const R = rng(13), W = 128, H = 512, c = cv(W, H), g = c.getContext('2d');
  g.clearRect(0, 0, W, H);
  g.lineCap = 'round';
  for (let i = 0; i < 17; i++) {
    const x = 10 + R() * (W - 20), len = H * (0.55 + R() * 0.45), wd = 2.5 + R() * 6;
    g.strokeStyle = 'rgba(255,255,255,1)'; g.lineWidth = wd; g.beginPath(); g.moveTo(x, 0);
    g.bezierCurveTo(x + (R() - 0.5) * 16, len * 0.3, x + (R() - 0.5) * 26, len * 0.7, x + (R() - 0.5) * 36, len); g.stroke();
  }
  const t = tex(c, { srgb: false }); return t;
}

// 顔。jaw 0..1 で口が裂けるように開く
export function drawFace(g, W, H, jaw, fr) {
  const R = rng(1000 + (fr | 0));
  const RS = rng(4242);                                   // フレームで変わらない乱数
  g.fillStyle = '#737a70'; g.fillRect(0, 0, W, H);
  let gr = g.createRadialGradient(W * 0.5, H * 0.36, 10, W * 0.5, H * 0.42, W * 0.78);
  gr.addColorStop(0, '#dcdccf'); gr.addColorStop(0.45, '#aeb3a5'); gr.addColorStop(0.8, '#5d665d'); gr.addColorStop(1, '#262b28');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  blotches(g, RS, W, H, 40, 14, 80, '70,84,78', 0.2);
  blotches(g, RS, W, H, 18, 10, 50, '90,60,90', 0.12);
  // 血管
  g.lineCap = 'round';
  for (let i = 0; i < 26; i++) {
    let x = W * (0.2 + RS() * 0.6), y = H * (0.18 + RS() * 0.6);
    g.strokeStyle = `rgba(40,50,70,${0.12 + RS() * 0.2})`; g.lineWidth = 0.8 + RS() * 1.4; g.beginPath(); g.moveTo(x, y);
    for (let k = 0; k < 6; k++) { x += (RS() - 0.5) * 46; y += (RS() - 0.2) * 34; g.lineTo(x, y); } g.stroke();
  }
  const ex = [W * 0.295, W * 0.705], ey = H * 0.37;
  for (let s = 0; s < 2; s++) {
    // 眼窩の黒い落ちくぼみ
    g.save(); g.translate(ex[s], ey); g.scale(1, 1.25);
    gr = g.createRadialGradient(0, 0, W * 0.05, 0, 0, W * 0.21);
    gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(0.55, 'rgba(6,4,6,0.93)'); gr.addColorStop(1, 'rgba(10,6,10,0)');
    g.fillStyle = gr; g.beginPath(); g.arc(0, 0, W * 0.22, 0, 7); g.fill(); g.restore();
    // 目から垂れる黒い筋
    for (let k = 0; k < 7; k++) {
      const x = ex[s] + (RS() - 0.5) * W * 0.2, len = H * (0.12 + RS() * 0.4), wd = 3 + RS() * 9;
      const g2 = g.createLinearGradient(0, ey, 0, ey + len); g2.addColorStop(0, 'rgba(4,2,4,0.9)'); g2.addColorStop(1, 'rgba(4,2,4,0)');
      g.fillStyle = g2; g.fillRect(x - wd / 2, ey, wd, len);
    }
    // 見開いた眼球
    const px = ex[s] + (R() - 0.5) * 3, py = ey + (R() - 0.5) * 3 + (s ? 5 : 0), er = W * (s ? 0.07 : 0.078);
    gr = g.createRadialGradient(px, py, 0, px, py, er);
    gr.addColorStop(0, '#e2ded0'); gr.addColorStop(0.6, '#b9b1a0'); gr.addColorStop(1, '#3a2a26');
    g.fillStyle = gr; g.beginPath(); g.arc(px, py, er, 0, 7); g.fill();
    for (let k = 0; k < 9; k++) {                            // 充血
      const a = RS() * 6.28; g.strokeStyle = `rgba(150,20,20,${0.35 + RS() * 0.4})`; g.lineWidth = 0.8 + RS();
      g.beginPath(); g.moveTo(px + Math.cos(a) * er, py + Math.sin(a) * er);
      g.quadraticCurveTo(px + Math.cos(a + 0.4) * er * 0.6, py + Math.sin(a + 0.4) * er * 0.6, px + Math.cos(a) * er * 0.28, py + Math.sin(a) * er * 0.28); g.stroke();
    }
    g.fillStyle = '#000'; g.beginPath(); g.arc(px, py + 1, W * (s ? 0.011 : 0.016), 0, 7); g.fill();          // 点のような瞳
  }
  // 鼻孔
  g.fillStyle = 'rgba(8,6,8,0.85)';
  g.beginPath(); g.ellipse(W * 0.465, H * 0.535, 7, 12, 0.2, 0, 7); g.fill();
  g.beginPath(); g.ellipse(W * 0.535, H * 0.535, 7, 12, -0.2, 0, 7); g.fill();
  // 口
  const mx = W * 0.5, my = H * (0.63 + 0.1 * jaw), mw = W * (0.2 + 0.06 * jaw), mh = H * (0.012 + 0.215 * jaw);
  // 裂けた口角
  g.strokeStyle = 'rgba(40,4,6,0.9)'; g.lineWidth = 5; g.lineCap = 'round';
  for (const sgn of [-1, 1]) {
    g.beginPath(); g.moveTo(mx + sgn * mw * 0.9, my - mh * 0.2);
    g.quadraticCurveTo(mx + sgn * (mw + W * 0.07), my - H * 0.03, mx + sgn * (mw + W * 0.1), my - H * (0.07 + 0.03 * jaw)); g.stroke();
  }
  gr = g.createRadialGradient(mx, my, 2, mx, my, Math.max(mw, mh) * 1.25);
  gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(0.8, 'rgba(10,0,2,1)'); gr.addColorStop(1, 'rgba(30,6,8,0)');
  g.fillStyle = gr; g.beginPath(); g.ellipse(mx, my, mw * 1.12, mh * 1.12 + 5, 0, 0, 7); g.fill();
  g.fillStyle = '#020001'; g.beginPath(); g.ellipse(mx, my, mw, mh + 2, 0, 0, 7); g.fill();
  if (jaw > 0.15) {
    // のどの奥の赤
    gr = g.createRadialGradient(mx, my + mh * 0.2, 0, mx, my + mh * 0.2, mh * 0.8);
    gr.addColorStop(0, 'rgba(70,6,10,0.75)'); gr.addColorStop(1, 'rgba(70,6,10,0)');
    g.fillStyle = gr; g.beginPath(); g.ellipse(mx, my, mw * 0.8, mh * 0.85, 0, 0, 7); g.fill();
    // 歯
    const T2 = rng(99);
    for (const top of [true, false]) {
      const n = 11;
      for (let i = 0; i < n; i++) {
        const u = (i + 0.5) / n * 2 - 1, x = mx + u * mw * 0.86;
        const edge = Math.sqrt(Math.max(0, 1 - u * u * 0.95)) * mh;
        const th = (10 + T2() * 16) * (0.5 + jaw * 0.7), tw = mw * 1.6 / n * (0.55 + T2() * 0.35);
        if (T2() < 0.12) continue;
        g.fillStyle = `rgb(${200 + T2() * 30 | 0},${190 + T2() * 25 | 0},${150 + T2() * 30 | 0})`;
        g.beginPath();
        if (top) { g.moveTo(x - tw / 2, my - edge); g.lineTo(x + tw / 2, my - edge); g.lineTo(x + tw * 0.15, my - edge + th); g.lineTo(x - tw * 0.15, my - edge + th); }
        else { g.moveTo(x - tw / 2, my + edge); g.lineTo(x + tw / 2, my + edge); g.lineTo(x + tw * 0.15, my + edge - th); g.lineTo(x - tw * 0.15, my + edge - th); }
        g.fill();
      }
    }
  }
  // 顔の外側ほど闇に沈める
  gr = g.createRadialGradient(W * 0.5, H * 0.47, W * 0.2, W * 0.5, H * 0.47, W * 0.72);
  gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(0.6, 'rgba(0,0,0,0.25)'); gr.addColorStop(1, 'rgba(0,0,0,0.85)');
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  // 顔にかかる髪
  const HR = rng(31);
  g.strokeStyle = 'rgba(0,0,0,0.92)'; g.lineCap = 'round';
  for (let i = 0; i < 16; i++) {
    let x = W * (HR() < 0.5 ? 0.02 + HR() * 0.3 : 0.7 + HR() * 0.28); g.lineWidth = 1.5 + HR() * 5; g.beginPath(); g.moveTo(x, 0);
    g.bezierCurveTo(x + (HR() - 0.5) * 60, H * 0.3, x + (HR() - 0.5) * 80, H * 0.6, x + (HR() - 0.5) * 110, H); g.stroke();
  }
  // 生え際と輪郭の影
  gr = g.createLinearGradient(0, 0, 0, H * 0.24); gr.addColorStop(0, 'rgba(0,0,0,0.95)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = gr; g.fillRect(0, 0, W, H * 0.24);
  for (const sgn of [0, 1]) {
    gr = g.createLinearGradient(sgn ? W : 0, 0, sgn ? W * 0.8 : W * 0.2, 0); gr.addColorStop(0, 'rgba(0,0,0,0.9)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(sgn ? W * 0.8 : 0, 0, W * 0.2, H);
  }
}
export { tex };
