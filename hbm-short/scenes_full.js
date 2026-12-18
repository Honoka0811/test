// 「HBMのつくりかた 完全版」: 2本(process / stacking)のシーンを流用し、章立てを組み直した版。
// scenes_process.js と scenes_stacking.js の後に読み込む。新しく描くのは「4ステップの地図」と「まとめ」だけで、
// 流用するシーンは見出し(STEP 番号など)を完全版の章立てに合わせて差し替える。
const P = SCENES_BY_EP.process, S = SCENES_BY_EP.stacking;

// fn を描くあいだだけ見出しを差し替える。map は 元のバッジ/タイトル → [新バッジ, 新タイトル]
function retitle(fn, map) {
  return lt => {
    window.HEADING_HOOK = (badge, title) => map[badge || title] || [badge, title];
    try { fn(lt); } finally { window.HEADING_HOOK = null; }
  };
}

// 4ステップの地図に描く小さな斜視図
function roadmapIcon(i, cx, cy) {
  if (i === 0) {          // 穴をあけて銅を埋める
    const x = cx - 115, y = cy - 50, w = 180, h = 96, ox = 62;
    slab(x, y, w, h, ox, 'si');
    for (let k = 0; k < 4; k++) {
      const vx = x + w * (k + 0.5) / 4, g = ctx.createLinearGradient(vx - 9, 0, vx + 9, 0);
      g.addColorStop(0, '#c9772a'); g.addColorStop(0.45, C.cuL); g.addColorStop(1, '#d98632');
      ctx.fillStyle = g; ctx.fillRect(vx - 9, y, 18, h * 0.72);
    }
    topDots(x, y, w, ox, 4, 2, C.cuL, 1, 9);
  } else if (i === 1) {   // 薄く削る
    const x = cx - 115, w = 180, ox = 62, yT = cy - 50, yB = cy + 22;
    ctx.save(); ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 3; ctx.setLineDash([8, 7]);
    ctx.strokeRect(x, yT, w, yB + 24 - yT); ctx.restore();
    slab(x, yB, w, 24, ox, 'si');
    const ay = yT + 10;
    ctx.fillStyle = C.yellow;
    ctx.fillRect(cx - 34, ay, 16, 26);
    ctx.beginPath(); ctx.moveTo(cx - 48, ay + 26); ctx.lineTo(cx - 4, ay + 26); ctx.lineTo(cx - 26, ay + 48); ctx.closePath(); ctx.fill();
  } else if (i === 2) {   // 積む
    const x = cx - 105, w = 160, ox = 58, base = cy + 40;
    slab(x - 10, base, w + 20, 18, ox, 'base');
    for (let k = 0; k < 4; k++) slab(x, base - (k + 1) * 24, w, 16, ox, 'dram');
    topDots(x, base - 4 * 24, w, ox, 4, 2, C.cu, 1, 8);
  } else {                // 固める
    const x = cx - 105, w = 160, ox = 58, base = cy + 40;
    slab(x - 10, base, w + 20, 18, ox, 'base');
    for (let k = 0; k < 4; k++) slab(x, base - (k + 1) * 24, w, 16, ox, 'dram');
    slab(x - 16, base - 4 * 24 - 10, w + 26, 4 * 24 + 10, ox + 10, 'mold', 1, { fa: 0.5 });
  }
}

// 作り方は4ステップ(この先の地図)
function sceneRoadmap(lt) {
  heading(lt, null, '作り方は4ステップ');
  const L = SC.roadmap.lines[1], t1 = L.start - SC.roadmap.start, d = L.end - L.start;
  const items = [['1', '穴をあける', 'TSV', C.cu], ['2', '削る', '薄化', C.dramL], ['3', '積む', '積層', C.ok], ['4', '固める', '封止', C.resin]];
  items.forEach(([nn, label, sub, col], i) => {
    const x = 80 + (i % 2) * 470, y = 470 + Math.floor(i / 2) * 330, w = 450, h = 300;
    const appear = easeOut(seg(lt, 0.2 + i * 0.12, 0.35)), th = t1 + i * d / 4, hi = seg(lt, th, 0.2);
    if (appear <= 0) return;
    const s = 1 + 0.06 * hi * (1 - seg(lt, th + 0.2, 0.35));
    pop(x + w / 2, y + h / 2, s, () => {
      ctx.save(); ctx.globalAlpha *= appear * lerp(0.45, 1, hi);
      box(x, y, w, h, 30, hi > 0 ? 'rgba(255,255,255,0.10)' : 'rgba(255,255,255,0.05)', hi > 0 ? col : 'rgba(255,255,255,0.14)', hi > 0 ? 5 : 2);
      ctx.beginPath(); ctx.arc(x + 58, y + 58, 36, 0, Math.PI * 2); ctx.fillStyle = col; ctx.fill();
      text(nn, x + 58, y + 60, { size: 44, weight: 900, color: C.dark });
      text(label, x + 112, y + 50, { size: 50, weight: 900, color: C.ink, align: 'left' });
      text(sub, x + 114, y + 98, { size: 28, weight: 800, color: C.ink3, align: 'left' });
      roadmapIcon(i, x + w / 2, y + 200);
      ctx.restore();
    });
  });
  // STEP 3 は後で詳しく見る
  const za = easeOut(seg(lt, t1 + d * 0.5, 0.3));
  if (za > 0) tag('STEP 3 はくわしく見るのだ', 540, 1150, { size: 34, alpha: za, color: C.ok, bg: 'rgba(79,224,138,0.14)' });
}

function sceneFullEnd(lt) {
  endCard(lt, [['1', '穴をあけて銅を埋める（TSV）', C.cu], ['2', 'ウェハを薄く削る', C.dramL], ['3', 'つかむ→合わせる→接合', C.ok], ['4', '樹脂で固める', C.resin]],
    '→ GPUのとなりに載せて完成！');
}

SCENES_BY_EP.full = {
  hook: P.hook, what: P.what, roadmap: sceneRoadmap,
  tsv: P.tsv, thin: P.thin,
  // STEP 3(積み上げ)は積み上げ方の動画のシーンで詳しく。番号を 3-1, 3-2 … に振り直す
  wafer: retitle(S.wafer, { '土台はウェハ': ['STEP 3', '積み上げ：土台はウェハ'] }),
  pick: retitle(S.pick, { 'STEP 1': ['STEP 3-1', '良品チップをつかむ'] }),
  align: retitle(S.align, { 'STEP 2': ['STEP 3-2', '位置をぴったり合わせる'] }),
  bond: retitle(S.bond, { 'STEP 3': ['STEP 3-3', 'はんだを溶かしてつなぐ'] }),
  repeat: retitle(S.repeat, { '1段ずつ、くり返す': ['STEP 3-4', '1段ずつ、くり返す'] }),
  methods: retitle(S.methods, { 'くっつけ方は2種類': ['STEP 3', 'くっつけ方は2種類'] }),
  mold: P.mold, pkg: P.pkg,
  // 難しさは2つの動画のものをまとめて1つの章に
  yield: retitle(P.yield, { 'なぜ難しい？': ['難しさ 1', '1段の失敗が命取り'] }),
  warp: retitle(S.warp, { 'なぜ難しい？': ['難しさ 2', '薄いチップは反る'] }),
  hybrid: S.hybrid,
  end: sceneFullEnd,
};
window.DRAW = SCENES_BY_EP.full;
