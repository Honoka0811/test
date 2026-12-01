// 05 自動搬送: FOUP(25枚入り) → 天井を走る搬送ロボット(OHT)
(function () {
  const RAIL = 210, FLOOR = 860;
  // 天井搬送ロボット。x: 位置、drop: FOUP をつり下げて降ろす量(px)、has: FOUP を持っているか
  function vehicle(ctx, x, drop, has, s = 1, t = 0) {
    ctx.save(); ctx.translate(x, RAIL); ctx.scale(s, s);
    circ(ctx, -46, 2, 11, '#cfe2f7', '#55708f', 3); circ(ctx, 46, 2, 11, '#cfe2f7', '#55708f', 3);
    box(ctx, -84, 12, 168, 92, 16, lg(ctx, 0, 12, 0, 104, ['#3f78c8', '#24508f']), '#bcd6f5', 3);
    box(ctx, -66, 26, 132, 22, 8, '#0d2a48'); circ(ctx, 58, 37, 6, Math.sin(t * 6) > 0 ? C.green : '#2b5a3c'); txt(ctx, 'OHT', -24, 38, { size: 18, w: 900, color: '#9fd8ff' });
    // ベルト
    if (drop > 2) { line(ctx, -36, 104, -36, 104 + drop, '#e6eef8', 4); line(ctx, 36, 104, 36, 104 + drop, '#e6eef8', 4); }
    box(ctx, -52, 100 + drop, 104, 14, 5, '#9fb1c7', '#e6eef8', 2);   // つかむ部分
    if (has) drawFoup(ctx, 0, 114 + drop + 124, 1, { wafers: 25, door: 1 });
    ctx.restore();
  }
  // 大きな製造装置(ロードポートつき)。基準点は床面、x は左端
  function bigTool(ctx, x, w, h, i, t, busy) {
    ctx.save(); ctx.translate(x, FLOOR);
    box(ctx, 70, -h, w - 70, h, 14, lg(ctx, 0, -h, 0, 0, ['#f4f8fc', '#bfcede']), '#8fa3ba', 3);
    ctx.fillStyle = '#93a6bd'; ctx.fillRect(70, -46, w - 70, 46);
    box(ctx, 110, -h + 40, (w - 70) * 0.5, h * 0.32, 8, '#0d2a48', '#6f8fb4', 3);
    const col = [C.violet, C.cyan, C.amber, C.pink][i % 4];
    glow(ctx, 110 + (w - 70) * 0.25, -h + 40 + h * 0.16, 90, col, busy * (0.6 + 0.4 * Math.sin(t * 5)));
    ctx.fillStyle = hexA(col, 0.4 + 0.5 * busy); ctx.fillRect(122, -h + 40 + h * 0.2, (w - 70) * 0.5 - 24, 12);
    for (let k = 0; k < 4; k++) { ctx.fillStyle = '#8496ad'; ctx.fillRect(w - 110, -h + 46 + k * 26, 70, 12); }
    ctx.fillStyle = '#6d7f96'; ctx.fillRect(w - 44, -h - 50, 8, 50); ctx.fillStyle = busy > 0.5 ? C.green : C.amber; ctx.fillRect(w - 50, -h - 72, 20, 22);
    // ロードポート(FOUP を置く台)
    box(ctx, 0, -150, 140, 150, 8, lg(ctx, 0, -150, 0, 0, ['#dfe8f2', '#a9b9cc']), '#8fa3ba', 3);
    ctx.fillStyle = '#55708f'; ctx.fillRect(4, -158, 132, 10);
    ctx.restore();
  }
  SCENES.transport = {
    chapter: ['05', '自動搬送'],
    draw(ctx, T) {
      const t = T.t, L0 = T.L(0), L1 = T.L(1), L2 = T.L(2);
      backdrop(ctx, T.g);
      // ---------- A: FOUP ----------
      const aA = 1 - seg(t, L1 - 0.5, L1);
      if (aA > 0) withAlpha(ctx, aA, () => {
        const fx = 640, fy = 800, s = 4.4, load = seg(t, L0 + 0.3, L0 + 2.9), n = Math.floor(load * 25), door = E.io2(seg(t, L0 + 3.1, L0 + 3.7));
        glow(ctx, fx, fy - 250, 520, C.cyan, 0.4);
        drawFoup(ctx, fx, fy, s, { wafers: n, door });
        // 入っていくウェハー
        if (load < 1) { const q = (load * 25) % 1, yy = fy + (-14 - n * 3.5) * s, x0 = lerp(fx + 620, fx, E.out3(q)); ctx.save(); ctx.globalAlpha *= clamp(q * 3); box(ctx, x0 - 44 * s, yy - 4, 88 * s, 8, 4, '#dfeaf6', '#ffffff', 1.5); ctx.restore(); }
        pill(ctx, 'FOUP(フープ)', fx, 190, { p: seg(t, L0 + 0.2, L0 + 0.7), size: 46, bg: C.cyan });
        const bx = 1100;
        panel(ctx, bx, 330, 640, 380, { a: seg(t, L0 + 0.5, L0 + 1.0) });
        withAlpha(ctx, seg(t, L0 + 0.6, L0 + 1.1), () => {
          txt(ctx, 'ウェハー', bx + 60, 420, { size: 40, w: 800, align: 'left' });
          txt(ctx, String(n), bx + 430, 425, { size: 120, w: 900, color: C.amber, align: 'right' });
          txt(ctx, '枚入り', bx + 450, 440, { size: 44, w: 800, align: 'left' });
          const lk = seg(t, L0 + 3.5, L0 + 4.0);
          at(ctx, bx + 110, 590, 0.8 + 0.2 * E.back(lk), () => {
            ctx.globalAlpha *= 0.35 + 0.65 * lk; ctx.strokeStyle = C.teal; ctx.lineWidth = 10; ctx.beginPath(); ctx.arc(0, -20, 26, Math.PI, TAU); ctx.stroke();
            box(ctx, -40, -22, 80, 62, 12, C.teal); circ(ctx, 0, 6, 9, '#04121f');
          });
          txt(ctx, 'チリが入らない', bx + 190, 566, { size: 38, w: 800, align: 'left', a: 0.35 + 0.65 * lk });
          txt(ctx, '密閉ケース', bx + 190, 620, { size: 46, w: 900, align: 'left', color: C.teal, a: 0.35 + 0.65 * lk });
        });
      });
      // ---------- B: 天井搬送 ----------
      const aB = seg(t, L1 - 0.5, L1 + 0.1);
      if (aB > 0) withAlpha(ctx, aB, () => {
        // 部屋
        ctx.fillStyle = lg(ctx, 0, 110, 0, FLOOR, ['#dcecf9', '#c2d8ec']); ctx.fillRect(0, 110, W, FLOOR - 110);
        ctx.fillStyle = 'rgba(140,175,210,0.25)'; for (let i = 0; i < 20; i++) ctx.fillRect(i * 100 + 40, 110, 3, FLOOR - 110);
        ctx.fillStyle = '#16385e'; ctx.fillRect(0, 0, W, 130);
        for (let i = 0; i < 12; i++) { box(ctx, 30 + i * 160, 96, 130, 34, 4, '#35557c', '#89a9cf', 2); ctx.fillStyle = '#f4fbff'; ctx.fillRect(34 + i * 160, 124, 122, 6); }
        // 奥のレーンのロボット
        ctx.fillStyle = '#9fb1c7'; ctx.fillRect(0, RAIL - 46, W, 6);
        for (let k = 0; k < 3; k++) { const x = W - ((t * 190 + k * 760) % (W + 400)) + 200; ctx.save(); ctx.globalAlpha *= 0.55; ctx.translate(0, -52); vehicle(ctx, x, 0, k % 2 === 0, 0.62, t); ctx.restore(); }
        // 床と装置
        ctx.fillStyle = '#6b7c93'; ctx.fillRect(0, FLOOR, W, 20); ctx.fillStyle = '#1a2c44'; for (let i = 0; i < 120; i++) ctx.fillRect(i * 16 + 4, FLOOR, 7, 20);
        ctx.fillStyle = '#0a1626'; ctx.fillRect(0, FLOOR + 20, W, 300);
        const tools = [[90, 400, 380], [560, 420, 440], [1050, 400, 400], [1520, 380, 420]];
        const P1 = 560 + 70, P2 = 1050 + 70;   // ロードポートの中心 x
        const d1 = seg(t, L1 + 1.9, L1 + 3.0), busy1 = seg(t, L1 + 3.2, L1 + 3.8);
        tools.forEach(([x, w, h], i) => bigTool(ctx, x, w, h, i, t, i === 1 ? busy1 : i === 2 ? 1 - seg(t, L2 + 1.6, L2 + 2.0) : 1));
        ctx.fillStyle = '#7a8da6'; ctx.fillRect(0, RAIL - 8, W, 10);
        const portTop = FLOOR - 158, maxDrop = portTop - (RAIL + 114 + 124);
        // 1台目: 運んできて降ろす
        const a1 = E.io2(seg(t, L1 - 0.4, L1 + 1.7)), lower1 = E.io2(d1), raise1 = E.io2(seg(t, L1 + 3.2, L1 + 4.0)), go1 = E.in3(seg(t, L1 + 4.1, L1 + 5.6));
        const x1 = lerp(-160, P1, a1) + go1 * 1700, released = t >= L1 + 3.1;
        if (released) drawFoup(ctx, P1, portTop, 1, {});
        vehicle(ctx, x1, (lower1 - raise1) * maxDrop, !released, 1, t);
        // 2台目: 処理の終わった FOUP を取りに来る
        const a2 = E.io2(seg(t, L2 - 0.9, L2 + 0.7)), lower2 = E.io2(seg(t, L2 + 0.8, L2 + 1.6)), raise2 = E.io2(seg(t, L2 + 1.9, L2 + 2.8)), go2 = E.in3(seg(t, L2 + 3.0, L2 + 4.6));
        const x2 = lerp(W + 180, P2, a2) - go2 * 1700, picked = t >= L2 + 1.75;
        if (!picked) drawFoup(ctx, P2, portTop, 1, {});
        vehicle(ctx, x2, (lower2 - raise2) * maxDrop, picked, 1, t);
        // 注記
        callout(ctx, '搬送ロボット(OHT)', x1 + 70, RAIL + 40, clamp(x1 + 220, 300, 1500), RAIL + 150, Math.min(seg(t, L1 + 0.6, L1 + 1.3), 1 - seg(t, L1 + 4.0, L1 + 4.3)), { size: 36, color: C.cyan, sub: '天井のレールを走る', box: 1 });
        callout(ctx, '装置の受け取り口', P1 - 60, portTop + 60, P1 - 210, portTop - 80, Math.min(seg(t, L1 + 2.2, L1 + 2.9), 1 - seg(t, L2 - 0.4, L2)), { size: 32, color: C.cyan, box: 1 });
        pill(ctx, 'ほとんど無人で動く工場', 960, 350, { p: seg(t, L2 + 2.4, L2 + 2.9), size: 54, bg: C.amber });
      });
    },
  };
})();
