// 「HBMのつくりかた 完全版」: 2本(process / stacking)のシーンを流用し、章立てを組み直した版。
// scenes_process.js と scenes_stacking.js の後に読み込む。
// 新しく描くのは「5ステップの地図」「回路をつくる」「ベースダイってなに？」「まとめ」で、
// 流用するシーンは見出し・文言・字幕タイミングを完全版の章立てに合わせて差し替える。
const P = SCENES_BY_EP.process, S = SCENES_BY_EP.stacking;
const C_CELL = '#5fe0c4';   // 回路(トランジスタ・キャパシタ)の色
KIND.wire = { f0: '#3a4f8f', f1: '#273766', top: '#6f86c9', side: '#1c2850', hi: '#8fa4e0' };
KIND.gate = { f0: '#e6ebf5', f1: '#9aa5bf', top: '#ffffff', side: '#6d7894', hi: '#ffffff' };

// fn を描くあいだだけ見出し・文言を差し替える。
// heads: 元のバッジ(なければタイトル) → [新バッジ, 新タイトル]、texts: 元の文字列 → 新しい文字列
function retitle(fn, heads, texts = {}) {
  return lt => {
    window.HEADING_HOOK = (badge, title) => heads[badge || title] || [badge, title];
    window.TEXT_HOOK = str => texts[str] || str;
    try { fn(lt); } finally { window.HEADING_HOOK = null; window.TEXT_HOOK = null; }
  };
}

// 斜め上から見たウェハ。cellColor(i, j) がそのマスの色(null なら塗らない)
function isoWafer(cx, cy, R, cell, cellColor, surface = ['#c8d2ea', '#7c89ad']) {
  for (const [dy, kind] of [[20, 'edge'], [0, 'top']]) {
    ctx.save(); ctx.transform(1, 0, 0.5, -0.31, cx, cy + dy);
    ctx.beginPath(); ctx.arc(0, 0, R, 0, Math.PI * 2);
    if (kind === 'edge') { ctx.fillStyle = '#3d465f'; ctx.fill(); ctx.restore(); continue; }
    const g = ctx.createRadialGradient(-R * 0.3, R * 0.3, 10, 0, 0, R); g.addColorStop(0, surface[0]); g.addColorStop(1, surface[1]);
    ctx.fillStyle = g; ctx.fill(); ctx.clip();
    const n = Math.ceil(R / cell) + 1;
    for (let j = -n; j < n; j++) for (let i = -n; i < n; i++) {
      const u = i * cell + 3, v = j * cell + 3;
      if (Math.hypot(u + cell / 2, v + cell / 2) > R - cell * 0.4) continue;
      const col = cellColor(i, j);
      if (col) { ctx.fillStyle = col; ctx.fillRect(u, v, cell - 6, cell - 6); }
    }
    ctx.restore();
  }
}

// 地図に描く小さな斜視図(中心 cx, cy)
function roadmapIcon(i, cx, cy) {
  if (i === 0) {          // 回路をつくる
    const x = cx - 110, y = cy - 10, w = 170, ox = 60;
    slab(x, y, w, 50, ox, 'si');
    for (let k = 0; k < 3; k++) {
      const gx = x + w * (k + 0.5) / 3;
      ctx.fillStyle = '#9fe0ff'; ctx.fillRect(gx - 26, y + 2, 14, 8); ctx.fillRect(gx + 12, y + 2, 14, 8);
      slab(gx - 9, y - 12, 18, 12, 10, 'gate');
      ctx.fillStyle = C_CELL; ctx.fillRect(gx + 14, y - 58, 12, 50);
    }
  } else if (i === 1) {   // 穴をあけて銅を埋める
    const x = cx - 115, y = cy - 50, w = 180, h = 96, ox = 62;
    slab(x, y, w, h, ox, 'si');
    for (let k = 0; k < 4; k++) {
      const vx = x + w * (k + 0.5) / 4, g = ctx.createLinearGradient(vx - 9, 0, vx + 9, 0);
      g.addColorStop(0, '#c9772a'); g.addColorStop(0.45, C.cuL); g.addColorStop(1, '#d98632');
      ctx.fillStyle = g; ctx.fillRect(vx - 9, y, 18, h * 0.72);
    }
    topDots(x, y, w, ox, 4, 2, C.cuL, 1, 9);
  } else if (i === 2) {   // 薄く削る
    const x = cx - 115, w = 180, ox = 62, yT = cy - 50, yB = cy + 22;
    ctx.save(); ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 3; ctx.setLineDash([8, 7]);
    ctx.strokeRect(x, yT, w, yB + 24 - yT); ctx.restore();
    slab(x, yB, w, 24, ox, 'si');
    const ay = yT + 10;
    ctx.fillStyle = C.yellow; ctx.fillRect(cx - 34, ay, 16, 26);
    ctx.beginPath(); ctx.moveTo(cx - 48, ay + 26); ctx.lineTo(cx - 4, ay + 26); ctx.lineTo(cx - 26, ay + 48); ctx.closePath(); ctx.fill();
  } else {                // 積む / 固める
    const x = cx - 105, w = 160, ox = 58, base = cy + 40;
    slab(x - 10, base, w + 20, 18, ox, 'base');
    for (let k = 0; k < 4; k++) slab(x, base - (k + 1) * 24, w, 16, ox, 'dram');
    if (i === 3) topDots(x, base - 4 * 24, w, ox, 4, 2, C.cu, 1, 8);
    else slab(x - 16, base - 4 * 24 - 10, w + 26, 4 * 24 + 10, ox + 10, 'mold', 1, { fa: 0.5 });
  }
}

// 作り方は5ステップ(この先の地図)
function sceneRoadmap(lt) {
  heading(lt, null, '作り方は5ステップ');
  const A = SC.roadmap.lines[1], B = SC.roadmap.lines[2], s0 = SC.roadmap.start;
  const dA = A.end - A.start, dB = B.end - B.start;
  const hiT = [A.start - s0, A.start - s0 + dA / 2, B.start - s0, B.start - s0 + dB / 3, B.start - s0 + dB * 2 / 3];
  const items = [['1', '回路をつくる', '前工程', C_CELL], ['2', '穴をあける', 'TSV', C.cu], ['3', '削る', '薄化', C.dramL], ['4', '積む', '積層', C.ok], ['5', '固める', '封止', C.resin]];
  items.forEach(([nn, label, sub, col], i) => {
    const x = 80, y = 455 + i * 146, w = 920, h = 134;
    const appear = easeOut(seg(lt, 0.2 + i * 0.1, 0.35)), hi = seg(lt, hiT[i], 0.2);
    if (appear <= 0) return;
    const s = 1 + 0.04 * hi * (1 - seg(lt, hiT[i] + 0.2, 0.35));
    pop(x + w / 2, y + h / 2, s, () => {
      ctx.save(); ctx.globalAlpha *= appear * lerp(0.45, 1, hi);
      box(x, y, w, h, 28, hi > 0 ? 'rgba(255,255,255,0.10)' : 'rgba(255,255,255,0.05)', hi > 0 ? col : 'rgba(255,255,255,0.14)', hi > 0 ? 5 : 2);
      ctx.beginPath(); ctx.arc(x + 66, y + h / 2, 38, 0, Math.PI * 2); ctx.fillStyle = col; ctx.fill();
      text(nn, x + 66, y + h / 2 + 2, { size: 46, weight: 900, color: C.dark });
      text(label, x + 126, y + h / 2 - 14, { size: 48, weight: 900, color: C.ink, align: 'left' });
      text(sub, x + 128, y + h / 2 + 34, { size: 28, weight: 800, color: C.ink3, align: 'left' });
      if (i === 3) tag('くわしく解説', 560, y + h / 2, { size: 28, color: C.ok, bg: 'rgba(79,224,138,0.16)', pad: 18 });
      ctx.save(); ctx.translate(x + 770, y + h / 2); ctx.scale(0.62, 0.62); roadmapIcon(i, 0, 0); ctx.restore();
      ctx.restore();
    });
  });
}

// STEP 1: 回路をつくる(DRAM の前工程)
function sceneFab(lt) {
  heading(lt, 'STEP 1', '回路をつくる');
  const t2 = rawT('fab', 2), t3 = rawT('fab', 3), t4 = rawT('fab', 4), t5 = rawT('fab', 5);
  // ウェハ全体 → チップに回路の模様ができていく
  const wa = easeOut(seg(lt, 0.15, 0.4)) * (1 - seg(lt, t3 - 0.35, 0.3));
  if (wa > 0) {
    const pat = seg(lt, t2 - 0.3, 1.6);
    ctx.save(); ctx.globalAlpha *= wa;
    isoWafer(540, 780, 320, 60, (i, j) => {
      const k = clamp(pat * 1.6 - (i + j + 12) / 24);
      return k > 0 ? `rgba(63,140,255,${0.25 + 0.6 * k})` : 'rgba(30,40,80,0.18)';
    });
    // 光で模様を写すイメージの光の帯
    if (pat > 0 && pat < 1) {
      const bx = lerp(140, 940, pat);
      const g = ctx.createLinearGradient(bx - 60, 0, bx + 60, 0);
      g.addColorStop(0, 'rgba(255,255,255,0)'); g.addColorStop(0.5, 'rgba(220,240,255,0.35)'); g.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = g; ctx.fillRect(bx - 60, 640, 120, 300);
    }
    text('シリコンウェハ（直径30cm）', 540, 950, { size: 34, weight: 800, color: C.ink2 });
    text('ここに数百個のチップぶんの回路をまとめてつくる', 540, 1000, { size: 28, weight: 800, color: C.ink3, alpha: seg(lt, t2, 0.3) });
    ctx.restore();
  }
  // 断面の拡大: トランジスタ → キャパシタ
  const ba = easeOut(seg(lt, t3 - 0.2, 0.4));
  if (ba > 0) {
    const x0 = 170, w = 620, ox = 150, yS = 880, hS = 150, n = 4;
    ctx.save(); ctx.globalAlpha *= ba;
    slab(x0, yS, w, hS, ox, 'si');
    text('断面', x0 + 18, yS + hS - 28, { size: 28, weight: 800, color: 'rgba(255,255,255,0.6)', align: 'left' });
    for (let i = 0; i < n; i++) {
      const cx = x0 + w * (i + 0.5) / n;
      const tr = easeOut(seg(lt, t3 + i * 0.12, 0.35)), cp = easeOut(seg(lt, t4 + i * 0.12, 0.7));
      if (tr > 0) {
        ctx.save(); ctx.globalAlpha *= tr;
        ctx.fillStyle = '#9fe0ff'; ctx.fillRect(cx - 62, yS + 2, 38, 20); ctx.fillRect(cx + 24, yS + 2, 38, 20);   // ソース・ドレイン
        slab(cx - 22, yS - 30, 44, 30, 22, 'gate');                                                              // ゲート
        ctx.restore();
      }
      if (cp > 0) {
        const H = 210 * cp, yb = yS - 40, g = ctx.createLinearGradient(cx + 26, 0, cx + 58, 0);
        ctx.fillStyle = C.cu; ctx.fillRect(cx + 37, yb, 10, 40);                                                 // 接続のプラグ
        g.addColorStop(0, '#2f9c86'); g.addColorStop(0.45, '#8ff5dd'); g.addColorStop(1, '#38b39a');
        ctx.fillStyle = g; ctx.fillRect(cx + 26, yb - H, 32, H);
        ctx.beginPath(); ctx.ellipse(cx + 42, yb - H, 16, 6, 0, 0, Math.PI * 2); ctx.fillStyle = '#c9fff2'; ctx.fill();
      }
    }
    ctx.restore();
    const a3 = easeOut(seg(lt, t3, 0.3)), a4 = easeOut(seg(lt, t4, 0.3));
    if (a3 > 0) tag('トランジスタ ＝ スイッチ', 540, 500, { size: 36, alpha: a3, color: '#cfefff', bg: 'rgba(159,224,255,0.16)' });
    if (a4 > 0) tag('キャパシタ ＝ 電気をためる', 540, 574, { size: 36, alpha: a4, color: '#c9fff2', bg: 'rgba(95,224,196,0.18)' });
    const ab = easeOut(seg(lt, t4 + 1.0, 0.3)) * (1 - seg(lt, t5 - 0.15, 0.2));
    if (ab > 0) text('1ビット ＝ トランジスタ1個 ＋ キャパシタ1個', 540, 1090, { size: 32, weight: 800, color: C.ink, alpha: ab });
  }
  // 成膜 → 露光 → エッチング のくり返し
  const la = easeOut(seg(lt, t5, 0.3));
  if (la > 0) {
    const k = Math.floor((lt - t5) * 2.4) % 3, names = ['膜をつける', '模様を写す', '削る'], xs = [235, 540, 845];
    ctx.save(); ctx.globalAlpha *= la;
    names.forEach((nm, i) => {
      tag(nm, xs[i], 1090, { size: 32, bg: i === k ? C.yellow : 'rgba(255,255,255,0.10)', color: i === k ? C.dark : C.ink2, pad: 22 });
      if (i < 2) text('→', (xs[i] + xs[i + 1]) / 2, 1092, { size: 34, weight: 900, color: C.ink3 });
    });
    text('↻ これを数百工程くり返す', 540, 1152, { size: 30, weight: 800, color: C.yellow });
    ctx.restore();
  }
}

// STEP 2: TSV(1本目のシーン)に「回路のあと・配線の前」を足す
const tsvBase = retitle(P.tsv, { 'STEP 1': ['STEP 2', '穴をあけて銅を埋める'] });
function sceneTsvFull(lt) {
  tsvBase(lt);
  const c1 = rawT('tsv', 1), c2 = rawT('tsv', 2), c6 = rawT('tsv', 6);
  const pa = seg(lt, c1, 0.25) * (1 - seg(lt, c2 - 0.1, 0.2));
  if (pa > 0) tag('回路（トランジスタ・キャパシタ）ができたウェハ', 540, 520, { size: 34, alpha: pa, color: '#c9fff2', bg: 'rgba(95,224,196,0.18)' });
  // そのあと上に配線を重ねる(sceneTsv のブロックと同じ位置)
  const x0 = 110, w = 700, top = 712, ox = 170;
  for (let k = 0; k < 2; k++) {
    const p = easeOut(seg(lt, c6 + 0.1 + k * 0.4, 0.4));
    if (p <= 0) continue;
    const y = top - (k + 1) * 13 - (1 - p) * 50;
    slab(x0, y, w, 12, ox, 'wire', p);
    ctx.save(); ctx.globalAlpha *= p; ctx.fillStyle = C.cu;
    for (let i = 0; i < 14; i++) ctx.fillRect(x0 + 120 + i * 40 + (k % 2) * 20, y + 4, 22, 4);
    ctx.restore();
  }
  const wa = easeOut(seg(lt, c6 + 0.9, 0.3));
  if (wa > 0) text('配線層', x0 + 14, top - 12, { size: 24, weight: 900, color: '#ffffff', align: 'left', alpha: wa });
}

// STEP 4 の前置き: ベースダイってなに？
function sceneBase(lt) {
  heading(lt, 'STEP 4', 'ベースダイってなに？');
  const t1 = rawT('base', 1), t2 = rawT('base', 2), t3 = rawT('base', 3), t4 = rawT('base', 4), t5 = rawT('base', 5);
  const aA = easeOut(seg(lt, 0.15, 0.4)) * (1 - seg(lt, t4 - 0.3, 0.3));
  if (aA > 0) {
    ctx.save(); ctx.globalAlpha *= aA;
    const bx = 110, bw = 400, by = 1000, box_ = 130;
    // DRAM の積層(少し暗く)とベースダイ(光らせる)
    const glow = seg(lt, t1, 0.3) * (0.6 + 0.4 * Math.sin(lt * 5));
    ctx.save(); ctx.shadowColor = `rgba(167,139,250,${glow})`; ctx.shadowBlur = 40 * glow;
    slab(bx, by, bw, 46, box_, 'base'); ctx.restore();
    for (let k = 0; k < 6; k++) slab(bx + 20, by - (k + 1) * 40, bw - 40, 26, box_ - 10, 'dram', lt > t1 ? 0.5 : 1);
    // GPU
    slab(720, 975, 220, 72, 70, 'gpu');
    text('GPU', 830, 1013, { size: 40, weight: 900, color: '#27314f' });
    // データの流れ: DRAM ↔ ベースダイ ↔ GPU
    const fa = seg(lt, t2, 0.3);
    if (fa > 0) {
      ctx.save(); ctx.globalAlpha *= fa; ctx.shadowColor = '#fff7c2'; ctx.shadowBlur = 16; ctx.fillStyle = '#fffbe0';
      for (let c = 0; c < 4; c++) {
        const x = bx + 20 + (bw - 40) * (c + 0.5) / 4, ph = (lt * 0.8 + c * 0.27) % 1, yy = c % 2 ? lerp(by, by - 240, ph) : lerp(by - 240, by, ph);
        ctx.beginPath(); ctx.arc(x, yy, 7, 0, Math.PI * 2); ctx.fill();
      }
      for (let k = 0; k < 3; k++) {
        const ph = (lt * 0.9 + k / 3) % 1, back = k % 2, q = back ? 1 - ph : ph;
        ctx.beginPath(); ctx.arc(lerp(bx + bw + 10, 720, q), by + 24, 8, 0, Math.PI * 2); ctx.fill();
      }
      ctx.restore();
      ctx.strokeStyle = 'rgba(255,251,224,0.5)'; ctx.lineWidth = 3; ctx.setLineDash([10, 8]);
      ctx.beginPath(); ctx.moveTo(bx + bw + 10, by + 24); ctx.lineTo(720, by + 24); ctx.stroke(); ctx.setLineDash([]);
    }
    if (lt > t1) pop(310, 1104, backOut(seg(lt, t1, 0.35)), () => tag('ベースダイ', 310, 1104, { size: 38, bg: C.base, color: C.dark }));
    text('DRAM', 680, by - 170, { size: 38, weight: 900, color: C.dramL, align: 'left', alpha: seg(lt, t1, 0.3) });
    // 役割
    const ra = easeOut(seg(lt, t2, 0.35));
    if (ra > 0) {
      ctx.save(); ctx.globalAlpha *= ra;
      box(90, 470, 900, 200, 26, 'rgba(255,255,255,0.07)', 'rgba(167,139,250,0.5)', 2);
      ['・DRAMへの読み書きを取りまとめる', '・GPUとデータをやりとりする', '・テストや修理のための回路も入る'].forEach((s, i) =>
        text(s, 130, 515 + i * 56, { size: 36, weight: 800, color: C.ink, align: 'left', alpha: seg(lt, t2 + 0.3 + i * 0.6, 0.3) }));
      ctx.restore();
    }
    ctx.restore();
  }
  // 別のウェハでつくる
  const bA = easeOut(seg(lt, t4 - 0.2, 0.4));
  if (bA > 0) {
    ctx.save(); ctx.globalAlpha *= bA;
    isoWafer(290, 700, 180, 44, () => 'rgba(63,140,255,0.85)');
    isoWafer(790, 700, 180, 44, () => 'rgba(167,139,250,0.9)', ['#d9dcef', '#8a90b0']);
    text('DRAMのウェハ', 290, 830, { size: 36, weight: 900, color: C.dramL });
    text('積み上げるチップ', 290, 876, { size: 28, weight: 800, color: C.ink3 });
    text('ベースウェハ', 790, 830, { size: 36, weight: 900, color: '#c9b8ff' });
    text('ベースダイが並んだウェハ', 790, 876, { size: 28, weight: 800, color: C.ink3 });
    ctx.restore();
    const fa = easeOut(seg(lt, t5, 0.35));
    if (fa > 0) {
      tag('HBM4世代から：ロジック半導体の工場（ファウンドリ）で製造も', 540, 990, { size: 30, alpha: fa, color: '#e2d8ff', bg: 'rgba(167,139,250,0.2)', pad: 22 });
      text('※ ベースダイにもTSVがあり、薄く削られる', 540, 1062, { size: 28, weight: 800, color: C.ink3, alpha: fa });
    }
  }
}

function sceneFullEnd(lt) {
  endCard(lt, [['1', '回路をつくる（DRAMの前工程）', C_CELL], ['2', '穴をあけて銅を埋める（TSV）', C.cu], ['3', 'ウェハを薄く削る', C.dramL],
    ['4', '良品をベースウェハに積む', C.ok], ['5', '樹脂で固める', C.resin]],
    '→ GPUのとなりに載せて完成！', { y0: 460, gap: 124, rh: 108, fy: 1112 });
}

// TSV シーンの字幕は1本目より増えている(回路のあと/配線の前)ので、元の番号 1〜4 を実際の番号に対応づける
LINE_MAP.tsv = { 1: 2, 2: 3, 3: 4, 4: 5 };

SCENES_BY_EP.full = {
  hook: P.hook, what: P.what, roadmap: sceneRoadmap,
  fab: sceneFab,
  tsv: sceneTsvFull,
  thin: retitle(P.thin, { 'STEP 2': ['STEP 3', 'ウェハを薄く削る'] }),
  // STEP 4(積み上げ)は積み上げ方の動画のシーンで詳しく。番号を 4-1, 4-2 … に振り直す
  base: sceneBase,
  wafer: retitle(S.wafer, { '土台はウェハ': ['STEP 4', '土台はベースウェハ'] }, { 'ベースダイが並んだウェハ': 'ベースウェハ（ベースダイが並んだウェハ）' }),
  pick: retitle(S.pick, { 'STEP 1': ['STEP 4-1', '良品チップをつかむ'] }),
  align: retitle(S.align, { 'STEP 2': ['STEP 4-2', '位置をぴったり合わせる'] }),
  bond: retitle(S.bond, { 'STEP 3': ['STEP 4-3', 'はんだを溶かしてつなぐ'] }),
  repeat: retitle(S.repeat, { '1段ずつ、くり返す': ['STEP 4-4', '1段ずつ、くり返す'] }),
  methods: retitle(S.methods, { 'くっつけ方は2種類': ['STEP 4', 'くっつけ方は2種類'] }),
  mold: retitle(P.mold, { 'STEP 4': ['STEP 5', '樹脂で固める'] }),
  pkg: P.pkg,
  // 難しさは2つの動画のものをまとめて1つの章に
  yield: retitle(P.yield, { 'なぜ難しい？': ['難しさ 1', '1段の失敗が命取り'] }),
  warp: retitle(S.warp, { 'なぜ難しい？': ['難しさ 2', '薄いチップは反る'] }),
  hybrid: S.hybrid,
  end: sceneFullEnd,
};
window.DRAW = SCENES_BY_EP.full;
