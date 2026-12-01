// 07 検査と仕上げ: ウェハーテスト → ダイシング → パッケージ
(function () {
  const WX = 560, WY = 500, R = 330, N = 13;
  const isNg = k => rnd(k, 91) < 0.11;
  SCENES.test = {
    chapter: ['07', '検査と仕上げ'],
    draw(ctx, T) {
      const t = T.t, L0 = T.L(0), L1 = T.L(1), L2 = T.L(2);
      backdrop(ctx, T.g);
      const probe = seg(t, L0 + 0.8, L1 - 0.2), TOT = 129, done = Math.floor(probe * TOT);
      glow(ctx, WX, WY, 520, C.cyan, 0.35);
      drawWafer(ctx, WX, WY, R, { dies: 1, n: N, t: t * 1.5, sheen: 0.6, map: (k) => k < done ? (isNg(k) ? 'ng' : 'ok') : (k === done && probe < 1 ? 'now' : null) });
      // ダイシングの切れ目
      const cutH = seg(t, L1 + 0.3, L1 + 1.6), cutV = seg(t, L1 + 1.6, L1 + 2.9), cs = R * 2 / N;
      if (cutH > 0) {
        ctx.save(); ctx.beginPath(); ctx.arc(WX, WY, R, 0, TAU); ctx.clip(); ctx.strokeStyle = '#04121f'; ctx.lineWidth = 5;
        const nh = Math.floor(cutH * (N + 1)), nv = Math.floor(cutV * (N + 1));
        for (let j = 0; j < nh; j++) { ctx.beginPath(); ctx.moveTo(WX - R, WY - R + j * cs); ctx.lineTo(WX + R, WY - R + j * cs); ctx.stroke(); }
        for (let i = 0; i < nv; i++) { ctx.beginPath(); ctx.moveTo(WX - R + i * cs, WY - R); ctx.lineTo(WX - R + i * cs, WY + R); ctx.stroke(); }
        ctx.restore();
        // 動くブレード
        const cutting = cutV < 1;
        if (cutting) {
          const horiz = cutH < 1, f = horiz ? (cutH * (N + 1)) % 1 : (cutV * (N + 1)) % 1, idx = horiz ? Math.floor(cutH * (N + 1)) : Math.floor(cutV * (N + 1));
          const bx = horiz ? WX - R + f * R * 2 : WX - R + idx * cs, by = horiz ? WY - R + idx * cs : WY - R + f * R * 2;
          glow(ctx, bx, by, 60, C.amber, 1);
          ctx.save(); ctx.translate(bx, by); if (!horiz) ctx.rotate(Math.PI / 2); box(ctx, -34, -5, 68, 10, 5, '#ffe7a8', '#ffffff', 2); ctx.restore();
          for (let k = 0; k < 8; k++) { const a = rnd(k, 3 + idx) * TAU, d = ((t * 4 + rnd(k, 5)) % 1) * 50; circ(ctx, bx + Math.cos(a) * d, by + Math.sin(a) * d, 3, hexA('#fff1c8', 1 - d / 50)); }
        }
      }
      const rx = 1060, rw = 790;
      // ---------- A: 針を当てて検査 ----------
      const aA = 1 - seg(t, L1 - 0.3, L1 + 0.1);
      if (aA > 0) withAlpha(ctx, aA, () => {
        panel(ctx, rx, 200, rw, 420, { title: '針を当てて電気を流す', a: seg(t, L0 + 0.2, L0 + 0.7) });
        withAlpha(ctx, seg(t, L0 + 0.3, L0 + 0.8), () => {
          const cx = rx + rw / 2, cy = 470, cyc = (probe * TOT) % 1, down = Math.min(seg(cyc, 0, 0.25), 1 - seg(cyc, 0.8, 1)), k = Math.min(done, TOT - 1), ng = isNg(k);
          box(ctx, cx - 190, cy - 20, 380, 120, 10, lg(ctx, 0, cy - 20, 0, cy + 100, ['#1d4f7a', '#12395e']), hexA(C.cyan, 0.8), 3);
          for (let i = 0; i < 6; i++) { box(ctx, cx - 170 + i * 62, cy - 12, 32, 22, 4, C.metal); }
          ctx.fillStyle = hexA(C.cyan, 0.5); for (let i = 0; i < 4; i++) ctx.fillRect(cx - 160, cy + 26 + i * 16, 200 + rnd(i, 7) * 110, 6);
          box(ctx, cx - 260, 250, 520, 50, 10, '#31456a', '#8fa9c9', 3); txt(ctx, 'プローブ(検査用の針)', cx, 276, { size: 26, w: 800 });
          for (let i = 0; i < 6; i++) { const px = cx - 154 + i * 62, tip = cy - 60 + down * 48; line(ctx, px + (i - 2.5) * 16, 300, px, tip, '#e6eef8', 4); circ(ctx, px, tip, 5, '#ffffff'); if (down > 0.95) glow(ctx, px, cy - 4, 30, ng ? C.red : C.green, 0.9 + 0.1 * Math.sin(t * 40)); }
          if (cyc > 0.45) { const col = ng ? C.red : C.green; at(ctx, cx + 250, cy + 40, E.back(seg(cyc, 0.45, 0.6)), () => { circ(ctx, 0, 0, 46, hexA(col, 0.2), col, 5); txt(ctx, ng ? '✕' : '○', 0, 3, { size: 52, w: 900, color: col }); }); }
        });
        const okN = Array.from({ length: done }, (_, k) => isNg(k) ? 0 : 1).reduce((a, b) => a + b, 0);
        panel(ctx, rx, 660, rw, 220, { a: seg(t, L0 + 0.6, L0 + 1.1) });
        withAlpha(ctx, seg(t, L0 + 0.7, L0 + 1.2), () => {
          box(ctx, rx + 50, 706, 44, 44, 8, '#1f8a5a'); txt(ctx, '合格', rx + 112, 730, { size: 38, w: 800, align: 'left' }); txt(ctx, String(okN), rx + 370, 732, { size: 64, w: 900, color: C.green, align: 'right' });
          box(ctx, rx + 430, 706, 44, 44, 8, '#b23b4a'); txt(ctx, '不良', rx + 492, 730, { size: 38, w: 800, align: 'left' }); txt(ctx, String(done - okN), rx + 730, 732, { size: 64, w: 900, color: C.red, align: 'right' });
          box(ctx, rx + 50, 800, rw - 100, 22, 11, '#12304f'); box(ctx, rx + 50, 800, (rw - 100) * probe, 22, 11, lg(ctx, rx, 0, rx + rw, 0, [C.cyan, C.teal]));
          txt(ctx, 'チップを1つずつ検査', rx + rw / 2, 852, { size: 26, w: 700, color: C.dim });
        });
      });
      // ---------- B: ダイシング ----------
      const aB = Math.min(seg(t, L1 - 0.1, L1 + 0.4), 1 - seg(t, L2 - 0.3, L2 + 0.1));
      if (aB > 0) withAlpha(ctx, aB, () => {
        panel(ctx, rx, 200, rw, 680, { title: 'ダイヤモンドのブレードで切る' });
        const cx = rx + rw / 2, by = 520, br = 190;
        box(ctx, rx + 60, by + br - 30, rw - 120, 34, 6, lg(ctx, 0, by + br - 30, 0, by + br + 4, ['#d3deeb', '#8da0b8']), '#eef4fa', 2);
        box(ctx, rx + 40, by + br + 4, rw - 80, 26, 6, '#2b4f7a'); txt(ctx, 'ウェハー', rx + 150, by + br + 70, { size: 30, w: 800 });
        ctx.fillStyle = '#04121f'; ctx.fillRect(cx - 7, by + br - 30, 14, 34);
        ctx.save(); ctx.translate(cx, by); ctx.rotate(t * 14);
        circ(ctx, 0, 0, br, lg(ctx, -br, -br, br, br, ['#f0f5fb', '#93a7be']), '#ffffff', 3);
        for (let k = 0; k < 28; k++) { ctx.rotate(TAU / 28); ctx.fillStyle = '#ffe7a8'; ctx.fillRect(br - 14, -4, 14, 8); }
        circ(ctx, 0, 0, br * 0.45, '#6a7c92', '#cfd9e6', 3); for (let k = 0; k < 4; k++) { ctx.rotate(TAU / 4); circ(ctx, br * 0.26, 0, 10, '#31456a'); }
        ctx.restore();
        for (let k = 0; k < 26; k++) { const ph = (t * 2.4 + rnd(k, 11)) % 1, a = -0.3 - rnd(k, 12) * 0.9; circ(ctx, cx + Math.cos(a) * ph * 260, by + br - 14 + Math.sin(a) * ph * 180 + ph * ph * 120, 4, hexA(k % 3 ? '#bfe9ff' : '#ffe7a8', 1 - ph)); }
        pill(ctx, 'チップを1つずつ切り分ける', cx, 250 + 30, { p: seg(t, L1 + 0.4, L1 + 0.9), size: 32, bg: C.amber });
      });
      // ---------- C: パッケージ ----------
      const aC = seg(t, L2 - 0.2, L2 + 0.4);
      if (aC > 0) withAlpha(ctx, aC, () => {
        panel(ctx, rx, 200, rw, 680, { title: 'パッケージに収める' });
        const cx = rx + rw / 2, cy = 520;
        const fly = E.io3(seg(t, L2 + 0.3, L2 + 1.5)), wire = seg(t, L2 + 1.6, L2 + 2.5), cap = seg(t, L2 + 2.6, L2 + 3.3), fin = seg(t, L2 + 3.4, L2 + 3.9);
        // 基板
        box(ctx, cx - 210, cy - 210, 420, 420, 22, lg(ctx, cx - 210, cy - 210, cx + 210, cy + 210, ['#1f6f55', '#12463a']), '#7fe0b8', 3);
        for (let s = 0; s < 4; s++) for (let i = 0; i < 7; i++) { ctx.save(); ctx.translate(cx, cy); ctx.rotate(s * Math.PI / 2); box(ctx, -150 + i * 46, -196, 24, 30, 5, C.metal); ctx.restore(); }
        // 合格チップが飛んでくる
        const sx = WX + cs * 1, sy = WY - cs * 2, dx = lerp(sx, cx, fly), dy = lerp(sy, cy, fly) - Math.sin(fly * Math.PI) * 160, ds = lerp(cs * 0.9, 190, fly);
        if (fly > 0 && fly < 1) glow(ctx, dx, dy, 120, C.green, 0.8);
        box(ctx, dx - ds / 2, dy - ds / 2, ds, ds, 6, lg(ctx, dx - ds / 2, dy - ds / 2, dx + ds / 2, dy + ds / 2, ['#1d4f7a', '#12395e']), hexA(C.cyan, 0.9), 3);
        if (ds > 100) { ctx.strokeStyle = hexA(C.cyan, 0.6); ctx.lineWidth = 3; for (let i = 0; i < 6; i++) { ctx.beginPath(); ctx.moveTo(dx - ds * 0.36, dy - ds * 0.3 + i * ds * 0.12); ctx.lineTo(dx - ds * 0.36 + ds * (0.3 + rnd(i, 3) * 0.4), dy - ds * 0.3 + i * ds * 0.12); ctx.stroke(); } }
        // 金の細い線でつなぐ
        if (wire > 0) for (let s = 0; s < 4; s++) for (let i = 0; i < 7; i++) {
          const q = seg(wire, (s * 7 + i) / 28 * 0.7, (s * 7 + i) / 28 * 0.7 + 0.3); if (q <= 0) continue;
          ctx.save(); ctx.translate(cx, cy); ctx.rotate(s * Math.PI / 2); ctx.strokeStyle = '#ffe08a'; ctx.lineWidth = 3; ctx.beginPath(); const x1 = -78 + i * 26, x2 = -138 + i * 46; ctx.moveTo(x1, -95); ctx.quadraticCurveTo(lerp(x1, x2, 0.5), -150, lerp(x1, x2, q), lerp(-95, -170, q)); ctx.stroke(); ctx.restore();
        }
        // 樹脂のふた
        if (cap > 0) { ctx.save(); ctx.globalAlpha *= cap; ctx.translate(cx, cy - (1 - E.out3(cap)) * 120); box(ctx, -170, -170, 340, 340, 26, lg(ctx, -170, -170, 170, 170, ['#2b3950', '#131c2c']), '#55688a', 3); circ(ctx, -130, -130, 10, '#6b7fa3'); ctx.restore(); }
        if (fin > 0) { glow(ctx, cx, cy, 420, C.cyan, 0.6 * fin); txt(ctx, 'CHIP', cx, cy, { size: 64, w: 900, color: hexA('#ffffff', 0.9), a: fin }); pill(ctx, '製品として完成!', cx, 810, { p: fin, size: 44, bg: C.amber }); }
        pill(ctx, wire < 0.05 ? '合格チップを基板にのせる' : cap < 0.05 ? '金の細い線でつなぐ' : '樹脂でしっかり保護', cx, 268, { p: fin > 0 ? 1 - fin : 1, size: 32, bg: C.teal });
      });
    },
  };
})();
