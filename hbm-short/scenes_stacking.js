// 「HBMの積み上げ方」(スタッキング工程)のシーン。共通の部品は lib.js
// チップ・装置はすべて斜視図(斜投影): 正面はそのまま、奥行きは右上方向

// ボンディングヘッド(チップをつかんで運ぶ装置の先端)。(x, y) は正面左上、heat は加熱の強さ 0..1
function head(x, y, w, h, ox, { heat = 0, shaft = 60, a = 1 } = {}) {
  ctx.save(); ctx.globalAlpha *= a;
  if (heat > 0) { ctx.shadowColor = `rgba(255,140,40,${0.9 * heat})`; ctx.shadowBlur = 40 * heat; }
  slab(x, y, w, h, ox, 'tool');
  ctx.shadowBlur = 0;
  if (heat > 0) {   // 加熱中は赤く光る
    ctx.fillStyle = `rgba(255,120,30,${0.6 * heat})`; ctx.fillRect(x, y, w, h);
    ctx.beginPath(); ctx.moveTo(x + w, y); ctx.lineTo(x + w + ox, y - ox * OB); ctx.lineTo(x + w + ox, y + h - ox * OB); ctx.lineTo(x + w, y + h); ctx.closePath();
    ctx.fillStyle = `rgba(230,90,20,${0.5 * heat})`; ctx.fill();
  }
  const v = ox * 0.35, sw = w * 0.3;   // 軸
  slab(x + w * 0.35 + v, y - v * OB - shaft, sw, shaft, ox * 0.3, 'tool');
  ctx.restore();
}
// 銅の柱+はんだのマイクロバンプを1個(正面から)。cy は柱の上端、gap は下のチップまでの距離、melt ではんだが溶けて広がる
function microBump(cx, cy, gap, melt, glow, s = 1) {
  const pw = 46 * s, ph = 24 * s, padH = 8 * s;
  const g = ctx.createLinearGradient(cx - pw / 2, 0, cx + pw / 2, 0);
  g.addColorStop(0, '#c9772a'); g.addColorStop(0.45, C.cuL); g.addColorStop(1, '#d98632');
  ctx.fillStyle = g; ctx.fillRect(cx - pw / 2, cy, pw, ph);
  const sh = Math.min(20 * s, Math.max(6, gap - ph - padH)) , sw = lerp(pw, pw + 12 * s, melt);
  const r = Math.round(lerp(223, 255, glow)), gg = Math.round(lerp(229, 236, glow)), b = Math.round(lerp(240, 150, glow));
  ctx.save();
  if (glow > 0) { ctx.shadowColor = `rgba(255,220,120,${glow})`; ctx.shadowBlur = 26 * glow; }
  ctx.fillStyle = `rgb(${r},${gg},${b})`;
  const top = cy + ph, hgt = melt > 0 ? lerp(sh, gap - ph - padH, melt) : sh;
  rr(cx - sw / 2, top, sw, hgt, Math.min(10 * s, hgt / 2)); ctx.fill();
  ctx.restore();
}

// 0. つかみ: チップが離れた分解図
function sceneHook(lt) {
  const a = backOut(seg(lt, 0.1, 0.5));
  tag('DRAMチップを8〜16枚重ねるHBM', 540, 330, { size: 40, alpha: easeOut(seg(lt, 0.3, 0.3)), bg: 'rgba(255,255,255,0.12)' });
  pop(540, 470, a, () => {
    ctx.save(); ctx.shadowColor = 'rgba(184,227,90,0.55)'; ctx.shadowBlur = 50;
    text('積み上げ方', 540, 470, { size: 170, weight: 900, color: C.zunda });
    ctx.restore();
  });
  const n = 5, bw = 380, bh = 28, ox = 130, x0 = 540 - (bw + ox) / 2 - 40, by = 1100;
  const close = easeInOut(seg(lt, 2.7, 0.9)), pitch = lerp(84, 38, close);
  slab(x0 - 25, by, bw + 50, 36, ox, 'base', easeOut(seg(lt, 0.05, 0.4)));
  for (let i = 0; i < n; i++) {
    const p = easeOut(seg(lt, 0.2 + i * 0.1, 0.45));
    if (p <= 0) continue;
    const y = by - (i + 1) * pitch + Math.sin(lt * 2.4 + i * 0.9) * 5 * (1 - close) - (1 - p) * 120;
    if (close < 0.9) {   // チップの間の矢印
      ctx.save(); ctx.globalAlpha *= p * (1 - close) * 0.9; ctx.fillStyle = C.yellow;
      const ax = x0 + bw / 2, ay = y + bh + 10 + ((lt * 30) % 12);
      ctx.beginPath(); ctx.moveTo(ax - 16, ay); ctx.lineTo(ax + 16, ay); ctx.lineTo(ax, ay + 20); ctx.closePath(); ctx.fill();
      ctx.restore();
    }
    slab(x0, y, bw, bh, ox, 'dram', p);
    if (i === n - 1) topDots(x0, y, bw, ox, 8, 4, C.cu, p);
  }
  pop(900, 850, backOut(seg(lt, 0.9, 0.4)), () => {
    ctx.save(); ctx.translate(900, 850); ctx.rotate(0.14 + Math.sin(lt * 3) * 0.05);
    text('？', 0, 0, { size: 230, weight: 900, color: C.yellow, stroke: '#0b1020', sw: 26 });
    ctx.restore();
  });
}

// 1. 土台はベースダイのウェハ
function sceneWafer(lt) {
  heading(lt, null, '土台はウェハ');
  const cx = 500, cy = 735, R = 300, cell = 74;
  const a = easeOut(seg(lt, 0.15, 0.4));
  const hl = [0, -1];   // 注目するチップ(マス目の位置)
  const toScreen = (u, v) => [cx + u + 0.5 * v, cy - 0.31 * v];
  ctx.save(); ctx.globalAlpha *= a;
  for (const [dy, col] of [[18, '#39425f'], [0, '#8d9abd']]) {   // 厚み → 表面
    ctx.save(); ctx.transform(1, 0, 0.5, -0.31, cx, cy + dy);
    ctx.beginPath(); ctx.arc(0, 0, R, 0, Math.PI * 2); ctx.fillStyle = col; ctx.fill();
    if (dy === 0) {
      ctx.clip();
      for (let j = -5; j <= 4; j++) for (let i = -5; i <= 4; i++) {
        const u = i * cell + 5, v = j * cell + 5;
        if (Math.hypot(u + 32, v + 32) > R - 26) continue;
        ctx.fillStyle = (i === hl[0] && j === hl[1]) ? C.yellow : (i + j) % 2 ? '#a48cf5' : '#9a80f0';
        ctx.fillRect(u, v, 64, 64);
      }
    }
    ctx.restore();
  }
  text('ベースダイが並んだウェハ', 540, 880, { size: 36, weight: 800, color: '#c9b8ff' });
  ctx.restore();
  tag('切り分ける前の状態で、この上に積んでいく', 540, 512, { size: 36, alpha: easeOut(seg(lt, 0.5, 0.3)) });
  // 1個ぶんを拡大
  const z = seg(lt, 1.3, 0.5);
  if (z > 0) {
    const sx = 320, sy = 1050, sw = 360, so = 130, e = easeOut(z);
    const [ax, ay] = toScreen(hl[0] * cell + 5, hl[1] * cell + 5), [bx, by] = toScreen(hl[0] * cell + 69, hl[1] * cell + 5);
    ctx.save(); ctx.globalAlpha *= e; ctx.strokeStyle = C.yellow; ctx.lineWidth = 3; ctx.setLineDash([10, 8]);
    ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(sx, sy); ctx.moveTo(bx, by); ctx.lineTo(sx + sw, sy); ctx.stroke();
    ctx.restore();
    pop(sx + (sw + so) / 2, sy, 0.7 + 0.3 * backOut(z), () => {
      slab(sx, sy, sw, 44, so, 'base', e);
      topDots(sx, sy, sw, so, 9, 4, C.cu, e);
    });
    text('ベースダイ 1個ぶん（上面に接続用の端子）', 540, 1150, { size: 32, weight: 800, color: C.ink2, alpha: e });
  }
}

// 2. STEP1: つかむ
function scenePick(lt) {
  heading(lt, 'STEP 1', '良品チップをつかむ');
  const t1 = lineT('pick', 1);
  const a = easeOut(seg(lt, 0.15, 0.35));
  const px = 150, py = 1050, cw = 170, ch = 26, cox = 70;
  const chipX = (i, v) => px + 37.5 + i * 207.5 + v, chipTop = v => py - v * OB - ch;
  const tx = chipX(1, 24), tTop = chipTop(24);                 // つかむチップ(手前の列・中央)
  const down = easeInOut(seg(lt, t1, 0.8)), up = easeInOut(seg(lt, t1 + 1.25, 0.95));
  const hb = lerp(lerp(720, tTop + 2, down), 790, up);         // ヘッド下面の高さ
  const picked = lt > t1 + 0.85, cy = picked ? Math.min(tTop, hb - 2) : tTop;
  ctx.save(); ctx.globalAlpha *= a;
  slab(px, py, 660, 20, 200, 'tape');
  for (const v of [110, 24]) for (let i = 0; i < 3; i++) {
    if (v === 24 && i === 1) continue;
    slab(chipX(i, v), chipTop(v), cw, ch, cox, 'dram');
  }
  if (!picked) {   // ねらいを定める枠
    const pulse = 0.5 + 0.5 * Math.sin(lt * 9);
    ctx.save(); ctx.globalAlpha *= seg(lt, 0.5, 0.3) * (0.4 + 0.6 * pulse); ctx.strokeStyle = C.yellow; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.moveTo(tx - 6, tTop + 4); ctx.lineTo(tx + cox - 6, tTop - cox * OB - 4); ctx.lineTo(tx + cw + cox + 6, tTop - cox * OB - 4); ctx.lineTo(tx + cw + 6, tTop + 4); ctx.closePath(); ctx.stroke();
    ctx.restore();
  }
  slab(tx, cy, cw, ch, cox, 'dram');
  const hx = tx - 14, hTop = hb - 64 + 2.5;
  head(hx, hTop, 190, 64, 78, { shaft: Math.max(40, hTop - 597) });
  ctx.restore();
  // 吸着のしるし
  const grab = seg(lt, t1 + 0.8, 0.2) * (1 - seg(lt, t1 + 1.9, 0.3));
  if (grab > 0) for (const sgn of [-1, 1]) for (let k = 0; k < 2; k++) {
    const ph = (lt * 2.4 + k / 2) % 1, x = tx + cw / 2 + sgn * (cw / 2 + 34 + k * 22), y = cy + 20 - ph * 46;
    ctx.save(); ctx.globalAlpha *= grab * (1 - ph); ctx.strokeStyle = '#8ff3ff'; ctx.lineWidth = 5; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(x - 9, y + 10); ctx.lineTo(x, y); ctx.lineTo(x + 9, y + 10); ctx.stroke(); ctx.restore();
  }
  const aA = easeOut(seg(lt, 0.5, 0.3)) * (1 - seg(lt, t1 + 0.7, 0.2)), aB = seg(lt, t1 + 0.85, 0.25);
  if (aA > 0) tag('ボンダー ＝ チップを運んで載せる装置', 540, 512, { size: 36, alpha: aA });
  if (aB > 0) tag('真空で吸いつけて持ち上げる', 540, 512, { size: 38, alpha: aB, color: '#bff7ff', bg: 'rgba(143,243,255,0.16)' });
  text('切り分けて検査に合格したチップ（KGD）', 540, 1140, { size: 32, weight: 800, color: C.ink2, alpha: a });
}

// 3. STEP2: 位置合わせ
function sceneAlign(lt) {
  heading(lt, 'STEP 2', '位置をぴったり合わせる');
  const t1 = lineT('align', 1), t2 = lineT('align', 2);
  const a = easeOut(seg(lt, 0.15, 0.35));
  const bx = 250, by = 890, w = 400, ox = 140, cy = 690, chh = 34;
  const dx = lerp(lerp(54, 7, easeInOut(seg(lt, t1 + 0.2, 1.0))), 0, easeInOut(seg(lt, t1 + 1.5, 0.7)));
  const ok = dx < 0.6, col = ok ? C.ok : C.ng, x = bx + dx;
  ctx.save(); ctx.globalAlpha *= a;
  slab(bx, by, w, 40, ox, 'base');
  topDots(bx, by, w, ox, 9, 4, C.cu);
  // 位置のガイド線(下のチップの端 と 上のチップの端)
  ctx.save(); ctx.lineWidth = 4;
  for (const sx of [0, w]) {
    ctx.strokeStyle = 'rgba(255,255,255,0.5)'; ctx.setLineDash([8, 8]);
    ctx.beginPath(); ctx.moveTo(bx + sx, by - 4); ctx.lineTo(bx + sx, cy + chh + 4); ctx.stroke();
    ctx.strokeStyle = col; ctx.setLineDash([]);
    ctx.beginPath(); ctx.moveTo(x + sx, cy + chh + 2); ctx.lineTo(x + sx, cy + chh + 70); ctx.stroke();
  }
  ctx.restore();
  bumps(x, cy + chh + 6, w, 9, 6.5);
  slab(x, cy, w, chh, ox, 'dram');
  head(x + 77, cy - 17 - 50, 300, 50, 86, { shaft: 46 });
  // カメラ
  const cyc = 800;
  box(96, cyc - 32, 92, 64, 12, '#8792ab', '#4c5670', 4);
  ctx.beginPath(); ctx.moveTo(188, cyc - 16); ctx.lineTo(214, cyc - 26); ctx.lineTo(214, cyc + 26); ctx.lineTo(188, cyc + 16); ctx.closePath(); ctx.fillStyle = '#5d6884'; ctx.fill();
  ctx.fillStyle = Math.floor(lt * 3) % 2 ? '#ff5a5f' : '#7a2a2d'; ctx.beginPath(); ctx.arc(116, cyc - 14, 7, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = 'rgba(143,243,255,0.14)'; ctx.beginPath(); ctx.moveTo(214, cyc); ctx.lineTo(bx + 60, cy + chh); ctx.lineTo(bx + 60, by); ctx.closePath(); ctx.fill();
  text('カメラ', 142, cyc + 60, { size: 28, weight: 800, color: C.ink2 });
  ctx.restore();
  // ずれの表示
  const um = Math.max(0.5, dx / 54 * 12);
  ctx.save(); ctx.globalAlpha *= a;
  tag(ok ? `ずれ ${um.toFixed(1)}µm  OK！` : `ずれ ${um.toFixed(1)}µm  調整中…`, 540, 486, { size: 42, bg: ok ? C.ok : 'rgba(255,90,95,0.22)', color: ok ? C.dark : '#ffc9cb' });
  ctx.restore();
  // 髪の毛との比較(同じ縮尺)
  const ha = easeOut(seg(lt, t2, 0.4));
  if (ha > 0) {
    ctx.save(); ctx.globalAlpha *= ha; ctx.translate(0, (1 - ha) * 30);
    box(110, 988, 860, 186, 30, 'rgba(20,26,46,0.92)', 'rgba(255,255,255,0.16)', 2);
    ctx.beginPath(); ctx.arc(215, 1081, 70, 0, Math.PI * 2);
    const hg = ctx.createRadialGradient(195, 1060, 8, 215, 1081, 70); hg.addColorStop(0, '#7a5a40'); hg.addColorStop(1, '#2e1f14');
    ctx.fillStyle = hg; ctx.fill();
    text('髪の毛の太さ', 395, 1056, { size: 32, weight: 800, color: C.ink2 });
    text('約80µm', 395, 1104, { size: 38, weight: 900, color: C.ink });
    ctx.fillStyle = C.yellow; ctx.fillRect(640, 1026, 4, 110);
    ctx.beginPath(); ctx.moveTo(606, 1081); ctx.lineTo(628, 1069); ctx.lineTo(628, 1093); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(678, 1081); ctx.lineTo(656, 1069); ctx.lineTo(656, 1093); ctx.closePath(); ctx.fill();
    text('許されるずれ', 830, 1056, { size: 32, weight: 800, color: C.ink2 });
    text('1〜2µm', 830, 1104, { size: 42, weight: 900, color: C.yellow });
    ctx.restore();
  }
}

// 4. STEP3: はんだを溶かして接合(断面つきの拡大図)。絵は TC-NCF 方式の例(NCF フィルム+ヘッドで熱と圧力)
function sceneBond(lt) {
  heading(lt, 'STEP 3', 'はんだを溶かしてつなぐ');
  const t1 = lineT('bond', 1), t2 = lineT('bond', 2);
  const a = easeOut(seg(lt, 0.15, 0.35));
  const x0 = 120, w = 640, h = 110, ox = 150, yL = 930, n = 7;
  const heat = seg(lt, t1, 0.5) * (1 - seg(lt, t2 + 0.15, 0.6));
  const melt = easeInOut(seg(lt, t1 + 0.55, 0.8));
  const glow = seg(lt, t1 + 0.3, 0.5) * (1 - seg(lt, t2 + 0.2, 0.7));
  const gap = lerp(lerp(105, 50, easeInOut(seg(lt, 0.35, 0.9))), 44, melt), yU = yL - gap - h;
  const done = seg(lt, t2 + 0.35, 0.3);
  const tsv = (y) => { for (let i = 0; i < n; i++) { const cx = x0 + w * (i + 0.5) / n; const g = ctx.createLinearGradient(cx - 12, 0, cx + 12, 0); g.addColorStop(0, '#c9772a'); g.addColorStop(0.45, C.cuL); g.addColorStop(1, '#d98632'); ctx.fillStyle = g; ctx.fillRect(cx - 12, y, 24, h); } };
  ctx.save(); ctx.globalAlpha *= a;
  // 下のチップ
  slab(x0, yL, w, h, ox, 'dram');
  tsv(yL);
  topDots(x0, yL, w, ox, n, 3, C.cu, 1, 26);
  // 奥の列のバンプ
  ctx.save(); ctx.globalAlpha *= 0.55;
  for (let i = 0; i < n; i++) microBump(x0 + w * (i + 0.5) / n + 62, yU + h - 38, gap, melt, glow, 0.72);
  ctx.restore();
  // 上のチップ
  slab(x0, yU, w, h, ox, 'dram');
  tsv(yU);
  for (let i = 0; i < n; i++) {
    const cx = x0 + w * (i + 0.5) / n;
    ctx.fillStyle = C.cu; ctx.fillRect(cx - 27, yL - 8, 54, 8);   // パッド
    microBump(cx, yU + h, gap, melt, glow);
  }
  // NCF(非導電性フィルム): 上のチップの下面に貼ってあり、押しつけるとバンプのすき間を埋める
  const fh = Math.min(gap, 50), fy = yU + h, oy = -ox * OB;
  ctx.fillStyle = 'rgba(207,233,138,0.42)'; ctx.fillRect(x0, fy, w, fh);
  ctx.beginPath(); ctx.moveTo(x0 + w, fy); ctx.lineTo(x0 + w + ox, fy + oy); ctx.lineTo(x0 + w + ox, fy + fh + oy); ctx.lineTo(x0 + w, fy + fh); ctx.closePath();
  ctx.fillStyle = 'rgba(140,170,80,0.6)'; ctx.fill();
  const la = easeOut(seg(lt, 0.6, 0.3)) * (1 - seg(lt, t2 + 0.2, 0.25));
  text('NCF', x0 + w + ox + 14, fy + oy + 6, { size: 34, weight: 900, color: '#d9f09a', align: 'left', alpha: la });
  text('（フィルム）', x0 + w + ox + 6, fy + oy + 46, { size: 26, weight: 800, color: C.ink2, align: 'left', alpha: la });
  for (let i = 0; i < n; i++) {
    const cx = x0 + w * (i + 0.5) / n;
    if (done > 0) {   // つながったTSVを電気が通る
      const ph = (lt * 0.9 + i * 0.17) % 1;
      ctx.save(); ctx.globalAlpha *= done; ctx.shadowColor = '#fff7c2'; ctx.shadowBlur = 20; ctx.fillStyle = '#fffbe0';
      ctx.beginPath(); ctx.arc(cx, yU + 6 + ph * (2 * h + gap - 12), 9, 0, Math.PI * 2); ctx.fill(); ctx.restore();
    }
  }
  text('断面', x0 + 18, yL + h - 30, { size: 30, weight: 800, color: 'rgba(255,255,255,0.6)', align: 'left' });
  // ヘッド
  const hTop = yU - 12 - 56;
  head(x0 + 80, hTop, 520, 56, 110, { heat, shaft: 34 });
  ctx.restore();
  // 圧力の矢印
  const pa = seg(lt, t1 + 0.1, 0.3) * (1 - seg(lt, t2 + 0.3, 0.4));
  if (pa > 0) for (const ax of [x0 + 190, x0 + 610]) {
    const off = ((lt * 60) % 18);
    ctx.save(); ctx.globalAlpha *= pa; ctx.fillStyle = C.yellow;
    ctx.fillRect(ax - 9, hTop - 150 + off, 18, 46);
    ctx.beginPath(); ctx.moveTo(ax - 26, hTop - 104 + off); ctx.lineTo(ax + 26, hTop - 104 + off); ctx.lineTo(ax, hTop - 70 + off); ctx.closePath(); ctx.fill();
    ctx.restore();
  }
  tag('例：TC-NCF方式（1枚ずつ熱＋圧力）', 540, 486, { size: 36, alpha: easeOut(seg(lt, 0.3, 0.3)), bg: pa > 0.5 ? '#ff9a3d' : 'rgba(255,154,61,0.22)', color: pa > 0.5 ? C.dark : '#ffd2a6' });
  const aA = easeOut(seg(lt, 0.5, 0.3)) * (1 - seg(lt, t2 + 0.2, 0.25));
  if (aA > 0) tag('マイクロバンプ ＝ 銅の柱 ＋ はんだ', 540, 1120, { size: 36, alpha: aA, color: C.cuL, bg: 'rgba(243,162,74,0.16)' });
  if (done > 0) {
    pop(540, 1120, backOut(done), () => tag('はんだが固まり、上下のTSVがつながる', 540, 1120, { size: 36, bg: C.zunda, color: C.dark }));
    mark(true, 940, yL - gap / 2 - 60, 34, backOut(done));
  }
}

// 5. くり返し
function sceneRepeat(lt) {
  heading(lt, null, '1段ずつ、くり返す');
  const baseY = 1090, dw = 380, dh = 28, pitch = 40, n = 12, ox = 120, x0 = 110;
  const T0 = 0.45, DT = 0.27, FALL = 0.2, DROP = 240;
  const a = easeOut(seg(lt, 0.1, 0.3));
  ctx.save(); ctx.globalAlpha *= a;
  slab(x0 - 25, baseY, dw + 50, 40, ox, 'base');
  let landed = 0, headY = null;
  for (let i = 0; i < n; i++) {
    const tl = T0 + i * DT, p = seg(lt, tl - FALL, FALL), tyy = baseY - (i + 1) * pitch;
    if (p <= 0) continue;
    const y = tyy - (1 - easeOut(p)) * DROP;
    if (p >= 1) { landed = i + 1; bumps(x0, tyy + dh + 6, dw, 10, 4.5); }
    slab(x0, y, dw, dh, ox, 'dram');
    if (p >= 1 && i === landed - 1) { const fl = seg(lt, tl, 0.2); if (fl < 1) { ctx.fillStyle = `rgba(255,255,255,${0.55 * (1 - fl)})`; ctx.fillRect(x0, tyy, dw, dh); } }
    // ヘッドは落下中のチップについていき、載せたらすぐ次を取りに上がる
    if (p < 1) headY = y;
    else if (lt < tl + (DT - FALL)) headY = lerp(tyy, tyy - pitch - DROP, easeInOut(seg(lt, tl, DT - FALL)));
  }
  if (landed > 0) topDots(x0, baseY - landed * pitch, dw, ox, 8, 4, C.cu, 0.9);
  if (headY !== null && lt < T0 + (n - 1) * DT + 0.02) head(x0 + 58, headY - 11 - 40, 280, 40, 76, { shaft: 40, a: seg(headY, 470, 110) });
  ctx.restore();
  // 段数カウンター
  if (landed > 0) {
    const tl = T0 + (landed - 1) * DT, s = 1 + 0.18 * (1 - seg(lt, tl, 0.18));
    pop(880, 760, s, () => {
      text(String(landed), 902, 760, { size: 150, weight: 900, color: C.yellow, align: 'right' });
      text('段', 912, 784, { size: 70, weight: 900, color: C.yellow, align: 'left' });
    });
  }
  text('製品によって', 860, 890, { size: 32, weight: 800, color: C.ink2, alpha: a });
  text('8〜16段', 860, 940, { size: 46, weight: 900, color: C.ink, alpha: a });
}

// 6. 接合方式は2種類
function miniStack(x0, baseY, k, { gapFill = null, glow = 0, fillP = 0, alpha = 1 } = {}) {
  const dw = 230, dh = 22, pitch = 32, ox = 76;
  ctx.save(); ctx.globalAlpha *= alpha;
  slab(x0 - 14, baseY, dw + 28, 28, ox, 'base');
  for (let i = 0; i < k; i++) {
    const y = baseY - (i + 1) * pitch;
    if (gapFill) { ctx.fillStyle = gapFill; ctx.fillRect(x0, y + dh, dw * (fillP || 1), pitch - dh); }
    ctx.save(); if (glow > 0) { ctx.shadowColor = `rgba(255,200,90,${glow})`; ctx.shadowBlur = 16 * glow; }
    bumps(x0, y + dh + 5, dw, 8, 4, 1, glow > 0 ? `rgb(255,${Math.round(lerp(229, 200, glow))},${Math.round(lerp(240, 110, glow))})` : C.bump);
    ctx.restore();
    slab(x0, y, dw, dh, ox, 'dram');
  }
  ctx.restore();
  return { dw, dh, pitch, ox };
}
function sceneMethods(lt) {
  heading(lt, null, 'くっつけ方は2種類');
  const t1 = lineT('methods', 1), t2 = lineT('methods', 2);
  const a = easeOut(seg(lt, 0.15, 0.35));
  const aL = a * lerp(1, 0.32, seg(lt, t2 - 0.1, 0.3)), aR = a * lerp(lerp(1, 0.32, seg(lt, t1 - 0.1, 0.3)), 1, seg(lt, t2 - 0.1, 0.3));
  const baseY = 1000, n = 5;
  ctx.save(); ctx.globalAlpha *= a; ctx.fillStyle = 'rgba(255,255,255,0.10)'; ctx.fillRect(538, 470, 4, 700); ctx.restore();
  // 左: TC-NCF(1枚ずつ熱+圧力)
  ctx.save(); ctx.globalAlpha *= aL;
  tag('TC-NCF', 290, 506, { size: 46, bg: C.dramL, color: C.dark });
  const xL = 130, T0 = t1 + 0.15, DT = 0.42, ZM = 1.42;
  ctx.save(); ctx.translate(xL + 153, baseY + 28); ctx.scale(ZM, ZM); ctx.translate(-(xL + 153), -(baseY + 28));
  const kL = lt < T0 ? 1 : Math.min(n, 1 + Math.floor((lt - T0) / DT) + 1);
  const g = miniStack(xL, baseY, Math.max(0, kL - 1), { gapFill: '#cfe98a' });
  if (kL >= 1) {   // いちばん上の1枚はヘッドで押しつける
    const i = kL - 1, tyy = baseY - (i + 1) * g.pitch, tt = lt < T0 ? 1 : ((lt - T0) % DT) / DT, lastDone = lt > T0 + (n - 1) * DT + DT;
    const p = lastDone || lt < T0 ? 1 : easeOut(seg(tt, 0, 0.45)), y = tyy - (1 - p) * 120;
    const pressing = !lastDone && lt >= T0 && tt > 0.45;
    ctx.fillStyle = '#cfe98a'; ctx.fillRect(xL, y + g.dh, g.dw, g.pitch - g.dh);
    slab(xL, y, g.dw, g.dh, g.ox, 'dram');
    if (lt >= T0 && !lastDone) head(xL + 36, y - 7 - 34, 180, 34, 52, { heat: pressing ? 1 : 0, shaft: 44 });
  }
  ctx.restore();
  text('1枚のせるたびに', 290, 1082, { size: 34, weight: 800, color: C.ink });
  text('熱と圧力で接合', 290, 1128, { size: 34, weight: 800, color: C.ink });
  text('主な採用：Samsung・Micron', 290, 1172, { size: 26, weight: 800, color: C.ink3 });
  ctx.restore();
  // 右: MR-MUF(まとめて加熱 → 樹脂)
  ctx.save(); ctx.globalAlpha *= aR;
  tag('MR-MUF', 790, 506, { size: 46, bg: C.zunda, color: C.dark });
  const xR = 640, hot = seg(lt, t2 + 0.1, 0.4) * (1 - seg(lt, t2 + 1.15, 0.4)), fill = easeInOut(seg(lt, t2 + 1.25, 0.7));
  ctx.save(); ctx.translate(xR + 153, baseY + 28); ctx.scale(ZM, ZM); ctx.translate(-(xR + 153), -(baseY + 28));
  if (hot > 0) {   // 炉
    ctx.save(); ctx.globalAlpha *= hot; ctx.shadowColor = 'rgba(255,140,40,0.9)'; ctx.shadowBlur = 40;
    box(xR - 30, baseY - n * 32 - 78, 230 + 76 + 60, n * 32 + 122, 22, 'rgba(255,120,30,0.16)', '#ff9a3d', 6);
    ctx.restore();
    for (let k = 0; k < 3; k++) {   // 熱のゆらぎ
      const wx = xR + 60 + k * 90, ph = (lt * 1.6 + k * 0.3) % 1;
      ctx.save(); ctx.globalAlpha *= hot * (1 - ph); ctx.strokeStyle = '#ffb066'; ctx.lineWidth = 6; ctx.lineCap = 'round';
      ctx.beginPath(); const wy = baseY - n * 32 - 92 - ph * 40;
      ctx.moveTo(wx, wy); ctx.bezierCurveTo(wx + 22, wy - 16, wx - 22, wy - 32, wx, wy - 48); ctx.stroke(); ctx.restore();
    }
  }
  miniStack(xR, baseY, n, { glow: hot, gapFill: fill > 0 ? C.resin : null, fillP: fill });
  ctx.restore();
  text('まとめて加熱して接合', 790, 1082, { size: 34, weight: 800, color: C.ink });
  text('樹脂はあとから注入', 790, 1128, { size: 34, weight: 800, color: C.ink });
  text('主な採用：SK hynix', 790, 1172, { size: 26, weight: 800, color: C.ink3 });
  ctx.restore();
}

// 7. 次世代: ハイブリッドボンディング
function sceneHybrid(lt) {
  heading(lt, 'NEXT', '銅どうしを直接つなぐ', C.yellow);
  const t1 = lineT('hybrid', 1), t2 = lineT('hybrid', 2);
  const a = easeOut(seg(lt, 0.15, 0.35));
  const x0 = 150, w = 540, h = 56, ox = 110, n = 9;
  const pads = (y, top) => { ctx.fillStyle = C.cuL; for (let i = 0; i < n; i++) ctx.fillRect(x0 + w * (i + 0.5) / n - 17, top ? y : y + h - 9, 34, 9); };
  // いま: バンプ接合
  ctx.save(); ctx.globalAlpha *= a * lerp(1, 0.5, seg(lt, t1, 0.4));
  tag('いま：はんだのバンプでつなぐ', 430, 488, { size: 34 });
  const y1 = 600, g1 = 30;
  slab(x0, y1 + h + g1, w, h, ox, 'dram');
  for (let i = 0; i < n; i++) { const cx = x0 + w * (i + 0.5) / n; ctx.fillStyle = C.cu; ctx.fillRect(cx - 14, y1 + h, 28, 12); ctx.fillStyle = C.bump; rr(cx - 16, y1 + h + 11, 32, g1 - 11, 8); ctx.fill(); }
  slab(x0, y1, w, h, ox, 'dram');
  ctx.strokeStyle = C.ink2; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(x0 + w + ox + 14, y1 + h - ox * OB); ctx.lineTo(x0 + w + ox + 30, y1 + h - ox * OB); ctx.lineTo(x0 + w + ox + 30, y1 + h + g1 - ox * OB); ctx.lineTo(x0 + w + ox + 14, y1 + h + g1 - ox * OB); ctx.stroke();
  text('すき間', x0 + w + ox + 44, y1 + h + g1 / 2 - ox * OB - 20, { size: 32, weight: 800, color: C.ink2, align: 'left' });
  text('十数µm', x0 + w + ox + 44, y1 + h + g1 / 2 - ox * OB + 22, { size: 34, weight: 900, color: C.ink, align: 'left' });
  ctx.restore();
  // 次世代: 銅パッドどうしを直接
  const b = seg(lt, t1 - 0.1, 0.35);
  if (b > 0) {
    const yL = 1010, e = easeInOut(seg(lt, t1 + 0.35, 1.3)), yU = lerp(yL - h - 56, yL - h, e), touch = seg(lt, t1 + 1.65, 0.25);
    ctx.save(); ctx.globalAlpha *= b;
    tag('開発中：ハイブリッドボンディング', 430, 800, { size: 34, bg: 'rgba(255,216,77,0.20)', color: C.yellow });
    slab(x0, yL, w, h, ox, 'dram'); pads(yL, true);
    topDots(x0, yL, w, ox, n, 3, C.cuL, 1 - e, 20);
    slab(x0, yU, w, h, ox, 'dram'); pads(yU, false);
    if (touch > 0) {   // 貼り合わせ面が光る
      const fl = 1 - seg(lt, t1 + 1.9, 0.9);
      ctx.save(); ctx.shadowColor = '#fff2b0'; ctx.shadowBlur = 30; ctx.fillStyle = `rgba(255,246,200,${0.25 + 0.75 * fl})`; ctx.globalAlpha *= touch;
      ctx.fillRect(x0, yL - 3, w, 6); ctx.restore();
      text('すき間', x0 + w + ox + 44, yL - ox * OB - 20, { size: 32, weight: 800, color: C.ink2, align: 'left', alpha: touch });
      text('ほぼゼロ', x0 + w + ox + 44, yL - ox * OB + 24, { size: 38, weight: 900, color: C.yellow, align: 'left', alpha: touch });
    }
    ctx.restore();
  }
  if (lt > t2 - 0.1) pop(540, 1132, backOut(seg(lt, t2 - 0.1, 0.35)), () => tag('薄くできて、熱も逃がしやすい', 540, 1132, { size: 40, bg: C.zunda, color: C.dark }));
}

// 8. なぜ難しい: 薄いチップの反り
function warpedDie(x0, y, w, h, ox, A) {   // 両端が A だけ浮いた(反った)チップ
  const N = 28, off = u => -A * (2 * u - 1) * (2 * u - 1), k = KIND.dram, oy = -ox * OB;
  const P = (u, dy, dep) => [x0 + u * w + (dep ? ox : 0), y + off(u) + dy + (dep ? oy : 0)];
  const poly = (pts, fill) => { ctx.beginPath(); pts.forEach(([px, py], i) => i ? ctx.lineTo(px, py) : ctx.moveTo(px, py)); ctx.closePath(); ctx.fillStyle = fill; ctx.fill(); };
  const us = Array.from({ length: N + 1 }, (_, i) => i / N), rev = us.slice().reverse();
  poly([...us.map(u => P(u, 0, false)), ...rev.map(u => P(u, 0, true))], k.top);
  poly([P(1, 0, false), P(1, 0, true), P(1, h, true), P(1, h, false)], k.side);
  poly([...us.map(u => P(u, 0, false)), ...rev.map(u => P(u, h, false))], vgrad(y - A, y + h, k.f0, k.f1));
  return off;
}
function sceneWarp(lt) {
  heading(lt, null, 'なぜ難しい？');
  const t1 = lineT('warp', 1);
  const a = easeOut(seg(lt, 0.1, 0.35));
  const x0 = 170, dw = 560, dh = 30, ox = 150, baseY = 1060, pitch = 58, n = 9, yW = baseY - 3 * pitch;
  const hb = lerp(730, yW, easeInOut(seg(lt, t1 + 0.3, 1.15)));              // ヘッド下面
  const grow = easeOut(seg(lt, 0.5, 0.9)) * (46 + Math.sin(lt * 5) * 3);
  const A = Math.min(grow, Math.max(0, yW - hb)), flat = A < 1.5 && lt > t1;
  ctx.save(); ctx.globalAlpha *= a;
  slab(x0 - 30, baseY, dw + 60, 44, ox, 'base');
  for (let i = 0; i < 2; i++) { const y = baseY - (i + 1) * pitch; bumps(x0, y + dh + 14, dw, n, 9); slab(x0, y, dw, dh, ox, 'dram'); }
  topDots(x0, baseY - 2 * pitch, dw, ox, n, 3, C.cu, 0.9, 16);
  // 反ったチップとそのバンプ
  const off = u => -A * (2 * u - 1) * (2 * u - 1);
  for (let i = 0; i < n; i++) {
    const u = (i + 0.5) / n, lift = -off(u), open = lift > 7;
    ctx.fillStyle = open ? C.ng : (flat ? C.ok : C.bump);
    ctx.beginPath(); ctx.arc(x0 + dw * u, yW + dh + 14 + off(u), 9, 0, Math.PI * 2); ctx.fill();
  }
  warpedDie(x0, yW, dw, dh, ox, A);
  if (lt > t1) head(x0 + 45, hb - 9 - 50, 500, 50, 120, { shaft: 36, a: seg(lt, t1 + 0.05, 0.25) });
  ctx.restore();
  const aA = easeOut(seg(lt, 1.0, 0.3)) * (1 - seg(lt, t1 + 0.9, 0.3));
  if (aA > 0) {
    tag('端が浮いて、バンプが届かない', 540, 512, { size: 40, alpha: aA * (1 - seg(lt, t1 - 0.1, 0.25)), bg: 'rgba(255,90,95,0.22)', color: '#ffc9cb' });
    for (const sgn of [-1, 1]) mark(false, x0 + dw / 2 + sgn * (dw / 2 + 46), yW + dh + 16, 26, aA * backOut(seg(lt, 1.0, 0.3)));
  }
  if (flat) {
    const p = seg(lt, t1 + 1.45, 0.3);
    pop(540, 512, backOut(p), () => tag('押さえて平らにしながら接合', 540, 512, { size: 40, bg: C.zunda, color: C.dark }));
  }
  text('厚さ数十µmのチップは、紙のように反る', 540, 1152, { size: 30, weight: 800, color: C.ink3, alpha: a });
}

// 9. まとめ
function sceneEnd(lt) {
  endCard(lt, [['1', '良品チップをつかむ', C.dramL], ['2', 'カメラで位置を合わせる', C.ok], ['3', 'はんだを溶かして接合する', C.cu], ['4', '8〜16段くり返す', C.yellow]],
    '方式：TC-NCF／MR-MUF／ハイブリッド');
}

SCENES_BY_EP.stacking = { hook: sceneHook, wafer: sceneWafer, pick: scenePick, align: sceneAlign, bond: sceneBond, repeat: sceneRepeat, methods: sceneMethods, hybrid: sceneHybrid, warp: sceneWarp, end: sceneEnd };
window.DRAW = SCENES_BY_EP.stacking;
