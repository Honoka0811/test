// 03 クリーンルーム: チリが大敵 → 髪の毛との比較 → 気流 → 手術室との比較 → クリーンスーツとエアシャワー
(function () {
  function dustBlob(ctx, x, y, r, rot = 0, a = 1) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.globalAlpha *= a;
    ctx.beginPath();
    for (let i = 0; i <= 14; i++) { const an = i / 14 * TAU, rr_ = r * (0.72 + 0.36 * rnd(i % 14, 77)); i ? ctx.lineTo(Math.cos(an) * rr_, Math.sin(an) * rr_) : ctx.moveTo(Math.cos(an) * rr_, Math.sin(an) * rr_); }
    ctx.closePath(); ctx.fillStyle = rg(ctx, -r * 0.3, -r * 0.3, 0, r * 1.2, ['#e9b06c', '#b06a2c', '#7a4315']); ctx.fill();
    ctx.strokeStyle = '#f6d3a0'; ctx.lineWidth = Math.max(1.5, r * 0.04); ctx.stroke();
    for (let i = 0; i < 6; i++) circ(ctx, (rnd(i, 81) - 0.5) * r, (rnd(i, 82) - 0.5) * r, r * 0.07, 'rgba(70,35,10,0.5)');
    ctx.restore();
  }
  function hair(ctx, a) {
    ctx.save(); ctx.globalAlpha *= a; ctx.translate(420, 520); ctx.rotate(-0.42);
    const th = 230, len = 1500;
    ctx.fillStyle = lg(ctx, 0, -th / 2, 0, th / 2, ['#3a2416', '#8a5a36', '#b98352', '#6e4526', '#2c1a10']); ctx.fillRect(-len / 2, -th / 2, len, th);
    ctx.strokeStyle = 'rgba(30,15,6,0.5)'; ctx.lineWidth = 3;
    for (let i = 0; i < 26; i++) { const x = -len / 2 + i * 60 + rnd(i, 5) * 20; ctx.beginPath(); ctx.moveTo(x, -th / 2); ctx.quadraticCurveTo(x + 46, 0, x + 6, th / 2); ctx.stroke(); }
    ctx.restore();
  }
  function ductArrow(ctx, x, y0, y1, t, a) {
    ctx.save(); ctx.globalAlpha *= a;
    box(ctx, x - 34, y0, 68, y1 - y0, 14, 'rgba(18,44,76,0.9)', hexA(C.cyan, 0.5), 2);
    for (let k = 0; k < 5; k++) { const ph = (t * 0.5 + k / 5) % 1, y = y1 - 30 - ph * (y1 - y0 - 60); ctx.globalAlpha = a * Math.sin(ph * Math.PI); arrow(ctx, x, y + 26, x, y - 14, { color: '#7fd0ff', lw: 5, head: 14 }); }
    ctx.restore();
  }
  SCENES.clean = {
    chapter: ['03', 'クリーンルーム'],
    draw(ctx, T) {
      const t = T.t, L0 = T.L(0), L1 = T.L(1), L2 = T.L(2), L3 = T.L(3), L4 = T.L(4);
      backdrop(ctx, T.g);
      // ---------- A1: チリ ----------
      const aA1 = 1 - seg(t, L1 - 0.3, L1 + 0.2);
      if (aA1 > 0) withAlpha(ctx, aA1, () => {
        for (let i = 0; i < 40; i++) { const x = (rnd(i, 1) * W + t * (10 + rnd(i, 2) * 30)) % W, y = (rnd(i, 3) * 860 + Math.sin(t + i) * 30 + t * 12) % 860; dustBlob(ctx, x, y, 5 + rnd(i, 4) * 12, t * 0.4 + i, 0.5); }
        const p = seg(t, L0, L0 + 0.8), bx = 960 + Math.sin(t * 0.8) * 40, by = 450 + Math.cos(t * 0.6) * 24;
        glow(ctx, bx, by, 420, C.amber, 0.5 * p);
        dustBlob(ctx, bx, by, 150 * E.back(p), t * 0.25, p);
        pill(ctx, '半導体の大敵 = チリ', 960, 770, { p: seg(t, L0 + 1.0, L0 + 1.5), size: 46, bg: C.amber });
        callout(ctx, '目に見えない小さなチリ', bx + 110, by - 80, bx + 260, by - 210, seg(t, L0 + 1.6, L0 + 2.4), { color: C.amber, size: 34 });
      });
      // ---------- A2: 髪の毛と回路の線 ----------
      const aA2 = Math.min(seg(t, L1 - 0.2, L1 + 0.4), 1 - seg(t, L2 - 0.4, L2 + 0.1));
      if (aA2 > 0) withAlpha(ctx, aA2, () => {
        ctx.save(); ctx.beginPath(); ctx.rect(0, 100, 900, 800); ctx.clip(); hair(ctx, seg(t, L1, L1 + 0.5)); ctx.restore();
        pill(ctx, '髪の毛(太さ 約0.08ミリ)', 360, 800, { p: seg(t, L1 + 0.4, L1 + 0.9), size: 36, bg: '#b98352', fg: '#1a0d05' });
        const zx = 1370, zy = 480, zr = 300, zp = seg(t, L1 + 0.9, L1 + 1.6);
        if (zp > 0) {
          const land = seg(t, L1 + 4.1, L1 + 4.9), hit = seg(t, L1 + 4.9, L1 + 5.3);
          ctx.save(); ctx.beginPath(); ctx.arc(zx, zy, zr * E.out3(zp), 0, TAU); ctx.clip();
          ctx.fillStyle = '#071a30'; ctx.fillRect(zx - zr, zy - zr, zr * 2, zr * 2);
          for (let i = -12; i <= 12; i++) {
            const lx = zx + i * 26, bad = hit > 0 && Math.abs(i) <= 2;
            ctx.fillStyle = bad ? hexA(C.red, 0.6 + 0.4 * Math.sin(t * 20)) : hexA(C.cyan, 0.85); ctx.fillRect(lx - 5, zy - zr, 10, zr * 2);
            if (!bad) { const ph = (t * 0.7 + rnd(i + 20, 9)) % 1; ctx.fillStyle = '#eaffff'; ctx.fillRect(lx - 5, zy - zr + ph * zr * 2, 10, 26); }
          }
          if (land > 0) { const yy = lerp(zy - zr - 120, zy + 10, E.out3(land)); dustBlob(ctx, zx + 6, yy, 74, land * 1.4); if (hit > 0 && hit < 1) glow(ctx, zx, zy, 300 * hit, C.red, 1 - hit); }
          ctx.restore();
          circ(ctx, zx, zy, zr * E.out3(zp), null, C.cyan, 6);
          pill(ctx, '回路の線(拡大)', zx, zy - zr - 44, { p: seg(t, L1 + 1.3, L1 + 1.8), size: 32, bg: 'rgba(8,24,44,0.95)', fg: C.cyan, outline: C.cyan });
          const sp = seg(t, L1 + 1.6, L1 + 2.2);
          arrow(ctx, 760, 470, 1040, 470, { color: C.amber, lw: 8, head: 26, p: sp });
          txt(ctx, '髪の毛の', 900, 350, { size: 38, w: 800, a: sp, stroke: 'rgba(4,11,23,0.8)' });
          txt(ctx, '数千分の1', 900, 410, { size: 60, w: 900, color: C.amber, a: sp, glowC: C.amber, stroke: 'rgba(4,11,23,0.8)' });
          if (hit > 0) {
            callout(ctx, 'チリ', zx + 50, zy - 30, zx + 150, zy - 190, seg(t, L1 + 4.9, L1 + 5.5), { color: C.amber, size: 34 });
            at(ctx, zx + 60, zy + 250, E.back(seg(t, L1 + 5.2, L1 + 5.7)), () => {
              ctx.globalAlpha *= seg(t, L1 + 5.2, L1 + 5.4);
              box(ctx, -170, -52, 340, 104, 16, 'rgba(40,6,10,0.92)', C.red, 6); txt(ctx, '✕ 不良品', 0, 4, { size: 62, w: 900, color: C.red });
            }, -0.08);
          }
        }
      });
      // ---------- B: 気流 ----------
      const aB = Math.min(seg(t, L2 - 0.3, L2 + 0.4), 1 - seg(t, L4 - 0.4, L4 + 0.1));
      if (aB > 0) withAlpha(ctx, aB, () => {
        const sx = 300, sy = 140, sw = 1320, sh = 700;
        const air = seg(t, L2 + 0.6, L2 + 1.6);
        ductArrow(ctx, 220, sy + 30, sy + sh - 30, t, air); ductArrow(ctx, 1700, sy + 30, sy + sh - 30, t, air);
        const g = drawCleanroomSection(ctx, sx, sy, sw, sh, t, { air, dust: seg(t, L2 + 0.2, L2 + 1), oht: 1 });
        // 作業者
        drawWorker(ctx, sx + 430 + Math.sin(t * 0.6) * 40, g.yf, 0.9, { walk: t * 4 }); drawWorker(ctx, sx + 1040, g.yf, 0.9, {});
        pill(ctx, 'フィルターを通したきれいな空気', 960, g.yc + 54, { p: seg(t, L2 + 1.4, L2 + 1.9), size: 34, bg: C.cyan });
        for (let i = 0; i < 3; i++) arrow(ctx, 660 + i * 300, g.yc + 110, 660 + i * 300, g.yc + 200 + 10 * Math.sin(t * 4 + i), { color: '#1a7fd0', lw: 12, head: 30, p: seg(t, L2 + 1.6 + i * 0.1, L2 + 2.1 + i * 0.1) });
        pill(ctx, 'チリは床下へ押し流す', 960, g.ys + g.hs * 0.62, { p: seg(t, L2 + 3.6, L2 + 4.1), size: 34, bg: C.amber });
        txt(ctx, '循環', 220, sy + sh + 24, { size: 28, w: 800, color: '#7fd0ff', a: air }); txt(ctx, '循環', 1700, sy + sh + 24, { size: 28, w: 800, color: '#7fd0ff', a: air });
        // 手術室との比較
        const cp = Math.min(seg(t, L3 - 0.1, L3 + 0.5), 1);
        if (cp > 0) withAlpha(ctx, cp, () => {
          ctx.fillStyle = 'rgba(4,11,23,0.6)'; ctx.fillRect(0, 0, W, H);
          const py = 230 + (1 - E.out3(cp)) * 40;
          panel(ctx, 360, py, 1200, 560, { title: '空気中のチリの量(イメージ)', fill: 'rgba(8,22,40,0.96)' });
          [['病院の手術室', 560, 150, C.dim, '#16304f'], ['クリーンルーム', 1100, 2, C.cyan, '#0e3350']].forEach(([name, bx, n, col, bgc], k) => {
            box(ctx, bx, py + 70, 400, 360, 20, bgc, col, 3);
            ctx.save(); rr(ctx, bx, py + 70, 400, 360, 20); ctx.clip();
            for (let i = 0; i < n; i++) { const ph = t * (0.1 + rnd(i, 51) * 0.1) + rnd(i, 52) * 9; const x = bx + 20 + ((rnd(i, 53) * 360 + Math.sin(ph) * 30 + 360) % 360), y = py + 90 + ((rnd(i, 54) * 320 + ph * 40) % 320); circ(ctx, x, y, 3 + rnd(i, 55) * 4, hexA('#e9a45c', 0.9)); }
            ctx.restore();
            txt(ctx, name, bx + 200, py + 478, { size: 40, w: 900, color: k ? C.cyan : C.ink });
          });
          txt(ctx, 'VS', 1030, py + 250, { size: 54, w: 900, color: C.amber });
          pill(ctx, 'はるかにきれい!', 1300, py + 60, { p: seg(t, L3 + 2.4, L3 + 2.9), size: 38, bg: C.amber });
        });
      });
      // ---------- C: クリーンスーツとエアシャワー ----------
      const aC = seg(t, L4 - 0.2, L4 + 0.4);
      if (aC > 0) withAlpha(ctx, aC, () => {
        const fy = 850, W0 = L4;
        ctx.fillStyle = '#12304f'; ctx.fillRect(0, fy, W, 60); line(ctx, 0, fy, W, fy, hexA(C.cyan, 0.5), 3);
        // クリーンルームへの扉
        const dOpen = E.io3(seg(t, W0 + 4.4, W0 + 5.2));
        box(ctx, 1500, 300, 300, 550, 10, '#1a3a5e', '#9fc1e6', 4);
        ctx.fillStyle = lg(ctx, 1520, 0, 1780, 0, ['#f4fbff', '#cfe9fb']); ctx.fillRect(1650 - 130 * dOpen, 320, 260 * dOpen, 530);
        if (dOpen > 0) glow(ctx, 1650, 600, 500 * dOpen, '#bfe6ff', 0.8);
        pill(ctx, 'クリーンルーム', 1650, 250, { p: seg(t, W0 + 0.2, W0 + 0.7), size: 32, bg: C.cyan });
        // エアシャワー室
        const bx0 = 880, bx1 = 1300;
        box(ctx, bx0, 280, bx1 - bx0, 570, 12, 'rgba(22,52,86,0.85)', '#9fc1e6', 4);
        pill(ctx, 'エアシャワー', (bx0 + bx1) / 2, 232, { p: seg(t, W0 + 0.4, W0 + 0.9), size: 32, bg: C.teal });
        const jet = Math.min(seg(t, W0 + 3.0, W0 + 3.3), 1 - seg(t, W0 + 4.5, W0 + 4.8));
        for (let k = 0; k < 5; k++) for (const side of [0, 1]) {
          const ny = 360 + k * 95, nx = side ? bx1 - 16 : bx0 + 16; box(ctx, nx - 12, ny - 14, 24, 28, 6, '#cfe2f7', '#6f8fb4', 2);
          if (jet > 0) for (let j = 0; j < 4; j++) {
            const ph = (t * 3 + j / 4 + k * 0.13) % 1, dir = side ? -1 : 1, x0 = nx + dir * (14 + ph * 150);
            ctx.save(); ctx.globalAlpha *= jet * (1 - ph); line(ctx, x0, ny + (j - 1.5) * 9 * ph, x0 + dir * 44, ny + (j - 1.5) * 11 * ph, '#bfe9ff', 5); ctx.restore();
          }
        }
        // 作業者
        const w1 = E.io2(seg(t, W0 + 2.0, W0 + 3.0)), w2 = E.io2(seg(t, W0 + 4.7, W0 + 5.8));
        const wx = lerp(lerp(430, (bx0 + bx1) / 2, w1), 1650, w2), walking = (w1 > 0 && w1 < 1) || (w2 > 0 && w2 < 1);
        const suit = seg(t, W0 + 0.5, W0 + 1.1), sc = 2.15;
        withAlpha(ctx, 1 - seg(w2, 0.75, 1), () => {
          if (suit < 1) withAlpha(ctx, 1 - suit, () => drawWorker(ctx, wx, fy, sc, { suit: 0 }));
          if (suit > 0) withAlpha(ctx, suit, () => drawWorker(ctx, wx, fy, sc, { suit: 1, walk: walking ? t * 9 : 0 }));
          if (suit > 0 && suit < 1) glow(ctx, wx, fy - 220, 360, C.cyan, Math.sin(suit * Math.PI));
        });
        // 飛ばされるチリ
        if (jet > 0) for (let i = 0; i < 26; i++) {
          const ph = (t * 0.9 + rnd(i, 61)) % 1, x = wx + (rnd(i, 62) - 0.5) * 150 + (rnd(i, 63) - 0.5) * 120 * ph, y = fy - 420 + rnd(i, 64) * 300 + ph * ph * 260;
          dustBlob(ctx, x, y, 5 + rnd(i, 65) * 5, t * 3 + i, jet * (1 - ph));
        }
        // 装備のチェックリスト
        const items = ['フード', 'ゴーグルとマスク', '手ぶくろ', 'ブーツ'], ys = [fy - 400, fy - 345, fy - 190, fy - 30];
        const la = 1 - seg(t, W0 + 1.9, W0 + 2.2);
        if (la > 0) withAlpha(ctx, la, () => items.forEach((s, i) => callout(ctx, s, 430 + (i === 2 ? 90 : 60), ys[i], 640, ys[i] - 20, seg(t, W0 + 0.9 + i * 0.25, W0 + 1.5 + i * 0.25), { size: 34, color: C.cyan })));
        pill(ctx, '全身を覆うクリーンスーツ', 430, 290, { p: Math.min(seg(t, W0 + 0.7, W0 + 1.2), la), size: 34, bg: C.cyan });
      });
    },
  };
})();
