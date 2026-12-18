// 「HBMのつくりかた」(製造プロセス全体)のシーン。共通の部品は lib.js
// ---------- シーン ----------
// 0. つかみ
function sceneHook(lt) {
  const a = backOut(seg(lt, 0.1, 0.5));
  // 積層チップ(斜視図)
  const n = 6, bw = 380, bh = 28, pitch = 38, ox = 130, x0 = 540 - (bw + ox) / 2, by = 1018;
  const fl = Math.sin(lt * 2.2) * 8;
  slab(x0 - 25, by + fl, bw + 50, 36, ox, 'base', easeOut(seg(lt, 0.05, 0.4)));
  for (let i = 0; i < n; i++) {
    const p = easeOut(seg(lt, 0.15 + i * 0.07, 0.4));
    if (p <= 0) continue;
    const y = by - (i + 1) * pitch + fl - (1 - p) * 160;
    slab(x0, y, bw, bh, ox, 'dram', p);
    if (i === n - 1) topDots(x0, y, bw, ox, 8, 4, C.cu, p);
  }
  pop(540, 520, a, () => {
    ctx.save(); ctx.shadowColor = 'rgba(184,227,90,0.55)'; ctx.shadowBlur = 50;
    text('HBM', 540, 510, { size: 250, weight: 900, color: C.zunda });
    ctx.restore();
  });
  text('High Bandwidth Memory', 540, 658, { size: 44, weight: 800, color: C.ink2, alpha: seg(lt, 0.5, 0.3) });
  tag('AIに欠かせない超高速メモリ', 540, 330, { size: 40, alpha: easeOut(seg(lt, 0.3, 0.3)), bg: 'rgba(255,255,255,0.12)' });
  const q = lineT('hook', 1);
  if (lt > q) {
    const s = backOut(seg(lt, q, 0.35));
    pop(540, 1122, s, () => {
      ctx.save(); ctx.translate(540, 1122); ctx.rotate(-0.04); ctx.translate(-540, -1122);
      text('どうやって作る？', 540, 1122, { size: 96, weight: 900, color: C.yellow, stroke: '#0b1020', sw: 22 });
      ctx.restore();
    });
  }
}

// 1. HBMってなに？
function sceneWhat(lt) {
  heading(lt, null, 'HBMってなに？');
  const baseY = 1050, dw = 440, dh = 40, pitch = 54, n = 8, ox = 150, x0 = 195, cols = 9;
  slab(x0 - 30, baseY, dw + 60, 54, ox, 'base', easeOut(seg(lt, 0.15, 0.3)));
  for (let i = 0; i < n; i++) {
    const p = easeOut(seg(lt, 0.4 + i * 0.26, 0.4));
    if (p <= 0) continue;
    const y = baseY - (i + 1) * pitch - (1 - p) * 260;
    bumps(x0, y + dh + 7, dw, 12, 5.5, p);
    slab(x0, y, dw, dh, ox, 'dram', p);
    if (i === n - 1) topDots(x0, y, dw, ox, cols, 4, C.cu, p);
  }
  // TSV(貫通電極)を透かして見せる + データの流れ
  const tv = seg(lt, 2.7, 0.5), top = baseY - n * pitch;
  if (tv > 0) {
    ctx.save(); ctx.globalAlpha *= tv;
    for (let k = 0; k < cols; k++) {
      const x = x0 + dw * (k + 0.5) / cols;
      ctx.fillStyle = 'rgba(243,162,74,0.9)'; ctx.fillRect(x - 4, top + 2, 8, n * pitch - 2);
      const ph = (lt * 0.9 + rnd(k) * 3) % 1, dir = k % 2 ? 1 : -1;
      const yy = dir > 0 ? lerp(top, baseY, ph) : lerp(baseY, top, ph);
      ctx.save(); ctx.shadowColor = '#fff7c2'; ctx.shadowBlur = 18; ctx.fillStyle = '#fffbe0';
      ctx.beginPath(); ctx.arc(x, yy, 8, 0, Math.PI * 2); ctx.fill(); ctx.restore();
    }
    ctx.restore();
  }
  // ラベル
  const la = easeOut(seg(lt, 1.6, 0.4));
  ctx.save(); ctx.globalAlpha *= la;
  const bx = x0 + dw + ox + 20, bot = baseY - 14;
  ctx.strokeStyle = C.dramL; ctx.lineWidth = 5; ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(bx, top - 60); ctx.lineTo(bx + 20, top - 60); ctx.lineTo(bx + 20, bot - 60); ctx.lineTo(bx, bot - 60); ctx.stroke();
  text('DRAM', bx + 36, (top + bot) / 2 - 90, { size: 46, weight: 900, color: C.dramL, align: 'left' });
  text('8〜16枚', bx + 36, (top + bot) / 2 - 32, { size: 40, weight: 800, color: C.ink, align: 'left' });
  text('ベースダイ（制御用ロジック）', x0 + (dw + ox) / 2, baseY + 96, { size: 36, weight: 800, color: '#c9b8ff' });
  ctx.restore();
  const b = lineT('what', 1);
  if (lt > b - 0.1) pop(540, 468, backOut(seg(lt, b - 0.1, 0.35)), () =>
    tag('データの通り道 1,000本以上！', 540, 468, { size: 42, bg: C.yellow, color: C.dark }));
}

// シリコンのブロック(切り口つき斜視図)。正面が断面、上面が回路面
function siBlock(x0, top, w, bot, ox, cl, gradBot) {
  slab(x0, top, w, bot - top, ox, 'si', 1, { front: vgrad(top, gradBot || bot, C.siL, C.siD) });
  ctx.fillStyle = '#1b2a5c'; ctx.fillRect(x0, top, w, cl);
  ctx.fillStyle = '#6fa0ff';
  for (let i = 0; i < Math.floor((w - 16) / 19.5); i++) ctx.fillRect(x0 + 8 + i * 19.5, top + 9 + (i % 3) * 8, 12, 5);
  onTop(x0, top, ox, 300, () => {   // 上面の配線パターン
    ctx.fillStyle = 'rgba(111,160,255,0.35)';
    for (let j = 0; j < 5; j++) for (let i = 0; i < 12; i++) ctx.fillRect(14 + i * (w - 28) / 12, 28 + j * 56 + (i % 2) * 14, (w - 28) / 12 - 16, 8);
  });
}

// 2. STEP1: TSV
function sceneTsv(lt) {
  heading(lt, 'STEP 1', '穴をあけて銅を埋める');
  const x0 = 110, w = 700, top = 712, cl = 40, bot = 1072, depth = 270, n = 6, vw = 46, ox = 170, rows = [0, 112, 218];
  const tE = lineT('tsv', 1), tF = lineT('tsv', 2), tL = lineT('tsv', 3), tP = lineT('tsv', 4);
  const a = easeOut(seg(lt, 0.2, 0.4));
  ctx.save(); ctx.globalAlpha *= a;
  siBlock(x0, top, w, bot, ox, cl);
  text('断面', x0 + 24, bot - 36, { size: 34, weight: 800, color: 'rgba(255,255,255,0.55)', align: 'left' });
  text('シリコン', x0 + w - 24, bot - 36, { size: 34, weight: 800, color: 'rgba(255,255,255,0.55)', align: 'right' });
  for (let i = 0; i < n; i++) {
    const cx = x0 + w * (i + 0.5) / n;
    const pe = easeInOut(seg(lt, tE + i * 0.05, 1.35)), pf = easeInOut(seg(lt, tF + i * 0.04, 0.9));
    if (pe <= 0) continue;
    // 上面の穴(奥の列ほど小さく見える)
    onTop(x0, top, ox, 300, () => {
      for (const v of rows) {
        ctx.beginPath(); ctx.arc(cx - x0, v, vw / 2, 0, v === 0 ? Math.PI : Math.PI * 2);
        ctx.fillStyle = '#070b18'; ctx.globalAlpha = a * seg(pe, 0, 0.15); ctx.fill();
        if (pf > 0.85) { ctx.beginPath(); ctx.arc(cx - x0, v, vw / 2 - 4, 0, v === 0 ? Math.PI : Math.PI * 2); ctx.fillStyle = C.cuL; ctx.globalAlpha = a * seg(pf, 0.85, 0.15); ctx.fill(); }
      }
    });
    // 断面の穴あけ → 銅埋め込み
    const d = depth * pe;
    ctx.fillStyle = '#070b18'; ctx.fillRect(cx - vw / 2, top, vw, d);
    if (pe < 1) {   // エッチング中の光
      ctx.save(); ctx.shadowColor = '#8ff3ff'; ctx.shadowBlur = 24; ctx.fillStyle = '#c8fbff';
      ctx.beginPath(); ctx.ellipse(cx, top + d, vw / 2, 7, 0, 0, Math.PI * 2); ctx.fill(); ctx.restore();
      for (let k = 0; k < 4; k++) {
        const ph = (lt * 3 + rnd(i * 9 + k)) % 1;
        ctx.fillStyle = `rgba(200,251,255,${0.8 * (1 - ph)})`;
        ctx.beginPath(); ctx.arc(cx + (rnd(i * 5 + k) - 0.5) * vw * 0.7, top + d - ph * Math.min(d, 90), 3.5, 0, Math.PI * 2); ctx.fill();
      }
    }
    if (pf > 0) {
      const hh = depth * pf, g = ctx.createLinearGradient(cx - vw / 2, 0, cx + vw / 2, 0);
      g.addColorStop(0, '#c9772a'); g.addColorStop(0.45, C.cuL); g.addColorStop(1, '#d98632');
      ctx.fillStyle = g; ctx.fillRect(cx - vw / 2 + 4, top + depth - hh, vw - 8, hh);
    }
    if (lt > tP) {   // 電気が流れる
      for (let k = 0; k < 2; k++) {
        const ph = ((lt - tP) * 1.3 + k * 0.5 + i * 0.13) % 1;
        ctx.save(); ctx.shadowColor = '#fff7c2'; ctx.shadowBlur = 20; ctx.fillStyle = '#fffbe0'; ctx.globalAlpha *= seg(lt, tP, 0.2);
        ctx.beginPath(); ctx.arc(cx, top + 8 + ph * (depth - 16), 9, 0, Math.PI * 2); ctx.fill(); ctx.restore();
      }
    }
  }
  ctx.restore();
  // 説明タグ
  const aE = seg(lt, tE, 0.25) * (1 - seg(lt, tF - 0.1, 0.2)), aF = seg(lt, tF, 0.25) * (1 - seg(lt, tL - 0.1, 0.2));
  if (aE > 0) tag('① エッチングで深い穴をあける', 540, 520, { size: 40, alpha: aE });
  if (aF > 0) tag('② 銅めっきで穴を埋める', 540, 520, { size: 40, alpha: aF, bg: 'rgba(243,162,74,0.25)' });
  if (lt > tL - 0.05) {
    pop(540, 522, backOut(seg(lt, tL - 0.05, 0.35)), () => {
      text('TSV', 330, 526, { size: 104, weight: 900, color: C.cu, stroke: '#0b1020', sw: 16 });
      text('シリコン貫通電極', 470, 506, { size: 46, weight: 900, color: C.ink, align: 'left' });
      text('Through-Silicon Via', 472, 560, { size: 30, weight: 800, color: C.ink3, align: 'left' });
    });
  }
  if (lt > tP) tag('太さはわずか数µm（髪の毛の1/10以下）', 540, 1134, { size: 36, alpha: easeOut(seg(lt, tP + 0.1, 0.3)), color: C.cuL, bg: 'rgba(243,162,74,0.16)' });
}

// 3. STEP2: 薄化
function sceneThin(lt) {
  heading(lt, 'STEP 2', 'ウェハを薄く削る');
  const x0 = 120, w = 700, top = 680, cl = 36, n = 6, vw = 46, ox = 140, tsvBot = 850, rows = [0, 112, 218];
  const g = easeInOut(seg(lt, 0.9, 2.1));
  const bot = lerp(1075, 840, g);
  const a = easeOut(seg(lt, 0.15, 0.35));
  ctx.save(); ctx.globalAlpha *= a;
  siBlock(x0, top, w, bot, ox, cl, 1075);
  for (let i = 0; i < n; i++) {
    const cx = x0 + w * (i + 0.5) / n, gr = ctx.createLinearGradient(cx - vw / 2, 0, cx + vw / 2, 0);
    gr.addColorStop(0, '#c9772a'); gr.addColorStop(0.45, C.cuL); gr.addColorStop(1, '#d98632');
    ctx.fillStyle = gr; ctx.fillRect(cx - vw / 2 + 4, top, vw - 8, tsvBot - top);
    onTop(x0, top, ox, 300, () => {
      ctx.fillStyle = C.cuL;
      for (const v of rows) { ctx.beginPath(); ctx.arc(cx - x0, v, vw / 2 - 4, 0, v === 0 ? Math.PI : Math.PI * 2); ctx.fill(); }
    });
    if (g >= 1) {   // 露出したTSVの先端が光る
      const fl = 1 - seg(lt, 3.0, 0.7);
      ctx.save(); ctx.shadowColor = '#fff2b0'; ctx.shadowBlur = 26; ctx.fillStyle = `rgba(255,246,200,${0.35 + 0.65 * fl})`;
      ctx.fillRect(cx - vw / 2 + 4, bot, vw - 8, tsvBot - bot); ctx.restore();
    }
  }
  // 砥石
  const ga = seg(lt, 0.45, 0.3) * (1 - seg(lt, 3.0, 0.3));
  if (ga > 0) {
    const gx = x0 + w / 2 + Math.sin((lt - 0.5) * 4.2) * 220, gw = 300, gy = bot + 4;
    ctx.save(); ctx.globalAlpha *= ga;
    box(gx - gw / 2, gy, gw, 64, 18, vgrad(gy, gy + 64, '#e6ebf5', '#8792ab'), '#4c5670', 4);
    ctx.save(); rr(gx - gw / 2, gy, gw, 64, 18); ctx.clip(); ctx.strokeStyle = 'rgba(40,48,70,0.55)'; ctx.lineWidth = 7;
    for (let k = -2; k < 14; k++) { const xx = gx - gw / 2 + k * 30 + ((lt * 260) % 30); ctx.beginPath(); ctx.moveTo(xx, gy); ctx.lineTo(xx - 22, gy + 64); ctx.stroke(); }
    ctx.restore();
    box(gx - 22, gy + 64, 44, 60, 6, '#6a7592');
    for (let k = 0; k < 16; k++) {   // 火花
      const ph = (lt * 2.6 + rnd(k)) % 1, dir = rnd(k + 40) < 0.5 ? -1 : 1;
      const sx = gx + dir * (gw / 2 - 10 + ph * (60 + rnd(k + 9) * 90)), sy = gy + 6 + ph * ph * (60 + rnd(k + 3) * 70);
      ctx.fillStyle = `rgba(255,${200 + Math.floor(rnd(k) * 50)},110,${1 - ph})`;
      ctx.beginPath(); ctx.arc(sx, sy, 5 * (1 - ph) + 1.5, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }
  ctx.restore();
  // 厚さ表示
  const um = Math.round(lerp(775, 40, g));
  ctx.save(); ctx.globalAlpha *= a;
  text('厚さ', 300, 524, { size: 44, weight: 800, color: C.ink2, align: 'right' });
  text(`約${um}µm`, 330, 520, { size: 92, weight: 900, color: g >= 1 ? C.yellow : C.ink, align: 'left' });
  ctx.restore();
  // 髪の毛との比較(同じ縮尺: 2px = 1µm)
  const ha = easeOut(seg(lt, 3.05, 0.4));
  if (ha > 0) {
    ctx.save(); ctx.globalAlpha *= ha; ctx.translate(0, (1 - ha) * 30);
    box(110, 890, 860, 280, 30, 'rgba(255,255,255,0.07)', 'rgba(255,255,255,0.14)', 2);
    const baseY = 1072;
    ctx.beginPath(); ctx.arc(300, baseY - 80, 80, 0, Math.PI * 2);
    const hg = ctx.createRadialGradient(275, baseY - 105, 10, 300, baseY - 80, 80); hg.addColorStop(0, '#7a5a40'); hg.addColorStop(1, '#2e1f14');
    ctx.fillStyle = hg; ctx.fill();
    text('髪の毛の断面', 300, 1108, { size: 32, weight: 800, color: C.ink2 });
    text('約80µm', 300, 1144, { size: 30, weight: 800, color: C.ink3 });
    die(520, baseY - 80, 380, 80, 'dram');
    text('削ったチップ', 710, 1108, { size: 32, weight: 800, color: C.ink2 });
    text('約40µm', 710, 1144, { size: 30, weight: 900, color: C.yellow });
    text('＞', 440, baseY - 70, { size: 60, weight: 900, color: C.ink });
    ctx.restore();
  }
}

// 4. STEP3: 積層
function sceneStack(lt) {
  heading(lt, 'STEP 3', '良品だけを積む');
  const tA = lineT('stack', 1), tB = lineT('stack', 2);
  const xs = [90, 300, 510, 720], cw = 170, ch = 36, tox = 56, ty = 548, bad = 2;
  // 検査トレイ
  const a = easeOut(seg(lt, 0.2, 0.35));
  ctx.save(); ctx.globalAlpha *= a;
  xs.forEach((x, i) => {
    const tt = tA + 0.1 + i * 0.3, judged = lt > tt + 0.22, mx = x + (cw + tox) / 2, my = ty - tox * OB - 38;
    if (i === bad) {
      const drop = easeIn(seg(lt, tt + 0.6, 0.5));
      ctx.save(); ctx.translate(x + cw / 2, ty + ch / 2 + drop * 140); ctx.rotate(drop * 0.5); ctx.globalAlpha *= 1 - drop;
      slab(-cw / 2, -ch / 2, cw, ch, tox, judged ? 'ng' : 'dram');
      ctx.restore();
      if (judged && drop < 1) mark(false, mx, my, 28, backOut(seg(lt, tt + 0.22, 0.25)) * (1 - drop));
    } else {
      slab(x, ty, cw, ch, tox, 'dram', lt > tB ? 0.45 : 1);
      if (judged) mark(true, mx, my, 28, backOut(seg(lt, tt + 0.22, 0.25)));
    }
    const sp = seg(lt, tt, 0.22);   // スキャン線
    if (sp > 0 && sp < 1) { ctx.fillStyle = 'rgba(255,255,255,0.9)'; ctx.fillRect(x + cw * sp - 3, ty - 8, 6, ch + 16); }
  });
  ctx.restore();
  if (lt > tA + 1.15) tag('KGD ＝ 検査に合格した良品チップ', 540, 652, { size: 34, alpha: easeOut(seg(lt, tA + 1.15, 0.3)) * (1 - seg(lt, tB - 0.05, 0.25)), color: C.ok, bg: 'rgba(79,224,138,0.14)' });
  // 積み上げ
  const baseY = 1092, dw = 440, dh = 38, pitch = 52, n = 6, ox = 140, x0 = 250;
  slab(x0 - 30, baseY, dw + 60, 48, ox, 'base', a);
  for (let i = 0; i < n; i++) {
    const t0 = tB + 0.05 + i * 0.26, p = seg(lt, t0, 0.36);
    if (p <= 0) continue;
    const e = easeInOut(p), tyy = baseY - (i + 1) * pitch;
    if (p >= 1) bumps(x0, tyy + dh + 7, dw, 12, 5.5);
    slab(lerp(xs[[0, 1, 3][i % 3]], x0, e), lerp(ty, tyy, e), lerp(cw, dw, e), lerp(ch, dh, e), lerp(tox, ox, e), 'dram');
    if (p >= 1) topDots(x0, tyy, dw, ox, 9, 4, C.cu, 0.9);
    const fl = seg(lt, t0 + 0.36, 0.25);
    if (p >= 1 && fl < 1) { ctx.fillStyle = `rgba(255,255,255,${0.5 * (1 - fl)})`; ctx.fillRect(x0, tyy, dw, dh); }
  }
  if (lt > tB + 0.3) {
    const k = Math.min(n, Math.floor((lt - tB - 0.05 - 0.36) / 0.26) + 1);
    if (k > 0) text(`${k}枚目`, 920, baseY - k * pitch + 19, { size: 40, weight: 900, color: C.yellow });
  }
}

// 5. STEP4: 封止
function sceneMold(lt) {
  heading(lt, 'STEP 4', '樹脂で固める');
  const tA = lineT('mold', 1), tB = lineT('mold', 2);
  const baseY = 1072, dw = 460, dh = 38, pitch = 54, n = 8, ox = 140, x0 = 280, gapH = pitch - dh, oy = -ox * OB;
  const a = easeOut(seg(lt, 0.15, 0.35));
  const cure = easeInOut(seg(lt, tB, 0.9));
  const mix = (c0, c1, k) => { const p = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16)); const A = p(c0), B = p(c1); return `rgb(${A.map((v, i) => Math.round(lerp(v, B[i], k))).join(',')})`; };
  const resinCol = mix(C.resin, '#39435e', cure), resinSide = mix('#b98628', '#1e2536', cure);
  ctx.save(); ctx.globalAlpha *= a;
  slab(x0 - 35, baseY, dw + 70, 54, ox, 'base');
  for (let i = 0; i < n; i++) {
    const y = baseY - (i + 1) * pitch;
    // すき間に流れ込む樹脂(正面 → 側面)
    const pf = easeInOut(seg(lt, tA + 0.05 + (i % 4) * 0.07, 1.15));
    if (pf > 0) {
      ctx.fillStyle = resinCol; ctx.fillRect(x0, y + dh, dw * pf, gapH);
      const ps = seg(pf, 0.8, 0.2);
      if (ps > 0) {
        ctx.beginPath(); ctx.moveTo(x0 + dw, y + dh); ctx.lineTo(x0 + dw + ox * ps, y + dh + oy * ps); ctx.lineTo(x0 + dw + ox * ps, y + pitch + oy * ps); ctx.lineTo(x0 + dw, y + pitch); ctx.closePath();
        ctx.fillStyle = resinSide; ctx.fill();
      }
    }
    bumps(x0, y + dh + gapH / 2, dw, 13, 6);
    slab(x0, y, dw, dh, ox, 'dram');
    if (i === n - 1) topDots(x0, y, dw, ox, 9, 4, C.cu, 0.9);
  }
  // 全体を包むモールド(正面は半透明にして中のチップを透かす)
  if (cure > 0) {
    const top = baseY - n * pitch - 22;
    slab(x0 - 42, top + 10, dw + 60, baseY - top - 10, ox + 30, 'mold', easeOut(seg(lt, tB, 0.5)), { fa: 0.5 });
  }
  ctx.restore();
  // 注入ノズル
  const na = seg(lt, tA - 0.1, 0.25) * (1 - seg(lt, tB - 0.15, 0.25));
  if (na > 0) {
    ctx.save(); ctx.globalAlpha *= na;
    box(76, 770, 120, 70, 14, '#8792ab', '#4c5670', 4);
    ctx.beginPath(); ctx.moveTo(196, 788); ctx.lineTo(242, 805); ctx.lineTo(196, 822); ctx.closePath(); ctx.fillStyle = '#8792ab'; ctx.fill();
    for (let k = 0; k < 3; k++) {
      const ph = (lt * 2 + k / 3) % 1;
      ctx.fillStyle = `rgba(232,179,75,${1 - ph})`; ctx.beginPath(); ctx.arc(242 + ph * 34, 805 + ph * 6, 9 - ph * 3, 0, Math.PI * 2); ctx.fill();
    }
    text('樹脂', 136, 806, { size: 32, weight: 900, color: C.dark });
    ctx.restore();
    tag('すき間に液状の樹脂を流し込む', 540, 486, { size: 38, alpha: na, color: '#ffe2a6', bg: 'rgba(232,179,75,0.18)' });
  }
  if (lt > tB + 0.1) {
    pop(540, 486, backOut(seg(lt, tB + 0.1, 0.35)), () => tag('熱で固めて、がっちり保護！', 540, 486, { size: 40, bg: C.zunda, color: C.dark }));
    for (let k = 0; k < 6; k++) {   // きらめき
      const ph = seg(lt, tB + 0.5 + k * 0.08, 0.6); if (ph <= 0 || ph >= 1) continue;
      const sx = x0 - 20 + rnd(k + 2) * (dw + 40), sy = baseY - 40 - rnd(k + 20) * (n * pitch - 40), r = 26 * Math.sin(ph * Math.PI);
      ctx.fillStyle = '#ffffff'; ctx.beginPath();
      ctx.moveTo(sx, sy - r); ctx.quadraticCurveTo(sx, sy, sx + r, sy); ctx.quadraticCurveTo(sx, sy, sx, sy + r); ctx.quadraticCurveTo(sx, sy, sx - r, sy); ctx.quadraticCurveTo(sx, sy, sx, sy - r); ctx.fill();
    }
  }
  text('※ 方式はメーカーで異なる（MR-MUF / TC-NCF など）', 540, 1162, { size: 28, weight: 800, color: C.ink3, alpha: a });
}

// 6. 実装
function hbmBlock(x, bottom, w, h, ox, a) {   // 封止済みHBM(斜視図)
  slab(x, bottom - h, w, h, ox, 'mold', a);
  ctx.save(); ctx.globalAlpha *= a;
  const n = 6, p = (h - 26) / n;
  die(x + 5, bottom - 18, w - 10, 14, 'base');
  for (let i = 0; i < n; i++) die(x + 8, bottom - 20 - (i + 1) * p, w - 16, p - 4, 'dram');
  ctx.restore();
}
function scenePkg(lt) {
  heading(lt, 'FINISH', 'GPUのとなりに実装', C.yellow);
  const tB = lineT('pkg', 1);
  const a = easeOut(seg(lt, 0.15, 0.35));
  const zoom = () => { ctx.translate(540, 1120); ctx.scale(1.15, 1.15); ctx.translate(-540, -1120); };
  // 基板 / インターポーザ / チップの配置(v は奥行き方向のずれ)
  const sx = 150, sw = 650, sy = 1050, sh = 46, sox = 130;
  const ix = sx + 47, iw = 570, ih = 32, iox = 104, iy = sy - 13 * OB - 6 - ih;
  const on = (v, h) => iy - v * OB - 4 - h;          // インターポーザ上、奥行き v に置いた高さ h の部品の上端
  const gx = ix + 187, gw = 240, gh = 66, gox = 60, gv = 22;
  const hw = 120, hh = 96, hox = 34, hxL = ix + 18, hxR = ix + iw - 18 - hw;
  ctx.save(); ctx.globalAlpha *= a; zoom();
  bumps(sx + 10, sy + sh + 15, sw - 20, 12, 12, 1, '#cfd6e4');
  slab(sx, sy, sw, sh, sox, 'sub');
  bumps(ix + 8, iy + ih + 3, iw - 16, 24, 3, 1, '#cfd6e4');
  slab(ix, iy, iw, ih, iox, 'itp');
  // インターポーザ内の配線
  ctx.strokeStyle = 'rgba(243,162,74,0.85)'; ctx.lineWidth = 3.5;
  const wires = [[hxL + hw / 2, gx + 40], [hxR + hw / 2, gx + gw - 40]];
  for (const [xa, xb] of wires) { ctx.beginPath(); ctx.moveTo(xa, iy + 5); ctx.lineTo(xa, iy + 19); ctx.lineTo(xb, iy + 19); ctx.lineTo(xb, iy + 5); ctx.stroke(); }
  // 奥のHBM → GPU → 手前のHBM の順に描く
  const hbm = (x, v, t0) => { const p = easeOut(seg(lt, t0, 0.5)); if (p > 0) hbmBlock(x + v, on(v, 0) - (1 - p) * 300, hw, hh, hox, p); return p; };
  const pL = hbm(hxL, 58, 0.6); hbm(hxR, 58, 0.75);
  const gp = easeOut(seg(lt, 0.3, 0.4)), gy = on(gv, gh) - (1 - gp) * 120;
  slab(gx + gv, gy, gw, gh, gox, 'gpu', gp);
  text('GPU', gx + gv + gw / 2, gy + gh / 2 + 2, { size: 44, weight: 900, color: '#27314f', alpha: gp });
  hbm(hxL, 6, 0.9); const pR = hbm(hxR, 6, 1.05);
  const ly = on(58, hh) - hox * OB - 30;
  text('HBM', hxL + 6 + (hw + 52 + hox) / 2, ly, { size: 40, weight: 900, color: C.zunda, alpha: pL });
  text('HBM', hxR + 6 + (hw + 52 + hox) / 2, ly, { size: 40, weight: 900, color: C.zunda, alpha: pR });
  ctx.restore();
  text('インターポーザ（中継基板）の上に並べる', 540, 1166, { size: 32, weight: 800, color: C.ink2, alpha: a });
  if (lt > tB) {
    // データの往復
    ctx.save(); zoom();
    for (const [xa, xb] of wires) for (let k = 0; k < 3; k++) {
      const ph = ((lt - tB) * 1.6 + k / 3) % 1, q = k % 2 ? 1 - ph : ph;
      const len = 14 + Math.abs(xb - xa) + 14, d = q * len; let px, py;
      if (d < 14) { px = xa; py = iy + 5 + d; } else if (d < len - 14) { px = xa + Math.sign(xb - xa) * (d - 14); py = iy + 19; } else { px = xb; py = iy + 19 - (d - (len - 14)); }
      ctx.save(); ctx.shadowColor = '#fff7c2'; ctx.shadowBlur = 16; ctx.fillStyle = '#fffbe0'; ctx.beginPath(); ctx.arc(px, py, 7, 0, Math.PI * 2); ctx.fill(); ctx.restore();
    }
    ctx.restore();
    // 紙吹雪
    const cols = [C.zunda, C.yellow, C.dramL, '#ff8fb1', '#ffffff'];
    for (let k = 0; k < 46; k++) {
      const tt = lt - tB, ang = -Math.PI / 2 + (rnd(k) - 0.5) * 2.4, sp = 500 + rnd(k + 50) * 700;
      const x = 540 + Math.cos(ang) * sp * tt * 0.9, y = 700 + Math.sin(ang) * sp * tt + 620 * tt * tt;
      ctx.save(); ctx.translate(x, y); ctx.rotate(tt * (4 + rnd(k + 7) * 8)); ctx.globalAlpha = clamp(1.6 - tt);
      ctx.fillStyle = cols[k % cols.length]; ctx.fillRect(-9, -5, 18, 10); ctx.restore();
    }
    pop(540, 560, backOut(seg(lt, tB, 0.4)), () => {
      ctx.save(); ctx.translate(540, 560); ctx.rotate(-0.05); ctx.translate(-540, -560);
      text('完成！', 540, 560, { size: 150, weight: 900, color: C.yellow, stroke: '#0b1020', sw: 26 });
      ctx.restore();
    });
  } else {
    tag('GPUのまわりにHBMを並べる', 540, 520, { size: 38, alpha: easeOut(seg(lt, 0.5, 0.3)) * (1 - seg(lt, tB - 0.15, 0.15)) });
  }
}

// 7. なぜ難しい？
function sceneYield(lt) {
  heading(lt, null, 'なぜ難しい？');
  const tA = lineT('yield', 0), tB = lineT('yield', 1), tC = lineT('yield', 2);
  const baseY = 1085, dw = 340, dh = 28, pitch = 38, n = 12, ox = 110, x0 = 90, bad = 6;
  const a = easeOut(seg(lt, 0.1, 0.35));
  ctx.save(); ctx.globalAlpha *= a;
  slab(x0 - 20, baseY, dw + 40, 42, ox, 'base');
  for (let i = 0; i < n; i++) {
    const y = baseY - (i + 1) * pitch;
    let kind = 'dram';
    if (i === bad && lt > tA + 0.35 && (lt > tA + 0.95 || Math.floor((lt - tA - 0.35) * 10) % 2 === 0)) kind = 'ng';
    if (lt > tB + Math.abs(i - bad) * 0.07) kind = 'ng';
    bumps(x0, y + dh + 5, dw, 10, 4.5);
    slab(x0, y, dw, dh, ox, kind);
  }
  ctx.restore();
  const by = baseY - (bad + 1) * pitch + dh / 2 - ox * OB / 2, lx = x0 + dw + ox;
  if (lt > tA + 0.35) {
    const s = backOut(seg(lt, tA + 0.35, 0.3));
    mark(false, lx + 44, by, 30, s);
    text('1段だけ接合不良', lx + 86, by, { size: 44, weight: 900, color: C.ng, align: 'left', alpha: seg(lt, tA + 0.4, 0.2) * (1 - seg(lt, tB, 0.2)) });
  }
  if (lt > tB + 0.25) {
    pop(805, 940, backOut(seg(lt, tB + 0.25, 0.35)), () => {
      ctx.save(); ctx.translate(805, 940); ctx.rotate(-0.10);
      box(-190, -70, 380, 140, 18, 'rgba(255,90,95,0.14)', C.ng, 8);
      text('全部NG', 0, 4, { size: 86, weight: 900, color: C.ng });
      ctx.restore();
    });
  }
  if (lt > tC) {
    const p = easeOut(seg(lt, tC, 0.35));
    ctx.save(); ctx.globalAlpha *= p; ctx.translate(0, (1 - p) * 20);
    box(580, 470, 440, 220, 26, 'rgba(255,255,255,0.08)', 'rgba(255,255,255,0.16)', 2);
    text('1段ごとの接合成功率', 800, 512, { size: 34, weight: 800, color: C.ink2 });
    text('99%でも12段積むと', 800, 562, { size: 34, weight: 800, color: C.ink2 });
    text('約89%', 800, 634, { size: 80, weight: 900, color: C.yellow });
    ctx.restore();
  }
}

// 8. まとめ
function sceneEnd(lt) {
  endCard(lt, [['1', '穴をあけて銅を埋める（TSV）', C.cu], ['2', 'ウェハを薄く削る', C.dramL], ['3', '良品だけを積み上げる', C.ok], ['4', '樹脂で固める', C.resin]],
    '→ GPUのとなりに載せて完成！');
}

SCENES_BY_EP.process = { hook: sceneHook, what: sceneWhat, tsv: sceneTsv, thin: sceneThin, stack: sceneStack, mold: sceneMold, pkg: scenePkg, yield: sceneYield, end: sceneEnd };
window.DRAW = SCENES_BY_EP.process;
