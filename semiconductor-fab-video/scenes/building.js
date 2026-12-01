// 02 工場のつくり: 外観 → 24時間稼働 → 断面(3層構造)
// 装置(製造装置)の箱。基準点は床面の左下
function drawTool(ctx, x, y, w, h, i, t) {
  ctx.save(); ctx.translate(x, y);
  box(ctx, 0, -h, w, h, Math.min(8, w * 0.06), lg(ctx, 0, -h, 0, 0, ['#f4f8fc', '#c4d2e2']), '#8fa3ba', 1.5);
  ctx.fillStyle = '#9fb1c7'; ctx.fillRect(0, -h * 0.16, w, h * 0.16);
  const ww = w * 0.46, wh = h * 0.3;
  box(ctx, w * 0.1, -h * 0.82, ww, wh, 4, '#0d2a48', '#6f8fb4', 1.5);
  const ph = 0.5 + 0.5 * Math.sin(t * 2.2 + i * 1.7);
  ctx.fillStyle = hexA([C.violet, C.cyan, C.amber, C.pink][i % 4], 0.35 + 0.5 * ph); ctx.fillRect(w * 0.1 + 4, -h * 0.82 + wh * 0.55, ww - 8, wh * 0.3);
  ctx.fillStyle = '#7d8fa6'; for (let k = 0; k < 3; k++) ctx.fillRect(w * 0.64, -h * 0.8 + k * h * 0.11, w * 0.26, h * 0.05);
  // シグナルタワー
  ctx.fillStyle = '#6d7f96'; ctx.fillRect(w * 0.86, -h - h * 0.16, w * 0.03, h * 0.16);
  const on = Math.sin(t * 3 + i * 2.3) > -0.6;
  ctx.fillStyle = on ? C.green : '#2b5a3c'; ctx.fillRect(w * 0.845, -h - h * 0.22, w * 0.06, h * 0.07);
  ctx.restore();
}
// クリーンルームの断面(天井裏 / クリーンルーム / 床下)。o.air: 気流、o.dust: チリ、o.hi: 各層の明るさ
function drawCleanroomSection(ctx, x, y, w, h, t, o = {}) {
  const { air = 0, dust = 0, hi = [1, 1, 1], oht = 1, tools = 1, loop = 0 } = o;
  const hp = h * 0.18, hc = h * 0.5, hf = h * 0.035, hs = h - hp - hc - hf;
  const yp = y, yc = y + hp, yf = yc + hc, ys = yf + hf, u = h / 400;
  ctx.save(); rr(ctx, x, y, w, h, 6 * u); ctx.clip();
  // --- 天井裏 ---
  ctx.fillStyle = lg(ctx, 0, yp, 0, yc, ['#102c4c', '#16385e']); ctx.fillRect(x, yp, w, hp);
  const nf = Math.round(w / (130 * u)), fw = w / nf;
  for (let i = 0; i < nf; i++) {
    const fx = x + i * fw + fw * 0.12, fww = fw * 0.76, fy = yp + hp * 0.3, fh = hp * 0.7;
    box(ctx, fx, fy, fww, fh, 3 * u, '#35557c', '#89a9cf', 1.2 * u);
    ctx.save(); ctx.translate(fx + fww / 2, fy + fh * 0.42);
    circ(ctx, 0, 0, fh * 0.3, '#16304f', '#9fc1e6', 1 * u); ctx.rotate(t * 9 + i);
    for (let k = 0; k < 4; k++) { ctx.rotate(TAU / 4); ctx.fillStyle = '#b9d2ee'; ctx.beginPath(); ctx.ellipse(fh * 0.14, 0, fh * 0.14, fh * 0.06, 0, 0, TAU); ctx.fill(); }
    ctx.restore();
    ctx.fillStyle = '#dff3ff'; ctx.fillRect(fx + 2 * u, fy + fh - 5 * u, fww - 4 * u, 5 * u);
  }
  // --- クリーンルーム ---
  ctx.fillStyle = lg(ctx, 0, yc, 0, yf, ['#eaf6ff', '#cfe3f5']); ctx.fillRect(x, yc, w, hc);
  ctx.fillStyle = 'rgba(160,190,220,0.25)'; for (let i = 0; i < w / (60 * u); i++) ctx.fillRect(x + i * 60 * u, yc, 1.5 * u, hc);
  if (tools) {
    let tx = x + 30 * u, i = 0;
    while (tx < x + w - 90 * u) {
      const tw_ = (90 + rnd(i, 21) * 80) * u, th = (70 + rnd(i, 22) * 70) * u;
      drawTool(ctx, tx, yf, tw_, th, i, t);
      tx += tw_ + (26 + rnd(i, 23) * 40) * u; i++;
    }
  }
  if (oht) {
    const ry = yc + 14 * u; ctx.fillStyle = '#7a8da6'; ctx.fillRect(x, ry, w, 4 * u);
    for (let k = 0; k < 3; k++) {
      const vx = x + ((t * 60 * u * (k % 2 ? 1 : 0.8) + k * w / 3) % (w + 80 * u)) - 40 * u;
      box(ctx, vx - 18 * u, ry + 4 * u, 36 * u, 16 * u, 3 * u, '#2f5d9a', '#bcd6f5', 1 * u);
      box(ctx, vx - 11 * u, ry + 20 * u, 22 * u, 18 * u, 2 * u, '#3c5a7c', '#9fc1e6', 1 * u);
      circ(ctx, vx + 12 * u, ry + 9 * u, 2.4 * u, C.green);
    }
  }
  // --- 床(穴あきの床) ---
  ctx.fillStyle = '#6b7c93'; ctx.fillRect(x, yf, w, hf);
  ctx.fillStyle = '#1a2c44'; for (let i = 0; i < w / (16 * u); i++) ctx.fillRect(x + i * 16 * u + 4 * u, yf, 7 * u, hf);
  // --- 床下 ---
  ctx.fillStyle = lg(ctx, 0, ys, 0, y + h, ['#12263f', '#0a1626']); ctx.fillRect(x, ys, w, hs);
  const pc = [C.teal, C.amber, C.pink, C.cyan];
  for (let k = 0; k < 3; k++) {
    const py = ys + hs * (0.14 + k * 0.1); ctx.fillStyle = hexA(pc[k], 0.75); ctx.fillRect(x, py, w, 4 * u);
    for (let d = 0; d < w / (90 * u) + 1; d++) { const dx = x + ((d * 90 * u + t * (50 + k * 22) * u) % (w + 90 * u)) - 45 * u; ctx.fillStyle = '#ffffff'; ctx.fillRect(dx, py, 12 * u, 4 * u); }
  }
  const np = Math.round(w / (150 * u));
  for (let i = 0; i < np; i++) {
    const px = x + (i + 0.5) * w / np, pw = 54 * u, ph = hs * 0.42, py = y + h - 6 * u;
    if (i % 3 === 2) { box(ctx, px - pw * 0.4, py - ph * 1.25, pw * 0.8, ph * 1.25, pw * 0.3, lg(ctx, px - pw / 2, 0, px + pw / 2, 0, ['#6f86a3', '#3d5270']), '#9fb7d3', 1.2 * u); }
    else {
      box(ctx, px - pw / 2, py - ph, pw, ph, 5 * u, lg(ctx, 0, py - ph, 0, py, ['#55708f', '#2f445f']), '#9fb7d3', 1.2 * u);
      ctx.save(); ctx.translate(px - pw * 0.18, py - ph / 2); circ(ctx, 0, 0, ph * 0.3, '#182c46', '#9fc1e6', 1 * u); ctx.rotate(-t * 6 - i);
      for (let k = 0; k < 3; k++) { ctx.rotate(TAU / 3); line(ctx, 0, 0, ph * 0.24, 0, '#cfe2f7', 2 * u); } ctx.restore();
      circ(ctx, px + pw * 0.26, py - ph * 0.7, 3 * u, Math.sin(t * 4 + i) > 0 ? C.green : '#2b5a3c');
    }
    ctx.fillStyle = hexA(pc[i % 4], 0.8); ctx.fillRect(px + pw * 0.3, ys, 3.5 * u, hs * 0.5);
  }
  // --- 気流とチリ ---
  if (air > 0) {
    ctx.save(); ctx.globalAlpha *= air; ctx.strokeStyle = hexA('#2a8fd8', 0.55); ctx.lineWidth = 2.2 * u; ctx.lineCap = 'round';
    const n = Math.round(w / (34 * u));
    for (let i = 0; i < n; i++) {
      const ax = x + (i + 0.5) * w / n;
      for (let k = 0; k < 4; k++) {
        const ph = ((t * 0.55 + k / 4 + rnd(i, 31)) % 1), ay = yc + ph * (hc + hf + hs * 0.25), len = 26 * u;
        ctx.globalAlpha = air * Math.sin(ph * Math.PI) * 0.9;
        ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(ax, ay + len); ctx.lineTo(ax - 4 * u, ay + len - 6 * u); ctx.moveTo(ax, ay + len); ctx.lineTo(ax + 4 * u, ay + len - 6 * u); ctx.stroke();
      }
    }
    ctx.restore();
  }
  if (dust > 0) {
    for (let i = 0; i < 46; i++) {
      const ph = ((t * (0.22 + rnd(i, 41) * 0.2) + rnd(i, 42)) % 1);
      const dx = x + rnd(i, 43) * w + Math.sin(t * 2 + i) * 6 * u * (1 - ph), dy = yc + ph * (hc + hf + hs * 0.5);
      const a = dust * Math.min(1, ph * 6) * (1 - seg(ph, 0.8, 1));
      circ(ctx, dx, dy, (2.2 + rnd(i, 44) * 2.4) * u, hexA(dy > yf ? '#ffb46a' : '#c9772f', a));
    }
  }
  // 層ごとの明暗
  ctx.fillStyle = `rgba(4,11,23,${0.72 * (1 - hi[0])})`; ctx.fillRect(x, yp, w, hp);
  ctx.fillStyle = `rgba(4,11,23,${0.72 * (1 - hi[1])})`; ctx.fillRect(x, yc, w, hc + hf);
  ctx.fillStyle = `rgba(4,11,23,${0.72 * (1 - hi[2])})`; ctx.fillRect(x, ys, w, hs);
  ctx.restore();
  ctx.strokeStyle = '#9fc1e6'; ctx.lineWidth = 2.5 * u; rr(ctx, x, y, w, h, 6 * u); ctx.stroke();
  return { yp, yc, yf, ys, hp, hc, hs };
}

(function () {
  const BX = 260, BY = 470, BW = 1400, BH = 330, GY = 800;
  function exterior(ctx, t, day, wall) {
    // 建物の外壁
    ctx.save(); ctx.globalAlpha *= wall;
    ctx.fillStyle = lg(ctx, 0, BY, 0, GY, [day > 0.5 ? '#dfe8f2' : '#33506f', day > 0.5 ? '#b9c7d8' : '#1d3552']); ctx.fillRect(BX, BY, BW, BH);
    ctx.fillStyle = 'rgba(0,0,0,0.12)'; for (let i = 0; i < 28; i++) ctx.fillRect(BX + i * 50, BY, 2, BH);
    ctx.fillStyle = hexA('#9fe6ff', 0.9); for (let i = 0; i < 33; i++) ctx.fillRect(BX + 24 + i * 41, BY + 70, 28, 14);
    ctx.fillStyle = hexA('#ffe08a', 0.9); for (let i = 0; i < 33; i++) if ((i * 7) % 5 !== 1) ctx.fillRect(BX + 24 + i * 41, BY + 250, 28, 18);
    box(ctx, BX + 620, BY + 150, 160, 54, 8, hexA(C.cyan, 0.9)); txt(ctx, 'FAB', BX + 700, BY + 179, { size: 34, w: 900, color: '#04121f' });
    ctx.restore();
    // 屋上
    ctx.fillStyle = day > 0.5 ? '#aebdd0' : '#27425f'; ctx.fillRect(BX + 60, BY - 34, BW - 120, 34);
    for (let i = 0; i < 5; i++) {
      const sx = BX + 170 + i * 110; ctx.fillStyle = day > 0.5 ? '#93a5bb' : '#1e3856'; ctx.fillRect(sx, BY - 110, 32, 78);
      for (let k = 0; k < 5; k++) { const ph = (t * 0.35 + k / 5 + i * 0.17) % 1; circ(ctx, sx + 16 + ph * 46 + Math.sin(t + k) * 6, BY - 116 - ph * 110, 12 + ph * 30, `rgba(220,235,250,${0.3 * (1 - ph)})`); }
    }
    ctx.fillStyle = day > 0.5 ? '#9fb0c4' : '#223d5b'; ctx.fillRect(BX + 980, BY - 78, 250, 46); ctx.fillRect(BX + 1040, BY - 104, 60, 28);
  }
  function pitch(ctx, x, y, w, h, p) {
    if (p <= 0) return;
    at(ctx, x + w / 2, y + h / 2, E.back(p), () => {
      ctx.globalAlpha *= clamp(p * 2);
      box(ctx, -w / 2, -h / 2, w, h, 6, '#2f9a5a', '#eafff0', 3);
      line(ctx, 0, -h / 2, 0, h / 2, '#eafff0', 2.5); circ(ctx, 0, 0, h * 0.22, null, '#eafff0', 2.5);
      ctx.strokeStyle = '#eafff0'; ctx.lineWidth = 2.5; ctx.strokeRect(-w / 2, -h * 0.25, w * 0.12, h * 0.5); ctx.strokeRect(w / 2 - w * 0.12, -h * 0.25, w * 0.12, h * 0.5);
    });
  }
  SCENES.building = {
    chapter: ['02', '工場のつくり'],
    draw(ctx, T) {
      const t = T.t, L0 = T.L(0), L1 = T.L(1), L2 = T.L(2), L3 = T.L(3), L4 = T.L(4);
      const d = seg(t, L1 + 0.2, L2 - 0.3), day = (1 - Math.cos(TAU * d)) / 2;
      const cut = E.io3(seg(t, L2 - 0.2, L2 + 1.3));
      const mix = (a, b) => { const pa = parseInt(a.slice(1), 16), pb = parseInt(b.slice(1), 16); const f = k => Math.round(lerp(pa >> k & 255, pb >> k & 255, day)); return `rgb(${f(16)},${f(8)},${f(0)})`; };
      ctx.fillStyle = lg(ctx, 0, 0, 0, GY, [mix('#06122a', '#4aa3ea'), mix('#14315a', '#bfe3fb')]); ctx.fillRect(0, 0, W, H);
      for (let i = 0; i < 70; i++) circ(ctx, rnd(i, 1) * W, rnd(i, 2) * 560, 1 + rnd(i, 3) * 1.8, `rgba(255,255,255,${(1 - day) * (0.4 + 0.5 * Math.sin(t * 2 + i))})`);
      withAlpha(ctx, 1 - day, () => { glow(ctx, 1600, 190, 150, '#fff6c8', 0.7); circ(ctx, 1600, 190, 46, '#fff3c4'); circ(ctx, 1584, 176, 9, '#ead9a0'); circ(ctx, 1616, 204, 12, '#ead9a0'); circ(ctx, 1612, 170, 5, '#ead9a0'); });
      if (day > 0.01) { const sx = lerp(180, 1740, d), sy = 430 - Math.sin(Math.PI * d) * 320; glow(ctx, sx, sy, 260, '#ffe9a0', day); circ(ctx, sx, sy, 56, hexA('#fff1b0', day)); }
      const s = lerp(1, 1.6, cut), cy = lerp(540, 640, cut);
      const X = x => 960 + (x - 960) * s, Y = y => 540 + (y - cy) * s;
      cam(ctx, 960, cy, s, () => {
        // 遠景と地面
        ctx.fillStyle = mix('#0c2140', '#7fb48e'); ctx.beginPath(); ctx.moveTo(-200, GY);
        for (let x = -200; x <= W + 200; x += 40) ctx.lineTo(x, GY - 60 - 50 * Math.sin(x * 0.004) - 30 * Math.sin(x * 0.011 + 2)); ctx.lineTo(W + 200, GY); ctx.fill();
        ctx.fillStyle = mix('#0a1a30', '#5d7c64'); ctx.fillRect(-300, GY, W + 600, 400);
        ctx.fillStyle = mix('#152c48', '#8c9aa8'); ctx.fillRect(-300, GY + 8, W + 600, 46);
        // 内部(断面)
        if (cut > 0) {
          const hiTop = 1 - seg(t, L3 - 0.2, L3 + 0.3) + seg(t, L4 - 0.2, L4 + 0.3) - seg(t, L4 + 2.6, L4 + 3.0);
          const hiMid = 1 - seg(t, L4 - 0.2, L4 + 0.3);
          const hiBot = 1 - seg(t, L3 - 0.2, L3 + 0.3) + seg(t, L4 + 2.6, L4 + 3.0);
          drawCleanroomSection(ctx, BX, BY, BW, BH, t, { hi: [clamp(hiTop), clamp(hiMid), clamp(hiBot)], air: seg(t, L3, L3 + 0.8) * 0.8 });
        }
        // 外壁(左から右へワイプして消える)
        if (cut < 1) { ctx.save(); ctx.beginPath(); ctx.rect(BX + BW * cut - 2, BY - 200, BW * (1 - cut) + 4, BH + 200); ctx.clip(); exterior(ctx, t, day, 1); ctx.restore(); line(ctx, BX + BW * cut, BY, BX + BW * cut, GY, hexA(C.cyan, cut > 0 ? 0.9 : 0), 4); }
        withAlpha(ctx, cut, () => { ctx.save(); ctx.beginPath(); ctx.rect(BX, BY - 200, BW * cut, 200); ctx.clip(); exterior(ctx, t, day, 0); ctx.restore(); });
        // 手前: 木・街灯・車
        for (let i = 0; i < 16; i++) { const x = 60 + i * 124 + rnd(i, 7) * 30, hh = 44 + rnd(i, 8) * 26; if (x > BX - 30 && x < BX + BW + 30 && (i % 3 || cut > 0)) continue; ctx.fillStyle = mix('#0d2a2c', '#2f8a55'); circ(ctx, x, GY - hh, 26, ctx.fillStyle); ctx.fillRect(x - 4, GY - hh, 8, hh); }
        for (let k = 0; k < 3; k++) { const x = ((t * (70 + k * 30) + k * 700) % (W + 400)) - 200, dir = k % 2 ? -1 : 1, xx = dir > 0 ? x : W - x; box(ctx, xx - 26, GY + 18, 52, 20, 7, ['#ff6f9f', '#ffc64a', '#e8f1fb'][k]); circ(ctx, xx - 14, GY + 40, 6, '#0a1220'); circ(ctx, xx + 14, GY + 40, 6, '#0a1220'); glow(ctx, xx + dir * 30, GY + 28, 30, '#fff2a8', 1 - day); }
      });
      // ---- 画面座標の注記 ----
      // サッカー場との比較
      const pa = Math.min(seg(t, L0 + 2.2, L0 + 2.6), 1 - seg(t, L1 - 0.1, L1 + 0.4));
      if (pa > 0) withAlpha(ctx, pa, () => {
        for (let i = 0; i < 5; i++) pitch(ctx, BX + 18 + i * 276, 838, 260, 78, seg(t, L0 + 2.4 + i * 0.22, L0 + 2.9 + i * 0.22));
        pill(ctx, 'サッカー場がいくつも入る大きさ', 960, 410, { p: seg(t, L0 + 3.0, L0 + 3.5), size: 38, bg: C.amber });
        line(ctx, BX, 440, BX + BW * E.out3(seg(t, L0 + 2.6, L0 + 3.6)), 440, C.amber, 4);
      });
      // 24時間365日
      const ca = Math.min(seg(t, L1, L1 + 0.4), 1 - seg(t, L2 - 0.4, L2));
      if (ca > 0) withAlpha(ctx, ca, () => {
        const cx = 960, cyy = 250;
        box(ctx, cx - 360, cyy - 80, 720, 160, 40, 'rgba(6,18,34,0.9)', hexA(C.cyan, 0.7), 3);
        circ(ctx, cx - 270, cyy, 56, '#0d2a48', C.cyan, 5);
        for (let k = 0; k < 12; k++) { const a = k * TAU / 12; line(ctx, cx - 270 + Math.cos(a) * 44, cyy + Math.sin(a) * 44, cx - 270 + Math.cos(a) * 50, cyy + Math.sin(a) * 50, C.dim, 3); }
        const ha = d * TAU * 2 - Math.PI / 2, ma = d * TAU * 24 - Math.PI / 2;
        line(ctx, cx - 270, cyy, cx - 270 + Math.cos(ha) * 26, cyy + Math.sin(ha) * 26, C.ink, 6);
        line(ctx, cx - 270, cyy, cx - 270 + Math.cos(ma) * 40, cyy + Math.sin(ma) * 40, C.amber, 4);
        txt(ctx, '24時間', cx - 180, cyy - 2, { size: 60, w: 900, align: 'left', color: C.ink });
        txt(ctx, '×', cx + 40, cyy, { size: 44, w: 800, color: C.dim });
        txt(ctx, Math.max(1, Math.round(365 * E.out3(seg(t, L1 + 1.6, L1 + 3.6)))) + '日', cx + 330, cyy - 2, { size: 60, w: 900, align: 'right', color: C.amber });
      });
      // 3 層のラベル
      if (cut > 0.5) {
        const hp = BH * 0.18, hc = BH * 0.5, hf = BH * 0.035;
        const rows = [
          ['天井裏', '空気をきれいにするフィルター', BY + hp / 2, C.cyan, seg(t, L2 + 1.0, L2 + 1.5), L4],
          ['クリーンルーム', 'チップを作る場所', BY + hp + hc / 2, C.amber, seg(t, L2 + 1.4, L2 + 1.9), L3],
          ['床下', 'ポンプ・配管などの設備', BY + hp + hc + hf + (BH - hp - hc - hf) / 2, C.teal, seg(t, L2 + 1.8, L2 + 2.3), L4 + 2.7],
        ];
        rows.forEach(([name, sub, wy, col, p, hiT], i) => {
          if (p <= 0) return;
          const y = Y(wy), big = seg(t, hiT - 0.1, hiT + 0.4);
          withAlpha(ctx, p, () => {
            box(ctx, 96, y - 34, 78, 68, 18, col); txt(ctx, String(i + 1), 135, y + 2, { size: 44, w: 900, color: '#04121f' });
            const wname = tw(ctx, name, 40, 900);
            box(ctx, 186, y - 34, wname + 44 + big * (tw(ctx, sub, 30, 700) + 30), 68, 18, 'rgba(4,14,28,0.88)', col, 2.5);
            txt(ctx, name, 208, y + 2, { size: 40, w: 900, align: 'left', color: col });
            txt(ctx, sub, 208 + wname + 24, y + 3, { size: 30, w: 700, align: 'left', a: seg(big, 0.5, 1) });
          });
        });
      }
    },
  };
})();
