// 06 回路をつくる: 導入 → 成膜 → レジスト塗布 → 露光 → 現像 → エッチング → イオン注入・洗浄
const STEPS = [['成膜', 'せいまく', C.amber], ['レジスト塗布', 'とふ', C.pink], ['露光', 'ろこう', C.violet], ['現像', 'げんぞう', C.cyan], ['エッチング', '', C.orange], ['イオン注入・洗浄', '', C.teal]];
const PL = { x: 70, y: 240, w: 860, h: 640 }, PR = { x: 990, y: 240, w: 860, h: 640 };
const XS = { x0: 1040, w: 760, ys: 650, sh: 190, tf: 56, tr: 70, open: [[0.30, 0.44], [0.56, 0.70], [0.82, 0.94]] };

// ウェハー断面。st = {film, resist, exposed, dev, etch, dope, strip} (各 0..1)
function crossSection(ctx, st, t, o = {}) {
  const { x0, w, ys, sh, tf, tr, open } = XS, { labels = 1 } = o;
  const film = st.film || 0, resist = st.resist || 0, exposed = st.exposed || 0, dev = st.dev || 0, etch = st.etch || 0, dope = st.dope || 0, strip = st.strip || 0;
  // シリコン
  ctx.fillStyle = lg(ctx, 0, ys, 0, ys + sh, ['#93a7be', '#5d6f88']); ctx.fillRect(x0, ys, w, sh);
  ctx.fillStyle = 'rgba(255,255,255,0.10)'; for (let j = 0; j < 5; j++) for (let i = 0; i < 26; i++) circ(ctx, x0 + 16 + i * 29.5 + (j % 2) * 14, ys + 22 + j * 36, 3, ctx.fillStyle);
  // 不純物を打ち込んだ領域
  if (dope > 0) open.forEach(([a, b]) => { const xa = x0 + a * w - 12, xb = x0 + b * w + 12, d = 96 * E.out3(dope); ctx.save(); ctx.beginPath(); ctx.rect(x0, ys, w, sh); ctx.clip(); box(ctx, xa, ys - 30, xb - xa, d + 30, 26, lg(ctx, 0, ys, 0, ys + d, [hexA(C.dope, 0.95), hexA(C.dope, 0.55)])); ctx.restore(); });
  // 膜
  const fh = tf * film;
  if (fh > 0) {
    const segs = []; let c = 0; open.forEach(([a, b]) => { segs.push([c, a, 1]); segs.push([a, b, 1 - etch]); c = b; }); segs.push([c, 1, 1]);
    segs.forEach(([a, b, k]) => { if (k <= 0) return; ctx.fillStyle = lg(ctx, 0, ys - fh, 0, ys, ['#ffc163', '#e08f2a']); ctx.fillRect(x0 + a * w, ys - fh * k, (b - a) * w + 0.5, fh * k); });
  }
  // レジスト
  if (resist > 0 && strip < 1) {
    const th = tr * lerp(1.7, 1, E.out3(resist)), half = w / 2 * E.out3(resist), yb = ys - fh - strip * 30;
    ctx.save(); ctx.beginPath(); ctx.rect(x0 + w / 2 - half, yb - 200, half * 2, 200 + 2); ctx.clip(); ctx.globalAlpha *= 1 - strip;
    const segs = []; let c = 0; open.forEach(([a, b]) => { segs.push([c, a, 0]); segs.push([a, b, 1]); c = b; }); segs.push([c, 1, 0]);
    segs.forEach(([a, b, isOpen]) => {
      const k = isOpen ? 1 - dev : 1; if (k <= 0) return;
      ctx.fillStyle = isOpen && exposed > 0 ? lg(ctx, 0, yb - th, 0, yb, [hexA(C.resistEx, 1), hexA(C.resistEx, 1)]) : lg(ctx, 0, yb - th, 0, yb, ['#de6583', '#b8425f']);
      if (isOpen && exposed > 0 && exposed < 1) { ctx.fillStyle = '#c9506e'; ctx.fillRect(x0 + a * w, yb - th * k, (b - a) * w + 0.5, th * k); ctx.fillStyle = hexA(C.resistEx, exposed); }
      ctx.fillRect(x0 + a * w, yb - th * k, (b - a) * w + 0.5, th * k);
    });
    ctx.restore();
  }
  ctx.strokeStyle = 'rgba(255,255,255,0.5)'; ctx.lineWidth = 2; ctx.strokeRect(x0, ys, w, sh);
  if (labels) {
    txt(ctx, 'シリコン基板', x0 + w / 2 - 190, ys + sh - 36, { size: 30, w: 800, color: '#eef4fa' });
    if (film > 0.6) txt(ctx, '膜', x0 + 60, ys - fh / 2 + 2, { size: 30, w: 900, color: '#3a1f00', a: seg(film, 0.6, 1) });
    if (resist > 0.9 && strip < 0.5) txt(ctx, 'レジスト', x0 + 110, ys - fh - tr / 2 + 2, { size: 30, w: 900, color: '#ffffff', a: seg(resist, 0.9, 1) * (1 - strip * 2) });
  }
}
function stepBar(ctx, cur) {
  const x0 = 430, gap = 12, total = W - 60 - x0;
  const ws = STEPS.map(s => tw(ctx, s[0], 26, 800) + 78), sum = ws.reduce((a, b) => a + b, 0), k = (total - gap * 5) / sum;
  let x = x0;
  STEPS.forEach(([name, , col], i) => {
    const w = ws[i] * k, on = i === cur, done = i < cur;
    box(ctx, x, 44, w, 54, 27, on ? col : 'rgba(8,24,44,0.88)', on ? '#ffffff' : hexA(done ? C.teal : C.line, 0.9), 2);
    circ(ctx, x + 27, 71, 18, on ? '#04121f' : done ? C.teal : '#1d3653');
    txt(ctx, done ? '✓' : String(i + 1), x + 27, 73, { size: 22, w: 900, color: on ? col : done ? '#04121f' : C.dim });
    txt(ctx, name, x + 54 + (w - 66) / 2, 73, { size: 26, w: 800, color: on ? '#04121f' : done ? C.ink : C.dim });
    x += w + gap;
  });
}
// 回転するウェハー台(スピンコーターなど)。onWafer(ctx) は半径 300 の円の座標系で呼ばれる
function spinStage(ctx, cx, cy, ang, onWafer, o = {}) {
  const rx = 300, ry = 78;
  // カップ
  ctx.fillStyle = '#16304f'; ctx.beginPath(); ctx.ellipse(cx, cy + 34, rx + 70, ry + 44, 0, 0, TAU); ctx.fill(); ctx.strokeStyle = '#6f8fb4'; ctx.lineWidth = 4; ctx.stroke();
  ctx.fillStyle = '#6a7c92'; ctx.fillRect(cx - 22, cy + 10, 44, 150); box(ctx, cx - 70, cy + 150, 140, 44, 10, '#4c5f78', '#8fa3ba', 2);
  ell(ctx, cx, cy + 12, rx, ry, '#4c5d76');
  ctx.save(); ctx.translate(cx, cy); ctx.scale(1, ry / rx); ctx.rotate(ang);
  ctx.beginPath(); ctx.arc(0, 0, rx, 0, TAU); ctx.fillStyle = lg(ctx, -rx, -rx, rx, rx, ['#d3deeb', '#8da0b8', '#b9c8d9']); ctx.fill();
  ctx.save(); ctx.clip(); if (onWafer) onWafer(ctx, rx); ctx.restore();
  ctx.strokeStyle = '#eef4fa'; ctx.lineWidth = 4; ctx.beginPath(); ctx.arc(0, 0, rx, 0, TAU); ctx.stroke();
  ctx.fillStyle = '#16304f'; ctx.beginPath(); ctx.arc(rx, 0, 14, 0, TAU); ctx.fill();   // ノッチ(回転が分かる目印)
  ctx.restore();
  // カップの手前側
  ctx.strokeStyle = '#8fa9c9'; ctx.lineWidth = 10; ctx.beginPath(); ctx.ellipse(cx, cy + 34, rx + 70, ry + 44, 0, 0.08, Math.PI - 0.08); ctx.stroke();
  if (o.spin) { ctx.save(); ctx.strokeStyle = hexA(C.cyan, 0.9 * o.spin); ctx.lineWidth = 5; ctx.beginPath(); ctx.ellipse(cx, cy - 4, rx + 30, ry + 12, 0, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke(); const ax = cx + Math.cos(Math.PI * 1.85) * (rx + 30), ay = cy - 4 + Math.sin(Math.PI * 1.85) * (ry + 12); arrow(ctx, ax - 16, ay - 8, ax + 6, ay + 4, { color: C.cyan, lw: 5, head: 18, a: o.spin }); ctx.restore(); }
}
function nozzle(ctx, cx, tipY, col) {
  ctx.strokeStyle = '#9fb1c7'; ctx.lineWidth = 16; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.beginPath(); ctx.moveTo(cx + 330, 268); ctx.lineTo(cx + 330, tipY - 90); ctx.lineTo(cx, tipY - 90); ctx.lineTo(cx, tipY - 20); ctx.stroke();
  box(ctx, cx - 16, tipY - 30, 32, 30, 6, col, '#eef4fa', 2);
}
// 真空チャンバー(成膜・エッチング共通)
function chamber(ctx, cx, t, o = {}) {
  box(ctx, cx - 330, 320, 660, 500, 30, '#0a1a2e', '#8fa9c9', 8);
  box(ctx, cx - 30, 258, 60, 70, 4, '#55708f', '#8fa9c9', 2);                 // ガスの入口
  box(ctx, cx - 250, 348, 500, 34, 8, lg(ctx, 0, 348, 0, 382, ['#b9c8d9', '#74889f']), '#eef4fa', 2);  // 上の板
  ctx.fillStyle = '#0a1a2e'; for (let i = 0; i < 12; i++) ctx.fillRect(cx - 232 + i * 40, 372, 14, 10);
  box(ctx, cx - 36, 720, 72, 100, 4, '#55708f');
  box(ctx, cx - 240, 690, 480, 34, 8, lg(ctx, 0, 690, 0, 724, o.hot ? ['#ffb86a', '#c95a1a'] : ['#b9c8d9', '#74889f']), '#eef4fa', 2);
  if (o.hot) glow(ctx, cx, 715, 300, C.orange, 0.35);
  box(ctx, cx - 220, 676, 440, 14, 4, '#cdd9e6', '#ffffff', 1.5);          // ウェハー
}

(function () {
  const leftAlpha = T => Math.min(seg(T.t, 0.1, 0.6), 1 - seg(T.t, T.dur - 0.35, T.dur - 0.05));
  // 共通レイアウト
  function frame(ctx, T, idx, st, leftFn, rightFn, o = {}) {
    backdrop(ctx, T.g, { tint: o.tint });
    stepBar(ctx, idx);
    const la = leftAlpha(T), [name, yomi, col] = STEPS[idx];
    panel(ctx, PL.x, PL.y, PL.w, PL.h, { title: `STEP ${idx + 1}  ${name}` + (yomi ? `(${yomi})` : ''), titleC: col, fill: o.leftFill });
    ctx.save(); rr(ctx, PL.x + 2, PL.y + 2, PL.w - 4, PL.h - 4, 24); ctx.clip(); ctx.globalAlpha = la; leftFn(PL.x + PL.w / 2); ctx.restore();
    panel(ctx, PR.x, PR.y, PR.w, PR.h, { title: 'ウェハーの断面(拡大)' });
    ctx.save(); rr(ctx, PR.x + 2, PR.y + 2, PR.w - 4, PR.h - 4, 24); ctx.clip();
    if (rightFn.before) rightFn.before();
    crossSection(ctx, st, T.t);
    if (rightFn.after) rightFn.after();
    ctx.restore();
  }
  const mk = (id, extra, draw) => { SCENES[id] = Object.assign({ chapter: ['06', '回路をつくる'], draw }, extra); };

  // ---------- 導入 ----------
  mk('procintro', {}, function (ctx, T) {
    const t = T.t, L0 = T.L(0), L1 = T.L(1), L2 = T.L(2);
    backdrop(ctx, T.g);
    const aA = 1 - seg(t, L1 - 0.4, L1 + 0.1);
    if (aA > 0) withAlpha(ctx, aA, () => {
      glow(ctx, 960, 480, 520, C.cyan, 0.4);
      drawWafer(ctx, 960, 480, 300, { t: t * 2, dies: 1, n: 15, rot: t * 0.15 });
      txt(ctx, '回路はどうやって作る?', 960, 850, { size: 64, w: 900, a: seg(t, L0, L0 + 0.5), glowC: hexA(C.cyan, 0.8) });
      for (let i = 0; i < 2; i++) at(ctx, 960 + (i ? 420 : -420), 330 + Math.sin(t * 3 + i) * 12, E.back(seg(t, L0 + 0.3 + i * 0.2, L0 + 0.9 + i * 0.2)), () => txt(ctx, '?', 0, 0, { size: 170, w: 900, color: C.amber, glowC: C.amber }), i ? 0.2 : -0.2);
    });
    const aB = Math.min(seg(t, L1 - 0.2, L1 + 0.4), 1 - seg(t, L2 - 0.4, L2 + 0.1));
    if (aB > 0) withAlpha(ctx, aB, () => {
      const cx = 960, cy = 520, rx = 640, ry = 250;
      ctx.strokeStyle = hexA(C.cyan, 0.4); ctx.lineWidth = 6; ctx.setLineDash([4, 18]); ctx.lineCap = 'round'; ctx.beginPath(); ctx.ellipse(cx, cy, rx, ry, 0, 0, TAU); ctx.stroke(); ctx.setLineDash([]);
      const ang = i => (-150 + i * 60) * Math.PI / 180;
      const run = (t - L1) * 1.5;
      for (let k = 0; k < 3; k++) { const a = ang(0) + run - k * 0.12; glow(ctx, cx + Math.cos(a) * rx, cy + Math.sin(a) * ry, 50 - k * 10, C.cyan, 1 - k * 0.3); circ(ctx, cx + Math.cos(a) * rx, cy + Math.sin(a) * ry, 9 - k * 2, '#eaffff'); }
      STEPS.forEach(([name, , col], i) => {
        const p = seg(t, L1 + 0.15 + i * 0.22, L1 + 0.6 + i * 0.22); if (p <= 0) return;
        const x = cx + Math.cos(ang(i)) * rx, y = cy + Math.sin(ang(i)) * ry;
        const hot = Math.pow(Math.max(0, Math.cos((ang(0) + run - ang(i)))), 12);
        at(ctx, x, y, E.back(p) * (1 + hot * 0.15), () => { glow(ctx, 0, 0, 120, col, 0.4 + hot); circ(ctx, 0, 0, 58, '#0a1a2e', col, 6); txt(ctx, String(i + 1), 0, 4, { size: 58, w: 900, color: col }); });
        pill(ctx, name, x, y + 96, { p, size: 30, bg: col });
      });
      txt(ctx, 'くり返し', cx, cy + 12, { size: 70, w: 900, color: C.ink, a: seg(t, L1 + 1.6, L1 + 2.1), glowC: hexA(C.cyan, 0.8) });
      pill(ctx, '写真の現像に似たしくみ', cx, cy - 76, { p: seg(t, L1 + 0.8, L1 + 1.3), size: 34, bg: C.amber });
    });
    const aC = seg(t, L2 - 0.2, L2 + 0.4);
    if (aC > 0) withAlpha(ctx, aC, () => {
      const wx = 480, wy = 560;
      ell(ctx, wx, wy + 14, 340, 340 * 0.4, '#4c5d76'); drawWafer(ctx, wx, wy, 340, { ry: 0.4, dies: 1, n: 15, t: t * 2 });
      pill(ctx, 'ウェハー', wx, wy + 210, { p: seg(t, L2, L2 + 0.4), size: 36, bg: C.cyan });
      const zp = E.out3(seg(t, L2 + 0.5, L2 + 1.5));
      box(ctx, wx + 60, wy - 30, 44, 26, 4, null, C.amber, 4);
      if (zp > 0) {
        ctx.save(); ctx.globalAlpha *= 0.35 * zp; ctx.fillStyle = C.amber; ctx.beginPath(); ctx.moveTo(wx + 104, wy - 30); ctx.lineTo(PR.x, PR.y); ctx.lineTo(PR.x, PR.y + PR.h); ctx.lineTo(wx + 104, wy - 4); ctx.closePath(); ctx.fill(); ctx.restore();
        withAlpha(ctx, zp, () => {
          panel(ctx, PR.x, PR.y, PR.w, PR.h, { title: 'ウェハーの断面(拡大)' });
          crossSection(ctx, {}, t);
          pill(ctx, '横から見たところ', PR.x + PR.w / 2, 420, { p: seg(t, L2 + 1.4, L2 + 1.9), size: 36, bg: C.amber });
          arrow(ctx, PR.x + PR.w / 2, 470, PR.x + PR.w / 2, 620, { color: C.amber, lw: 8, head: 26, p: seg(t, L2 + 1.6, L2 + 2.2) });
        });
      }
    });
  });

  // ---------- 1. 成膜 ----------
  mk('depo', { noFadeOut: 1 }, function (ctx, T) {
    const t = T.t, L = T.L(0), film = seg(t, L + 2.6, L + 6.2), gas = Math.min(seg(t, L + 1.5, L + 2.2), 1 - seg(t, L + 6.0, L + 6.6));
    frame(ctx, T, 0, { film }, cx => {
      chamber(ctx, cx, t, { hot: 1 });
      for (let i = 0; i < 6; i++) { const ph = (t * 1.2 + i / 6) % 1; circ(ctx, cx, 262 + ph * 80, 6, hexA(C.teal, gas)); }
      for (let i = 0; i < 70; i++) {
        const ph = (t * (0.5 + rnd(i, 1) * 0.3) + rnd(i, 2)) % 1, x = cx - 226 + (i % 12) * 40 + 7 + Math.sin(t * 3 + i) * 8 * ph, y = 386 + ph * 286;
        circ(ctx, x, y, 6, hexA(i % 3 ? C.teal : C.amber, gas * (1 - seg(ph, 0.9, 1))));
      }
      if (film > 0) { ctx.fillStyle = C.film; ctx.fillRect(cx - 220, 676 - 10 * film, 440, 10 * film + 1); glow(ctx, cx, 670, 260, C.film, 0.25 * gas); }
      callout(ctx, '材料のガス', cx + 120, 470, cx + 230, 440, seg(t, L + 1.7, L + 2.4), { size: 30, color: C.teal });
      callout(ctx, 'ウェハー', cx - 180, 682, cx - 290, 600, seg(t, L + 3.0, L + 3.7), { size: 30, color: C.cyan });
      callout(ctx, 'ヒーター', cx + 200, 708, cx + 250, 770, seg(t, L + 3.3, L + 4.0), { size: 28, color: C.orange });
    }, {
      after() {
        const { x0, w, ys, tf } = XS, top = ys - tf * film;
        for (let i = 0; i < 44; i++) {
          const ph = (t * (0.45 + rnd(i, 5) * 0.3) + rnd(i, 6)) % 1, x = x0 + 20 + rnd(i, 7) * (w - 40) + Math.sin(t * 2 + i) * 10, y = 270 + ph * (top - 270);
          circ(ctx, x, y, 9, hexA(i % 3 ? C.teal : C.amber, gas * (1 - seg(ph, 0.92, 1)))); circ(ctx, x + 9, y + 6, 6, hexA('#ffffff', 0.6 * gas * (1 - seg(ph, 0.92, 1))));
        }
        if (film > 0 && film < 1) { ctx.fillStyle = hexA('#fff1c8', 0.9); ctx.fillRect(x0, top - 3, w, 5); glow(ctx, x0 + w / 2, top, 380, C.film, 0.3); }
        pill(ctx, 'うすい膜ができていく', x0 + w / 2, 330, { p: seg(t, L + 3.8, L + 4.3), size: 34, bg: C.amber });
      },
    });
  });

  // ---------- 2. レジスト塗布 ----------
  mk('coat', { noFadeIn: 1, noFadeOut: 1 }, function (ctx, T) {
    const t = T.t, L = T.L(0), spread = seg(t, L + 2.2, L + 5.6), drip = Math.min(seg(t, L + 1.4, L + 1.7), 1 - seg(t, L + 3.3, L + 3.6));
    const speed = 1.5 + 9 * E.io2(seg(t, L + 2.6, L + 4.4)), ang = t * 1.5 + 9 * (t - L - 2.6 > 0 ? Math.pow(Math.min(t - L - 2.6, 1.8), 2) / 3.6 + Math.max(0, t - L - 4.4) : 0);
    frame(ctx, T, 1, { film: 1, resist: spread }, cx => {
      const wy = 590;
      spinStage(ctx, cx, wy, ang, (c, r) => {
        if (spread > 0) { c.fillStyle = hexA(C.resist, 0.92); c.beginPath(); c.arc(0, 0, r * (0.12 + 0.9 * E.out3(spread)), 0, TAU); c.fill(); c.strokeStyle = 'rgba(255,255,255,0.25)'; c.lineWidth = 6; for (let k = 0; k < 5; k++) { c.beginPath(); c.arc(0, 0, r * (0.15 + k * 0.17) * E.out3(spread), k, k + 2.2); c.stroke(); } }
      }, { spin: seg(t, L + 3.3, L + 3.8) });
      nozzle(ctx, cx, 420, C.resist);
      if (drip > 0) { ctx.fillStyle = hexA(C.resist, drip); ctx.fillRect(cx - 7, 420, 14, wy - 420); ell(ctx, cx, wy, 30, 9, hexA(C.resist, drip)); }
      // 飛び散るしずく
      const fl = Math.min(seg(t, L + 3.6, L + 4.0), 1 - seg(t, L + 5.6, L + 6.2));
      if (fl > 0) for (let i = 0; i < 18; i++) { const ph = (t * 2 + rnd(i, 3)) % 1, side = i % 2 ? 1 : -1; circ(ctx, cx + side * (300 + ph * 70), wy + 6 + ph * ph * 40 + rnd(i, 4) * 16, 5, hexA(C.resist, fl * (1 - ph))); }
      callout(ctx, 'フォトレジスト', cx + 4, 470, cx - 150, 400, seg(t, L + 1.6, L + 2.3), { size: 30, color: C.pink, sub: '光に反応する液' });
      pill(ctx, '回転の力で薄く均一に広げる', cx, 820, { p: seg(t, L + 4.6, L + 5.1), size: 32, bg: C.pink });
    }, {
      after() {
        const { x0, w, ys, tf } = XS;
        const dp = seg(t, L + 1.5, L + 2.2);
        if (dp > 0 && dp < 1) { const y = lerp(270, ys - tf - 30, E.in3(dp)); circ(ctx, x0 + w / 2, y, 26, C.resist); ctx.fillStyle = C.resist; ctx.beginPath(); ctx.moveTo(x0 + w / 2 - 20, y - 16); ctx.lineTo(x0 + w / 2, y - 60); ctx.lineTo(x0 + w / 2 + 20, y - 16); ctx.fill(); }
        if (spread > 0 && spread < 1) for (const s of [-1, 1]) arrow(ctx, x0 + w / 2 + s * 60, 500, x0 + w / 2 + s * 200, 500, { color: C.pink, lw: 7, head: 22 });
        pill(ctx, 'レジストの膜でおおう', x0 + w / 2, 330, { p: seg(t, L + 4.2, L + 4.7), size: 34, bg: C.pink });
      },
    });
  });

  // ---------- 3. 露光 ----------
  mk('expo', { noFadeIn: 1, noFadeOut: 1 }, function (ctx, T) {
    const t = T.t, L0 = T.L(0), L1 = T.L(1);
    const beam = Math.min(seg(t, L0 + 3.0, L0 + 3.4), 1 - seg(t, L1 - 0.5, L1 - 0.1)), exposed = seg(t, L0 + 3.6, L0 + 6.6);
    const yel = 0.06 + 0.1 * seg(t, L1 - 0.2, L1 + 0.6);
    frame(ctx, T, 2, { film: 1, resist: 1, exposed }, cx => {
      // 黄色い照明
      for (let i = 0; i < 4; i++) { box(ctx, PL.x + 60 + i * 200, PL.y + 26, 140, 16, 8, '#ffe27a'); glow(ctx, PL.x + 130 + i * 200, PL.y + 40, 150, '#ffd84a', 0.35 + 0.35 * seg(t, L1 - 0.2, L1 + 0.6)); }
      const step = Math.floor(clamp((t - L0 - 3.0) / 0.8, 0, 4)), flash = beam * (0.6 + 0.4 * Math.sin(t * 30)) * (((t - L0 - 3.0) / 0.8) % 1 < 0.7 ? 1 : 0.15);
      const colx = cx - 60;
      box(ctx, colx - 90, 292, 180, 70, 14, lg(ctx, 0, 292, 0, 362, ['#5c4a9e', '#372b6a']), '#c9b8ff', 3); txt(ctx, '光源', colx, 328, { size: 28, w: 800 });
      // 光のビーム
      ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = hexA(C.violet, 0.45 * flash);
      ctx.beginPath(); ctx.moveTo(colx - 60, 362); ctx.lineTo(colx + 60, 362); ctx.lineTo(colx + 150, 430); ctx.lineTo(colx - 150, 430); ctx.fill();
      ctx.beginPath(); ctx.moveTo(colx - 150, 446); ctx.lineTo(colx + 150, 446); ctx.lineTo(colx + 120, 500); ctx.lineTo(colx - 120, 500); ctx.fill();
      ctx.beginPath(); ctx.moveTo(colx - 120, 500); ctx.lineTo(colx + 120, 500); ctx.lineTo(colx + 34, 742); ctx.lineTo(colx - 34, 742); ctx.fill(); ctx.restore();
      // マスク
      box(ctx, colx - 190, 430, 380, 16, 4, '#d6e3f1', '#ffffff', 2); ctx.fillStyle = '#1a2c44'; for (let i = 0; i < 9; i++) if (i % 2 === 0) ctx.fillRect(colx - 150 + i * 34, 432, 30, 12);
      // レンズ
      box(ctx, colx - 150, 500, 300, 190, 18, 'rgba(60,84,112,0.55)', '#8fa9c9', 4);
      for (let i = 0; i < 3; i++) ell(ctx, colx, 535 + i * 60, 120 - i * 26, 20, hexA('#bfe6ff', 0.55), '#eaf6ff', 2.5);
      // ステージとウェハー
      const sx = cx - 60 + (1.5 - Math.min(step, 3)) * 74 * (1) + (step >= 4 ? 0 : 0);
      box(ctx, cx - 330, 770, 560, 30, 8, '#4c5f78', '#8fa3ba', 2);
      box(ctx, sx - 230, 742, 460, 14, 4, '#cdd9e6', '#ffffff', 1.5); ctx.fillStyle = C.resist; ctx.fillRect(sx - 230, 736, 460, 7);
      for (let i = 0; i < Math.min(step + (flash > 0.3 ? 1 : 0), 4); i++) { ctx.fillStyle = C.resistEx; ctx.fillRect(sx - 146 + i * 74, 736, 66, 7); }
      if (flash > 0.3) glow(ctx, colx, 740, 90, C.violet, flash);
      const ar = seg(t, L0 + 3.0, L0 + 3.4) * (1 - seg(t, L1 - 0.5, L1));
      arrow(ctx, sx + 250, 790, sx + 300, 790, { color: C.cyan, lw: 5, head: 16, a: ar }); arrow(ctx, sx - 250, 790, sx - 300, 790, { color: C.cyan, lw: 5, head: 16, a: ar });
      const rx_ = cx + 150;
      callout(ctx, 'フォトマスク', colx + 180, 438, rx_ + 50, 420, seg(t, L0 + 1.4, L0 + 2.1), { size: 30, color: C.cyan, sub: '回路の原版' });
      callout(ctx, 'レンズ', colx + 140, 590, rx_ + 50, 580, seg(t, L0 + 3.8, L0 + 4.5), { size: 30, color: C.cyan, sub: '小さく縮める' });
      callout(ctx, 'ウェハー', colx + 200, 748, rx_ + 80, 716, seg(t, L0 + 5.4, L0 + 6.1), { size: 30, color: C.cyan });
      pill(ctx, 'イエロールーム', PL.x + PL.w - 150, PL.y + 86, { p: seg(t, L1, L1 + 0.5), size: 30, bg: '#ffd84a' });
    }, {
      before() {
        const { x0, w, ys, tf, tr, open } = XS, top = ys - tf - tr, ma = 1 - seg(t, L1 - 0.5, L1 - 0.1);
        if (ma > 0) withAlpha(ctx, ma, () => {
          // 光
          ctx.save(); ctx.globalCompositeOperation = 'lighter';
          ctx.fillStyle = lg(ctx, 0, 262, 0, 360, [hexA(C.violet, 0.5 * beam), hexA(C.violet, 0.3 * beam)]); ctx.fillRect(x0, 262, w, 100);
          open.forEach(([a, b]) => { ctx.fillStyle = hexA(C.violet, 0.5 * beam * (0.8 + 0.2 * Math.sin(t * 25))); ctx.fillRect(x0 + a * w, 384, (b - a) * w, top - 384); });
          ctx.restore();
          // マスク
          const mp = E.out3(seg(t, L0 + 1.2, L0 + 2.0));
          ctx.save(); ctx.translate(0, -(1 - mp) * 140); ctx.globalAlpha *= mp;
          box(ctx, x0 - 10, 360, w + 20, 26, 4, 'rgba(214,227,241,0.35)', '#ffffff', 2);
          let c = 0; ctx.fillStyle = '#1a2c44'; [...open, [1, 1]].forEach(([a, b]) => { ctx.fillRect(x0 + c * w, 362, (a - c) * w, 22); c = b; });
          txt(ctx, 'フォトマスク', x0 + 130, 340, { size: 28, w: 800, color: C.ink });
          ctx.restore();
          txt(ctx, '光', x0 + w - 60, 310, { size: 40, w: 900, color: '#e3d8ff', a: beam });
        });
      },
      after() {
        const { x0, w } = XS;
        // なぜ黄色い照明?
        const p = seg(t, L1 + 0.3, L1 + 0.9);
        if (p > 0) withAlpha(ctx, p, () => {
          [['ふつうの白い光', '#ffffff', 'レジストが反応してしまう', '✕', C.red, 330], ['黄色い光', '#ffd84a', 'レジストは反応しない', '○', C.green, 450]].forEach(([a, col, b, mark, mc, y], i) => {
            const q = seg(t, L1 + 0.5 + i * 1.3, L1 + 1.0 + i * 1.3); if (q <= 0) return;
            withAlpha(ctx, q, () => {
              box(ctx, x0, y - 46, w, 92, 20, 'rgba(6,18,34,0.9)', hexA(col, 0.7), 2.5);
              circ(ctx, x0 + 52, y, 24, col); glow(ctx, x0 + 52, y, 60, col, 0.6);
              txt(ctx, a, x0 + 96, y - 16, { size: 28, w: 800, align: 'left', color: col });
              txt(ctx, b, x0 + 96, y + 20, { size: 28, w: 700, align: 'left' });
              txt(ctx, mark, x0 + w - 56, y + 2, { size: 60, w: 900, color: mc });
            });
          });
        });
        pill(ctx, '光が当たったところだけ性質が変わる', x0 + w / 2, 484, { p: Math.min(seg(t, L0 + 4.6, L0 + 5.1), 1 - seg(t, L1 - 0.5, L1 - 0.1)), size: 30, bg: C.violet });
      },
    }, { tint: `rgba(255,214,74,${yel})` });
  });

  // ---------- 4. 現像 ----------
  mk('develop', { noFadeIn: 1, noFadeOut: 1 }, function (ctx, T) {
    const t = T.t, L = T.L(0), spray = Math.min(seg(t, L + 0.3, L + 0.7), 1 - seg(t, L + 3.6, L + 4.2)), dev = seg(t, L + 1.8, L + 4.0);
    frame(ctx, T, 3, { film: 1, resist: 1, exposed: 1, dev }, cx => {
      const wy = 590;
      spinStage(ctx, cx, wy, t * 2.4, (c, r) => {
        c.fillStyle = C.resist; c.fillRect(-r, -r, r * 2, r * 2);
        if (dev > 0) { c.globalAlpha = dev; const cs = r * 2 / 9; for (let j = 0; j < 9; j++) for (let i = 0; i < 9; i++) { c.fillStyle = '#2a5f8f'; c.fillRect(-r + i * cs + cs * 0.1, -r + j * cs + cs * 0.1, cs * 0.8, cs * 0.8); c.fillStyle = C.film; c.fillRect(-r + i * cs + cs * 0.22, -r + j * cs + cs * 0.25, cs * 0.56, cs * 0.14); c.fillRect(-r + i * cs + cs * 0.22, -r + j * cs + cs * 0.55, cs * 0.36, cs * 0.14); } c.globalAlpha = 1; }
        if (spray > 0) { c.fillStyle = hexA('#8fd8ff', 0.35 * spray); c.fillRect(-r, -r, r * 2, r * 2); }
      }, { spin: 1 });
      nozzle(ctx, cx, 420, '#8fd8ff');
      if (spray > 0) { ctx.save(); ctx.globalAlpha *= spray; ctx.fillStyle = hexA('#8fd8ff', 0.3); ctx.beginPath(); ctx.moveTo(cx - 12, 420); ctx.lineTo(cx + 12, 420); ctx.lineTo(cx + 190, wy); ctx.lineTo(cx - 190, wy); ctx.fill(); for (let i = 0; i < 30; i++) { const ph = (t * 2.2 + rnd(i, 1)) % 1; circ(ctx, cx + (rnd(i, 2) - 0.5) * 380 * ph, 424 + ph * (wy - 424), 5, hexA('#d6f1ff', 1 - ph * 0.5)); } ctx.restore(); }
      callout(ctx, '現像液', cx + 60, 500, cx + 180, 430, seg(t, L + 0.6, L + 1.3), { size: 30, color: C.cyan });
      pill(ctx, '回路の模様が現れる', cx, 820, { p: seg(t, L + 3.4, L + 3.9), size: 32, bg: C.cyan });
    }, {
      after() {
        const { x0, w, ys, tf, tr, open } = XS, top = ys - tf - tr;
        const liq = Math.min(seg(t, L + 0.6, L + 1.6), 1 - seg(t, L + 4.0, L + 4.8));
        if (liq > 0) {
          ctx.save(); ctx.globalAlpha *= liq; ctx.fillStyle = hexA('#8fd8ff', 0.4); ctx.beginPath(); ctx.moveTo(x0, ys - tf); ctx.lineTo(x0, top - 50);
          for (let x = 0; x <= w; x += 20) ctx.lineTo(x0 + x, top - 50 + Math.sin(x * 0.03 + t * 4) * 8); ctx.lineTo(x0 + w, ys - tf); ctx.fill();
          open.forEach(([a, b], k) => { for (let i = 0; i < 7; i++) { const ph = (t * 1.1 + rnd(i + k * 9, 3)) % 1; circ(ctx, x0 + (a + (b - a) * rnd(i + k * 9, 4)) * w, ys - tf - ph * (tr + 40), 4 + rnd(i, 5) * 5, null, hexA('#ffffff', (1 - ph) * (dev > 0 && dev < 1 ? 1 : 0)), 2); } });
          ctx.restore();
        }
        pill(ctx, '光が当たった部分だけ溶ける', x0 + w / 2, 330, { p: seg(t, L + 2.0, L + 2.5), size: 34, bg: C.cyan });
      },
    });
  });

  // ---------- 5. エッチング ----------
  mk('etch', { noFadeIn: 1, noFadeOut: 1 }, function (ctx, T) {
    const t = T.t, L = T.L(0), pl = Math.min(seg(t, L + 1.4, L + 2.0), 1 - seg(t, L + 6.2, L + 6.8)), etch = seg(t, L + 3.4, L + 6.2);
    frame(ctx, T, 4, { film: 1, resist: 1, exposed: 1, dev: 1, etch }, cx => {
      chamber(ctx, cx, t, {});
      const fl = 0.75 + 0.25 * Math.sin(t * 17) * Math.sin(t * 7.3);
      glow(ctx, cx, 530, 330, C.violet, pl * fl); glow(ctx, cx, 530, 200, C.pink, pl * fl * 0.8);
      for (let i = 0; i < 40; i++) { const ph = (t * (1.1 + rnd(i, 1)) + rnd(i, 2)) % 1, x = cx - 200 + rnd(i, 3) * 400, y = 400 + ph * 270; ctx.save(); ctx.globalAlpha *= pl; line(ctx, x, y - 26, x, y, hexA('#ffd0e6', 0.5), 3); circ(ctx, x, y, 5, '#ffe6f2'); ctx.restore(); }
      // 高周波電源
      line(ctx, cx, 820, cx, 850, '#8fa9c9', 4); line(ctx, cx, 850, cx + 270, 850, '#8fa9c9', 4); circ(ctx, cx + 300, 850, 30, '#0a1a2e', C.amber, 4); txt(ctx, '〜', cx + 300, 852, { size: 30, w: 900, color: C.amber });
      callout(ctx, 'プラズマ', cx + 110, 490, cx + 190, 440, seg(t, L + 1.8, L + 2.5), { size: 32, color: C.pink, sub: '電気を帯びたガス' });
      callout(ctx, 'ウェハー', cx + 180, 682, cx + 250, 620, seg(t, L + 3.2, L + 3.9), { size: 30, color: C.cyan });
    }, {
      before() { const { x0, w } = XS; ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = lg(ctx, 0, 250, 0, 520, [hexA(C.violet, 0.55 * pl), hexA(C.pink, 0)]); ctx.fillRect(PR.x, 250, PR.w, 270); ctx.restore(); },
      after() {
        const { x0, w, ys, tf, tr, open } = XS, top = ys - tf - tr;
        for (let i = 0; i < 46; i++) {
          const ph = (t * (1.0 + rnd(i, 11) * 0.6) + rnd(i, 12)) % 1, u = rnd(i, 13), x = x0 + u * w;
          const inOpen = open.some(([a, b]) => u > a + 0.01 && u < b - 0.01), yEnd = inOpen ? ys - tf * (1 - etch) : top, y = 262 + ph * (yEnd - 262);
          ctx.save(); ctx.globalAlpha *= pl; line(ctx, x, y - 34, x, y, hexA('#ffd0e6', 0.45), 4); circ(ctx, x, y, 8, '#ffe6f2'); txt(ctx, '+', x, y + 1, { size: 13, w: 900, color: '#a01f5a' });
          if (ph > 0.93) glow(ctx, x, yEnd, 26, inOpen ? C.amber : '#ffffff', 1);
          ctx.restore();
        }
        if (etch > 0 && etch < 1) open.forEach(([a, b], k) => { for (let i = 0; i < 5; i++) { const ph = (t * 1.6 + rnd(i + k * 7, 15)) % 1; circ(ctx, x0 + (a + (b - a) * rnd(i + k * 7, 16)) * w + (rnd(i, 17) - 0.5) * 30 * ph, ys - tf * (1 - etch) - ph * 150, 5, hexA(C.film, 1 - ph)); } });
        pill(ctx, 'レジストのない部分だけ削れる', x0 + w / 2, 330, { p: seg(t, L + 3.8, L + 4.3), size: 34, bg: C.orange });
      },
    });
  });

  // ---------- 6. イオン注入・洗浄 ----------
  mk('implant', { noFadeIn: 1 }, function (ctx, T) {
    const t = T.t, L0 = T.L(0), L1 = T.L(1);
    const beam = Math.min(seg(t, L0 + 2.0, L0 + 2.5), 1 - seg(t, L0 + 6.3, L0 + 6.8)), dope = seg(t, L0 + 3.2, L0 + 6.3);
    const strip = seg(t, L1 + 0.3, L1 + 1.5), wash = seg(t, L1 + 1.5, L1 + 3.2), ph2 = seg(t, L1 - 0.3, L1 + 0.2);
    frame(ctx, T, 5, { film: 1, resist: 1, exposed: 1, dev: 1, etch: 1, dope, strip }, cx => {
      // 前半: イオン注入装置
      withAlpha(ctx, 1 - ph2, () => {
        const by = 560, x0 = PL.x + 70, wx = PL.x + PL.w - 150;
        box(ctx, x0, by - 80, 170, 160, 18, lg(ctx, 0, by - 80, 0, by + 80, ['#2f6a5a', '#173d35']), C.teal, 3); txt(ctx, 'イオン源', x0 + 85, by, { size: 28, w: 800 });
        for (let i = 0; i < 4; i++) { const ex = x0 + 230 + i * 80; box(ctx, ex - 10, by - 110, 20, 84, 6, '#b9c8d9', '#ffffff', 2); box(ctx, ex - 10, by + 26, 20, 84, 6, '#b9c8d9', '#ffffff', 2); }
        const scan = Math.sin(t * 5) * 130;
        ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = hexA(C.dope, 0.3 * beam); ctx.beginPath(); ctx.moveTo(x0 + 170, by - 12); ctx.lineTo(x0 + 520, by - 12); ctx.lineTo(wx - 20, by + scan - 8); ctx.lineTo(wx - 20, by + scan + 8); ctx.lineTo(x0 + 520, by + 12); ctx.lineTo(x0 + 170, by + 12); ctx.fill(); ctx.restore();
        for (let i = 0; i < 16; i++) { const ph = (t * 2.6 + i / 16) % 1, x = x0 + 170 + ph * (wx - 20 - x0 - 170), yy = by + (ph > 0.6 ? scan * (ph - 0.6) / 0.4 : 0); ctx.save(); ctx.globalAlpha *= beam; line(ctx, x - 30, yy, x, yy, hexA(C.dope, 0.6), 4); circ(ctx, x, yy, 6, '#d6fff0'); ctx.restore(); }
        ell(ctx, wx + 8, by, 40, 200, '#4c5d76'); ell(ctx, wx, by, 40, 200, lg(ctx, wx - 40, 0, wx + 40, 0, ['#d3deeb', '#8da0b8']), '#eef4fa', 3);
        glow(ctx, wx - 10, by + scan, 70, C.dope, beam);
        box(ctx, wx + 44, by - 16, 60, 32, 6, '#55708f');
        callout(ctx, '加速', x0 + 350, by + 112, x0 + 400, by + 180, seg(t, L0 + 2.4, L0 + 3.1), { size: 30, color: C.cyan, sub: '電気の力で高速に' });
        callout(ctx, 'ウェハー', wx - 10, by - 190, wx - 120, by - 250, seg(t, L0 + 3.4, L0 + 4.1), { size: 30, color: C.cyan, align: 'right' });
        pill(ctx, '不純物の原子(イオン)を打ち込む', cx, 820, { p: seg(t, L0 + 2.8, L0 + 3.3), size: 30, bg: C.teal });
      });
      // 後半: レジスト除去と洗浄
      withAlpha(ctx, ph2, () => {
        const wy = 590;
        spinStage(ctx, cx, wy, t * 2.4, (c, r) => {
          c.fillStyle = hexA(C.resist, 1 - strip); c.fillRect(-r, -r, r * 2, r * 2);
          const cs = r * 2 / 9; for (let j = 0; j < 9; j++) for (let i = 0; i < 9; i++) { c.fillStyle = '#2a5f8f'; c.fillRect(-r + i * cs + cs * 0.1, -r + j * cs + cs * 0.1, cs * 0.8, cs * 0.8); c.fillStyle = C.film; c.fillRect(-r + i * cs + cs * 0.22, -r + j * cs + cs * 0.25, cs * 0.56, cs * 0.14); c.fillRect(-r + i * cs + cs * 0.22, -r + j * cs + cs * 0.55, cs * 0.36, cs * 0.14); }
          c.fillStyle = hexA(C.resist, 0.9 * (1 - strip)); c.fillRect(-r, -r, r * 2, r * 2);
        }, { spin: 1 });
        nozzle(ctx, cx, 420, '#bfe9ff');
        const sp = Math.min(seg(t, L1 + 0.2, L1 + 0.5), 1);
        ctx.save(); ctx.globalAlpha *= sp; ctx.fillStyle = hexA('#bfe9ff', 0.28); ctx.beginPath(); ctx.moveTo(cx - 12, 420); ctx.lineTo(cx + 12, 420); ctx.lineTo(cx + 190, wy); ctx.lineTo(cx - 190, wy); ctx.fill(); for (let i = 0; i < 30; i++) { const ph = (t * 2.2 + rnd(i, 1)) % 1; circ(ctx, cx + (rnd(i, 2) - 0.5) * 380 * ph, 424 + ph * (wy - 424), 5, hexA('#eaf8ff', 1 - ph * 0.5)); } ctx.restore();
        for (let i = 0; i < 6; i++) { const q = seg(t, L1 + 1.8 + i * 0.15, L1 + 2.5 + i * 0.15); if (q > 0 && q < 1) { const sx_ = cx + (rnd(i, 21) - 0.5) * 460, sy_ = wy + (rnd(i, 22) - 0.5) * 100, ss = 26 * Math.sin(q * Math.PI); line(ctx, sx_ - ss, sy_, sx_ + ss, sy_, '#ffffff', 4); line(ctx, sx_, sy_ - ss, sx_, sy_ + ss, '#ffffff', 4); } }
        pill(ctx, 'レジストを落として洗浄', cx, 820, { p: seg(t, L1 + 0.5, L1 + 1.0), size: 32, bg: C.teal });
      });
    }, {
      after() {
        const { x0, w, ys, tf, tr, open, sh } = XS, top = ys - tf - tr;
        for (let i = 0; i < 40; i++) {
          const ph = (t * (1.3 + rnd(i, 31) * 0.6) + rnd(i, 32)) % 1, u = rnd(i, 33), x = x0 + u * w;
          const inOpen = open.some(([a, b]) => u > a + 0.012 && u < b - 0.012), yEnd = inOpen ? ys + 20 + rnd(i, 34) * 60 * dope : top + 6, y = 262 + ph * (yEnd - 262);
          ctx.save(); ctx.globalAlpha *= beam * (1 - seg(ph, 0.92, 1)); line(ctx, x, y - 44, x, y, hexA(C.dope, 0.5), 4); circ(ctx, x, y, 7, '#d6fff0'); ctx.restore();
        }
        pill(ctx, 'シリコンの性質が変わる', x0 + w / 2, 330, { p: Math.min(seg(t, L0 + 4.2, L0 + 4.7), 1 - seg(t, L1 - 0.3, L1)), size: 34, bg: C.teal });
        if (dope > 0.5) callout(ctx, '電気を通しやすい部分', x0 + 0.63 * w, ys + 60, x0 + 0.60 * w, ys + 150, Math.min(seg(t, L0 + 5.2, L0 + 5.9), 1), { size: 26, color: C.dope, align: 'left' });
        // 洗浄の水
        if (wash > 0 && wash < 1) { const wxp = x0 - 200 + wash * (w + 400); ctx.save(); ctx.fillStyle = hexA('#bfe9ff', 0.45); ctx.beginPath(); ctx.moveTo(wxp - 180, ys); for (let k = 0; k <= 10; k++) ctx.lineTo(wxp - 180 + k * 36, ys - tf - 14 - Math.sin(k / 10 * Math.PI) * 44 + Math.sin(k + t * 8) * 5); ctx.lineTo(wxp + 180, ys); ctx.fill(); ctx.restore(); }
        for (let i = 0; i < 5; i++) { const q = seg(t, L1 + 2.4 + i * 0.14, L1 + 3.1 + i * 0.14); if (q > 0 && q < 1) { const sx_ = x0 + 60 + i * 160, sy_ = ys - tf - 30 - (i % 2) * 40, ss = 24 * Math.sin(q * Math.PI); line(ctx, sx_ - ss, sy_, sx_ + ss, sy_, '#ffffff', 4); line(ctx, sx_, sy_ - ss, sx_, sy_ + ss, '#ffffff', 4); } }
        pill(ctx, '回路の1層ぶんが完成!', x0 + w / 2, 330, { p: seg(t, L1 + 2.0, L1 + 2.5), size: 36, bg: C.amber });
      },
    });
  });
})();
