// 06 回路をつくる(つづき): 何十回もくり返して層を積み重ねる → 工程数と期間
(function () {
  const X0 = 130, XW = 800, BASE = 780;
  const HS = [34, 34, 36, 40, 42, 46, 50, 56, 62, 70], NS = [20, 20, 16, 14, 11, 10, 7, 6, 4, 3];
  function tower(ctx, t, tr, layers) {
    // シリコンとトランジスタ
    ctx.fillStyle = lg(ctx, 0, BASE, 0, BASE + 86, ['#93a7be', '#5d6f88']); ctx.fillRect(X0, BASE, XW, 86);
    const n = 10, pw = XW / n;
    for (let i = 0; i < n; i++) {
      const p = seg(tr, i * 0.07, i * 0.07 + 0.35); if (p <= 0) continue; const x = X0 + i * pw;
      ctx.save(); ctx.globalAlpha *= p;
      box(ctx, x + pw * 0.08, BASE - 4, pw * 0.3, 34, 8, C.dope); box(ctx, x + pw * 0.62, BASE - 4, pw * 0.3, 34, 8, C.dope);
      ctx.fillStyle = '#eaf4ff'; ctx.fillRect(x + pw * 0.36, BASE - 6, pw * 0.28, 6);
      ctx.fillStyle = lg(ctx, 0, BASE - 34, 0, BASE - 6, ['#ffc163', '#e08f2a']); ctx.fillRect(x + pw * 0.38, BASE - 6 - 28 * E.back(p), pw * 0.24, 28 * E.back(p));
      ctx.restore();
    }
    ctx.fillStyle = hexA('#16304f', tr); ctx.fillRect(X0, BASE - 44, XW, 44 - 0);
    ctx.globalCompositeOperation = 'destination-over'; ctx.globalCompositeOperation = 'source-over';
    for (let i = 0; i < n; i++) { const p = seg(tr, i * 0.07, i * 0.07 + 0.35); if (p <= 0) continue; const x = X0 + i * pw; ctx.fillStyle = hexA('#ffc163', p); ctx.fillRect(x + pw * 0.38, BASE - 34, pw * 0.24, 28); ctx.fillStyle = hexA('#eaf4ff', p); ctx.fillRect(x + pw * 0.36, BASE - 6, pw * 0.28, 6); }
    // 配線の層
    let y = BASE - 44;
    HS.forEach((h, i) => {
      const p = clamp(layers - i); if (p <= 0) { y -= h; return; }
      const q = E.out3(p), yy = y - h - (1 - q) * 70;
      ctx.save(); ctx.globalAlpha *= clamp(p * 2);
      ctx.fillStyle = i % 2 ? '#14304f' : '#193a5e'; ctx.fillRect(X0, yy, XW, h);
      const m = NS[i], pitch = XW / m;
      for (let k = 0; k < m; k++) {
        const mx = X0 + k * pitch + pitch * 0.22, mw = pitch * 0.56;
        ctx.fillStyle = lg(ctx, 0, yy, 0, yy + h * 0.55, ['#ffd79a', '#cf8232']); ctx.fillRect(mx, yy + h * 0.08, mw, h * 0.5);
        if ((k + i) % 2 === 0) ctx.fillRect(mx + mw * 0.3, yy + h * 0.55, Math.min(mw * 0.4, 14), h * 0.45);
      }
      if (p < 1) { ctx.fillStyle = hexA('#ffffff', 0.8 * (1 - p)); ctx.fillRect(X0, yy, XW, h); }
      ctx.restore(); y -= h;
    });
    ctx.strokeStyle = 'rgba(255,255,255,0.45)'; ctx.lineWidth = 2; ctx.strokeRect(X0, y, XW, BASE + 86 - y);
    return y;
  }
  SCENES.repeat = {
    chapter: ['06', '回路をつくる'],
    draw(ctx, T) {
      const t = T.t, L0 = T.L(0), L1 = T.L(1);
      backdrop(ctx, T.g);
      const tr = seg(t, 0.3, L0 + 1.4), layers = 10 * seg(t, L0 + 1.8, L1 + 1.6);
      panel(ctx, 70, 160, 920, 730, { title: 'チップの断面(イメージ)' });
      const top = tower(ctx, t, tr, layers);
      callout(ctx, 'トランジスタ', X0 + XW * 0.35, BASE - 20, X0 + XW * 0.35 + 50, BASE + 50, Math.min(seg(t, L0 + 2.4, L0 + 3.0), 1), { size: 26, color: C.amber, box: 1 });
      if (layers > 1) { const bx = X0 + XW + 22, y1 = BASE - 46; line(ctx, bx, y1, bx, top + 2, C.metal, 4); line(ctx, bx - 10, y1, bx, y1, C.metal, 4); line(ctx, bx - 10, top + 2, bx, top + 2, C.metal, 4); }
      pill(ctx, `配線の層  ${Math.min(10, Math.ceil(layers))}層め`, X0 + XW / 2, 212, { p: seg(t, L0 + 3.4, L0 + 3.9), size: 28, bg: C.metal });
      // 右側: くり返し
      const rx = 1060, rw = 790;
      panel(ctx, rx, 160, rw, 310, { a: seg(t, 0.3, 0.8) });
      withAlpha(ctx, seg(t, 0.4, 0.9), () => {
        const cx = rx + 170, cy = 320, R = 100, run = t * 3.2;
        ctx.strokeStyle = hexA(C.cyan, 0.3); ctx.lineWidth = 5; ctx.beginPath(); ctx.arc(cx, cy, R, 0, TAU); ctx.stroke();
        STEPS.forEach(([, , col], i) => { const a = -Math.PI / 2 + i * TAU / 6, hot = Math.pow(Math.max(0, Math.cos(run - a)), 10); glow(ctx, cx + Math.cos(a) * R, cy + Math.sin(a) * R, 50, col, hot); circ(ctx, cx + Math.cos(a) * R, cy + Math.sin(a) * R, 19 + hot * 6, col); txt(ctx, String(i + 1), cx + Math.cos(a) * R, cy + Math.sin(a) * R + 2, { size: 22, w: 900, color: '#04121f' }); });
        ctx.save(); ctx.translate(cx, cy); ctx.rotate(run); ctx.strokeStyle = C.ink; ctx.lineWidth = 7; ctx.lineCap = 'round'; ctx.beginPath(); ctx.arc(0, 0, 42, 0.5, TAU - 0.9); ctx.stroke(); arrow(ctx, 30, -29, 38, -18, { color: C.ink, lw: 0.1, head: 24 }); ctx.restore();
        const cnt = Math.round(1 + 49 * E.io2(seg(t, L0 + 0.2, L1 + 1.4)));
        txt(ctx, '6つの工程を', rx + 330, 262, { size: 34, w: 800, align: 'left' });
        txt(ctx, String(cnt), rx + 560, 356, { size: 130, w: 900, color: C.amber, align: 'right', glowC: hexA(C.amber, 0.5) });
        txt(ctx, '回…', rx + 574, 380, { size: 50, w: 900, align: 'left' });
        txt(ctx, '何十回もくり返す', rx + 330, 432, { size: 30, w: 700, color: C.dim, align: 'left' });
      });
      // 工程数と期間
      const c2 = seg(t, L1 - 0.2, L1 + 0.4), c3 = seg(t, L1 + 2.9, L1 + 3.5);
      panel(ctx, rx, 510, rw / 2 - 15, 380, { a: c2, stroke: hexA(C.cyan, 0.5) });
      withAlpha(ctx, c2, () => {
        const mx = rx + (rw / 2 - 15) / 2, n = Math.round(1000 * E.out3(seg(t, L1 + 0.4, L1 + 2.6)));
        txt(ctx, '工程の数', mx, 570, { size: 36, w: 800 });
        txt(ctx, n >= 1000 ? '1000' : String(n), mx - 10, 690, { size: 120, w: 900, color: C.cyan, glowC: n >= 1000 ? C.cyan : null });
        txt(ctx, '以上', mx + 150, 760, { size: 40, w: 900, color: C.cyan, a: seg(t, L1 + 2.5, L1 + 2.8), align: 'right' });
        txt(ctx, '(数百〜千以上)', mx, 838, { size: 30, w: 700, color: C.dim });
      });
      panel(ctx, rx + rw / 2 + 15, 510, rw / 2 - 15, 380, { a: c3, stroke: hexA(C.amber, 0.6) });
      withAlpha(ctx, c3, () => {
        const x0 = rx + rw / 2 + 15, mx = x0 + (rw / 2 - 15) / 2;
        txt(ctx, '完成までの期間', mx, 570, { size: 36, w: 800 });
        for (let i = 0; i < 3; i++) {
          const q = seg(t, L1 + 3.4 + i * 0.6, L1 + 3.9 + i * 0.6), cx = mx - 112 + i * 112;
          at(ctx, cx, 690, 0.6 + 0.4 * E.back(q), () => { ctx.globalAlpha *= 0.25 + 0.75 * q; box(ctx, -46, -52, 92, 104, 12, '#f4f8fc'); box(ctx, -46, -52, 92, 30, 12, C.red); ctx.fillStyle = C.red; ctx.fillRect(-46, -36, 92, 14); txt(ctx, String(i + 1), 0, 16, { size: 56, w: 900, color: '#1a2c44' }); });
        }
        txt(ctx, '約3か月', mx, 818, { size: 76, w: 900, color: C.amber, a: seg(t, L1 + 4.8, L1 + 5.3), glowC: C.amber });
      });
    },
  };
})();
