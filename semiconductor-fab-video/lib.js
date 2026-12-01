// 共通の描画ヘルパー。すべて時刻 t から決定論的に描く(乱数は rnd() のハッシュのみ)
const W = 1920, H = 1080;
const C = {
  bg0: '#040b17', bg1: '#0b1f38', ink: '#eaf4ff', dim: '#8ea9c6', line: '#23405f',
  cyan: '#38d6ff', teal: '#3fe3b4', amber: '#ffc64a', pink: '#ff6f9f', violet: '#a98bff',
  red: '#ff5a5a', green: '#5fe08a', blue: '#4d8dff', orange: '#ff9a4a',
  si: '#8296ad', siDark: '#52647c', film: '#f2a53d', resist: '#c9506e', resistEx: '#f0a7b8',
  dope: '#42e0a5', metal: '#e8b25a', panel: 'rgba(14,34,58,0.82)', steel: '#aebccd', steelD: '#6a7c92',
};
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const seg = (t, a, b) => clamp((t - a) / (b - a));
const E = {
  out3: t => 1 - Math.pow(1 - t, 3),
  out5: t => 1 - Math.pow(1 - t, 5),
  in3: t => t * t * t,
  io3: t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
  io2: t => t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2,
  back: t => { const c = 1.70158; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); },
  elastic: t => t === 0 || t === 1 ? t : Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * (2 * Math.PI / 3)) + 1,
};
// 決定論的な擬似乱数 [0,1)
function rnd(i, salt = 0) {
  let x = Math.sin(i * 127.1 + salt * 311.7 + 0.123) * 43758.5453;
  return x - Math.floor(x);
}
const TAU = Math.PI * 2;
const FONT = '"MPR", "NSJ", "IPAPGothic", sans-serif';
const F = (size, w = 700) => `${w} ${size}px ${FONT}`;

function hexA(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`;
}
function rr(ctx, x, y, w, h, r) {
  r = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath();
}
function box(ctx, x, y, w, h, r, fill, stroke, lw = 2) {
  rr(ctx, x, y, w, h, r);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
}
function circ(ctx, x, y, r, fill, stroke, lw = 2) {
  ctx.beginPath(); ctx.arc(x, y, Math.max(0, r), 0, TAU);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
}
function ell(ctx, x, y, rx, ry, fill, stroke, lw = 2) {
  ctx.beginPath(); ctx.ellipse(x, y, Math.max(0, rx), Math.max(0, ry), 0, 0, TAU);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
}
function line(ctx, x1, y1, x2, y2, color, lw = 2, dash) {
  ctx.save(); ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2);
  ctx.strokeStyle = color; ctx.lineWidth = lw; ctx.lineCap = 'round';
  if (dash) ctx.setLineDash(dash); ctx.stroke(); ctx.restore();
}
function lg(ctx, x1, y1, x2, y2, stops) {
  const g = ctx.createLinearGradient(x1, y1, x2, y2);
  stops.forEach((s, i) => g.addColorStop(Array.isArray(s) ? s[0] : i / (stops.length - 1), Array.isArray(s) ? s[1] : s));
  return g;
}
function rg(ctx, x, y, r0, r1, stops) {
  const g = ctx.createRadialGradient(x, y, r0, x, y, Math.max(r1, r0 + 0.01));
  stops.forEach((s, i) => g.addColorStop(Array.isArray(s) ? s[0] : i / (stops.length - 1), Array.isArray(s) ? s[1] : s));
  return g;
}
function glow(ctx, x, y, r, color, a = 1) {
  if (a <= 0 || r <= 0) return;
  ctx.save(); ctx.globalCompositeOperation = 'lighter';
  ctx.fillStyle = rg(ctx, x, y, 0, r, [hexA(color, 0.55 * a), hexA(color, 0.18 * a), hexA(color, 0)]);
  ctx.fillRect(x - r, y - r, r * 2, r * 2); ctx.restore();
}
// テキスト
function txt(ctx, s, x, y, o = {}) {
  const { size = 40, w = 700, color = C.ink, align = 'center', base = 'middle', a = 1, glowC, stroke, sw = 8, ls } = o;
  if (a <= 0) return 0;
  ctx.save(); ctx.globalAlpha *= clamp(a); ctx.font = F(size, w); ctx.textAlign = align; ctx.textBaseline = base;
  if (ls !== undefined && 'letterSpacing' in ctx) ctx.letterSpacing = ls + 'px';
  if (glowC) { ctx.shadowColor = glowC; ctx.shadowBlur = size * 0.6; }
  if (stroke) { ctx.lineJoin = 'round'; ctx.lineWidth = sw; ctx.strokeStyle = stroke; ctx.strokeText(s, x, y); }
  ctx.fillStyle = color; ctx.fillText(s, x, y);
  const m = ctx.measureText(s).width; ctx.restore(); return m;
}
function tw(ctx, s, size, w = 700) { ctx.save(); ctx.font = F(size, w); const m = ctx.measureText(s).width; ctx.restore(); return m; }
// ピル型ラベル。p は出現の進み(0→1 でポップイン)
function pill(ctx, s, x, y, o = {}) {
  const { size = 30, bg = C.cyan, fg = '#04121f', p = 1, w = 800, padX = 0.7, align = 'center', outline } = o;
  if (p <= 0) return;
  const k = E.back(clamp(p));
  const tw_ = tw(ctx, s, size, w), bw = tw_ + size * padX * 2, bh = size * 1.7;
  let cx = x; if (align === 'left') cx = x + bw / 2; if (align === 'right') cx = x - bw / 2;
  ctx.save(); ctx.translate(cx, y); ctx.scale(k, k); ctx.globalAlpha *= clamp(p * 2.5);
  box(ctx, -bw / 2, -bh / 2, bw, bh, bh / 2, bg, outline, 2);
  txt(ctx, s, 0, 2, { size, w, color: fg });
  ctx.restore(); return bw;
}
// 引き出し線つきラベル: (x1,y1) の対象から (x2,y2) のラベルへ
function callout(ctx, s, x1, y1, x2, y2, p, o = {}) {
  if (p <= 0) return;
  const { color = C.cyan, size = 28, sub, align } = o;
  const q = E.out3(clamp(p * 1.6));
  ctx.save(); ctx.globalAlpha *= clamp(p * 3);
  circ(ctx, x1, y1, 6, color); circ(ctx, x1, y1, 12 + 4 * Math.sin(p * 9), null, hexA(color, 0.5), 2);
  line(ctx, x1, y1, lerp(x1, x2, q), lerp(y1, y2, q), color, 2.5);
  ctx.restore();
  const al = align || (x2 >= x1 ? 'left' : 'right');
  const pp = seg(p, 0.45, 1);
  if (pp > 0) {
    ctx.save(); ctx.globalAlpha *= pp;
    const dx = al === 'left' ? 12 : -12;
    if (o.box) { const bw = Math.max(tw(ctx, s, size, 800), sub ? tw(ctx, sub, size * 0.74, 500) : 0) + 36, bh = (sub ? size * 2.3 : size * 1.5); box(ctx, al === 'left' ? x2 - 6 : x2 + 6 - bw, y2 - bh / 2, bw, bh, 14, 'rgba(6,18,34,0.9)', hexA(color, 0.8), 2); }
    txt(ctx, s, x2 + dx, y2 - (sub ? size * 0.55 : 0), { size, w: 800, color: C.ink, align: al, stroke: 'rgba(4,11,23,0.85)', sw: 8 });
    if (sub) txt(ctx, sub, x2 + dx, y2 + size * 0.62, { size: size * 0.74, w: 500, color: C.dim, align: al, stroke: 'rgba(4,11,23,0.85)', sw: 6 });
    ctx.restore();
  }
}
function arrow(ctx, x1, y1, x2, y2, o = {}) {
  const { color = C.cyan, lw = 5, head = 16, p = 1, a = 1 } = o;
  if (p <= 0 || a <= 0) return;
  const q = clamp(p), ex = lerp(x1, x2, q), ey = lerp(y1, y2, q), ang = Math.atan2(y2 - y1, x2 - x1);
  ctx.save(); ctx.globalAlpha *= a; ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = lw; ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(ex - Math.cos(ang) * head * 0.6, ey - Math.sin(ang) * head * 0.6); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(ex, ey);
  ctx.lineTo(ex - Math.cos(ang - 0.45) * head, ey - Math.sin(ang - 0.45) * head);
  ctx.lineTo(ex - Math.cos(ang + 0.45) * head, ey - Math.sin(ang + 0.45) * head); ctx.closePath(); ctx.fill();
  ctx.restore();
}
// 背景: グラデーション + ゆっくり流れるグリッド + 漂う光の粒
function backdrop(ctx, t, o = {}) {
  const { top = C.bg1, bottom = C.bg0, grid = 0.07, dots = 1, tint } = o;
  ctx.fillStyle = lg(ctx, 0, 0, 0, H, [top, bottom]); ctx.fillRect(0, 0, W, H);
  if (grid > 0) {
    ctx.save(); ctx.strokeStyle = hexA(C.cyan, grid); ctx.lineWidth = 1;
    const g = 80, off = (t * 6) % g;
    ctx.beginPath();
    for (let x = -g + off; x < W + g; x += g) { ctx.moveTo(x, 0); ctx.lineTo(x, H); }
    for (let y = -g + off * 0.5; y < H + g; y += g) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
    ctx.stroke(); ctx.restore();
  }
  if (dots > 0) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    for (let i = 0; i < 36; i++) {
      const x = (rnd(i, 1) * W + t * (6 + rnd(i, 2) * 14)) % W, y = (rnd(i, 3) * H - t * (4 + rnd(i, 4) * 10) + H * 10) % H;
      const r = 2 + rnd(i, 5) * 5, a = (0.05 + 0.1 * rnd(i, 6)) * (0.6 + 0.4 * Math.sin(t * 0.8 + i)) * dots;
      circ(ctx, x, y, r, hexA(i % 3 ? C.cyan : C.teal, a));
    }
    ctx.restore();
  }
  if (tint) { ctx.fillStyle = tint; ctx.fillRect(0, 0, W, H); }
  // ビネット
  ctx.fillStyle = rg(ctx, W / 2, H / 2, H * 0.45, H * 1.05, ['rgba(0,0,0,0)', 'rgba(0,0,0,0.45)']); ctx.fillRect(0, 0, W, H);
}
function panel(ctx, x, y, w, h, o = {}) {
  const { r = 26, fill = C.panel, stroke = hexA(C.cyan, 0.35), title, a = 1, titleC = C.cyan } = o;
  ctx.save(); ctx.globalAlpha *= a;
  box(ctx, x, y, w, h, r, fill, stroke, 2);
  if (title) {
    const bw = tw(ctx, title, 26, 800) + 44;
    box(ctx, x + 28, y - 22, bw, 44, 22, '#0a1a2e', hexA(titleC, 0.8), 2);
    txt(ctx, title, x + 28 + bw / 2, y + 1, { size: 26, w: 800, color: titleC });
  }
  ctx.restore();
}
function cam(ctx, cx, cy, s, fn) { ctx.save(); ctx.translate(W / 2, H / 2); ctx.scale(s, s); ctx.translate(-cx, -cy); fn(); ctx.restore(); }
function withAlpha(ctx, a, fn) { if (a <= 0) return; ctx.save(); ctx.globalAlpha *= clamp(a); fn(); ctx.restore(); }
function at(ctx, x, y, s, fn, rot = 0) { ctx.save(); ctx.translate(x, y); if (rot) ctx.rotate(rot); ctx.scale(s, s); fn(); ctx.restore(); }

// ---- よく使う絵 ----
// チップ(パッケージ)。size は一辺
function drawChip(ctx, cx, cy, size, o = {}) {
  const { t = 0, lit = 1, pins = 9, label } = o;
  const s = size, h = s / 2;
  ctx.save(); ctx.translate(cx, cy);
  const pl = s * 0.11, pw = s * 0.045, step = s * 0.86 / pins;
  ctx.fillStyle = lg(ctx, 0, -h, 0, h, ['#f1d58a', '#b8893a']);
  for (let i = 0; i < pins; i++) {
    const o_ = -s * 0.43 + step * (i + 0.5);
    ctx.fillRect(o_ - pw / 2, -h - pl, pw, pl + 4); ctx.fillRect(o_ - pw / 2, h - 4, pw, pl + 4);
    ctx.fillRect(-h - pl, o_ - pw / 2, pl + 4, pw); ctx.fillRect(h - 4, o_ - pw / 2, pl + 4, pw);
  }
  box(ctx, -h, -h, s, s, s * 0.09, lg(ctx, -h, -h, h, h, ['#2b3950', '#131c2c']), '#55688a', Math.max(1.5, s * 0.012));
  const d = s * 0.56;
  box(ctx, -d / 2, -d / 2, d, d, s * 0.03, lg(ctx, -d / 2, -d / 2, d / 2, d / 2, ['#16395a', '#0c2440']), hexA(C.cyan, 0.7 * lit), Math.max(1.5, s * 0.01));
  // 回路パターン
  ctx.save(); rr(ctx, -d / 2, -d / 2, d, d, s * 0.03); ctx.clip();
  ctx.lineWidth = Math.max(1, s * 0.008); ctx.lineCap = 'round';
  for (let i = 0; i < 14; i++) {
    const y = -d / 2 + d * (i + 0.5) / 14, x0 = -d / 2 + d * rnd(i, 11) * 0.5, x1 = x0 + d * (0.2 + rnd(i, 12) * 0.5);
    const ph = (t * 0.6 + rnd(i, 13)) % 1;
    ctx.strokeStyle = hexA(i % 3 ? C.cyan : C.teal, (0.25 + 0.5 * Math.pow(1 - ph, 3)) * lit);
    ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.lineTo(x1, y + d / 14 * (i % 2 ? 1 : -1)); ctx.stroke();
  }
  ctx.restore();
  if (label) txt(ctx, label, 0, 0, { size: s * 0.13, w: 900, color: hexA('#ffffff', 0.92) });
  circ(ctx, -h + s * 0.1, -h + s * 0.1, s * 0.025, '#6b7fa3');
  ctx.restore();
}
// ウェハー(上面)。dies: 0..1 でチップ格子の出現量
function drawWafer(ctx, cx, cy, r, o = {}) {
  const { dies = 0, t = 0, rot = 0, ry = 1, map, n = 13, sheen = 1 } = o;
  ctx.save(); ctx.translate(cx, cy); ctx.scale(1, ry); ctx.rotate(rot);
  ctx.beginPath(); ctx.arc(0, 0, r, 0.12 + Math.PI / 2, TAU - 0.12 + Math.PI / 2); ctx.closePath();
  ctx.fillStyle = lg(ctx, -r, -r, r, r, ['#cbd8e8', '#7b8da6', '#aab9cc', '#63758f']); ctx.fill();
  ctx.strokeStyle = '#e6eef8'; ctx.lineWidth = Math.max(1.5, r * 0.012); ctx.stroke();
  ctx.save(); ctx.clip();
  if (dies > 0) {
    const cs = r * 2 / n; let k = 0, tot = 0;
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const x = -r + i * cs, y = -r + j * cs, mx = x + cs / 2, my = y + cs / 2;
      if (Math.hypot(mx, my) > r * 0.93) continue; tot++;
    }
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const x = -r + i * cs, y = -r + j * cs, mx = x + cs / 2, my = y + cs / 2;
      if (Math.hypot(mx, my) > r * 0.93) continue;
      const pp = clamp(dies * tot - k); k++;
      if (pp <= 0) continue;
      let col = hexA('#1d4f7a', 0.9 * pp);
      const st = map ? map(k - 1, tot, i, j) : null;
      if (st === 'ok') col = hexA('#1f8a5a', 0.95); else if (st === 'ng') col = hexA('#b23b4a', 0.95); else if (st === 'now') col = hexA('#ffd45a', 0.95);
      ctx.fillStyle = col; ctx.fillRect(x + cs * 0.06, y + cs * 0.06, cs * 0.88, cs * 0.88);
      ctx.fillStyle = hexA(C.cyan, 0.35 * pp); ctx.fillRect(x + cs * 0.2, y + cs * 0.2, cs * 0.6, cs * 0.12);
      ctx.fillRect(x + cs * 0.2, y + cs * 0.45, cs * 0.35, cs * 0.1);
    }
  }
  // 虹色の反射
  if (sheen > 0) {
    ctx.globalCompositeOperation = 'lighter';
    const a = t * 0.5;
    for (let i = 0; i < 3; i++) {
      const ang = a + i * 2.1, g = ctx.createLinearGradient(Math.cos(ang) * -r, Math.sin(ang) * -r, Math.cos(ang) * r, Math.sin(ang) * r);
      const col = [C.cyan, C.pink, C.amber][i];
      g.addColorStop(0.35, hexA(col, 0)); g.addColorStop(0.5, hexA(col, 0.16 * sheen)); g.addColorStop(0.65, hexA(col, 0));
      ctx.fillStyle = g; ctx.fillRect(-r, -r, r * 2, r * 2);
    }
  }
  ctx.restore(); ctx.restore();
}
// FOUP(ウェハーの密閉ケース)。基準点は底面中央、s=1 で幅 120
function drawFoup(ctx, x, y, s = 1, o = {}) {
  const { wafers = 25, door = 1 } = o;
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  box(ctx, -60, -112, 120, 112, 12, lg(ctx, -60, 0, 60, 0, ['#3c5a7c', '#2a425f']), '#9fc1e6', 2.5);
  box(ctx, -40, -124, 80, 16, 5, '#5b7ea6', '#9fc1e6', 2);       // 上部のつかみ部(OHT 用フランジ)
  box(ctx, -50, -102, 100, 92, 6, 'rgba(8,22,40,0.85)');
  ctx.strokeStyle = '#cfe2f7'; ctx.lineWidth = 1.6;
  for (let i = 0; i < Math.min(25, wafers); i++) { const yy = -14 - i * 3.5; ctx.beginPath(); ctx.moveTo(-44, yy); ctx.lineTo(44, yy); ctx.stroke(); }
  if (door > 0) { ctx.globalAlpha *= door; box(ctx, -50, -102, 100, 92, 6, lg(ctx, -50, -102, 50, -10, ['rgba(120,170,220,0.55)', 'rgba(60,100,150,0.75)']), '#9fc1e6', 1.5); }
  ctx.restore();
}
// クリーンスーツの作業者。基準点は足元中央、s=1 で身長 200
function drawWorker(ctx, x, y, s = 1, o = {}) {
  const { suit = 1, walk = 0, color = '#e8f1fb' } = o;
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  const sw = Math.sin(walk) * 10;
  const body = suit ? color : '#4d8dff', leg = suit ? '#d5e2f1' : '#2d3f5c';
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.strokeStyle = leg; ctx.lineWidth = 24;
  ctx.beginPath(); ctx.moveTo(-12, -86); ctx.lineTo(-14 - sw, -12); ctx.moveTo(12, -86); ctx.lineTo(14 + sw, -12); ctx.stroke();
  ctx.fillStyle = suit ? '#b8c9dd' : '#1c2536'; rr(ctx, -30 - sw, -16, 34, 16, 7); ctx.fill(); rr(ctx, -2 + sw, -16, 34, 16, 7); ctx.fill();
  ctx.strokeStyle = body; ctx.lineWidth = 20;
  ctx.beginPath(); ctx.moveTo(-30, -146); ctx.lineTo(-40 + sw * 0.6, -92); ctx.moveTo(30, -146); ctx.lineTo(40 - sw * 0.6, -92); ctx.stroke();
  circ(ctx, -40 + sw * 0.6, -88, 10, suit ? '#9fd8ff' : '#f0c8a0'); circ(ctx, 40 - sw * 0.6, -88, 10, suit ? '#9fd8ff' : '#f0c8a0');
  box(ctx, -32, -158, 64, 80, 20, body);
  circ(ctx, 0, -178, 25, suit ? color : '#f0c8a0');
  if (suit) {
    box(ctx, -17, -188, 34, 14, 7, '#1d3550', '#7fb6e6', 2);   // ゴーグル
    box(ctx, -13, -171, 26, 13, 5, '#bfd3ea');                 // マスク
  } else {
    ctx.fillStyle = '#2b2f3a'; ctx.beginPath(); ctx.arc(0, -184, 25, Math.PI, TAU); ctx.fill();
    circ(ctx, -8, -178, 2.6, '#222'); circ(ctx, 8, -178, 2.6, '#222');
  }
  ctx.restore();
}
