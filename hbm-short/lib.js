// ------------------------------------------------------------
// 共通の描画コード(9:16 ショート動画)
// render(t) は時刻 t[秒] の静止フレームを決定論的に描画する。
// シーンの尺と字幕は narrate.py が書き出す timeline_<ep>.js(音声の実測長)に従い、
// 各シーンの絵は scenes_<ep>.js が SCENES_BY_EP に登録し、window.DRAW に入れたものが描く。
// 複数の動画のシーンを組み合わせる場合(完全版)は、後から読む scenes_full.js が DRAW を組み直す。
// ------------------------------------------------------------
const W = 1080, H = 1920;
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');
const FONT = '"M PLUS Rounded 1c","IPAPGothic","IPAGothic",sans-serif';
const TL = window.TIMELINE;
const FPS = TL.fps, DURATION = TL.duration;
const SC = Object.fromEntries(TL.scenes.map(s => [s.id, s]));
const C = {
  bg0: '#0b1020', bg1: '#16204a', ink: '#f4f6fb', ink2: '#b9c2d8', ink3: '#7b86a3',
  zunda: '#b8e35a', zundaD: '#6fa52a', dram: '#3f8cff', dramL: '#7db4ff', dramD: '#1f57c4',
  base: '#a78bfa', baseD: '#6d4fd8', si: '#5a6788', siL: '#7a88ad', siD: '#3b4563',
  cu: '#f3a24a', cuL: '#ffd08a', bump: '#dfe5f0', resin: '#e8b34b', cured: '#2a3247',
  ok: '#4fe08a', ng: '#ff5a5f', yellow: '#ffd84d', dark: '#141a2e',
};
const USED_TEXT = new Set();   // フォント読み込み用に描画した文字列を記録

// ---------- ユーティリティ ----------
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const seg = (t, s, d) => clamp((t - s) / d);
const easeOut = t => 1 - Math.pow(1 - clamp(t), 3);
const easeIn = t => Math.pow(clamp(t), 3);
const easeInOut = t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
const backOut = t => { t = clamp(t); const c = 1.9; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };
const rnd = i => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
// シーン内での字幕 i の開始時刻。別の動画のシーンを流用して字幕の数が変わったときは、
// LINE_MAP[シーンid][元の番号] = 実際の字幕番号 で対応づける
window.LINE_MAP = {};
const rawT = (id, i) => SC[id].lines[i].start - SC[id].start;
const lineT = (id, i) => rawT(id, (LINE_MAP[id] && LINE_MAP[id][i] !== undefined) ? LINE_MAP[id][i] : i);
// 文言の差し替え(流用したシーンの画面の文字を変える): str => str
window.TEXT_HOOK = null;

function rr(x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
function box(x, y, w, h, r, fill, stroke, lw = 3) {
  rr(x, y, w, h, r);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
}
function text(str, x, y, { size = 48, weight = 800, color = C.ink, align = 'center', base = 'middle', alpha = 1, stroke = null, sw = 10 } = {}) {
  if (window.TEXT_HOOK) str = window.TEXT_HOOK(str);
  USED_TEXT.add(weight + '|' + str);
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.font = `${weight} ${size}px ${FONT}`;
  ctx.textAlign = align; ctx.textBaseline = base;
  if (stroke) { ctx.lineJoin = 'round'; ctx.lineWidth = sw; ctx.strokeStyle = stroke; ctx.strokeText(str, x, y); }
  ctx.fillStyle = color; ctx.fillText(str, x, y);
  ctx.restore();
}
function tw(str, size, weight = 800) { ctx.font = `${weight} ${size}px ${FONT}`; return ctx.measureText(str).width; }
// 中心 (x,y) を基準に拡大して描く
function pop(x, y, s, fn) { ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.translate(-x, -y); fn(); ctx.restore(); }
function vgrad(y0, y1, c0, c1) { const g = ctx.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, c0); g.addColorStop(1, c1); return g; }
function tag(str, x, y, { size = 38, bg = 'rgba(255,255,255,0.10)', color = C.ink, pad = 26, alpha = 1, stroke = null } = {}) {
  if (window.TEXT_HOOK) str = window.TEXT_HOOK(str);
  ctx.save(); ctx.globalAlpha *= alpha;
  const w = tw(str, size) + pad * 2, h = size * 1.75;
  box(x - w / 2, y - h / 2, w, h, h / 2, bg, stroke, 3);
  text(str, x, y + 2, { size, color });
  ctx.restore();
}
function mark(ok, x, y, r, s = 1) {   // ✓ / ✗ マーク
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fillStyle = ok ? C.ok : C.ng; ctx.fill();
  ctx.strokeStyle = '#0b1020'; ctx.lineWidth = r * 0.24; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.beginPath();
  if (ok) { ctx.moveTo(-r * .45, 0); ctx.lineTo(-r * .1, r * .36); ctx.lineTo(r * .48, -r * .34); }
  else { ctx.moveTo(-r * .38, -r * .38); ctx.lineTo(r * .38, r * .38); ctx.moveTo(r * .38, -r * .38); ctx.lineTo(-r * .38, r * .38); }
  ctx.stroke(); ctx.restore();
}

// チップ(横から見た断面)を1枚描く
function die(x, y, w, h, kind = 'dram', a = 1) {
  const col = { dram: [C.dramL, C.dram, C.dramD], base: ['#c9b8ff', C.base, C.baseD], ng: ['#ff9a9d', C.ng, '#b52b33'], gpu: ['#ffffff', '#dfe6f3', '#8e9bb8'] }[kind];
  ctx.save(); ctx.globalAlpha *= a;
  box(x, y, w, h, Math.min(8, h / 3), vgrad(y, y + h, col[1], col[2]), null);
  ctx.fillStyle = col[0]; ctx.globalAlpha *= 0.85;
  rr(x + 3, y + 2, w - 6, Math.max(3, h * 0.16), 3); ctx.fill();
  ctx.restore();
}
function bumps(x, y, w, n, r, a = 1, color = C.bump) {
  ctx.save(); ctx.globalAlpha *= a; ctx.fillStyle = color;
  for (let i = 0; i < n; i++) { ctx.beginPath(); ctx.arc(x + w * (i + 0.5) / n, y, r, 0, Math.PI * 2); ctx.fill(); }
  ctx.restore();
}

// ---------- 背景 ----------
const bgCv = document.createElement('canvas'); bgCv.width = W; bgCv.height = H;
(() => {
  const b = bgCv.getContext('2d');
  const g = b.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#0c1228'); g.addColorStop(0.55, '#121a3c'); g.addColorStop(1, '#0b1020');
  b.fillStyle = g; b.fillRect(0, 0, W, H);
  const r1 = b.createRadialGradient(540, 820, 60, 540, 820, 760); r1.addColorStop(0, 'rgba(96,130,255,0.20)'); r1.addColorStop(1, 'rgba(96,130,255,0)');
  b.fillStyle = r1; b.fillRect(0, 0, W, H);
  b.fillStyle = 'rgba(255,255,255,0.045)';
  for (let y = 30; y < H; y += 60) for (let x = 30; x < W; x += 60) { b.beginPath(); b.arc(x, y, 2.2, 0, Math.PI * 2); b.fill(); }
})();

// ---------- 共通UI ----------
function header(t) {
  text(TL.title, 540, 168, { size: 34, weight: 800, color: C.ink2 });
  box(90, 208, 900, 10, 5, 'rgba(255,255,255,0.10)');
  const p = clamp(t / (DURATION - 0.3));
  box(90, 208, Math.max(10, 900 * p), 10, 5, C.zunda);
}
window.SCENES_BY_EP = {};
// 見出しの差し替え: 別の動画のシーンを流用するとき、バッジ・タイトルを (badge, title) => [badge, title] で書き換える
window.HEADING_HOOK = null;
function heading(lt, badge, title, badgeColor = C.zunda) {
  if (window.HEADING_HOOK) [badge, title] = window.HEADING_HOOK(badge, title);
  const a = easeOut(seg(lt, 0.05, 0.3));
  ctx.save(); ctx.globalAlpha *= a; ctx.translate(0, (1 - a) * 24);
  let ty = 372;
  if (badge) {
    pop(540, 288, 0.8 + 0.2 * backOut(seg(lt, 0.05, 0.35)), () => {
      const w = tw(badge, 40, 900) + 64;
      box(540 - w / 2, 254, w, 68, 34, badgeColor);
      text(badge, 540, 290, { size: 40, weight: 900, color: C.dark });
    });
    ty = 392;
  }
  text(title, 540, ty, { size: 70, weight: 900, color: C.ink });
  ctx.restore();
}
function caption(t) {
  let cur = null;
  for (const s of TL.scenes) for (const l of s.lines) if (t >= l.start - 0.02 && t < l.end + 0.12) cur = l;
  if (!cur) return;
  const lines = cur.text.split('\n');
  const maxW = Math.max(...lines.map(ln => tw(ln, 62))), size = maxW > 900 ? Math.floor(62 * 900 / maxW) : 62;   // はみ出す行は縮める
  const lh = 84, h = 62 + lines.length * lh, y1 = 1440, y0 = y1 - h;
  const s = 0.94 + 0.06 * backOut(seg(t, cur.start - 0.02, 0.16));
  pop(540, y1 - h / 2, s, () => {
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,0.35)'; ctx.shadowBlur = 30; ctx.shadowOffsetY = 10;
    box(60, y0, 960, h, 40, '#ffffff');
    ctx.restore();
    lines.forEach((ln, i) => text(ln, 540, y0 + 31 + lh * (i + 0.5) + 2, { size, weight: 800, color: '#17203a' }));
  });
}

// 音声クレジット(常時表示)
function credit() {
  tag('音声 VOICEVOX:ずんだもん', 540, 1512, { size: 30, color: C.ink2, bg: 'rgba(255,255,255,0.08)' });
}

// まとめ画面: 番号つきの行 [番号, 文, 色] と、下の黄色いタグ
// o: 行の開始位置 y0・間隔 gap・高さ rh・下のタグの位置 fy(行数が多いときに詰める)
function endCard(lt, rows, footer, { y0 = 480, gap = 140, rh = 116, fy = 1088 } = {}) {
  heading(lt, null, 'まとめ');
  rows.forEach(([nn, label, col], i) => {
    const p = easeOut(seg(lt, 0.15 + i * 0.12, 0.35)), y = y0 + i * gap;
    ctx.save(); ctx.globalAlpha *= p; ctx.translate((1 - p) * 60, 0);
    box(90, y, 900, rh, 28, 'rgba(255,255,255,0.08)', 'rgba(255,255,255,0.14)', 2);
    ctx.beginPath(); ctx.arc(160, y + rh / 2, 38, 0, Math.PI * 2); ctx.fillStyle = col; ctx.fill();
    text(nn, 160, y + rh / 2 + 2, { size: 46, weight: 900, color: C.dark });
    text(label, 226, y + rh / 2 + 2, { size: 46, weight: 900, color: C.ink, align: 'left' });
    ctx.restore();
  });
  const p = backOut(seg(lt, 0.75, 0.4));
  pop(540, fy, p, () => tag(footer, 540, fy, { size: 44, bg: C.yellow, color: C.dark, pad: 36 }));
  const ca = easeOut(seg(lt, 0.5, 0.4));
  text('音声：VOICEVOX:ずんだもん', 540, 1290, { size: 36, weight: 800, color: C.ink2, alpha: ca });
  text('BGM：オリジナル（自作）', 540, 1346, { size: 32, weight: 800, color: C.ink3, alpha: ca });
}

// ---------- 斜視図(斜投影)のヘルパー ----------
// 正面はそのままの形で、奥行きを右上方向 (ox, -ox*OB) にずらして上面と右側面を描く
const OB = 0.62;
const KIND = {
  dram: { f0: C.dram, f1: C.dramD, top: '#9cc6ff', side: '#173f96', hi: C.dramL },
  base: { f0: C.base, f1: C.baseD, top: '#d9ceff', side: '#4a339f', hi: '#c9b8ff' },
  ng: { f0: C.ng, f1: '#b52b33', top: '#ffb0b3', side: '#7f1c23', hi: '#ff9a9d' },
  gpu: { f0: '#dfe6f3', f1: '#8e9bb8', top: '#ffffff', side: '#667291', hi: '#ffffff' },
  si: { f0: C.siL, f1: C.siD, top: '#1b2a5c', side: '#2c3550', hi: '#9aa8cc' },
  sub: { f0: '#3fbf86', f1: '#1f7a55', top: '#7be0b4', side: '#145238', hi: '#7be0b4' },
  itp: { f0: '#93a0c2', f1: '#55618a', top: '#c3cde6', side: '#39425f', hi: '#c3cde6' },
  mold: { f0: '#3d4763', f1: '#2a3247', top: '#56627f', side: '#1e2536', hi: '#6b7797' },
  tool: { f0: '#e6ebf5', f1: '#8792ab', top: '#f6f8fc', side: '#5d6884', hi: '#ffffff' },
  tape: { f0: '#2b3350', f1: '#1c2238', top: '#3a446b', side: '#141a2c', hi: '#4a5580' },
};
function slab(x, y, w, h, ox, kind = 'dram', a = 1, o = {}) {
  const k = KIND[kind], oy = -ox * OB;
  ctx.save(); ctx.globalAlpha *= a;
  ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + ox, y + oy); ctx.lineTo(x + w + ox, y + oy); ctx.lineTo(x + w, y); ctx.closePath();
  ctx.fillStyle = k.top; ctx.fill();                                   // 上面
  ctx.beginPath(); ctx.moveTo(x + w, y); ctx.lineTo(x + w + ox, y + oy); ctx.lineTo(x + w + ox, y + h + oy); ctx.lineTo(x + w, y + h); ctx.closePath();
  ctx.fillStyle = k.side; ctx.fill();                                  // 右側面
  ctx.globalAlpha *= o.fa === undefined ? 1 : o.fa;
  ctx.fillStyle = o.front || vgrad(y, y + h, k.f0, k.f1); ctx.fillRect(x, y, w, h);   // 正面
  ctx.fillStyle = k.hi; ctx.globalAlpha *= 0.8; ctx.fillRect(x, y, w, Math.max(2, Math.min(5, h * 0.12)));
  ctx.restore();
}
// 上面に沿った座標系 (u: 幅方向, v: 奥行き方向。v = dep が奥の辺) で描く
function onTop(x, y, ox, dep, fn) { ctx.save(); ctx.transform(1, 0, ox / dep, -ox * OB / dep, x, y); fn(); ctx.restore(); }
function topDots(x, y, w, ox, cols, rows, color, a = 1, r = 11) {
  onTop(x, y, ox, w, () => {
    ctx.globalAlpha *= a; ctx.fillStyle = color;
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) { ctx.beginPath(); ctx.arc(w * (i + 0.5) / cols, w * (j + 0.5) / rows, r, 0, Math.PI * 2); ctx.fill(); }
  });
}

function render(t) {
  t = clamp(t, 0, DURATION - 1e-6);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.drawImage(bgCv, 0, 0);
  header(t);
  const sc = TL.scenes.find(s => t >= s.start && t < s.end) || TL.scenes[TL.scenes.length - 1];
  const lt = t - sc.start;
  const fade = sc.id === 'end' ? 1 : 1 - seg(t, sc.end - 0.16, 0.16);
  ctx.save(); ctx.globalAlpha = fade;
  window.DRAW[sc.id](lt);
  ctx.restore();
  caption(t);
  if (sc.id !== 'end') credit();   // まとめ画面は本文にクレジットがある
}
window.render = render; window.FPS = FPS; window.DURATION = DURATION; window.USED_TEXT = USED_TEXT;
