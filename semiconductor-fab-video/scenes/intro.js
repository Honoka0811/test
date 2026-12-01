// 01 オープニング: 身の回りの製品 → チップ → トランジスタ → タイトル
(function () {
  function phone(ctx, lit) {
    box(ctx, -62, -122, 124, 244, 22, '#1a2740', '#7f9cc4', 3);
    box(ctx, -52, -106, 104, 206, 10, lg(ctx, 0, -106, 0, 100, [hexA('#2f7fd0', 0.25 + 0.75 * lit), hexA('#35d6c0', 0.2 + 0.7 * lit)]));
    for (let i = 0; i < 12; i++) {
      const cx = -36 + (i % 3) * 36, cy = -80 + Math.floor(i / 3) * 40;
      box(ctx, cx - 12, cy - 12, 24, 24, 7, hexA(['#ffffff', '#ffd45a', '#ff8fb0', '#9fe8ff'][i % 4], (0.15 + 0.75 * lit)));
    }
    box(ctx, -18, -116, 36, 6, 3, '#0a1220');
  }
  function laptop(ctx, lit) {
    box(ctx, -150, -120, 300, 190, 14, '#1a2740', '#7f9cc4', 3);
    box(ctx, -136, -106, 272, 162, 6, lg(ctx, 0, -106, 0, 56, [hexA('#254f8e', 0.3 + 0.7 * lit), hexA('#143056', 0.4 + 0.6 * lit)]));
    for (let i = 0; i < 5; i++) box(ctx, -116, -86 + i * 26, 90 + rnd(i, 3) * 120, 10, 5, hexA(i % 2 ? C.cyan : '#ffffff', (0.12 + 0.6 * lit)));
    box(ctx, 40, 0, 80, 40, 6, hexA(C.amber, 0.15 + 0.6 * lit));
    ctx.beginPath(); ctx.moveTo(-190, 74); ctx.lineTo(190, 74); ctx.lineTo(170, 96); ctx.lineTo(-170, 96); ctx.closePath();
    ctx.fillStyle = '#31456a'; ctx.fill(); ctx.strokeStyle = '#7f9cc4'; ctx.lineWidth = 3; ctx.stroke();
  }
  function car(ctx, lit, t) {
    ctx.beginPath(); ctx.moveTo(-185, 40); ctx.lineTo(-185, -4); ctx.quadraticCurveTo(-180, -26, -140, -30);
    ctx.lineTo(-92, -34); ctx.quadraticCurveTo(-50, -92, 10, -92); ctx.lineTo(48, -92); ctx.quadraticCurveTo(96, -90, 128, -32);
    ctx.quadraticCurveTo(186, -26, 190, 6); ctx.lineTo(190, 40); ctx.closePath();
    ctx.fillStyle = lg(ctx, 0, -92, 0, 40, ['#4d8dff', '#2c58b8']); ctx.fill(); ctx.strokeStyle = '#a9c8ff'; ctx.lineWidth = 3; ctx.stroke();
    ctx.beginPath(); ctx.moveTo(-70, -36); ctx.quadraticCurveTo(-40, -78, 8, -78); ctx.lineTo(18, -78); ctx.lineTo(18, -36); ctx.closePath();
    ctx.moveTo(32, -78); ctx.lineTo(48, -78); ctx.quadraticCurveTo(80, -76, 104, -36); ctx.lineTo(32, -36); ctx.closePath();
    ctx.fillStyle = hexA('#bfe6ff', 0.35 + 0.5 * lit); ctx.fill();
    for (const wx of [-108, 112]) {
      circ(ctx, wx, 42, 36, '#0e1626', '#7f9cc4', 3);
      ctx.save(); ctx.translate(wx, 42); ctx.rotate(t * 5);
      for (let k = 0; k < 5; k++) { ctx.rotate(TAU / 5); line(ctx, 0, 0, 0, 22, '#9db4d6', 4); }
      ctx.restore(); circ(ctx, wx, 42, 8, '#c8d8ee');
    }
    box(ctx, 168, -8, 20, 14, 5, hexA('#fff2a8', 0.3 + 0.7 * lit));
    if (lit > 0) glow(ctx, 196, 0, 90 * lit, '#fff2a8', lit);
  }
  // 微細なトランジスタの格子(拡大レンズの中身)
  function transistorGrid(ctx, cx, cy, r, t, zoom) {
    ctx.save(); ctx.beginPath(); ctx.arc(cx, cy, r, 0, TAU); ctx.clip();
    ctx.fillStyle = '#081a30'; ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
    const cs = 46 * zoom, n = Math.ceil(r * 2 / cs) + 2;
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const x = cx - r + (i - 0.5) * cs + ((t * 14) % cs), y = cy - r + (j - 0.5) * cs;
      const id = i * 31 + j * 57, on = Math.sin(t * (2 + rnd(id, 1) * 5) + rnd(id, 2) * 9) > 0.2;
      box(ctx, x + cs * 0.12, y + cs * 0.3, cs * 0.76, cs * 0.4, cs * 0.06, on ? hexA(C.teal, 0.9) : '#1b3e60');
      box(ctx, x + cs * 0.4, y + cs * 0.14, cs * 0.2, cs * 0.72, cs * 0.05, on ? '#ffe28a' : '#56708f');
      if (on && cs > 20) glow(ctx, x + cs / 2, y + cs / 2, cs * 0.7, C.teal, 0.5);
    }
    ctx.restore();
    circ(ctx, cx, cy, r, null, C.cyan, 5);
  }
  function fabSilhouette(ctx, y, a) {
    ctx.save(); ctx.globalAlpha *= a; ctx.fillStyle = '#12395e';
    ctx.fillRect(300, y - 150, 1320, 150); ctx.fillRect(380, y - 190, 1160, 44);
    for (let i = 0; i < 4; i++) ctx.fillRect(460 + i * 90, y - 250, 34, 70);
    ctx.fillRect(1380, y - 230, 120, 44);
    ctx.fillStyle = hexA(C.cyan, 0.75);
    for (let i = 0; i < 30; i++) ctx.fillRect(330 + i * 42, y - 104, 28, 12);
    ctx.fillStyle = hexA(C.amber, 0.7);
    for (let i = 0; i < 30; i++) if (i % 4 !== 1) ctx.fillRect(330 + i * 42, y - 60, 28, 12);
    ctx.restore();
  }

  SCENES.intro = {
    chapter: null,
    draw(ctx, T) {
      const t = T.t, L0 = T.L(0), L1 = T.L(1), L2 = T.L(2), L3 = T.L(3);
      backdrop(ctx, T.g);
      // ---------- A: 製品とチップ ----------
      const aA = 1 - seg(t, L1 - 0.1, L1 + 0.5);
      const chipIn = seg(t, L0 + 4.3, L0 + 5.0), pulseOn = seg(t, L0 + 5.4, L0 + 6.2);
      const prods = [[470, 380, phone, 0.1, 'スマートフォン'], [960, 350, laptop, 1.2, 'パソコン'], [1450, 390, car, 2.1, '自動車']];
      const chipX = 960, chipY = 730;
      if (aA > 0) {
        ctx.save(); ctx.globalAlpha = aA;
        // 配線
        prods.forEach(([px, py], i) => {
          const pp = seg(t, L0 + 4.9 + i * 0.12, L0 + 5.7 + i * 0.12);
          if (pp <= 0) return;
          const sx = chipX + (i - 1) * 60, pts = [[sx, chipY - 100], [sx, 610], [px, 610], [px, py + 150]];
          let tot = 0; const lens = []; for (let k = 1; k < pts.length; k++) { const d = Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]); lens.push(d); tot += d; }
          const pos = d => { for (let k = 0; k < lens.length; k++) { if (d <= lens[k]) { const u = d / lens[k]; return [lerp(pts[k][0], pts[k + 1][0], u), lerp(pts[k][1], pts[k + 1][1], u)]; } d -= lens[k]; } return pts[pts.length - 1]; };
          ctx.strokeStyle = hexA(C.cyan, 0.55); ctx.lineWidth = 4; ctx.lineJoin = 'round'; ctx.beginPath();
          const end = tot * E.io2(pp); ctx.moveTo(pts[0][0], pts[0][1]);
          for (let d = 0; d <= end; d += 8) { const q = pos(d); ctx.lineTo(q[0], q[1]); } ctx.stroke();
          if (pulseOn > 0) for (let k = 0; k < 3; k++) {
            const d = ((t * 0.55 + k / 3 + i * 0.13) % 1) * tot, q = pos(d);
            glow(ctx, q[0], q[1], 34, C.cyan, pulseOn); circ(ctx, q[0], q[1], 6, '#eaffff');
          }
        });
        prods.forEach(([px, py, fn, off, name], i) => {
          const p = seg(t, L0 + off, L0 + off + 0.55); if (p <= 0) return;
          const bob = Math.sin(t * 1.6 + i * 2) * 6;
          at(ctx, px, py + bob, E.back(p), () => { ctx.globalAlpha *= clamp(p * 2); fn(ctx, pulseOn, t); });
          pill(ctx, name, px, py - (i === 1 ? 170 : i === 0 ? 172 : 150) + bob, { p: seg(t, L0 + off + 0.2, L0 + off + 0.7), size: 30, bg: 'rgba(8,24,44,0.9)', fg: C.ink, outline: hexA(C.cyan, 0.6) });
        });
        if (chipIn > 0) {
          glow(ctx, chipX, chipY, 260 * chipIn, C.cyan, 0.5 + 0.3 * Math.sin(t * 4));
          at(ctx, chipX, chipY, E.back(chipIn), () => drawChip(ctx, 0, 0, 190, { t, lit: 1 }));
          pill(ctx, '半導体チップ', chipX + 250, chipY, { p: seg(t, L0 + 4.7, L0 + 5.2), size: 34, bg: C.cyan });
        }
        ctx.restore();
      }
      // ---------- B: 指先のチップ → トランジスタ ----------
      const aB = Math.min(seg(t, L1 - 0.1, L1 + 0.6), 1 - seg(t, L2 - 0.3, L2 + 0.2));
      if (aB > 0) {
        ctx.save(); ctx.globalAlpha = aB;
        const fx = 520, fy = 560;
        // 指
        const rise = E.out3(seg(t, L1, L1 + 0.9));
        ctx.save(); ctx.translate(fx, fy + 150 + (1 - rise) * 300); ctx.rotate(-0.08);
        box(ctx, -150, -60, 300, 700, 150, lg(ctx, -150, 0, 150, 0, ['#f3c9a5', '#e2ad84']), '#c9906a', 3);
        box(ctx, -100, -44, 200, 150, 90, 'rgba(255,255,255,0.28)');   // 爪
        ctx.restore();
        const cs = 120;
        glow(ctx, fx, fy, 200, C.cyan, 0.5 * rise);
        at(ctx, fx, fy - 4 + (1 - rise) * 300, 1, () => drawChip(ctx, 0, 0, cs, { t, lit: 1 }));
        callout(ctx, '指先サイズのチップ', fx + 50, fy - 60, fx + 130, fy - 220, seg(t, L1 + 0.6, L1 + 1.5), { size: 32 });
        // 拡大レンズ
        const zp = seg(t, L1 + 2.2, L1 + 3.2);
        if (zp > 0) {
          const zx = 1330, zy = 470, zr = 310 * E.out3(zp);
          ctx.save(); ctx.globalAlpha *= zp * 0.5; ctx.fillStyle = hexA(C.cyan, 0.2);
          ctx.beginPath(); ctx.moveTo(fx + 20, fy - 30); ctx.lineTo(zx - zr * 0.3, zy - zr * 0.95); ctx.lineTo(zx - zr * 0.3, zy + zr * 0.95); ctx.lineTo(fx + 20, fy + 20); ctx.closePath(); ctx.fill(); ctx.restore();
          transistorGrid(ctx, zx, zy, zr, t, lerp(2.2, 1, E.out3(seg(t, L1 + 2.2, L1 + 5))));
          pill(ctx, 'チップの中を拡大', zx, zy - 350, { p: seg(t, L1 + 2.6, L1 + 3.1), size: 30, bg: 'rgba(8,24,44,0.95)', fg: C.cyan, outline: C.cyan });
          const cp = seg(t, L1 + 2.9, L1 + 5.0);
          if (cp > 0) {
            const n = Math.floor(Math.pow(10, 9.7 * E.io2(cp)));
            const s = cp < 1 ? n.toLocaleString('en-US') + ' 個' : '数十億個!';
            box(ctx, zx - 330, zy + 330, 660, 110, 26, 'rgba(6,18,34,0.92)', hexA(C.amber, 0.8), 3);
            txt(ctx, 'トランジスタの数', zx - 300, zy + 385, { size: 30, w: 700, color: C.dim, align: 'left' });
            txt(ctx, s, zx + 300, zy + 387, { size: cp < 1 ? 46 : 60, w: 900, color: C.amber, align: 'right', glowC: cp >= 1 ? C.amber : null });
          }
        }
        ctx.restore();
      }
      // ---------- C: 問いかけ ----------
      const aC = Math.min(seg(t, L2 - 0.1, L2 + 0.4), 1 - seg(t, L3 - 0.35, L3 + 0.05));
      if (aC > 0) {
        ctx.save(); ctx.globalAlpha = aC;
        const p = seg(t, L2, L2 + 0.7);
        glow(ctx, 960, 470, 420, C.cyan, 0.6);
        at(ctx, 960, 470, 0.7 + 0.3 * E.back(p), () => drawChip(ctx, 0, 0, 300, { t }));
        for (let i = 0; i < 3; i++) {
          const q = seg(t, L2 + 0.3 + i * 0.25, L2 + 0.9 + i * 0.25), ang = -0.5 + i * 0.5;
          at(ctx, 960 + (i - 1) * 330, 250 + Math.abs(i - 1) * 70 + Math.sin(t * 3 + i) * 10, E.back(q), () => txt(ctx, '?', 0, 0, { size: 150, w: 900, color: C.amber, glowC: C.amber, a: q }), ang * 0.4);
        }
        txt(ctx, 'どうやって作るの?', 960, 760, { size: 76, w: 900, a: seg(t, L2 + 0.5, L2 + 1.0), glowC: hexA(C.cyan, 0.8) });
        ctx.restore();
      }
      // ---------- D: タイトル(シャッターが開く) ----------
      const dp = seg(t, L3 - 0.1, L3 + 1.1);
      if (dp > 0) {
        const open = E.io3(dp);
        ctx.save();
        ctx.beginPath(); ctx.rect(W / 2 - open * W / 2, 0, open * W, H); ctx.clip();
        ctx.fillStyle = lg(ctx, 0, 0, 0, H, ['#0f3558', '#06182c']); ctx.fillRect(0, 0, W, H);
        // 光のすじ
        ctx.save(); ctx.globalCompositeOperation = 'lighter';
        for (let i = 0; i < 9; i++) {
          const x = 160 + i * 200; ctx.fillStyle = lg(ctx, 0, 0, 0, 760, [hexA(C.cyan, 0.16), hexA(C.cyan, 0)]);
          ctx.beginPath(); ctx.moveTo(x - 30, 0); ctx.lineTo(x + 30, 0); ctx.lineTo(x + 110 + Math.sin(t + i) * 20, 760); ctx.lineTo(x - 110 + Math.sin(t + i) * 20, 760); ctx.closePath(); ctx.fill();
        }
        ctx.restore();
        fabSilhouette(ctx, 880, 1);
        ctx.fillStyle = '#06182c'; ctx.fillRect(0, 880, W, 200);
        const tp = seg(t, L3 + 0.5, L3 + 1.3), s = 0.9 + 0.1 * E.out3(tp);
        at(ctx, W / 2, 370, s, () => {
          txt(ctx, '半導体工場のなかを', 0, -70, { size: 104, w: 900, a: tp, glowC: hexA(C.cyan, 0.9), ls: 4 });
          txt(ctx, 'のぞいてみよう', 0, 70, { size: 124, w: 900, a: seg(t, L3 + 0.8, L3 + 1.5), color: C.amber, glowC: hexA(C.amber, 0.7), ls: 6 });
        });
        pill(ctx, 'アニメーションでわかる!', W / 2, 190, { p: seg(t, L3 + 1.1, L3 + 1.6), size: 34, bg: C.cyan });
        ctx.restore();
        // 扉
        if (open < 1) {
          ctx.fillStyle = '#0a1c33'; ctx.strokeStyle = hexA(C.cyan, 0.8); ctx.lineWidth = 4;
          line(ctx, W / 2 - open * W / 2, 0, W / 2 - open * W / 2, H, hexA(C.cyan, 0.9), 5);
          line(ctx, W / 2 + open * W / 2, 0, W / 2 + open * W / 2, H, hexA(C.cyan, 0.9), 5);
        }
      }
    },
  };
})();
