// 08 まとめ
(function () {
  function card(ctx, x, y, w, h, p, col, title, sub, icon) {
    if (p <= 0) return;
    at(ctx, x + w / 2, y + h / 2, 0.85 + 0.15 * E.back(p), () => {
      ctx.globalAlpha *= clamp(p * 2);
      box(ctx, -w / 2, -h / 2, w, h, 30, 'rgba(10,28,50,0.92)', col, 3);
      ctx.save(); ctx.translate(0, -h / 2 + 150); icon(); ctx.restore();
      txt(ctx, title, 0, h / 2 - 130, { size: 44, w: 900, color: col });
      txt(ctx, sub, 0, h / 2 - 66, { size: 30, w: 700, color: C.ink });
    });
  }
  SCENES.outro = {
    chapter: ['08', 'まとめ'],
    headerHide: (lt, sc) => seg(lt, sc.lines[2].s + 3.4, sc.lines[2].s + 3.9),
    draw(ctx, T) {
      const t = T.t, L0 = T.L(0), L1 = T.L(1), L2 = T.L(2);
      backdrop(ctx, T.g);
      // ---------- A: 3つのポイント ----------
      const aA = 1 - seg(t, L1 - 0.3, L1 + 0.2);
      if (aA > 0) withAlpha(ctx, aA, () => {
        const w = 520, h = 520, y = 230, xs = [130, 700, 1270];
        card(ctx, xs[0], y, w, h, seg(t, L0 - 0.1, L0 + 0.5), C.cyan, 'チリひとつない空間', 'クリーンルーム', () => {
          box(ctx, -170, -100, 340, 200, 16, '#dcecf9');
          for (let i = 0; i < 6; i++) for (let k = 0; k < 2; k++) { const ph = (t * 0.6 + k / 2 + i * 0.13) % 1; arrow(ctx, -140 + i * 56, -80 + ph * 110, -140 + i * 56, -50 + ph * 110, { color: '#2a8fd8', lw: 5, head: 14, a: Math.sin(ph * Math.PI) }); }
          drawWorker(ctx, 0, 96, 0.72, {});
        });
        card(ctx, xs[1], y, w, h, seg(t, L0 + 1.7, L0 + 2.3), C.violet, 'ナノメートルの精度', '髪の毛の数千分の1', () => {
          box(ctx, -170, -100, 340, 200, 16, '#081a30');
          ctx.save(); rr(ctx, -170, -100, 340, 200, 16); ctx.clip(); for (let i = -8; i <= 8; i++) { ctx.fillStyle = hexA(C.cyan, 0.85); ctx.fillRect(i * 22 - 4, -100, 8, 200); const ph = (t * 0.7 + rnd(i + 9, 9)) % 1; ctx.fillStyle = '#eaffff'; ctx.fillRect(i * 22 - 4, -100 + ph * 200, 8, 20); } ctx.restore();
          line(ctx, -70, 74, 70, 74, C.amber, 4); line(ctx, -70, 62, -70, 86, C.amber, 4); line(ctx, 70, 62, 70, 86, C.amber, 4); box(ctx, -40, 56, 80, 36, 10, C.amber); txt(ctx, 'nm', 0, 76, { size: 26, w: 900, color: '#04121f' });
        });
        card(ctx, xs[2], y, w, h, seg(t, L0 + 3.5, L0 + 4.1), C.amber, '数か月・数百の工程', '何十回ものくり返し', () => {
          const run = t * 2.4;
          ctx.strokeStyle = hexA(C.cyan, 0.3); ctx.lineWidth = 5; ctx.beginPath(); ctx.arc(-80, 0, 84, 0, TAU); ctx.stroke();
          STEPS.forEach(([, , col], i) => { const a = -Math.PI / 2 + i * TAU / 6, hot = Math.pow(Math.max(0, Math.cos(run - a)), 10); circ(ctx, -80 + Math.cos(a) * 84, Math.sin(a) * 84, 15 + hot * 6, col); });
          for (let i = 0; i < 3; i++) { ctx.save(); ctx.translate(70 + i * 44, -10 + i * 10); box(ctx, -32, -40, 64, 80, 8, '#f4f8fc', '#9fb1c7', 2); ctx.fillStyle = C.red; ctx.fillRect(-32, -40, 64, 20); txt(ctx, String(i + 1), 0, 14, { size: 36, w: 900, color: '#1a2c44' }); ctx.restore(); }
        });
      });
      // ---------- B: 世界でもっとも精密な工場 ----------
      const aB = Math.min(seg(t, L1 - 0.2, L1 + 0.5), 1 - seg(t, L2 - 0.3, L2 + 0.2));
      if (aB > 0) withAlpha(ctx, aB, () => {
        ctx.save(); ctx.globalCompositeOperation = 'lighter';
        for (let i = 0; i < 9; i++) { const x = 160 + i * 200; ctx.fillStyle = lg(ctx, 0, 880, 0, 200, [hexA(C.cyan, 0.2), hexA(C.cyan, 0)]); ctx.beginPath(); ctx.moveTo(x - 40, 880); ctx.lineTo(x + 40, 880); ctx.lineTo(x + 150 + Math.sin(t * 0.8 + i) * 40, 200); ctx.lineTo(x - 150 + Math.sin(t * 0.8 + i) * 40, 200); ctx.fill(); }
        ctx.restore();
        const gy = 880; ctx.fillStyle = '#12395e'; ctx.fillRect(260, gy - 170, 1400, 170); ctx.fillRect(340, gy - 210, 1240, 44); for (let i = 0; i < 5; i++) ctx.fillRect(420 + i * 100, gy - 280, 34, 74); ctx.fillRect(1320, gy - 252, 150, 44);
        ctx.fillStyle = hexA(C.cyan, 0.8); for (let i = 0; i < 33; i++) ctx.fillRect(284 + i * 41, gy - 120, 28, 12);
        ctx.fillStyle = hexA(C.amber, 0.75); for (let i = 0; i < 33; i++) if ((i * 7) % 5 !== 1) ctx.fillRect(284 + i * 41, gy - 66, 28, 14);
        ctx.fillStyle = '#06182c'; ctx.fillRect(0, gy, W, 200);
        const p = seg(t, L1 + 2.2, L1 + 2.9);
        txt(ctx, '人類の技術を結集した', 960, 300, { size: 56, w: 800, a: seg(t, L1 + 0.6, L1 + 1.2) });
        at(ctx, 960, 430, 0.9 + 0.1 * E.out3(p), () => txt(ctx, '世界でもっとも精密な工場のひとつ', 0, 0, { size: 88, w: 900, color: C.amber, a: p, glowC: hexA(C.amber, 0.7) }));
      });
      // ---------- C: スマートフォンの中のチップ → エンドカード ----------
      const aC = seg(t, L2 - 0.2, L2 + 0.4), end = seg(t, L2 + 3.6, L2 + 4.4);
      if (aC > 0) withAlpha(ctx, aC * (1 - end), () => {
        const px = 960, py = 470, fly = E.io3(seg(t, L2 + 0.3, L2 + 1.6)), lit = seg(t, L2 + 1.5, L2 + 2.1);
        glow(ctx, px, py, 560, C.cyan, 0.3 + 0.5 * lit);
        // 手とスマートフォン
        box(ctx, px - 250, py + 150, 500, 600, 120, lg(ctx, px - 250, 0, px + 250, 0, ['#f3c9a5', '#e2ad84']));
        box(ctx, px - 170, py - 330, 340, 660, 44, '#16233a', '#8fa9c9', 5);
        box(ctx, px - 150, py - 300, 300, 600, 26, lg(ctx, 0, py - 300, 0, py + 300, [hexA('#2f7fd0', 0.25 + 0.75 * lit), hexA('#35d6c0', 0.2 + 0.6 * lit)]));
        for (let i = 0; i < 12; i++) box(ctx, px - 118 + (i % 4) * 66, py - 250 + Math.floor(i / 4) * 78, 40, 40, 11, hexA(['#ffffff', '#ffd45a', '#ff8fb0', '#9fe8ff'][i % 4], 0.1 + 0.7 * lit));
        box(ctx, px - 210, py + 160, 110, 300, 55, '#e9b890'); box(ctx, px + 110, py + 200, 110, 260, 55, '#e9b890');
        const cx = lerp(1500, px, fly), cy = lerp(300, py + 110, fly) - Math.sin(fly * Math.PI) * 120, cs = lerp(200, 120, fly);
        glow(ctx, cx, cy, 160, C.cyan, 0.9); drawChip(ctx, cx, cy, cs, { t });
        if (lit > 0) for (let k = 0; k < 3; k++) { const ph = (t * 0.6 + k / 3) % 1; circ(ctx, px, py + 110, 90 + ph * 420, null, hexA(C.cyan, (1 - ph) * 0.7 * lit), 4); }
        pill(ctx, '長い旅を終えたチップ', px + 470, 300, { p: Math.min(seg(t, L2 + 0.5, L2 + 1.0), 1 - seg(t, L2 + 1.5, L2 + 1.8)), size: 36, bg: C.cyan });
      });
      if (end > 0) withAlpha(ctx, end, () => {
        glow(ctx, 960, 420, 700, C.cyan, 0.35);
        drawChip(ctx, 960, 300, 150, { t });
        txt(ctx, '半導体工場のなかをのぞいてみよう', 960, 490, { size: 76, w: 900, glowC: hexA(C.cyan, 0.8) });
        txt(ctx, 'ご視聴ありがとうございました', 960, 600, { size: 44, w: 800, color: C.amber });
        txt(ctx, 'ナレーション:' + (TIMELINE.voice || 'VOICEVOX') + '  /  映像・音楽:オリジナル制作', 960, 760, { size: 28, w: 700, color: C.dim });
        txt(ctx, '※ 図はしくみを分かりやすくするためのイメージです。実際の工程・寸法とは異なります。', 960, 820, { size: 24, w: 500, color: C.dim });
      });
    },
  };
})();
