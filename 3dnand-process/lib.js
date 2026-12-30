'use strict';
// 3D NAND 解説動画の共通部品: 描画の小道具、タイムライン、背景、構造図(斜投影)、共通 UI。
// timeline.js(window.TIMELINE)の後、各動画の render.html のスクリプトより前に読み込む。
// 各動画側は stateAt() などで構造の状態 st を作り、drawStructure(st, t) に渡す。

const TL = window.TIMELINE;
const W = 1080, H = 1920;
window.FPS = TL.fps; window.DURATION = TL.duration;
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');
const FONT = '"Noto Sans CJK JP", "Noto Sans JP", "IPAGothic", sans-serif';

const C = {
  bg0: '#0A0F1E', bg1: '#131C38', panel: '#111930', panelLine: '#26335A',
  text: '#F3F6FB', sub: '#A3B3CF', dim: '#6B7A99', accent: '#5CE1E6', accent2: '#B892FF', warn: '#FF6B6B',
  si: '#56627F', siDark: '#3E4963', oxide: '#9DB8DC', nitride: '#2FB38A', w: '#F5B83D', wLight: '#FFDD8F',
  poly: '#B892FF', ono: '#FF7EB6', resist: '#D0604A', ild: '#5F779C', void: '#060A14', cu: '#E8884A',
  metal: '#D5DDEC', liquid: '#4FD8E8', plasma: '#C56BFF',
};

// ---------- 小道具 ----------
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, u) => a + (b - a) * u;
const prog = (t, a, b) => clamp((t - a) / Math.max(1e-6, b - a));
const eOut = u => 1 - Math.pow(1 - u, 3);
const eInOut = u => u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
const eBack = u => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2); };
const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

function font(size, weight = 400) { ctx.font = `${weight} ${size}px ${FONT}`; }
function txt(s, x, y, size, color, o = {}) {
  font(size, o.weight || 400);
  ctx.textAlign = o.align || 'left';
  ctx.textBaseline = o.baseline || 'alphabetic';
  ctx.globalAlpha = (o.alpha == null ? 1 : o.alpha) * GA;
  if (o.stroke) { ctx.lineJoin = 'round'; ctx.lineWidth = o.strokeW || 8; ctx.strokeStyle = o.stroke; ctx.strokeText(s, x, y); }
  ctx.fillStyle = color;
  ctx.fillText(s, x, y);
  ctx.globalAlpha = GA;
}
function tw(s, size, weight = 400) { font(size, weight); return ctx.measureText(s).width; }
function fitSize(s, size, weight, maxW) { const w = tw(s, size, weight); return w > maxW ? Math.floor(size * maxW / w) : size; }
function rr(x, y, w, h, r, fill, stroke, lw = 2) {
  ctx.beginPath(); ctx.roundRect(x, y, w, h, r);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
}
function rect(x, y, w, h, fill) { ctx.fillStyle = fill; ctx.fillRect(x, y, w, h); }
let GA = 1;  // 現在のグローバルα(入れ子で掛け合わせる)
function withAlpha(a, fn) { if (a <= 0.001) return; const p = GA; GA = p * clamp(a); ctx.globalAlpha = GA; fn(); GA = p; ctx.globalAlpha = GA; }
function arrow(x0, y0, x1, y1, color, lw = 4, head = 14) {
  const a = Math.atan2(y1 - y0, x1 - x0);
  ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = lw; ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1 - Math.cos(a) * head * 0.6, y1 - Math.sin(a) * head * 0.6); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(x1, y1);
  ctx.lineTo(x1 - Math.cos(a - 0.45) * head, y1 - Math.sin(a - 0.45) * head);
  ctx.lineTo(x1 - Math.cos(a + 0.45) * head, y1 - Math.sin(a + 0.45) * head);
  ctx.closePath(); ctx.fill(); ctx.lineCap = 'butt';
}

// ---------- タイムライン ----------
const SC = {}; TL.scenes.forEach((s, i) => { s.i = i; SC[s.id] = s; });
const sceneAt = t => TL.scenes.find(s => t < s.t1) || TL.scenes[TL.scenes.length - 1];
const cue = (id, k) => SC[id].cues[k];
// シーン内の要素用α(入り 0.3s / 出 0.22s)
const sceneAlpha = (s, t) => Math.min(eOut(prog(t, s.t0, s.t0 + 0.3)), 1 - prog(t, s.t1 - 0.22, s.t1));

// ---------- 背景 ----------
const bgCv = document.createElement('canvas'); bgCv.width = W; bgCv.height = H;
(() => {
  const b = bgCv.getContext('2d');
  const g = b.createLinearGradient(0, 0, 0, H); g.addColorStop(0, C.bg1); g.addColorStop(0.45, C.bg0); g.addColorStop(1, '#070A14');
  b.fillStyle = g; b.fillRect(0, 0, W, H);
  b.strokeStyle = 'rgba(120,150,220,0.045)'; b.lineWidth = 1;
  for (let x = 0; x <= W; x += 60) { b.beginPath(); b.moveTo(x + 0.5, 0); b.lineTo(x + 0.5, H); b.stroke(); }
  for (let y = 0; y <= H; y += 60) { b.beginPath(); b.moveTo(0, y + 0.5); b.lineTo(W, y + 0.5); b.stroke(); }
  const r = b.createRadialGradient(W / 2, 300, 50, W / 2, 300, 900);
  r.addColorStop(0, 'rgba(92,225,230,0.10)'); r.addColorStop(1, 'rgba(92,225,230,0)');
  b.fillStyle = r; b.fillRect(0, 0, W, H);
})();

// ---------- 構造図のジオメトリ ----------
// 手前の面(z = 0)が断面。奥行き z を右上へ斜めに伸ばして(斜投影)、上面と側面も見せる。
const G = { x0: 90, x1: 920, subTop: 1090, subH: 56, L: 22, pairs: 8, cap: 26, stepW: 40,
  holes: [136, 202, 268, 412, 478, 544], hw: 30, slitX: 340, slitW: 24,
  dw: 216, dx: 84, dy: -108,          // 奥行き dw を画面上の (dx, dy) に写す
  rows: [0, 57, 114, 171], rowOff: 33 };  // 上面の穴の列(奥行き位置)と、奇数列の横ずらし(千鳥配置)
G.ax = G.dx / G.dw; G.ay = G.dy / G.dw;
G.top = G.subTop - G.pairs * 2 * G.L - G.cap;       // 積層の上面 = 712
G.stairX = G.x1 - (G.pairs - 1) * G.stepW;          // 階段領域の左端 = 640
const PANEL = { x: 50, y: 380, w: 980, h: 816 };

function shade(hex, k) {
  const n = parseInt(hex.slice(1), 16), f = v => Math.max(0, Math.min(255, Math.round(v * k)));
  return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`;
}
// 高さ y の水平面: 手前の辺 xa..xb から奥へ len だけ伸びる平行四辺形
function topFace(xa, xb, y, fill, len = G.dw) {
  const ox = G.ax * len, oy = G.ay * len;
  ctx.fillStyle = fill; ctx.beginPath(); ctx.moveTo(xa, y); ctx.lineTo(xb, y); ctx.lineTo(xb + ox, y + oy); ctx.lineTo(xa + ox, y + oy); ctx.closePath(); ctx.fill();
}
// x 一定の垂直面(右向きの側面): 画面上の高さ ya..yb
function sideFace(x, ya, yb, fill, len = G.dw) {
  if (yb - ya <= 0.01) return;
  const ox = G.ax * len, oy = G.ay * len;
  ctx.fillStyle = fill; ctx.beginPath(); ctx.moveTo(x, ya); ctx.lineTo(x + ox, ya + oy); ctx.lineTo(x + ox, yb + oy); ctx.lineTo(x, yb); ctx.closePath(); ctx.fill();
}
// 高さ y の水平面の上に (x, z) 座標で描く
function onPlane(y, fn) { ctx.save(); ctx.transform(1, 0, G.ax, G.ay, 0, y); fn(); ctx.restore(); }
function disc(x, z, r, fill, half) {
  if (r <= 0) return;
  ctx.fillStyle = fill; ctx.beginPath(); ctx.arc(x, z, r, 0, half ? Math.PI : 2 * Math.PI); ctx.fill();
}
// 上面に並ぶ穴の位置 [x, z, 手前の列か]
const HOLE_TOPS = [];
G.rows.forEach((z, k) => G.holes.forEach(hx => HOLE_TOPS.push([hx + (k % 2 ? G.rowOff : 0), z, k === 0])));

// 階段: 右から r 番目の列で削られた量(px)
function stairCut(st, r) {
  let px = 0;
  for (let k = r; k < 7; k++) {
    const f = clamp(st.stair - k);
    const e = clamp((f - 0.4) / 0.6);
    px += e * (k === r ? G.cap + 2 * G.L : 2 * G.L);
  }
  return px;
}
const stairSurfaceY = r => G.subTop - (r + 1) * 2 * G.L;   // 完成後の r 列目の段の上面

const layerBox = j => j === 16 ? { y: G.top, h: G.cap } : { y: G.subTop - (j + 1) * G.L, h: G.L };
// j 番目の層の、位置 x での材料の色(窒化膜はスリットからの距離に応じて 窒化膜 → 空洞 → タングステン)
function layerColor(st, j, x) {
  if (j === 16 || j % 2 === 0) return C.oxide;
  const wob = 1 + 0.07 * Math.sin(j * 1.9);
  const d = x > G.slitX ? x - (G.slitX + G.slitW / 2) : (G.slitX - G.slitW / 2) - x;
  return st.wf * wob >= d ? C.w : st.rem * wob >= d ? C.void : C.nitride;
}
function sideStrips(st, x, ya, yb) {
  for (let j = 0; j < 17; j++) {
    const { y, h } = layerBox(j), a = Math.max(y, ya), b = Math.min(y + h, yb);
    if (b > a) sideFace(x, a - 0.3, b + 0.3, shade(layerColor(st, j, x), 0.7));
  }
}
function colorAtY(st, y, x) {
  for (let j = 16; j >= 0; j--) { const b = layerBox(j); if (y >= b.y - 0.01 && y < b.y + b.h) return layerColor(st, j, x); }
  return C.si;
}

function drawStructure(st, t) {
  const { x0, x1, subTop, subH, L, top, stepW } = G;
  const slL = G.slitX - G.slitW / 2, slR = G.slitX + G.slitW / 2;
  const built = st.dep >= 17;
  const colTop = r => top + stairCut(st, r);
  const a = clamp(st.film / 0.3), b = clamp((st.film - 0.3) / 0.3), cc = clamp((st.film - 0.6) / 0.4);
  const tO = 5 * a, tC = 4 * b;

  // 基板
  topFace(x0 - 14, x1 + 14, subTop, shade(C.si, 1.2));
  sideFace(x1 + 14, subTop, subTop + subH, C.siDark);
  rect(x0 - 14, subTop, x1 - x0 + 28, subH, C.si);
  rect(x0 - 14, subTop, x1 - x0 + 28, 3, '#7584A6');
  txt('シリコン基板', (x0 + x1) / 2, subTop + subH / 2 + 2, 28, '#C9D3EA', { align: 'center', baseline: 'middle', weight: 700 });

  if (!built) {
    // 成膜中: 下から 1 層ずつ、正面・側面・上面を描く
    for (let j = 0; j < 17; j++) {
      const f = clamp(st.dep - j);
      if (f <= 0) break;
      const bx = layerBox(j), y = bx.y - (1 - eOut(f)) * 46, col = layerColor(st, j, x0);
      withAlpha(eOut(f), () => {
        sideFace(x1, y, y + bx.h, shade(col, 0.7));
        topFace(x0, x1, y, shade(col, 1.13));
        rect(x0, y, x1 - x0, bx.h, col);
        if (col === C.oxide) rect(x0, y, x1 - x0, 2, 'rgba(255,255,255,0.22)');
      });
    }
    return;
  }

  // ---- 奥行きのある面(上面・階段・側面) ----
  topFace(x0, G.stairX, top, shade(C.oxide, 1.13));
  for (let r = 6; r >= 0; r--) {
    const xa = x1 - (r + 1) * stepW, yT = colTop(r);
    sideStrips(st, xa, r === 6 ? top : colTop(r + 1), yT);                     // 段差(蹴上げ)
    topFace(xa - 0.6, xa + stepW + 0.6, yT, shade(colorAtY(st, yT + 0.5, xa + stepW / 2), 1.13));  // 段の上面
  }
  sideStrips(st, x1, colTop(0), subTop);
  if (st.ild > 0) withAlpha(st.ild, () => {       // 階段を埋める層間絶縁膜
    topFace(G.stairX, x1, top, shade(C.ild, 1.18));
    sideFace(x1, top, colTop(0), shade(C.ild, 0.72));
  });
  // 上面: スリットの溝と、びっしり並ぶメモリホール
  onPlane(top, () => {
    if (st.slit > 0) withAlpha(clamp(st.slit * 6), () => {
      rect(slL, 0, G.slitW, G.dw, C.void);
      if (st.liquid > 0) withAlpha(0.75 * st.liquid, () => rect(slL, 0, G.slitW, G.dw, C.liquid));
      if (st.slitFill > 0) withAlpha(st.slitFill, () => rect(slL, 0, G.slitW, G.dw, shade(C.ild, 1.18)));
    });
    if (st.hole > 0) for (const [hx, z, front] of HOLE_TOPS) {
      const R = G.hw / 2;
      disc(hx, z, R, a > 0 ? C.ono : C.void, front);
      if (a > 0) disc(hx, z, R - tO, b > 0 ? C.poly : C.void, front);
      if (b > 0) { disc(hx, z, R - tO - tC, C.void, front); if (cc > 0) withAlpha(cc, () => disc(hx, z, R - tO - tC, '#C6D6EC', front)); }
    }
  });

  // ---- 手前の断面 ----
  ctx.save(); ctx.beginPath(); ctx.moveTo(x0, top); ctx.lineTo(G.stairX, top);
  for (let r = 6; r >= 0; r--) { const xa = x1 - (r + 1) * stepW; ctx.lineTo(xa, colTop(r)); ctx.lineTo(xa + stepW, colTop(r)); }
  ctx.lineTo(x1, subTop); ctx.lineTo(x0, subTop); ctx.closePath(); ctx.clip();
  for (let j = 0; j < 17; j++) {
    const { y, h } = layerBox(j);
    if (j === 16 || j % 2 === 0) {
      rect(x0, y, x1 - x0, h, C.oxide);
      rect(x0, y, x1 - x0, 2, 'rgba(255,255,255,0.22)');
    } else {
      const wob = 1 + 0.07 * Math.sin(j * 1.9), rem = st.rem * wob, wf = st.wf * wob;
      rect(x0, y, x1 - x0, h, C.nitride);
      if (rem > 0) {  // 空洞
        rect(Math.max(x0, slL - rem), y, Math.min(rem, slL - x0), h, C.void);
        rect(slR, y, Math.min(rem, x1 - slR), h, C.void);
      }
      if (wf > 0) {   // タングステン
        rect(Math.max(x0, slL - wf), y, Math.min(wf, slL - x0), h, C.w);
        rect(slR, y, Math.min(wf, x1 - slR), h, C.w);
        rect(Math.max(x0, slL - wf), y, Math.min(wf, slL - x0), 3, C.wLight);
        rect(slR, y, Math.min(wf, x1 - slR), 3, C.wLight);
        // st.noSlit: スリットを描かない図(動作の説明用)では、スリットの位置もワード線でつなぐ
        if (st.noSlit) { rect(slL - 1, y, G.slitW + 2, h, C.w); rect(slL - 1, y, G.slitW + 2, 3, C.wLight); }
      }
    }
  }
  ctx.restore();
  if (st.ild > 0) withAlpha(st.ild, () => {
    for (let r = 0; r < 7; r++) rect(x1 - (r + 1) * stepW, top, stepW + 0.5, stairCut(st, r), C.ild);
  });

  // レジスト(階段づくり用の板)
  if (st.resist > 0) {
    let trim = 0; for (let k = 0; k < 7; k++) trim += clamp(clamp(st.stair - k) / 0.4);
    const edge = x1 - stepW * trim, hgt = 46 - 3 * trim;
    withAlpha(st.resist, () => {
      sideFace(edge, top - hgt, top, shade(C.resist, 0.7));
      topFace(x0, edge, top - hgt, shade(C.resist, 1.13));
      rect(x0, top - hgt, edge - x0, hgt, C.resist);
      txt('レジスト', x0 + 18, top - hgt / 2 + 1, 24, '#FFE9E2', { baseline: 'middle', weight: 700 });
    });
  }

  // メモリホール(断面): 掘る → メモリ膜 → チャネル → コア
  const fullDepth = subTop - top + 14;
  if (st.hole > 0) {
    const depth = fullDepth * st.hole;
    for (const hx of G.holes) {
      const x = hx - G.hw / 2;
      rect(x, top, G.hw, depth, C.void);
      if (a > 0) {
        rect(x, top, G.hw, depth, C.ono);
        rect(x + tO, top, G.hw - 2 * tO, depth - tO, b > 0 ? C.poly : C.void);
        if (b > 0) {
          rect(x + tO + tC, top, G.hw - 2 * (tO + tC), depth - tO - tC, C.void);
          if (cc > 0) withAlpha(cc, () => rect(x + tO + tC, top, G.hw - 2 * (tO + tC), depth - tO - tC, '#C6D6EC'));
          // st.plug: 穴の底でチャネルを基板(ソース側)につなぐ。動作の説明用
          if (st.plug) rect(x + tO, top + depth - tO - tC - 1, G.hw - 2 * tO, tO + tC + 1, C.poly);
        }
      }
    }
  }
  // ハードマスク(穴あけ用の型)とプラズマ
  if (st.mask > 0) withAlpha(st.mask, () => {
    const mh = 14;
    sideFace(G.stairX, top - mh, top, '#2B3246');
    topFace(x0, G.stairX, top - mh, '#4B556F');
    onPlane(top - mh, () => { for (const [hx, z, front] of HOLE_TOPS) disc(hx, z, G.hw / 2, C.void, front); });
    let px = x0;
    for (const hx of G.holes) { rect(px, top - mh, hx - G.hw / 2 - px, mh, '#3A4257'); px = hx + G.hw / 2; }
    rect(px, top - mh, G.stairX - px, mh, '#3A4257');
  });
  if (st.plasma > 0) withAlpha(st.plasma, () => {
    const g = ctx.createLinearGradient(0, PANEL.y + 20, 0, top - 14);
    g.addColorStop(0, 'rgba(197,107,255,0.0)'); g.addColorStop(0.4, 'rgba(197,107,255,0.40)'); g.addColorStop(1, 'rgba(255,126,182,0.12)');
    ctx.fillStyle = g; ctx.beginPath();
    ctx.moveTo(x0, PANEL.y + 20); ctx.lineTo(G.stairX + G.dx, PANEL.y + 20); ctx.lineTo(G.stairX + G.dx, top - 14 + G.dy);
    ctx.lineTo(G.stairX, top - 14); ctx.lineTo(x0, top - 14); ctx.closePath(); ctx.fill();
    txt('プラズマ（イオン）', (x0 + G.stairX + G.dx) / 2, PANEL.y + 96, 30, '#F1DBFF', { align: 'center', weight: 700 });
    // イオンが穴へ向かって降る(手前の列は穴の底まで)
    ctx.lineCap = 'round'; ctx.lineWidth = 3;
    HOLE_TOPS.forEach(([hx, z, front], i) => {
      const tx = hx + z * G.ax, ty = top - 14 + z * G.ay;
      for (let k = 0; k < (front ? 4 : 2); k++) {
        const ph = (t * 1.9 + hash(i * 7 + k) * 3) % 1;
        const y = lerp(ty - 110, front ? top + fullDepth * st.hole - 10 : ty - 4, ph);
        const xx = tx + (hash(i * 13 + k * 5) - 0.5) * 12;
        ctx.strokeStyle = `rgba(241,219,255,${0.85 * (1 - Math.abs(ph - 0.5) * 1.2)})`;
        ctx.beginPath(); ctx.moveTo(xx, y - 14); ctx.lineTo(xx, y); ctx.stroke();
      }
    });
    ctx.lineCap = 'butt';
  });

  // スリット(断面)
  if (st.slit > 0) {
    const d = (subTop - top + 8) * st.slit;
    rect(slL, top, G.slitW, d, C.void);
    if (st.liquid > 0) {
      withAlpha(0.75 * st.liquid, () => rect(slL, top + d * (1 - st.liquid), G.slitW, d * st.liquid, C.liquid));
      // 空洞に入り込んだ薬液
      if (st.rem > 0 && st.wf <= 0) withAlpha(0.22 * st.liquid, () => {
        for (let j = 1; j < 16; j += 2) {
          const y = subTop - (j + 1) * L, rem = st.rem * (1 + 0.07 * Math.sin(j * 1.9));
          rect(Math.max(x0, slL - rem), y, Math.min(rem, slL - x0), L, C.liquid);
          rect(slR, y, Math.max(0, Math.min(rem, x1 - Math.floor(j / 2) * stepW - slR)), L, C.liquid);
        }
      });
    }
    if (st.slitFill > 0) withAlpha(st.slitFill, () => rect(slL, top, G.slitW, d, C.ild));
  }

  // コンタクト(階段の各段へ降りる電極)
  const yM = top - 34, mt = 14;
  const stairXs = [6, 5, 4, 3, 2, 1, 0].map(r => x1 - (r + 0.5) * stepW);
  if (st.contacts > 0) {
    for (let r = 0; r < 7; r++) {
      const u = eOut(clamp(st.contacts * 7 / 3 - (6 - r) * 0.22));
      if (u <= 0) continue;
      const cx = x1 - (r + 0.5) * stepW, y1 = lerp(yM, stairSurfaceY(r), u);
      rect(cx - 7, yM, 14, y1 - yM, '#1B2440');
      rect(cx - 5, yM, 10, y1 - yM, C.wLight);
    }
  }
  // 配線: 奥行き方向に走る金属線(穴の列の上はビット線)
  if (st.wiring > 0) withAlpha(clamp(st.wiring * 4), () => {
    for (const hx of G.holes) rect(hx - 4, yM, 8, 34, C.wLight);
    const len = G.dw * eOut(st.wiring);
    const xs = G.holes.flatMap(h => [h, h + G.rowOff]).concat(stairXs);
    for (const x of xs) {                       // 左から順に(右の線が左の線の側面を隠す)
      sideFace(x + 7, yM - mt, yM, shade(C.metal, 0.62), len);
      topFace(x - 7, x + 7, yM - mt, C.metal, len);
      rect(x - 7, yM - mt, 14, mt, shade(C.metal, 0.82));
    }
  });
  // セル側の工程は高温(回路を別ウェハで作る理由)
  if (st.heat > 0) withAlpha(st.heat, () => {
    const g = ctx.createLinearGradient(0, top, 0, subTop);
    const k = 0.30 + 0.08 * Math.sin(t * 6);
    g.addColorStop(0, `rgba(255,90,60,${k * 0.5})`); g.addColorStop(1, `rgba(255,90,60,${k})`);
    ctx.fillStyle = g; ctx.fillRect(x0, top, x1 - x0, subTop - top);
    ctx.strokeStyle = 'rgba(255,170,140,0.9)'; ctx.lineWidth = 5; ctx.lineCap = 'round';
    for (let i = 0; i < 6; i++) {             // 立ちのぼる熱
      const hx = x0 + 70 + i * 140, ph = (t * 0.7 + i * 0.37) % 1, yb = lerp(subTop - 30, top + 40, ph);
      ctx.globalAlpha = GA * Math.sin(ph * Math.PI);
      ctx.beginPath(); ctx.moveTo(hx, yb);
      ctx.bezierCurveTo(hx + 16, yb - 14, hx - 16, yb - 28, hx, yb - 42); ctx.stroke();
    }
    ctx.globalAlpha = GA; ctx.lineCap = 'butt';
    const lw = tw('セルづくりは高温', 40, 700) + 64;
    rr((x0 + x1) / 2 - lw / 2, 868, lw, 76, 18, C.warn);
    txt('セルづくりは高温', (x0 + x1) / 2, 908, 40, '#2A0A0A', { align: 'center', baseline: 'middle', weight: 700 });
  });
  // 制御回路ウェハ(上から降りてきて貼り合わさる)
  if (st.cmos > 0) {
    const yPad = yM - mt - 14;                 // メモリ側パッド上面
    const off = (1 - st.cmos) * -190 + (1 - st.bond) * -72;
    const xs = [G.holes[0], G.holes[2], G.holes[3], G.holes[5], stairXs[1], stairXs[4]];
    withAlpha(clamp(st.cmos * 3), () => { for (const x of xs) rr(x - 18, yPad, 36, 14, 3, C.cu); });
    ctx.save(); ctx.beginPath(); ctx.rect(PANEL.x, PANEL.y, PANEL.w, PANEL.h); ctx.clip();
    withAlpha(clamp(st.cmos * 2.5), () => {
      const bh = 112, bt = yPad + off - bh;
      topFace(x0 - 14, x1 + 14, bt, shade(C.si, 1.2));
      sideFace(x1 + 14, bt, bt + bh, C.siDark);
      rect(x0 - 14, bt, x1 - x0 + 28, bh, C.si);
      rect(x0 - 14, bt, x1 - x0 + 28, 3, '#7584A6');
      rect(x0 - 14, bt + bh - 40, x1 - x0 + 28, 40, '#44506C');
      for (let i = 0; i < 11; i++) {           // トランジスタ風の模様
        const tx = x0 + 16 + i * 76;
        rect(tx, bt + bh - 60, 36, 8, '#8FA2C8'); rect(tx + 12, bt + bh - 74, 12, 14, C.resist);
      }
      for (const x of xs) rr(x - 18, bt + bh - 14, 36, 14, 3, C.cu);
      txt('制御回路（CMOS）ウェハ', (x0 + x1) / 2, bt + 32, 28, '#E4EAF7', { align: 'center', weight: 700 });
    });
    ctx.restore();
  }
}

// ---------- 共通 UI ----------
function header(pill, title, sub, a) {
  withAlpha(a, () => {
    const pw = tw(pill, 34, 700) + 44;
    rr(60, 168, pw, 58, 29, C.accent);
    txt(pill, 60 + pw / 2, 198, 34, '#06202A', { align: 'center', baseline: 'middle', weight: 700 });
    const ts = fitSize(title, 78, 700, 960);
    txt(title, 60, 318, ts, C.text, { weight: 700 });
    txt(sub, 62, 366, fitSize(sub, 34, 400, 960), C.sub);
  });
}
function facts(list, t, t0s) {
  // list: [[ラベル, 値], ...] を横並びのカードで出す
  const n = list.length, gap = 20, x0 = 50, w = (980 - gap * (n - 1)) / n, y = 1212, h = 140;
  list.forEach((it, i) => {
    const u = eOut(prog(t, t0s[i], t0s[i] + 0.35));
    if (u <= 0) return;
    withAlpha(u, () => {
      const x = x0 + i * (w + gap), yy = y + (1 - u) * 24;
      rr(x, yy, w, h, 18, 'rgba(24,34,64,0.92)', C.panelLine, 2);
      rect(x + 22, yy + 26, 5, h - 52, C.accent);
      txt(it[0], x + 44, yy + 50, 28, C.sub, { weight: 700 });
      txt(it[1], x + 44, yy + 108, fitSize(it[1], 46, 700, w - 66), C.text, { weight: 700 });
    });
  });
}
// 字幕: 1 行に収まらなければ中央付近で 2 行に折る
const NO_START = '、。，．・？！」』）ーっゃゅょぁぃぅぇぉッャュョァィゥェォんをはがにのでもとへ';
function wrapCaption(s, size, maxW) {
  if (tw(s, size, 700) <= maxW) return [s];
  // 文節の切れ目(ひらがな → 漢字・カタカナ・英数字)を優先し、左右の幅がなるべく揃う位置で折る
  let best = null;
  const full = tw(s, size, 700);
  for (let i = 2; i < s.length - 1; i++) {
    if (NO_START.includes(s[i])) continue;
    if (/[A-Za-z0-9]/.test(s[i]) && /[A-Za-z0-9]/.test(s[i - 1])) continue;
    const phrase = /[ぁ-ん]/.test(s[i - 1]) && !/[ぁ-ん]/.test(s[i]);
    const d = Math.abs(tw(s.slice(0, i), size, 700) - tw(s.slice(i), size, 700)) + (phrase ? 0 : full);
    if (!best || d < best.d) best = { i, d };
  }
  return [s.slice(0, best.i), s.slice(best.i)];
}
function captions(t) {
  const sc = sceneAt(t);
  const c = sc.cues.find(c => t >= c.t0 - 0.03 && t < c.show1);
  if (!c) return;
  const size = 60, lines = wrapCaption(c.text, size, 900), lh = 82;
  const u = eOut(prog(t, c.t0 - 0.03, c.t0 + 0.1));
  const cy = 1476, wMax = Math.max(...lines.map(l => tw(l, size, 700)));
  withAlpha(lerp(0.3, 1, u), () => {
    const bh = lines.length * lh + 36;
    rr(W / 2 - wMax / 2 - 36, cy - bh / 2, wMax + 72, bh, 22, 'rgba(5,8,16,0.72)');
    lines.forEach((l, i) => {
      const y = cy + (i - (lines.length - 1) / 2) * lh + 3 + (1 - u) * 8;
      txt(l, W / 2, y, size, '#FFFFFF', { align: 'center', baseline: 'middle', weight: 700, stroke: 'rgba(5,8,16,0.9)', strokeW: 8 });
    });
  });
}
function panel(a) {
  withAlpha(a, () => rr(PANEL.x, PANEL.y, PANEL.w, PANEL.h, 26, C.panel, C.panelLine, 2));
}
function callout(text, x, y, tx, ty, color, a, size = 30) {
  // (tx,ty) を指す吹き出しラベル
  withAlpha(a, () => {
    const w = tw(text, size, 700) + 36, h = size + 26;
    ctx.strokeStyle = color; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(clamp(tx, x + 16, x + w - 16), y + h / 2); ctx.lineTo(tx, ty); ctx.stroke();
    ctx.beginPath(); ctx.arc(tx, ty, 6, 0, 7); ctx.fillStyle = color; ctx.fill();
    rr(x, y, w, h, 12, '#0B1226', color, 3);
    txt(text, x + 18, y + h / 2 + 2, size, C.text, { baseline: 'middle', weight: 700 });
  });
}
