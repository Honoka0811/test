// 2D の共通部品(文字・図形・見出し・字幕)。前作 dram-process/render.html と同じ見た目にするため、同じコードを使う
const W = 1080, H = 1920;
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');
const TL = window.TIMELINE;
const FPS = TL.fps, DURATION = TL.total;
const F = '"NSJ","IPAPGothic",sans-serif';
const C = {
  bg0: '#070B16', bg1: '#0D1630', hole: '#090F20', panel: '#131C33', line: '#2A3757',
  ink: '#F3F6FB', ink2: '#B3BED3', ink3: '#7483A0',
  amber: '#FFC247',                                   // 強調
  si: '#4A68A0', siHi: '#7FA0DC', siDk: '#2B4170',    // シリコン
  ox: '#8FD8E2',                                      // 絶縁膜
  metal: '#F0A63A', cu: '#E88B52',                    // 電極・配線
  resist: '#EC6FA8',                                  // レジスト
  charge: '#62F0C0',                                  // 電荷・良品
  hik: '#B98CFF', euv: '#A98BFF',                     // 高誘電率膜・EUV光
  top: '#A9BEDF', cap: '#5A6B8C', bad: '#FF6B6B',
  bl: '#5CC8FF', plug: '#C99A4A',                     // ビット線・接続用の柱
};

// ---------- ユーティリティ ----------
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = t => { t = clamp(t); return 1 - Math.pow(1 - t, 3); };
const eio = t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
const back = t => { t = clamp(t); const c = 1.70158; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };
const lerp = (a, b, t) => a + (b - a) * t;
const seg = (t, s, d) => clamp((t - s) / d);
const rnd = i => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

function T(str, x, y, { size = 40, w = 700, color = C.ink, align = 'left', base = 'alphabetic', alpha = 1, ls = 0 } = {}) {
  if (alpha <= 0) return;
  ctx.save(); ctx.globalAlpha *= alpha; ctx.fillStyle = color;
  ctx.font = `${w} ${size}px ${F}`; ctx.textAlign = align; ctx.textBaseline = base;
  if (ls) ctx.letterSpacing = ls + 'px';
  ctx.fillText(str, x, y); ctx.restore();
}
function tw(str, size, w = 700) { ctx.font = `${w} ${size}px ${F}`; return ctx.measureText(str).width; }
function rr(x, y, w, h, r, fill, alpha = 1, stroke = null, lw = 2) {
  if (w <= 0 || h <= 0 || alpha <= 0) return;
  ctx.save(); ctx.globalAlpha *= alpha;
  ctx.beginPath(); ctx.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2));
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
  ctx.restore();
}
function ln(x1, y1, x2, y2, color, lw = 2, alpha = 1, dash = null) {
  if (alpha <= 0) return;
  ctx.save(); ctx.globalAlpha *= alpha; ctx.strokeStyle = color; ctx.lineWidth = lw; ctx.lineCap = 'round';
  if (dash) ctx.setLineDash(dash);
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); ctx.restore();
}
function dot(x, y, r, color, alpha = 1) {
  if (alpha <= 0 || r <= 0) return;
  ctx.save(); ctx.globalAlpha *= alpha; ctx.fillStyle = color;
  ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill(); ctx.restore();
}
function poly(pts, color, lw = 4, alpha = 1, dash = null, off = 0) {
  if (alpha <= 0) return;
  ctx.save(); ctx.globalAlpha *= alpha; ctx.strokeStyle = color; ctx.lineWidth = lw; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
  if (dash) { ctx.setLineDash(dash); ctx.lineDashOffset = off; }
  ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.stroke(); ctx.restore();
}
// 折れ線 pts 上の割合 u(0..1) の点
function along(pts, u) {
  const L = []; let tot = 0;
  for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); L.push(d); tot += d; }
  let d = clamp(u) * tot;
  for (let i = 0; i < L.length; i++) { if (d <= L[i]) { const k = d / L[i]; return [lerp(pts[i][0], pts[i + 1][0], k), lerp(pts[i][1], pts[i + 1][1], k)]; } d -= L[i]; }
  return pts[pts.length - 1];
}
function arrowHead(x, y, ang, size, color, alpha = 1) {
  ctx.save(); ctx.globalAlpha *= alpha; ctx.translate(x, y); ctx.rotate(ang); ctx.fillStyle = color;
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-size, -size * .55); ctx.lineTo(-size, size * .55); ctx.closePath(); ctx.fill(); ctx.restore();
}
// 引き出し線つきラベル(線は縦)
function callout(str, x, yText, yTo, color, alpha, size = 32) {
  if (alpha <= 0) return;
  T(str, x, yText, { size, w: 900, color, align: 'center', alpha });
  ln(x, yText + 14, x, yTo, color, 3, alpha * .9);
  dot(x, yTo, 7, color, alpha);
}
function sparkle(x, y, r, color, alpha) {
  if (alpha <= 0 || r <= 0) return;
  ctx.save(); ctx.globalAlpha *= alpha; ctx.fillStyle = color; ctx.translate(x, y);
  ctx.beginPath();
  for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4, rr_ = i % 2 ? r * .22 : r; ctx.lineTo(Math.cos(a) * rr_, Math.sin(a) * rr_); }
  ctx.closePath(); ctx.fill(); ctx.restore();
}

// ---------- 共通の画面要素 ----------
function drawBg(t) {
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, C.bg1); g.addColorStop(.55, C.bg0); g.addColorStop(1, '#05080F');
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  // うっすらとしたグリッド(ウェハー上のチップ区画のイメージ)
  ctx.save(); ctx.strokeStyle = '#8FB0FF'; ctx.globalAlpha = .045; ctx.lineWidth = 2;
  const off = (t * 6) % 120;
  ctx.beginPath();
  for (let x = -120 + off; x < W + 120; x += 120) { ctx.moveTo(x, 0); ctx.lineTo(x, H); }
  for (let y = -120 + off; y < H + 120; y += 120) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
  ctx.stroke(); ctx.restore();
  const rg = ctx.createRadialGradient(W / 2, 820, 100, W / 2, 820, 1100);
  rg.addColorStop(0, 'rgba(70,110,220,0.10)'); rg.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = rg; ctx.fillRect(0, 0, W, H);
}
function drawChrome(t, si, lt, s) {
  const n = TL.scenes.length, x0 = 70, x1 = 1010, gap = 10, sw = (x1 - x0 - gap * (n - 1)) / n;
  for (let i = 0; i < n; i++) {
    const x = x0 + i * (sw + gap);
    rr(x, 126, sw, 7, 4, C.line);
    const p = i < si ? 1 : i === si ? clamp(lt / s.dur) : 0;
    if (p > 0) rr(x, 126, Math.max(7, sw * p), 7, 4, C.amber);
  }
  T('半導体ざっくり解説', 70, 184, { size: 28, w: 700, color: C.ink3 });
  T('VOICEVOX:四国めたん', 1010, 184, { size: 26, w: 700, color: C.ink3, align: 'right' });
}
function header(badge, title, sub, lt) {
  const a = eo(seg(lt, 0.05, 0.45)), dy = (1 - a) * 18;
  const bw = tw(badge, 30, 900) + 48;
  rr(70, 222 + dy, bw, 54, 27, C.amber, a);
  T(badge, 70 + bw / 2, 251 + dy, { size: 30, w: 900, color: '#1A1203', align: 'center', base: 'middle', alpha: a });
  T(title, 68, 352 + dy, { size: 72, w: 900, alpha: a });
  if (sub) T(sub, 72, 408 + dy, { size: 34, w: 500, color: C.ink2, alpha: a });
}

// ---------- 字幕 ----------
const CAP_SIZE = 56, CAP_MAXW = 800, CAP_LH = 80, CAP_CY = 1410;
const isHira = ch => /[ぁ-ん]/.test(ch), isPunct = ch => /[、。？！]/.test(ch);
const segmenter = new Intl.Segmenter('ja', { granularity: 'word' });
const wrapCache = {};
// 1行に収まらない字幕を2行に分ける。改行は単語の境界(助詞・読点の直後を優先)に限る
function wrapCaption(str) {
  if (wrapCache[str]) return wrapCache[str];
  const m = s => tw(s, CAP_SIZE, 900);
  let out = [str];
  if (m(str) > CAP_MAXW) {
    const words = [...segmenter.segment(str)].map(x => x.segment);
    let best = null, i = 0;
    for (let k = 0; k < words.length - 1; k++) {
      i += words[k].length;
      const prev = words[k], next = words[k + 1];
      if (isPunct(next[0]) || next[0] === 'ー' || (isHira(next[0]) && !isPunct(prev))) continue;   // 行頭に助詞・句読点を置かない(読点の直後は可)
      const wl = m(str.slice(0, i)), wr = m(str.slice(i));
      if (wl > CAP_MAXW || wr > CAP_MAXW) continue;
      let sc = Math.abs(wl - wr);
      if (isPunct(prev)) sc -= 400;                         // 読点の直後が最良
      else if (prev === 'の') sc += 60;                     // 「碁盤の｜目」のように、次の名詞と結びつきが強い
      else if ([...prev].every(isHira)) sc -= 60;           // 助詞の直後
      else if (isHira(prev[prev.length - 1]) && !/[一-龥]/.test(next[0])) sc += 100;   // 「高い｜キャパシタ」のような修飾
      else sc += 300;                                       // 複合語の途中かもしれない
      if (!best || sc < best.sc) best = { sc, i };
    }
    if (best) out = [str.slice(0, best.i), str.slice(best.i)];
  }
  return (wrapCache[str] = out);
}
function drawCaption(t, s) {
  const cap = s.captions.find((c, i) => t >= c.a - 0.05 && t < (s.captions[i + 1] ? s.captions[i + 1].a - 0.05 : c.b + 0.35));
  const frame = Math.min(TL.env.length - 1, Math.floor(t * FPS));
  // 話者タグ(声に合わせてバーが動く)
  const e = TL.env[frame] || 0, tagW = 264, tx = W / 2 - tagW / 2, ty = 1262;
  rr(tx, ty, tagW, 50, 25, 'rgba(19,28,51,0.92)', 1, C.line, 2);
  for (let i = 0; i < 4; i++) {
    const h = 6 + 24 * e * (0.55 + 0.45 * Math.sin(t * 17 + i * 1.9));
    rr(tx + 24 + i * 10, ty + 25 - h / 2, 6, h, 3, C.amber);
  }
  T('四国めたん', tx + 76, ty + 26, { size: 28, w: 700, color: C.ink, base: 'middle' });
  if (!cap) return;
  const lines = wrapCaption(cap.text.replace(/[。、]$/, ''));
  const a = eo(seg(t, cap.a - 0.05, 0.14));
  const wmax = Math.max(...lines.map(l => tw(l, CAP_SIZE, 900)));
  const bh = lines.length * CAP_LH + 44, bw = wmax + 80, by = CAP_CY - bh / 2 + 12;
  ctx.save(); ctx.globalAlpha = a; ctx.translate(0, (1 - a) * 10);
  rr(W / 2 - bw / 2, by, bw, bh, 26, 'rgba(6,10,22,0.86)', 1, 'rgba(255,255,255,0.10)', 2);
  lines.forEach((l, i) => T(l, W / 2, by + 22 + CAP_LH * (i + .5) + 2, { size: CAP_SIZE, w: 900, align: 'center', base: 'middle' }));
  ctx.restore();
}

// ---------- 部品 ----------
