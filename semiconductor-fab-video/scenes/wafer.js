// 04 シリコンウェハー: 円盤 → 石からインゴットへ → スライスと研磨 → 直径30cmと数百個のチップ
(function () {
  function rocks(ctx, x, y, p, t) {
    for (let i = 0; i < 9; i++) {
      const q = seg(p, i * 0.08, i * 0.08 + 0.4); if (q <= 0) continue;
      const rx = x + (rnd(i, 1) - 0.5) * 260, ry = y - (i < 4 ? 0 : i < 7 ? 55 : 105) - (1 - E.out3(q)) * -40, r = 36 + rnd(i, 2) * 26;
      ctx.save(); ctx.translate(rx, ry + (1 - E.back(q)) * 60); ctx.globalAlpha *= q; ctx.beginPath();
      for (let k = 0; k < 7; k++) { const an = k / 7 * TAU, rr_ = r * (0.75 + 0.3 * rnd(i * 7 + k, 3)); k ? ctx.lineTo(Math.cos(an) * rr_, Math.sin(an) * rr_ * 0.8) : ctx.moveTo(Math.cos(an) * rr_, Math.sin(an) * rr_ * 0.8); }
      ctx.closePath(); ctx.fillStyle = lg(ctx, -r, -r, r, r, ['#b9b3a6', '#77715f']); ctx.fill(); ctx.strokeStyle = '#d9d3c4'; ctx.lineWidth = 2; ctx.stroke(); ctx.restore();
    }
  }
  function polysilicon(ctx, x, y, p, t) {
    for (let i = 0; i < 7; i++) {
      const q = seg(p, i * 0.06, i * 0.06 + 0.4); if (q <= 0) continue;
      const rx = x + (rnd(i, 11) - 0.5) * 220, ry = y - (i < 4 ? 0 : 60), r = 34 + rnd(i, 12) * 20;
      ctx.save(); ctx.translate(rx, ry); ctx.scale(E.back(q), E.back(q)); ctx.beginPath();
      for (let k = 0; k < 6; k++) { const an = k / 6 * TAU + i, rr_ = r * (0.8 + 0.25 * rnd(i * 5 + k, 13)); k ? ctx.lineTo(Math.cos(an) * rr_, Math.sin(an) * rr_ * 0.85) : ctx.moveTo(Math.cos(an) * rr_, Math.sin(an) * rr_ * 0.85); }
      ctx.closePath(); ctx.fillStyle = lg(ctx, -r, -r, r, r, ['#f2f7fc', '#8fa3ba', '#dfe9f3', '#6b7f98']); ctx.fill(); ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 2; ctx.stroke(); ctx.restore();
      const tw_ = Math.sin(t * 5 + i * 2); if (tw_ > 0.6) glow(ctx, rx + 10, ry - 14, 40, '#ffffff', (tw_ - 0.6) * 2.5 * q);
    }
  }
  // 引き上げ中の結晶(るつぼ + インゴット)。grow: 0..1
  function puller(ctx, x, y, grow, t) {
    const len = 30 + grow * 330, iw = 120;
    glow(ctx, x, y, 260, C.orange, 0.7);
    line(ctx, x, y - len - 220, x, y - len - 40, '#cfe2f7', 4);
    ctx.fillStyle = '#9fb1c7'; ctx.fillRect(x - 70, y - len - 236, 140, 18);
    // インゴット
    ctx.fillStyle = lg(ctx, x - iw / 2, 0, x + iw / 2, 0, ['#5f7088', '#dbe6f2', '#9aaac0', '#4f6078']);
    ctx.beginPath(); ctx.moveTo(x - 6, y - len - 40); ctx.lineTo(x + 6, y - len - 40); ctx.lineTo(x + iw / 2, y - len + 20); ctx.lineTo(x + iw / 2, y + 6); ctx.lineTo(x - iw / 2, y + 6); ctx.lineTo(x - iw / 2, y - len + 20); ctx.closePath(); ctx.fill();
    ctx.save(); ctx.beginPath(); ctx.rect(x - iw / 2, y - len + 20, iw, len); ctx.clip(); ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 3;
    for (let k = -2; k < 14; k++) { const yy = y - k * 34 + ((t * 30) % 34); ctx.beginPath(); ctx.moveTo(x - iw / 2, yy); ctx.quadraticCurveTo(x, yy + 14, x + iw / 2, yy); ctx.stroke(); }
    ctx.restore();
    // るつぼ
    ctx.fillStyle = lg(ctx, 0, y - 10, 0, y + 90, ['#ffd27a', '#ff8a2a', '#d24a10']); ctx.beginPath(); ctx.moveTo(x - 150, y); ctx.lineTo(x + 150, y); ctx.quadraticCurveTo(x + 150, y + 100, x, y + 100); ctx.quadraticCurveTo(x - 150, y + 100, x - 150, y); ctx.fill();
    ell(ctx, x, y, 150, 16, '#ffe2a0');
    ctx.strokeStyle = '#cfd9e6'; ctx.lineWidth = 14; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(x - 164, y - 30); ctx.lineTo(x - 164, y + 20); ctx.quadraticCurveTo(x - 164, y + 118, x, y + 118); ctx.quadraticCurveTo(x + 164, y + 118, x + 164, y + 20); ctx.lineTo(x + 164, y - 30); ctx.stroke();
    // 回転の矢印
    ctx.save(); ctx.strokeStyle = hexA(C.cyan, 0.9); ctx.lineWidth = 4; ctx.beginPath(); ctx.ellipse(x, y - len - 70, 60, 14, 0, 0.4 + t * 2, 0.4 + t * 2 + 4.6); ctx.stroke(); ctx.restore();
    arrow(ctx, x + 110, y - len / 2 + 30, x + 110, y - len / 2 - 50, { color: C.cyan, lw: 6, head: 18 });
  }
  function ingotH(ctx, x, y, len, r) {
    ctx.fillStyle = lg(ctx, 0, y - r, 0, y + r, ['#5f7088', '#e3edf7', '#9aaac0', '#4f6078']);
    ctx.beginPath(); ctx.moveTo(x - 70, y); ctx.lineTo(x, y - r); ctx.lineTo(x + len, y - r); ctx.lineTo(x + len, y + r); ctx.lineTo(x, y + r); ctx.closePath(); ctx.fill();
    ell(ctx, x + len, y, r * 0.3, r, '#c5d3e3', '#eef4fa', 2);
  }
  SCENES.wafer = {
    chapter: ['04', 'シリコンウェハー'],
    draw(ctx, T) {
      const t = T.t, L0 = T.L(0), L1 = T.L(1), L2 = T.L(2), L3 = T.L(3);
      backdrop(ctx, T.g);
      // ---------- A: 円盤 ----------
      const aA = 1 - seg(t, L1 - 0.4, L1 + 0.1);
      if (aA > 0) withAlpha(ctx, aA, () => {
        const p = E.out3(seg(t, 0.2, 1.4)), cy = 470 + Math.sin(t * 1.2) * 12;
        glow(ctx, 960, cy, 560, C.cyan, 0.45);
        ell(ctx, 960, cy + 150 + 80, 300 * p, 30, 'rgba(0,0,0,0.35)');
        at(ctx, 960, cy, p, () => { ell(ctx, 0, 14, 380, 380 * 0.42, '#4c5d76'); drawWafer(ctx, 0, 0, 380, { ry: 0.42, rot: t * 0.5, t: t * 2, sheen: 1.6 }); });
        pill(ctx, 'シリコンウェハー', 960, 760, { p: seg(t, L0 + 1.0, L0 + 1.5), size: 50, bg: C.cyan });
        callout(ctx, 'チップの材料になる円盤', 1220, cy - 60, 1380, cy - 200, seg(t, L0 + 2.2, L0 + 3.0), { size: 34 });
      });
      // ---------- B: 石 → 高純度 → 結晶 ----------
      const aB = Math.min(seg(t, L1 - 0.2, L1 + 0.4), 1 - seg(t, L2 - 0.4, L2 + 0.1));
      if (aB > 0) withAlpha(ctx, aB, () => {
        const p1 = seg(t, L1, L1 + 1.2), p2 = seg(t, L1 + 1.7, L1 + 2.8), p3 = seg(t, L1 + 3.2, L1 + 3.8);
        rocks(ctx, 340, 640, p1, t);
        pill(ctx, '① 石や砂(ケイ石)', 340, 780, { p: seg(t, L1 + 0.3, L1 + 0.8), size: 34, bg: '#b9b3a6' });
        arrow(ctx, 540, 600, 700, 600, { color: C.amber, lw: 10, head: 30, p: seg(t, L1 + 1.4, L1 + 1.9) });
        if (p2 > 0) {
          polysilicon(ctx, 900, 640, p2, t);
          pill(ctx, '② ケイ素を取り出して純粋に', 900, 780, { p: seg(t, L1 + 1.9, L1 + 2.4), size: 34, bg: C.teal });
          const nines = Math.round(2 + 9 * E.out3(seg(t, L1 + 2.0, L1 + 3.2)));
          const s = '99.' + '9'.repeat(Math.max(0, nines - 2)) + '%';
          box(ctx, 900 - 250, 380, 500, 110, 22, 'rgba(6,18,34,0.92)', hexA(C.teal, 0.8), 3);
          txt(ctx, '純度', 900 - 220, 436, { size: 30, w: 800, color: C.dim, align: 'left' });
          txt(ctx, s, 900 + 226, 437, { size: 44, w: 900, color: C.teal, align: 'right' });
        }
        arrow(ctx, 1100, 600, 1260, 600, { color: C.amber, lw: 10, head: 30, p: seg(t, L1 + 3.0, L1 + 3.5) });
        if (p3 > 0) withAlpha(ctx, p3, () => {
          puller(ctx, 1520, 640, E.io2(seg(t, L1 + 3.4, L2 - 0.3)), t);
          pill(ctx, '③ 結晶の柱に育てる', 1520, 800, { p: seg(t, L1 + 3.6, L1 + 4.1), size: 34, bg: C.cyan });
        });
      });
      // ---------- C: スライスと研磨 ----------
      const aC = Math.min(seg(t, L2 - 0.2, L2 + 0.4), 1 - seg(t, L3 - 0.4, L3 + 0.1));
      if (aC > 0) withAlpha(ctx, aC, () => {
        const cy = 480, r = 170, cut = seg(t, L2 + 0.2, L2 + 1.7), n = 7;
        const k = Math.floor(cut * n), bodyLen = 620 - k * 34;
        ingotH(ctx, 260, cy, bodyLen, r);
        // 切り出された薄い板
        for (let i = 0; i < k; i++) { const q = E.out3(seg(cut * n - i, 0, 1.2)); const x = 260 + 620 - i * 34 + q * (120 + (k - i) * 36); ell(ctx, x, cy, r * 0.3, r, lg(ctx, x - 40, cy - r, x + 40, cy + r, ['#eef4fa', '#9aaac0']), '#ffffff', 2); }
        // ワイヤー(切断位置)
        if (cut > 0 && cut < 1) { const wx = 260 + bodyLen, sp = (cut * n) % 1; line(ctx, wx, cy - r - 80, wx, cy + r + 80, C.amber, 5); glow(ctx, wx, cy - r + sp * r * 2, 60, C.amber, 1); for (let j = 0; j < 6; j++) circ(ctx, wx + (rnd(j, 5) - 0.5) * 50, cy - r + sp * r * 2 + rnd(j, 6) * 40, 3, hexA('#ffe7a8', 0.9)); }
        pill(ctx, 'うすくスライス', 560, 760, { p: seg(t, L2 + 0.3, L2 + 0.8), size: 40, bg: C.amber });
        // 研磨
        const pp = seg(t, L2 + 1.5, L2 + 2.1);
        if (pp > 0) {
          const wx = 1480, wr = 220;
          at(ctx, wx, cy, E.back(pp), () => drawWafer(ctx, 0, 0, wr, { t: t * 3, sheen: 0.6 + 1.6 * seg(t, L2 + 2.0, L2 + 3.0) }));
          const sw = seg(t, L2 + 2.0, L2 + 3.1);
          if (sw > 0 && sw < 1) { ctx.save(); ctx.beginPath(); ctx.arc(wx, cy, wr, 0, TAU); ctx.clip(); ctx.globalCompositeOperation = 'lighter'; const sxp = wx - wr * 1.6 + sw * wr * 3.2; ctx.fillStyle = lg(ctx, sxp - 90, 0, sxp + 90, 0, ['rgba(255,255,255,0)', 'rgba(255,255,255,0.85)', 'rgba(255,255,255,0)']); ctx.transform(1, 0, -0.4, 1, 0, 0); ctx.fillRect(sxp - 90 + cy * 0.4, cy - wr, 180, wr * 2); ctx.restore(); }
          for (let i = 0; i < 5; i++) { const q = seg(t, L2 + 2.3 + i * 0.12, L2 + 2.9 + i * 0.12); if (q > 0 && q < 1) { const sx_ = wx + (rnd(i, 21) - 0.5) * 340, sy_ = cy + (rnd(i, 22) - 0.5) * 340, ss = 30 * Math.sin(q * Math.PI); line(ctx, sx_ - ss, sy_, sx_ + ss, sy_, '#ffffff', 4); line(ctx, sx_, sy_ - ss, sx_, sy_ + ss, '#ffffff', 4); } }
          pill(ctx, '鏡のようにピカピカに', wx, 760, { p: seg(t, L2 + 1.9, L2 + 2.4), size: 40, bg: C.cyan });
        }
      });
      // ---------- D: 直径30cm・数百個 ----------
      const aD = seg(t, L3 - 0.2, L3 + 0.4);
      if (aD > 0) withAlpha(ctx, aD, () => {
        const wx = 720, wy = 500, r = 330, dp = seg(t, L3 + 2.0, L3 + 4.2);
        glow(ctx, wx, wy, 520, C.cyan, 0.4);
        drawWafer(ctx, wx, wy, r, { t: t * 2, dies: dp, n: 15, sheen: 1 });
        // 寸法線
        const mp = E.out3(seg(t, L3 + 0.1, L3 + 0.8)), my = wy - r - 46;
        line(ctx, wx - r * mp, my, wx + r * mp, my, C.amber, 4); line(ctx, wx - r * mp, my - 16, wx - r * mp, my + 30, C.amber, 4); line(ctx, wx + r * mp, my - 16, wx + r * mp, my + 30, C.amber, 4);
        pill(ctx, '直径 30cm', wx, my, { p: seg(t, L3 + 0.3, L3 + 0.8), size: 40, bg: C.amber });
        const bx = 1180;
        panel(ctx, bx, 300, 600, 400, { a: seg(t, L3 + 1.6, L3 + 2.1) });
        withAlpha(ctx, seg(t, L3 + 1.7, L3 + 2.2), () => {
          txt(ctx, '1枚のウェハーから', bx + 300, 372, { size: 40, w: 800 });
          drawChip(ctx, bx + 110, 520, 110, { t });
          txt(ctx, '×', bx + 222, 522, { size: 60, w: 800, color: C.dim });
          txt(ctx, dp < 1 ? String(Math.round(dp * 580)) : '数百個', bx + 420, 522, { size: 110, w: 900, color: C.amber, glowC: dp >= 1 ? C.amber : null });
          txt(ctx, 'のチップが生まれる', bx + 300, 640, { size: 40, w: 800 });
        });
      });
    },
  };
})();
