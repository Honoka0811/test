// ------------------------------------------------------------
// DRAM の完成したセル構造を、斜視図のまま回して見せる(9:16 ショート動画)
// 図の寸法・色は前作(dram-process/render.html の斜視図)と同じ。回り込めるよう three.js で立体として組み直した。
// render(t) は時刻 t[秒] の静止フレームを決定論的に描く。きっかけは timeline.js(narrate.py が音声の実測長から生成)の節の開始時刻。
// 座標: x = ワード線が並ぶ向き(ビット線が伸びる向き)、y = ビット線が並ぶ向き(ワード線が伸びる向き)、z = 高さ。
// ------------------------------------------------------------
import * as THREE from 'three';

// ---------- 時間 ----------
const scn = id => TL.scenes.find(s => s.id === id);
const ct = (id, i) => { const s = scn(id); return s.clauses[Math.min(i, s.clauses.length - 1)].a; };   // 節 i の開始(絶対時刻)
const st = id => scn(id).start, en = id => scn(id).start + scn(id).dur;
const up = (t, t0, d = .45) => eo(seg(t, t0, d));
const win = (t, t0, t1, d = .4) => eo(seg(t, t0, d)) * (1 - seg(t, t1 - d, d));
// 階段状に変わる量。steps = [[時刻, 値, かける時間, 'lin'?], …]
function track(t, init, steps) {
  let v = init;
  for (const [t0, to, d, kind] of steps) { if (t <= t0) break; v = lerp(v, to, kind === 'lin' ? clamp((t - t0) / d) : eio(seg(t, t0, d))); }
  return v;
}

// ---------- 寸法(前作と同じ) ----------
const ZS = .82;                                   // 高さの縮尺
const NW = 4, SEL = 2, PB = 1.15, BLY = [.6, .6 + PB, .6 + 2 * PB], DY = PB / 3, PY = .46;
const LIFT = .34;                                  // ビット線を持ち上げて見せるときの高さ
const HC = 2.4, ZP = .6, ZC = .68, RC = .28, LZ0 = .04, LZ1 = .24, BITS = [1, 0, 1];
const E0 = -.35, E1 = 4.4, E2 = 5.8, ZBASE = -.72, ZBOT = -.86, WZ0 = -.56, WZ1 = -.15, WW = .14, OXW = .045;
const islands = [], cells = [];
BLY.forEach((y, n) => (n % 2 ? [1, 3] : [0, 2, 4]).forEach(cx => {
  const L = cx >= 1, R = cx <= 3, K = 1.13;
  const isl = { n, cx, y, a: L ? [cx - K, y - K * DY] : [cx, y], b: R ? [cx + K, y + K * DY] : [cx, y] };
  islands.push(isl);
  const add = (d, wl) => { const x = cx + d; cells.push({ n, cx, y, d, wl, x, py: y + d * PY, cpy: y + d * PB / 2 + (x % 2 ? 1 : -1) * PB / 4, isl }); };
  if (L) add(-1, cx - 1);
  if (R) add(1, cx);
}));
cells.forEach((q, i) => { q.b = q.wl === SEL ? BITS[q.n] : [1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 0, 1][i % 12]; });
// 主役: ビット線 1 本目(n=1)の島(中心 x=3)。セル A = 左のセル(ワード線 SEL)、セル B = 右のセル
const FI = islands.find(q => q.n === 1 && q.cx === 3), FY = FI.y, FX = FI.cx;
const A = cells.find(q => q.isl === FI && q.d === -1), B = cells.find(q => q.isl === FI && q.d === 1);
const yI = x => FY + (x - FX) * DY;               // 主役の島の中心線
const XW = SEL + .5;                              // セル A のワード線の位置

// ---------- 電圧と電荷(1 = 高い電圧、0.5 = 半分) ----------
const WOFF = -.15, WON = 1.8;                     // ワード線のオンは、ビット線の高い電圧の 1.5〜2 倍ほど
const vWL = t => track(t, 0, [
  [ct('switch', 3) + .3, WON, .5], [ct('switch', 6) + .1, 0, .45], [ct('switch', 9) + .2, WOFF, .5],
  [ct('write', 3) + .1, WON, .4],
  [ct('hold', 0) + .3, WOFF, .4], [ct('hold', 7) + .1, WON, .25], [ct('hold', 7) + 1.3, WOFF, .25],
  [ct('read', 3) + .3, WON, .4], [ct('read', 22) + .8, WOFF, .3],
  [ct('read', 23) + .5, WON, .3], [ct('read', 25) + 1.0, WOFF, .3],
]);
const vBL = t => track(t, 0, [
  [ct('write', 7) + .4, 1, .45], [ct('write', 10) + .1, 0, .45], [ct('write', 12) + .1, 1, .45],
  [ct('hold', 0) + .9, .5, .5],
  [ct('hold', 7) + .3, .585, .25], [ct('hold', 7) + .6, 1, .25], [ct('hold', 7) + 1.45, .5, .3],
  [ct('read', 4) + .2, .585, 1.0], [ct('read', 13) + .3, 1, .7], [ct('read', 22) + 1.0, .5, .35],
  [ct('read', 23) + .8, .585, .4], [ct('read', 24) + .1, 1, .4], [ct('read', 25) + 1.2, .5, .35],
]);
const vREF = t => track(t, .5, [
  [ct('read', 13) + .3, 0, .7], [ct('read', 22) + 1.0, .5, .35], [ct('read', 24) + .1, 0, .4], [ct('read', 25) + 1.2, .5, .35],
]);
const vCELL = t => track(t, 0, [
  [ct('write', 7) + .7, 1, 1.6], [ct('write', 10) + .4, 0, 1.3], [ct('write', 12) + .4, 1, 1.3],
  [ct('hold', 2), .7, ct('hold', 7) + .1 - ct('hold', 2), 'lin'], [ct('hold', 7) + .3, .62, .25], [ct('hold', 7) + .6, 1, .55],
  [ct('read', 4) + .2, .6, 1.0], [ct('read', 13) + .6, .84, 1.6], [ct('read', 18) + .4, 1, 1.6],
  [ct('read', 23) + .8, .6, .4], [ct('read', 24) + .2, 1, .7],
]);
const rowRead = t => win(t, ct('read', 23) + .4, ct('read', 25) + 1.4, .3);       // その行をまとめて読む場面
const vROW = t => track(t, 1, [[ct('read', 23) + .8, .6, .4], [ct('read', 24) + .2, 1, .7]]);
const chanOn = t => clamp((vWL(t) - .45) / .6);

// ---------- 立体 ----------
const gl = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
gl.setPixelRatio(1); gl.setSize(W, H, false); gl.setClearColor(0x000000, 0);
const scene = new THREE.Scene();
scene.add(new THREE.AmbientLight(0xffffff, 1.25));
const key = new THREE.DirectionalLight(0xffffff, 2.15); key.position.set(.16, 1, .52); scene.add(key);
const fill = new THREE.DirectionalLight(0xffffff, .5); fill.position.set(-.8, .25, -.6); scene.add(fill);
const cam = new THREE.PerspectiveCamera(20, W / H, 1, 600);

const parts = [];
const V3 = (x, y, z = 0) => new THREE.Vector3(x, z * ZS, y);
const lam = (hex, o = {}) => new THREE.MeshLambertMaterial({ color: hex, ...o });
function reg(mesh, kind, extra = {}) {
  mesh.userData = { kind, base: mesh.material.opacity, col: mesh.material.color ? mesh.material.color.clone() : null, ...extra };
  scene.add(mesh); parts.push(mesh); return mesh;
}
function box(x0, x1, y0, y1, z0, z1, mat) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, (z1 - z0) * ZS, y1 - y0), mat);
  m.position.set((x0 + x1) / 2, (z0 + z1) / 2 * ZS, (y0 + y1) / 2); return m;
}
function cyl(x, y, z0, h, r, mat, n = 36) {
  const g = new THREE.CylinderGeometry(r, r, h * ZS, n); g.translate(0, h * ZS / 2, 0);
  const m = new THREE.Mesh(g, mat); m.position.set(x, z0 * ZS, y); return m;
}
const ext = (shape, y0, y1, mat) => { const m = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: y1 - y0, bevelEnabled: false, curveSegments: 12 }), mat); m.position.z = y0; return m; };
// 溝の形(上が平らで底が丸い U 字)の輪郭。x–高さ の面
function uPts(xc, w, zTop, zBot, n = 12) {
  const rz = w * 1.25, p = [[xc - w, zTop], [xc - w, zBot + rz]];
  for (let k = 1; k < n; k++) { const an = Math.PI * k / n; p.push([xc - w * Math.cos(an), zBot + rz - rz * Math.sin(an)]); }
  p.push([xc + w, zBot + rz], [xc + w, zTop]); return p;
}
const shapeOf = pts => { const s = new THREE.Shape(); pts.forEach(([x, z], i) => i ? s.lineTo(x, z * ZS) : s.moveTo(x, z * ZS)); s.closePath(); return s; };
const uShape = (xc, w, zTop, zBot) => shapeOf(uPts(xc, w, zTop, zBot));
const uBand = (xc, wIn, zBotIn, wOut, zBotOut, zTop) => shapeOf([...uPts(xc, wOut, zTop, zBotOut), ...uPts(xc, wIn, zTop, zBotIn).reverse()]);
// 輪郭が濃く見えるガラス(キャパシタ・絶縁膜)
const glass = (hex, base = .1, rim = .78) => new THREE.ShaderMaterial({
  uniforms: { color: { value: new THREE.Color(hex) }, opacity: { value: 1 }, base: { value: base }, rim: { value: rim } },
  vertexShader: 'varying vec3 vN; varying vec3 vV; void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }',
  fragmentShader: 'uniform vec3 color; uniform float opacity; uniform float base; uniform float rim; varying vec3 vN; varying vec3 vV;\nvoid main(){ float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 2.2); gl_FragColor = vec4(color * (0.85 + 0.5 * f), (base + rim * f) * opacity);\n#include <colorspace_fragment>\n}',
  transparent: true, depthWrite: false, side: THREE.DoubleSide,
});

// --- シリコン基板(手前の角を切り欠いた L 字)。上の層は透かして、中のワード線と島を見せる ---
const SI = '#3F5B8E';
const slabShape = new THREE.Shape();
[[E0, E0], [E2, E0], [E2, E1], [E1, E1], [E1, E2], [E0, E2]].forEach(([x, y], i) => i ? slabShape.lineTo(x, y) : slabShape.moveTo(x, y)); slabShape.closePath();
const mkSlab = (zTop, zBot, mat) => { const g = new THREE.ExtrudeGeometry(slabShape, { depth: (zTop - zBot) * ZS, bevelEnabled: false }); g.rotateX(Math.PI / 2); const m = new THREE.Mesh(g, mat); m.position.y = zTop * ZS; return m; };
reg(mkSlab(ZBASE, ZBOT, lam('#2A3F6B')), 'base');
const slab = reg(mkSlab(.004, ZBASE, lam(SI, { transparent: true, opacity: .36, depthWrite: false })), 'slab'); slab.renderOrder = 1;
const slabEdge = new THREE.LineSegments(new THREE.EdgesGeometry(slab.geometry), new THREE.LineBasicMaterial({ color: '#7C9BD8', transparent: true, opacity: .85 }));
slabEdge.position.copy(slab.position); scene.add(slabEdge);

// --- ワード線: 溝の中の金属。まわりは薄い絶縁膜、上は絶縁膜のフタ。主役の島の手前で 2 つに分けておく(断面を見せるため) ---
const wlMetal = [];
for (let i = 0; i < NW; i++) {
  const x = i + .5, cutY = (i === SEL || i === SEL + 1) ? yI(x) - .2 : null;
  const segs = cutY === null ? [[-.1, E2 + .012, false]] : [[-.1, cutY, true], [cutY, E2 + .012, false]];
  segs.forEach(([y0, y1, front]) => {
    reg(ext(uBand(x, WW, WZ0, WW + OXW, WZ0 - .06, 0), y0, y1, lam(C.ox)), 'wlox', { i, front });
    const m = reg(ext(uShape(x, WW, WZ1, WZ0), y0, y1, lam('#E0A63C')), 'wl', { i, front }); wlMetal.push(m);
    const cap = reg(box(x - WW, x + WW, y0, y1, WZ1, 0, lam(C.cap, { transparent: true, opacity: .16, depthWrite: false })), 'wlcap', { i, front }); cap.renderOrder = 2;
  });
}
// --- 島(素子領域): ワード線を斜めにまたぐシリコン ---
islands.forEach(q => {
  const dx = q.b[0] - q.a[0], dy = q.b[1] - q.a[1], L = Math.hypot(dx, dy);
  const m = new THREE.Mesh(new THREE.BoxGeometry(L, (-.004 - ZBASE) * ZS, .19), lam('#2C8C96'));
  m.position.set((q.a[0] + q.b[0]) / 2, (-.004 + ZBASE) / 2 * ZS, (q.a[1] + q.b[1]) / 2); m.rotation.y = -Math.atan2(dy, dx);
  reg(m, 'isl', { isl: q }); m.renderOrder = 2;
});
// --- 通り道(チャネル): ワード線の溝に沿って、島の中にできる ---
cells.forEach(q => {
  const x = q.wl + .5, yc = q.y + (x - q.cx) * DY;
  const m = reg(ext(uBand(x, WW + OXW + .004, WZ0 - .064, WW + OXW + .05, WZ0 - .11, -.012), yc - .125, yc + .125,
    new THREE.MeshBasicMaterial({ color: C.charge, transparent: true, opacity: 1, depthWrite: false })), 'chan', { cell: q });
  m.renderOrder = 4;
});
// --- ビット線: シリコンの表面すれすれを走る。島の中央でだけ短い接点で下とつながる。上と横は絶縁膜 ---
const blMesh = [];
BLY.forEach((y, n) => {
  islands.filter(q => q.n === n).forEach(q => reg(box(q.cx - .09, q.cx + .09, y - .09, y + .09, -.07, LZ0 + .01, lam('#3E8CB3')), 'foot', { n, isl: q }));
  if (n === 1) {                                   // ビット線の下の絶縁膜(足のある場所だけ途切れる)。持ち上げたときに見せる
    const xs = [-.1, ...islands.filter(q => q.n === n).map(q => q.cx).sort((a, b) => a - b).flatMap(cx => [cx - .16, cx + .16]), 4.95];
    for (let i = 0; i < xs.length; i += 2) if (xs[i + 1] - xs[i] > .05) {
      const m = reg(box(xs[i], xs[i + 1], y - .12, y + .12, .002, LZ0 - .008, lam('#DCE6F7', { transparent: true, opacity: 1, depthWrite: false })), 'under', { n }); m.renderOrder = 3;
    }
  }
  blMesh[n] = reg(box(-.1, 4.95, y - .11, y + .11, LZ0, LZ1, lam(C.bl)), 'bl', { n });
  const ins = reg(box(-.1, 4.95, y - .17, y + .17, .012, ZP - .07, glass('#C7D3EA', .16, .6)), 'ins', { n }); ins.renderOrder = 3;
});
// --- 柱 → パッド → キャパシタ ---
const CAPCOL = '#9FB3D6';
cells.forEach(q => {
  q.pillar = reg(cyl(q.x, q.py, 0, ZP, .085, lam(C.plug)), 'pillar', { cell: q });
  q.pad = reg(box(q.x - .11, q.x + .11, Math.min(q.py, q.cpy) - .1, Math.max(q.py, q.cpy) + .1, ZP - .02, ZC, lam(C.plug)), 'pad', { cell: q });
  q.solid = reg(cyl(q.x, q.cpy, ZC, HC, RC, lam(CAPCOL)), 'cap', { cell: q });
  q.glass = reg(cyl(q.x, q.cpy, ZC, HC, RC, glass('#B4C6EA')), 'capg', { cell: q }); q.glass.renderOrder = 6;
  q.chg = reg(cyl(q.x, q.cpy, ZC + .04, HC - .1, RC - .07, lam('#5FE6BA', { emissive: '#17604B', transparent: true, opacity: .86 }), 28), 'chg', { cell: q });
});
// --- 端の回路(模式的な箱): 行を選ぶ回路(ワード線側)と、センスアンプ(ビット線側) ---
const BH = .3, drvTile = [], saTile = [];
reg(box(.05, 3.95, 4.95, 5.65, 0, BH, lam('#3A3320')), 'drv');
for (let i = 0; i < NW; i++) drvTile[i] = reg(box(i + .3, i + .7, 5.05, 5.4, BH, BH + .03, lam('#7A5B1F')), 'drvt', { i });
reg(box(4.95, 5.65, .05, 3.95, 0, BH, lam('#1F3447')), 'sa');
BLY.forEach((y, n) => { saTile[n] = reg(box(5.05, 5.4, y - .2, y + .2, BH, BH + .03, lam('#2E5A78')), 'sat', { n }); });
// --- まわりに続くセル(最後に引いて見せる) ---
const field = (() => {
  const pos = [];
  for (let x = -46; x <= 52; x++) for (let k = -42; k <= 46; k++) {
    const y = (x % 2 ? .3125 : .8875) + k * PB;
    if (x > -1.2 && x < 6.6 && y > -1.2 && y < 6.6) continue;
    pos.push([x, y]);
  }
  const g = new THREE.CylinderGeometry(RC, RC, HC * ZS, 10); g.translate(0, HC * ZS / 2, 0);
  const im = new THREE.InstancedMesh(g, lam(CAPCOL, { transparent: true, opacity: 1 }), pos.length), mtx = new THREE.Matrix4();
  pos.forEach(([x, y], i) => { mtx.makeTranslation(x, ZC * ZS, y); im.setMatrixAt(i, mtx); });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(110, 110), lam('#22345C', { transparent: true, opacity: 1 }));
  floor.rotation.x = -Math.PI / 2; floor.position.set(2.7, -.02, 2.7);
  const grp = new THREE.Group(); grp.add(im, floor); scene.add(grp); return { grp, im, floor };
})();

// 不透明度を設定(薄いものは奥行きを書かず、うしろが透けるように)
function op(mesh, a) {
  const m = mesh.material, o = clamp(a) * mesh.userData.base;
  mesh.visible = o > .012;
  if (m.uniforms) { m.uniforms.opacity.value = clamp(a); return; }
  m.opacity = o;
  const tr = o < .995; if (m.transparent !== tr) { m.transparent = tr; m.needsUpdate = true; }
  m.depthWrite = !tr;
}
const mixHex = (a, b, k) => new THREE.Color(a).lerp(new THREE.Color(b), clamp(k));

// ---------- カメラ(方位 az・仰角 el・距離 d・注視点・注視点の画面上の高さ) ----------
const CEN = [2.5, 2.5];
const KEYS = [
  [0, 20, 30, 62, [...CEN, 1.0], 760],
  [ct('intro', 2), 30, 30, 56, [...CEN, 1.0], 760],
  [st('tour') + .2, 45, 30, 52, [...CEN, 1.0], 760],
  [ct('tour', 2), 56, 27, 54, [...CEN, 1.4], 770],
  [ct('tour', 3) + .9, 66, 20, 86, [...CEN, 4.2], 790],
  [ct('tour', 4) + .8, 84, 20, 44, [...CEN, .7], 780],
  [ct('tour', 7) + .3, 104, 26, 50, [...CEN, .5], 770],
  [ct('tour', 9) + .7, 124, 22, 28, [2.6, FY, .35], 760],
  [ct('tour', 11) + .6, 146, 26, 50, [2.5, 2.6, -.1], 760],
  [ct('tour', 13) + .5, 166, 24, 50, [2.5, 2.6, -.1], 760],
  [ct('tour', 14) + .9, 186, 56, 50, [...CEN, 0], 780],
  [ct('unit', 0) + .3, 202, 50, 48, [2.6, 2.2, 0], 780],
  [ct('unit', 2) + .5, 236, 20, 16, [FX, FY, .22], 800],
  [ct('unit', 3) + .7, 243, 16, 12.5, [FX, FY, .2], 800],
  [ct('unit', 5) + .5, 250, 16, 12.5, [FX, FY, .2], 800],
  [ct('unit', 6) + .7, 254, 18, 14, [FX, FY, .2], 800],
  [ct('unit', 8) + 1.0, 250, 22, 18, [FX, FY, .22], 790],
  [ct('unit', 10) + .2, 244, 27, 28, [FX, FY - .2, .2], 770],
  [ct('unit', 12) + .9, 256, 30, 30, [FX, FY - .2, .5], 780],
  [ct('switch', 0) + .6, 264, 15, 15, [XW + .15, yI(XW), -.2], 790],
  [ct('switch', 3) + .5, 270, 12, 14, [XW + .1, yI(XW), -.2], 790],
  [ct('switch', 6) + .5, 277, 13, 14, [XW + .1, yI(XW), -.2], 790],
  [ct('switch', 8) + .5, 282, 15, 14.5, [XW + .1, yI(XW), -.2], 790],
  [ct('switch', 11) + .5, 274, 17, 14, [XW + .1, yI(XW), -.2], 790],
  [st('write') + .6, 288, 22, 29, [2.7, 1.5, .55], 770],
  [ct('write', 4) + .3, 300, 20, 27, [2.7, 1.5, .45], 765],
  [ct('write', 7) + .3, 312, 22, 28, [2.6, 1.4, .6], 770],
  [ct('write', 10) + .3, 322, 22, 28, [2.6, 1.4, .6], 770],
  [ct('write', 12) + .5, 334, 24, 26, [2.5, 1.3, .7], 770],
  [ct('hold', 0) + .4, 344, 22, 27, [2.6, 1.4, .6], 770],
  [ct('hold', 2) + .6, 352, 18, 21, [2.4, 1.4, .1], 760],
  [ct('hold', 6) + .5, 366, 22, 27, [2.6, 1.4, .6], 770],
  [st('read') + .6, 378, 26, 31, [3.0, 1.6, .45], 765],
  [ct('read', 3) + .4, 390, 24, 29, [2.8, 1.5, .55], 770],
  [ct('read', 6) + .4, 404, 28, 36, [3.2, FY, .4], 765],
  [ct('read', 10) + .5, 418, 30, 37, [3.7, 1.9, .3], 765],
  [ct('read', 13) + .5, 428, 30, 37, [3.7, 1.9, .3], 765],
  [ct('read', 16) + .5, 438, 28, 35, [3.3, 1.8, .45], 765],
  [ct('read', 18) + .5, 448, 24, 29, [2.7, 1.5, .55], 770],
  [ct('read', 21) + .5, 458, 26, 31, [2.7, 1.5, .55], 770],
  [ct('read', 23) + 1.0, 474, 30, 52, [...CEN, .9], 760],
  [st('outro') + .5, 486, 30, 52, [...CEN, .9], 760],
  [ct('outro', 4) + .4, 500, 33, 58, [...CEN, .8], 770],
  [ct('outro', 6), 516, 38, 120, [...CEN, .5], 820],
  [DURATION + .1, 532, 40, 150, [...CEN, .5], 840],
].map(([t, az, el, d, tg, sy]) => ({ t, v: [az, el, d, tg[0], tg[1], tg[2], sy] }));
// 区分 3 次エルミート補間(キーの前後で速度が途切れない)
function camAt(t) {
  const K = KEYS; let i = 0; while (i < K.length - 2 && t > K[i + 1].t) i++;
  const a = K[i], b = K[i + 1], h = b.t - a.t, u = clamp((t - a.t) / h);
  const slope = j => K[j].v.map((_, k) => { const p = K[Math.max(0, j - 1)], n = K[Math.min(K.length - 1, j + 1)]; return (n.v[k] - p.v[k]) / (n.t - p.t); });
  const ma = slope(i), mb = slope(i + 1), u2 = u * u, u3 = u2 * u;
  return a.v.map((p, k) => (2 * u3 - 3 * u2 + 1) * p + (u3 - 2 * u2 + u) * h * ma[k] + (-2 * u3 + 3 * u2) * b.v[k] + (u3 - u2) * h * mb[k]);
}
function setCam(t) {
  const [az, el, d, tx, ty, tz, sy] = camAt(t), a = az * Math.PI / 180, e = el * Math.PI / 180, tg = V3(tx, ty, tz);
  cam.position.set(tg.x + d * Math.cos(e) * Math.cos(a), tg.y + d * Math.sin(e), tg.z + d * Math.cos(e) * Math.sin(a));
  cam.up.set(0, 1, 0); cam.lookAt(tg); cam.near = Math.max(1, d - 70); cam.far = d + 220;
  cam.setViewOffset(W, H, 0, H / 2 - sy, W, H); cam.updateMatrixWorld();
  return { az, el, d };
}
const _v = new THREE.Vector3();
const P = (x, y, z = 0) => { _v.set(x, z * ZS, y).project(cam); return [(_v.x + 1) / 2 * cv.width, (1 - _v.y) / 2 * cv.height]; };

// ---------- 見せ方(どの層を薄くするか・何を光らせるか) ----------
function look(t) {
  const L = {};
  const tEnd = up(t, st('unit') + .1, .7);
  L.tall = win(t, ct('tour', 2) - .1, ct('tour', 4), .9);                                   // 実物の細長さに引き伸ばす
  L.xray = up(t, ct('tour', 4) - .2, .7) * (1 - up(t, ct('outro', 4) - .2, .9));            // キャパシタを透かす
  const tBL = up(t, ct('tour', 7) - .2, .6), tWL = up(t, ct('tour', 11) - .2, .6), tIS = up(t, ct('tour', 14) - .2, .6);
  L.upper = lerp(1, .2, tBL * (1 - tEnd));                                                  // 柱・パッド・キャパシタ
  L.capDim = lerp(1, .35, up(t, ct('tour', 4) - .2, .7) * (1 - tBL) );                       // 足元を見るあいだ、キャパシタは控えめに
  L.blA = lerp(1, .22, tWL * (1 - tEnd));
  L.ins = win(t, ct('tour', 9) - .2, ct('tour', 11) - .1, .5);                              // ビット線を包む絶縁膜
  L.insF = 0;
  L.lift = eio(seg(t, ct('unit', 2) + .15, 1.0)) * (1 - eio(seg(t, ct('unit', 6) + .1, 1.0)));       // ビット線を持ち上げて、足と接点を見せる
  L.liftV = win(t, ct('unit', 2) - .3, ct('unit', 9) - .2, .6);                              // そのあいだ、柱とキャパシタを控えめに
  L.wlA = lerp(1, .5, tIS * (1 - tEnd));
  L.islHot = win(t, ct('tour', 14), st('unit') + .4, .4);
  L.blHot = win(t, ct('tour', 7), ct('tour', 9), .4);
  L.wlHot = win(t, ct('tour', 12), ct('tour', 14), .4);
  L.unit = up(t, ct('unit', 0) + .3, 1.0) * (1 - up(t, ct('read', 23) - .3, 1.0));          // 島ひとつに絞る
  L.cut = win(t, st('switch') - .3, st('write') + .2, .7);                                  // スイッチの断面を見る(手前のワード線を外す)
  L.volt = up(t, st('write') + .2, .6) * (1 - up(t, st('outro') + .2, .8));                 // 電圧を色で表す
  L.wide = up(t, ct('outro', 4) - .1, 1.2);                                                 // まわりのセルを見せる
  L.sa = win(t, ct('read', 10) + .2, ct('read', 18), .5);
  L.capK = 1 + 2.6 * L.tall - .42 * L.unit;                                                  // キャパシタの高さ(拡大中は低く描く)
  return L;
}

function update3D(t) {
  const L = look(t), nf = lerp(1, .055, L.unit), wl = vWL(t), on = chanOn(t), bl = vBL(t), row = rowRead(t);
  const capK = L.capK;
  slab.material.opacity = lerp(lerp(.36, .12, L.unit), .09, L.cut) * (1 - .6 * L.wide);
  slabEdge.material.opacity = lerp(.85, .28, L.unit) * (1 - L.wide);
  for (const m of parts) {
    const u = m.userData, q = u.cell, foc = q ? q.isl === FI : false;
    switch (u.kind) {
      case 'wl': case 'wlox': case 'wlcap': {
        const mine = u.i === SEL || u.i === SEL + 1;
        op(m, (u.front ? 1 - L.cut : 1) * (mine ? 1 : lerp(1, .16, L.unit)) * L.wlA);
        if (u.kind === 'wl') {
          const lit = Math.max(u.i === SEL ? clamp(wl / WON) : 0, L.wlHot * .7);
          m.material.color.copy(mixHex('#E0A63C', '#FFF1C4', lit)); m.material.emissive.copy(mixHex('#000000', '#9A6A08', lit));
        }
        break;
      }
      case 'isl': {
        const mine = u.isl === FI;
        op(m, mine ? lerp(lerp(.6, 1, Math.max(L.islHot, L.unit)), .62, L.cut) : nf * lerp(.6, 1, L.islHot));
        m.material.color.copy(mixHex('#2C8C96', '#5FD6DE', Math.max(L.islHot, mine ? L.unit * .45 : 0)));
        m.material.emissive.copy(mixHex('#000000', '#1D6E76', L.islHot));
        break;
      }
      case 'chan': {
        const a = q === A ? on : q.wl === SEL ? row * on : 0;
        op(m, a * (.75 + .25 * Math.sin(t * 9)));
        break;
      }
      case 'bl': case 'foot': {
        const mine = u.n === 1;
        op(m, (mine ? 1 : nf) * L.blA);
        if (m.userData.y0 === undefined) m.userData.y0 = m.position.y;
        m.position.y = m.userData.y0 + (mine ? LIFT * L.lift * ZS : 0);
        if (u.kind === 'foot' && mine) {
          const k = L.liftV * (.75 + .25 * Math.sin(t * 7));
          m.material.color.copy(mixHex('#3E8CB3', '#BDF0FF', k)); m.material.emissive.copy(mixHex('#000000', '#2F86B8', k));
        }
        if (u.kind === 'bl') {
          const v = mine ? bl : (row > 0 ? lerp(.5, 1, row) : .5), k = mine ? L.volt : row;
          const c = v < .5 ? mixHex('#2B5F86', C.bl, v / .5) : mixHex(C.bl, '#C4ECFF', (v - .5) / .5);
          m.material.color.copy(mixHex(C.bl, '#' + c.getHexString(), k)).lerp(new THREE.Color('#DDF3FF'), L.blHot * .6);
          m.material.emissive.copy(mixHex('#000000', '#2F86B8', Math.max(k * clamp((v - .5) * 2), L.blHot * .8)));
        }
        break;
      }
      case 'ins': op(m, u.n === 1 ? Math.max(L.ins, L.insF) : L.ins); break;
      case 'under': op(m, L.lift * lerp(.5, .9, win(t, ct('unit', 4), ct('unit', 6), .4) * (.7 + .3 * Math.sin(t * 7)))); break;
      case 'pillar': case 'pad': op(m, (foc ? lerp(1, .3, L.liftV) : nf) * L.upper); break;
      case 'cap': m.scale.y = capK; op(m, (1 - L.xray) * (foc ? 1 : nf)); break;
      case 'capg': m.scale.y = capK; op(m, L.xray * (foc ? lerp(1, .16, Math.max(L.cut, L.liftV)) : lerp(1, .035, L.unit)) * L.upper * L.capDim * (q === B ? lerp(1, .45, L.unit) : 1)); break;
      case 'chg': {
        const lv = q === A ? vCELL(t) : (q.wl === SEL ? q.b * vROW(t) : q.b);
        m.scale.y = Math.max(.001, lv) * capK;
        op(m, lv > .02 ? L.xray * (foc ? lerp(1, .2, L.cut) : nf) * L.upper * L.capDim * (q === B ? lerp(1, .5, L.unit) : 1) : 0);
        break;
      }
      case 'drv': case 'sa': op(m, lerp(1, u.kind === 'sa' ? lerp(.4, 1, L.sa) : .4, L.unit) * (1 - .5 * L.wide)); break;
      case 'drvt': {
        const lit = u.i === SEL ? clamp(wl / WON) * L.volt + row : 0;
        op(m, lerp(1, .3, L.unit * (1 - lit))); m.material.color.copy(mixHex('#7A5B1F', '#FFE9A8', lit)); m.material.emissive.copy(mixHex('#000000', '#8A6200', lit));
        break;
      }
      case 'sat': {
        const lit = Math.max(u.n === 1 ? L.sa : 0, row);
        op(m, lerp(1, .3, L.unit * (1 - lit))); m.material.color.copy(mixHex('#2E5A78', '#C8F1FF', lit)); m.material.emissive.copy(mixHex('#000000', '#1E78A8', lit));
        break;
      }
    }
  }
  field.grp.visible = L.wide > .01;
  field.im.material.opacity = L.wide; field.floor.material.opacity = L.wide * .9;
  return L;
}

// ---------- 2D の重ね描き ----------
const pj = pts => pts.map(p => P(p[0], p[1], p[2]));
// セル A の電荷の道すじ: キャパシタ → パッド → 柱 → 島 → 溝をくぐる → 島の中央 → ビット線 → センスアンプ
const XA = XW - WW - OXW - .028, XB = XW + WW + OXW + .028, ZU = WZ0 - .088;
const uPath = (() => { const p = [[XA, yI(XA), -.02]]; uPts(XW, XB - XW, -.02, ZU).slice(1, -1).forEach(([x, z]) => p.push([x, yI(x), z])); p.push([XB, yI(XB), -.02]); return p; })();
const pathA = () => [[A.x, A.cpy, ZC + HC * CAPK * .75], [A.x, A.cpy, ZC], [A.x, A.py, ZC - .03], [A.x, A.py, 0], ...uPath, [FX, FY, 0], [FX, FY, LZ1], [4.95, FY, LZ1]];
function glowPoly(pts, col, lw, alpha, dash, off) {
  if (alpha <= 0) return;
  ctx.save(); ctx.shadowColor = col; ctx.shadowBlur = 16; poly(pts, col, lw, alpha, dash, off); ctx.restore();
}
// 流れ: 破線 + 進む粒。dir = +1 で道すじの向き(キャパシタ → センスアンプ)
function flow(pts3, t, dir, col, alpha, n = 7, speed = .22) {
  if (alpha <= 0) return;
  const pts = pj(pts3);
  glowPoly(pts, col, 6, alpha * .9, [14, 12], -dir * t * 70);
  for (let k = 0; k < n; k++) {
    let u = ((t * speed + k / n) % 1 + 1) % 1; if (dir < 0) u = 1 - u;
    const p = along(pts, u);
    ctx.save(); ctx.shadowColor = '#FFFFFF'; ctx.shadowBlur = 14; dot(p[0], p[1], 6.5, '#F4FFFB', alpha * Math.sin(Math.PI * clamp(dir < 0 ? 1 - u : u) * .98 + .03) ** .3); ctx.restore();
  }
}
// 立体の点を指すラベル
let TAG_YMAX = 1230, TAG_YMIN = 440;
function tag3(str, at, dx, dy, col, alpha, size = 28) {
  if (alpha <= 0) return;
  const p = P(at[0], at[1], at[2]), w = tw(str, size, 900) + size * 1.25, h = size * 1.75;
  const cx = clamp(p[0] + dx, 24 + w / 2, W - 24 - w / 2), cy = clamp(p[1] + dy, TAG_YMIN, TAG_YMAX);
  const ex = clamp(p[0], cx - w / 2 + 8, cx + w / 2 - 8), ey = cy + (p[1] > cy ? h / 2 : -h / 2);
  ln(ex, ey, p[0], p[1], col, 3, alpha * .9); dot(p[0], p[1], 6.5, col, alpha);
  rr(cx - w / 2, cy - h / 2, w, h, h / 2, 'rgba(6,10,22,0.88)', alpha, col, 2.5);
  T(str, cx, cy + 2, { size, w: 900, color: col, align: 'center', base: 'middle', alpha });
}
// 画面に固定の注記
function note(str, y, alpha, col = C.ink2, size = 30) {
  if (alpha <= 0) return;
  const w = tw(str, size, 700) + 56;
  rr(W / 2 - w / 2, y - 30, w, 60, 30, 'rgba(6,10,22,0.86)', alpha, C.line, 2);
  T(str, W / 2, y + 2, { size, w: 700, color: col, align: 'center', base: 'middle', alpha });
}
// 電圧の時間変化(グラフ)。場面の始めから「いま」までを描く
function chart(t, t0, t1, traces, alpha, xnote) {
  if (alpha <= 0) return;
  const X = 56, Y = 1046, PW = 968, PH = 200, x0 = X + 150, x1 = X + PW - 30, y0 = Y + 52, y1 = Y + PH - 34;
  const yv = v => y1 - (v + .25) / (WON + .35) * (y1 - y0), xt = tt => x0 + (tt - t0) / (t1 - t0) * (x1 - x0);
  ctx.save(); ctx.globalAlpha *= alpha;
  rr(X, Y, PW, PH, 22, 'rgba(8,13,28,0.9)', 1, C.line, 2);
  [[1, '高い電圧'], [.5, '半分'], [0, '0ボルト']].forEach(([v, s]) => {
    ln(x0, yv(v), x1, yv(v), '#3A4A70', 2, .9, [4, 8]); T(s, x0 - 14, yv(v) + 1, { size: 22, w: 700, color: C.ink3, align: 'right', base: 'middle' });
  });
  let lx = X + 28;
  traces.forEach(tr => {
    ctx.save(); ctx.strokeStyle = tr.col; ctx.lineWidth = 5; ctx.lineCap = 'round'; if (tr.dash) ctx.setLineDash([3, 9]);
    ctx.beginPath(); ctx.moveTo(lx, Y + 27); ctx.lineTo(lx + 34, Y + 27); ctx.stroke(); ctx.restore();
    T(tr.name, lx + 44, Y + 28, { size: 23, w: 700, color: tr.col, base: 'middle' }); lx += 44 + tw(tr.name, 23, 700) + 30;
  });
  const tn = clamp(t, t0, t1);
  traces.forEach(tr => {
    ctx.save(); ctx.strokeStyle = tr.col; ctx.lineWidth = tr.dash ? 3.5 : 4.5; ctx.lineJoin = 'round'; ctx.lineCap = 'round'; if (tr.dash) ctx.setLineDash([3, 8]);
    ctx.beginPath();
    for (let tt = t0; tt <= tn + 1e-6; tt += 1 / 30) { const x = xt(tt), y = yv(tr.f(tt)); tt === t0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y); }
    ctx.stroke(); ctx.restore();
    dot(xt(tn), yv(tr.f(tn)), 7, tr.col);
  });
  ln(xt(tn), y0 - 8, xt(tn), y1 + 8, '#FFFFFF', 2, .28);
  if (xnote) T(xnote, x1, Y + PH - 12, { size: 21, w: 700, color: C.ink3, align: 'right' });
  ctx.restore();
  return { xt, yv };
}
const TR = {
  wl: { f: vWL, col: C.amber, name: 'ワード線' }, bl: { f: vBL, col: C.bl, name: 'ビット線' },
  cell: { f: vCELL, col: C.charge, name: 'キャパシタ' }, ref: { f: vREF, col: '#8FA6C8', name: '基準のビット線', dash: true },
};

let CAPK = 1;
const capTop = q => [q.x, q.cpy, ZC + HC * CAPK];
function overlay(t, L, s, lt) {
  const c = i => ct(s.id, i), id = s.id, a = eo(seg(lt, .1, .4)) * (1 - seg(lt, s.dur - .25, .25));
  const wl = vWL(t), on = chanOn(t), bl = vBL(t), cv_ = vCELL(t), dv = bl - cv_;
  CAPK = L.capK;
  TAG_YMAX = ['switch', 'write', 'hold', 'read'].includes(id) ? 1006 : 1230;
  // 選んだワード線・ビット線のにじみ
  if (on > 0 && id !== 'intro' && id !== 'tour') glowPoly(pj([[XW, L.cut > .5 ? yI(XW) - .2 : -.1, WZ1], [XW, 4.9, WZ1]]), '#FFD877', 7, on * .55 * (.75 + .25 * Math.sin(t * 8)));
  // 電荷の流れ(スイッチがオンで、ビット線とキャパシタの電圧が違うあいだ)
  if (L.volt > 0 && on > .5 && Math.abs(dv) > .012) flow(pathA(), t, dv > 0 ? -1 : 1, '#62F0C0', clamp(Math.abs(dv) * 9) * L.volt);
  if (rowRead(t) > 0) cells.filter(q => q.wl === SEL && q !== A).forEach(q => {
    const x = q.wl + .5, d = vBL(t) - vROW(t);
    if (Math.abs(d) > .012) flow([[q.x, q.cpy, ZC + HC * CAPK * .7], [q.x, q.cpy, ZC], [q.x, q.py, ZC - .03], [q.x, q.py, 0], [q.cx, q.y, 0], [q.cx, q.y, LZ1], [4.95, q.y, LZ1]], t, d > 0 ? -1 : 1, '#62F0C0', clamp(Math.abs(d) * 9) * rowRead(t), 6);
  });

  if (id === 'intro') {
    header('構造と動作', 'DRAMはどう動く？', '完成したセルを、斜視図でぐるっと一周', lt);
    note('前の動画の斜視図を、立体のまま回します', 1190, win(t, c(2), s.start + s.dur, .4));
  }
  if (id === 'tour') {
    header('つくり', '上から順に見ていく', '完成したセルの並び(模式図)', lt);
    const q = cells.find(k => k.n === 1 && k.x === 2 && k.d === 1), q2 = cells.find(k => k.n === 2 && k.x === 1 && k.d === -1) || cells[cells.length - 1];
    tag3('キャパシタ(電荷をためる)', [q.x, q.cpy, ZC + HC * CAPK], 120, -70, C.ink, win(t, c(0), c(2), .35));
    tag3('実物は直径の数十倍の高さ', [q.x, q.cpy, ZC + HC * CAPK * .7], 170, 10, C.ink, win(t, c(2) + .5, c(4) - .1, .35));
    tag3('パッド', [A.x, (A.py + A.cpy) / 2, ZC], -150, -80, C.plug, win(t, c(5) - .1, c(7), .35));
    tag3('電気を通す柱', [A.x, A.py, ZP * .5], -170, 70, C.plug, win(t, c(6) - .1, c(7), .35));
    tag3('ビット線', [.4, BLY[1], LZ1], -40, -110, C.bl, win(t, c(7) + .5, c(11), .35));
    tag3('絶縁膜(ビット線を包む)', [2.2, FY, ZP - .07], 60, -150, '#C7D3EA', win(t, c(9) + .6, c(11), .35));
    tag3('ワード線(溝の中の金属)', [1.5, 4.2, WZ1], 0, -170, C.amber, win(t, c(12), c(14), .35));
    tag3('島(シリコン)', [FI.a[0] + .5, FI.a[1] + .5 * DY, 0], -60, -150, '#6FE0E8', win(t, c(15) - .3, s.start + s.dur, .35));
    note('※ 線の間隔と島の傾きは実物の比率。高さは大きく縮めています', 1196, a * (1 - win(t, c(2), c(4), .4)), C.ink3, 25);
  }
  if (id === 'unit') {
    header('つくり', '島ひとつ ＝ セル2個', null, lt);
    {                                              // ビット線を持ち上げて、足と接点を見せる
      const zf = -.07 + LIFT * L.lift, col = '#9FE8FF', aM = win(t, c(3) - .3, c(9) - .2, .4);
      const sq = pj([[FX - .13, FY - .13, 0], [FX + .13, FY - .13, 0], [FX + .13, FY + .13, 0], [FX - .13, FY + .13, 0], [FX - .13, FY - .13, 0]]);
      glowPoly(sq, col, 4, aM * (.7 + .3 * Math.sin(t * 7)));
      if (L.lift > .04) glowPoly(pj([[FX, FY - .09, 0], [FX, FY - .09, Math.max(0, zf)]]), col, 3.5, aM * L.lift, [7, 8], -t * 30);
      if (L.lift > .04) {                           // 足の輪郭を光らせる
        const z1 = zf + .12, a = aM * L.lift * (.75 + .25 * Math.sin(t * 7));
        glowPoly(pj([[FX - .09, FY - .09, zf], [FX + .09, FY - .09, zf], [FX + .09, FY - .09, z1], [FX - .09, FY - .09, z1], [FX - .09, FY - .09, zf]]), '#F1FCFF', 3.5, a);
      }
      tag3('ビット線', [FX - .8, FY - .11, LZ0 + .1 + LIFT * L.lift], -30, -120, C.bl, win(t, c(2) + .2, c(6), .35));
      tag3('ビット線の足', [FX, FY - .09, zf + .05], -190, 30, col, win(t, c(3), c(6), .35));
      tag3('絶縁膜(足のない場所)', [FX + .8, FY - .12, .02], 60, 190, '#DCE6F7', win(t, c(4), c(6) + .3, .35));
      tag3('島の中央', [FX - .13, FY - .13, 0], -210, 120, C.ox, win(t, c(3) + .5, c(4), .35));
      const tl = c(6) + 1.05, fl = win(t, tl, tl + 1.1, .25), p0 = P(FX, FY - .09, 0);
      if (fl > 0) { sparkle(p0[0], p0[1], 60 + 50 * seg(t, tl, 1.1), '#EAFBFF', fl); }
      tag3('接点：ここだけ島に触れる', [FX, FY - .09, .01], -40, 170, col, win(t, c(7), c(9) - .1, .35));
    }
    tag3('柱 → キャパシタ', [A.x, A.py, ZP * .6], -180, -30, C.plug, win(t, c(9), c(11), .35));
    tag3('柱 → キャパシタ', [B.x, B.py, ZP * .6], -200, -40, C.plug, win(t, c(9) + .25, c(11), .35));
    tag3('ワード線', [XW, yI(XW) - .9, WZ1], -190, 130, C.amber, win(t, c(11) - .2, c(13), .35));
    tag3('ワード線', [XW + 1, yI(XW + 1) - .9, WZ1], 150, 110, C.amber, win(t, c(11), c(13), .35));
    tag3('セル A', capTop(A), -60, -60, C.charge, win(t, c(14) - .2, s.start + s.dur, .35), 32);
    tag3('セル B', capTop(B), 60, -60, C.charge, win(t, c(14), s.start + s.dur, .35), 32);
  }
  if (id === 'switch') {
    header('スイッチ', 'ワード線が道を開閉する', null, lt);
    tag3('ワード線(金属)', [XW, yI(XW) - .2, (WZ0 + WZ1) / 2], -210, 150, C.amber, win(t, c(0), c(3), .35));
    tag3('薄い絶縁膜', [XW + WW + OXW / 2, yI(XW) - .2, WZ0 + .12], 200, 170, C.ox, win(t, c(1), c(3), .35));
    tag3('島(シリコン)', [FX + .55, yI(FX + .55), -.35], 150, 60, '#6FE0E8', win(t, c(2), c(3) + .2, .35));
    tag3('キャパシタへ', [A.x, A.py, ZP * .7], 170, -90, C.plug, win(t, c(2), c(8), .35));
    tag3('ビット線へ', [FX, FY, LZ1], -150, -110, C.bl, win(t, c(2), c(8), .35));
    // オンのあいだ、溝をくぐる電子
    const e = on * win(t, c(3), c(8), .3);
    if (e > 0) {
      glowPoly(pj(uPath), C.charge, 6, e * .9, [10, 10], -t * 60);
      for (let k = 0; k < 5; k++) { const p = along(pj(uPath), (t * .45 + k / 5) % 1); dot(p[0], p[1], 6, '#F4FFFB', e); }
    }
    tag3('電子の通り道', [XW, yI(XW), ZU], 0, 110, C.charge, win(t, c(5) - .2, c(6) + .3, .35), 30);
    note(wl > .6 ? 'オン：通れる' : wl < -.05 ? 'オフ：マイナスの電圧で、道をふさぐ' : 'オフ：通れない', 470, win(t, c(3) - .3, c(11), .35), wl > .6 ? C.charge : C.ink2, 32);
    // 遠回り: まっすぐなら短い距離を、溝に沿って長くする
    const far = win(t, c(11), s.start + s.dur, .4);
    if (far > 0) {
      const u = pj(uPath), sLine = pj([[XA, yI(XA), -.02], [XB, yI(XB), -.02]]);
      glowPoly(u, C.charge, 6, far, [10, 10], 0);
      poly(sLine, '#FF8A8A', 4, far * .95, [6, 8]);
      tag3('まっすぐだと短すぎて漏れる', [XW, yI(XW), -.02], 0, -120, '#FF9C9C', far, 26);
      tag3('溝に沿うと長い ＝ 漏れにくい', [XW, yI(XW), ZU], 0, 110, C.charge, far, 26);
    }
    chart(t, s.start, s.start + s.dur, [TR.wl], a, '時間 →');
  }
  if (id === 'write') {
    header('書く', 'ビット線から充電する', '※ 実物は、先にその行を読み出してから上書きします', lt);
    TAG_YMIN = 484;
    tag3('ワード線：オン', [XW, yI(XW) - 1.0, WZ1], -150, 120, C.amber, win(t, c(3), c(4), .35));
    tag3('ビット線より高い電圧', [XW, yI(XW) - 1.0, WZ1], -150, 120, C.amber, win(t, c(4), c(7), .35));
    tag3(bl > .75 ? 'ビット線：高い電圧' : bl < .25 ? 'ビット線：0ボルト' : 'ビット線', [3.9, FY, LZ1], 60, -130, C.bl, win(t, c(7), c(12), .35));
    const one = win(t, c(9) - .2, c(10) + .5, .3), zero = win(t, c(11) + .3, c(12) + .5, .3), one2 = win(t, c(13), s.start + s.dur, .3);
    tag3('1', capTop(A), 0, -64, C.charge, Math.max(one, one2), 54);
    tag3('0', capTop(A), 0, -64, C.ink2, zero, 54);
    tag3('電子 数万個ぶんの電荷', [A.x, A.cpy, ZC + HC * CAPK * .5], -200, 30, C.charge, win(t, c(13) + .2, s.start + s.dur, .35));
    note('※ 光る粒は、プラスの電荷が動く向き(電子は逆向き)', 1012, win(t, c(8) - .2, c(10), .35), C.ink2, 25);
    note('※ 実物の 0 は空ではなく、逆向きにたまった状態', 1012, win(t, c(10) + .4, c(12), .35), C.ink2, 25);
    chart(t, s.start, s.start + s.dur, [TR.wl, TR.bl, TR.cell], a, '時間 →');
    TAG_YMIN = 440;
  }
  if (id === 'hold') {
    header('ためる', 'オフにしても少しずつ漏れる', '※ 漏れ方は誇張。ふつうのセルはもっと長く持ちます', lt);
    tag3('ワード線：オフ', [XW, yI(XW) - 1.0, WZ1], -150, 120, C.amber, win(t, c(0), c(2), .35));
    tag3('閉じ込めた電荷', [A.x, A.cpy, ZC + HC * CAPK * .5], -190, 20, C.charge, win(t, c(1), c(2) + .3, .35));
    // 漏れ: オフのスイッチ(溝に沿って)と、柱の足元のシリコンとの境目から
    const lk = win(t, c(3), c(6) + .2, .4);
    if (lk > 0) {
      const p1 = [[A.x, A.py, 0], ...uPath.slice(0, 8)], p2 = [[A.x, A.py, 0], [A.x - .12, A.py, -.25], [A.x - .2, A.py + .05, -.62]];
      [p1, p2].forEach((pp, j) => { const al = lk * (j ? win(t, c(4), c(6) + .2, .4) : 1); glowPoly(pj(pp), '#FF9C9C', 4, al * .8, [4, 9], -t * 26); for (let k = 0; k < 3; k++) { const q = along(pj(pp), (t * .16 + k / 3 + j * .2) % 1); dot(q[0], q[1], 4.5, '#FFD0D0', al); } });
      tag3('オフのスイッチから', [XW - .1, yI(XW), ZU], 190, 120, '#FF9C9C', lk * win(t, c(3), c(6) + .2, .35), 26);
      tag3('シリコンとの境目から', [A.x - .2, A.py + .05, -.62], -170, 150, '#FF9C9C', win(t, c(4), c(6) + .2, .35), 26);
    }
    tag3('リフレッシュ：読んで書き直す', capTop(A), 40, -70, C.charge, win(t, c(7), s.start + s.dur, .35));
    chart(t, s.start, s.start + s.dur, [TR.wl, TR.bl, TR.cell], a, '時間 →(数十ミリ秒)');
  }
  if (id === 'read') {
    header('読む', 'わずかな差を増幅する', null, lt);
    const zoom = 1 - up(t, c(23) - .3, .6);
    tag3('ビット線：半分の電圧', [3.9, FY, LZ1], 60, -130, C.bl, win(t, c(1), c(3), .35));
    tag3('ワード線：オン', [XW, yI(XW) - 1.0, WZ1], -150, 120, C.amber, win(t, c(3), c(4) + .4, .35));
    tag3('電荷を分け合う', [FX, FY, LZ1], 110, -150, C.charge, win(t, c(4) + .2, c(6), .35));
    tag3('ビット線は長く、容量が大きい', [3.6, FY, LZ1], 40, -150, C.bl, win(t, c(6), c(8), .35));
    tag3('変化は 0.1ボルト以下', [3.6, FY, LZ1], 40, -150, C.bl, win(t, c(8), c(10), .35));
    tag3('センスアンプ', [5.3, FY, BH], 0, -170, C.bl, win(t, c(11), c(18), .35), 30);
    tag3('基準のビット線(反対側から)', [5.65, FY + .15, BH * .5], 40, 130, '#B9C6E0', win(t, c(12), c(16), .35), 25);
    tag3('1', capTop(A), 0, -64, C.charge, win(t, c(16), c(17), .3) + win(t, c(20), c(23), .3), 54);
    tag3('書き戻し', [A.x, A.cpy, ZC + HC * CAPK * .5], -170, 20, C.charge, win(t, c(19), c(21), .35));
    note('0 のときは上下が逆：ビット線は 0ボルトへ', 470, win(t, c(17), c(18) + .2, .35), C.ink, 30);
    note('読んで書き戻すまで 数十ナノ秒', 470, win(t, c(21) + .2, c(23), .35), C.ink, 32);
    note('同じワード線のセルを、まとめて読んで書き戻す', 1190, win(t, c(23) + .2, s.start + s.dur, .4), C.ink, 30);
    const g = chart(t, s.start, c(23), [TR.wl, TR.bl, TR.ref, TR.cell], a * zoom, '時間 →(全体で数十ナノ秒)');
    if (g && zoom > 0) {
      // 分け合った直後の小さな差
      const dv = win(t, c(8), c(13) + .2, .35) * zoom, tx = g.xt(Math.min(t, c(13) + .2)) - 8;
      if (dv > 0) { ln(tx, g.yv(.5), tx, g.yv(.585), '#FFFFFF', 3, dv); T('0.1V以下', tx - 12, g.yv(.56) - 16, { size: 24, w: 900, color: '#FFFFFF', align: 'right', alpha: dv }); }
    }
  }
  if (id === 'outro') {
    if (L.wide > 0) { const g = ctx.createLinearGradient(0, 1090, 0, 1330); g.addColorStop(0, 'rgba(6,9,20,0)'); g.addColorStop(1, 'rgba(6,9,20,1)'); ctx.save(); ctx.globalAlpha = L.wide; ctx.fillStyle = g; ctx.fillRect(0, 1090, W, H - 1090); ctx.restore(); }
    header('まとめ', '4つの動きのくり返し', null, lt);
    const words = ['ためる', '閉じ込める', '比べる', '書き戻す'], cw = 222, gap = 16, x0 = (W - (cw * 4 + gap * 3)) / 2, fade = 1 - up(t, c(6) - .3, .5);
    words.forEach((wd, i) => {
      const k = up(t, c(i) - .05, .3), x = x0 + i * (cw + gap);
      rr(x, 1120, cw, 84, 42, k > .5 ? C.amber : 'rgba(19,28,51,0.92)', a * fade, C.amber, 3);
      T(wd, x + cw / 2, 1164, { size: 38, w: 900, color: k > .5 ? '#1A1203' : C.ink3, align: 'center', base: 'middle', alpha: a * fade });
    });
    note('この仕組みが 1チップに100億個以上', 470, win(t, c(5) - .2, c(6), .4), C.ink, 34);
    const e = up(t, c(6) - .2, .6);
    if (e > 0) {
      ctx.save(); ctx.globalAlpha = e * .8; ctx.fillStyle = '#050810'; ctx.fillRect(0, 0, W, H); ctx.restore();
      T('DRAM', W / 2, 770, { size: 230, w: 900, color: C.amber, align: 'center', alpha: e });
      T('ためて、閉じ込めて、比べて、書き戻す', W / 2, 870, { size: 46, w: 900, align: 'center', alpha: e });
      T('1チップに 100億個以上のセル', W / 2, 950, { size: 38, w: 700, color: C.ink2, align: 'center', alpha: e });
      T('ナレーション  VOICEVOX:四国めたん', W / 2, 1090, { size: 32, w: 700, color: C.ink2, align: 'center', alpha: e });
      T('図はすべて模式図です', W / 2, 1146, { size: 26, w: 500, color: C.ink3, align: 'center', alpha: e });
    }
  }
}

// ---------- 1 フレーム ----------
function render(t, opts = {}) {
  t = clamp(t, 0, DURATION - 1e-4);
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1;
  drawBg(t);
  let si = TL.scenes.findIndex(s => t < s.start + s.dur); if (si < 0) si = TL.scenes.length - 1;
  const s = TL.scenes[si], lt = t - s.start;
  setCam(t);
  const L = update3D(t);
  gl.render(scene, cam);
  ctx.drawImage(gl.domElement, 0, 0);
  if (!opts.bare) {
    const g = ctx.createLinearGradient(0, 0, 0, 470); g.addColorStop(0, 'rgba(9,15,34,0.96)'); g.addColorStop(.72, 'rgba(9,15,34,0.82)'); g.addColorStop(1, 'rgba(9,15,34,0)');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, 470);
    overlay(t, L, s, lt); drawChrome(t, si, lt, s); if (!opts.noCaption) drawCaption(t, s);
  }
}
window.render = render; window.FPS = FPS; window.DURATION = DURATION;

// ---------- サムネイル(1 枚絵)。kind: 'tall' = 1080×1920 / 'wide' = 1920×1080 ----------
function thumb(kind) {
  const wide = kind === 'wide', w = wide ? 1920 : W, h = wide ? 1080 : H, t = ct('read', 24) + .55;
  cv.width = w; cv.height = h; gl.setSize(w, h, false); cam.aspect = w / h; cam.fov = wide ? 24 : 20;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1;
  const g = ctx.createLinearGradient(0, 0, 0, h); g.addColorStop(0, '#111D40'); g.addColorStop(.6, C.bg0); g.addColorStop(1, '#05080F');
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  ctx.save(); ctx.strokeStyle = '#8FB0FF'; ctx.globalAlpha = .05; ctx.lineWidth = 2; ctx.beginPath();
  for (let x = 60; x < w; x += 120) { ctx.moveTo(x, 0); ctx.lineTo(x, h); }
  for (let y = 60; y < h; y += 120) { ctx.moveTo(0, y); ctx.lineTo(w, y); }
  ctx.stroke(); ctx.restore();
  const cx = wide ? 1400 : 540, cy = wide ? 610 : 1120, rg = ctx.createRadialGradient(cx, cy, 40, cx, cy, 900);
  rg.addColorStop(0, 'rgba(80,130,255,0.26)'); rg.addColorStop(1, 'rgba(0,0,0,0)'); ctx.fillStyle = rg; ctx.fillRect(0, 0, w, h);
  // 図: その行をまとめて読んでいる瞬間を、前作と同じ向きから
  update3D(t);
  const a = 45 * Math.PI / 180, e = 30 * Math.PI / 180, d = wide ? 25 : 46, tg = V3(2.5, 2.5, .9);
  cam.position.set(tg.x + d * Math.cos(e) * Math.cos(a), tg.y + d * Math.sin(e), tg.z + d * Math.cos(e) * Math.sin(a));
  cam.up.set(0, 1, 0); cam.lookAt(tg); cam.near = 1; cam.far = 300;
  cam.setViewOffset(w, h, wide ? w / 2 - 1420 : 0, wide ? h / 2 - 590 : h / 2 - 1130, w, h); cam.updateMatrixWorld();
  gl.render(scene, cam); ctx.drawImage(gl.domElement, 0, 0);
  glowPoly(pj([[XW, -.1, WZ1], [XW, 4.9, WZ1]]), '#FFD877', 8, .6);
  const pill = (str, x, y, size, center) => {
    const pw = tw(str, size, 900) + size * 1.3, ph = size * 1.75, x0 = center ? x - pw / 2 : x;
    rr(x0, y - ph / 2, pw, ph, ph / 2, C.amber); T(str, x0 + pw / 2, y + 2, { size, w: 900, color: '#1A1300', align: 'center', base: 'middle' });
  };
  const titleRow = (x, y, size, center) => {
    const s2 = size * .46, w1 = tw('DRAM', size, 900), w2 = tw('は', s2, 900), x0 = center ? x - (w1 + 14 + w2) / 2 : x;
    T('DRAM', x0, y, { size, w: 900, color: C.amber }); T('は', x0 + w1 + 14, y, { size: s2, w: 900 });
  };
  if (!wide) {
    pill('斜視図でぐるっと一周', 540, 208, 46, true);
    titleRow(540, 484, 262, true);
    T('どう動く？', 540, 652, { size: 150, w: 900, align: 'center' });
    rr(150, 692, 780, 8, 4, C.amber);
    T('書く・ためる・読む・書き戻す', 540, 1560, { size: 62, w: 900, color: C.amber, align: 'center' });
    T('セルの中の動きを 3分で図解', 540, 1640, { size: 40, w: 700, color: C.ink2, align: 'center' });
    T('半導体ざっくり解説 ｜ VOICEVOX:四国めたん', 540, 1716, { size: 28, w: 700, color: C.ink3, align: 'center' });
  } else {
    pill('斜視図でぐるっと一周', 96, 150, 44, false);
    titleRow(92, 430, 270, false);
    T('どう動く？', 92, 590, { size: 140, w: 900 });
    rr(96, 626, 760, 8, 4, C.amber);
    T('書く・ためる・', 92, 760, { size: 84, w: 900, color: C.amber });
    T('読む・書き戻す', 92, 866, { size: 84, w: 900, color: C.amber });
    T('半導体ざっくり解説 ｜ VOICEVOX:四国めたん', 96, 990, { size: 28, w: 700, color: C.ink3 });
  }
  return cv.toDataURL('image/png');
}
window.thumb = thumb;

const fontsReady = Promise.all([500, 700, 900].map(w => document.fonts.load(`${w} 40px "NSJ"`, 'あA1')));
window.ready = fontsReady;
fontsReady.then(() => {
  const q = new URLSearchParams(location.search);
  if (q.has('capture')) return;
  if (q.has('t')) { render(parseFloat(q.get('t'))); return; }
  cv.style.height = '100vh'; cv.style.margin = '0 auto';
  const t0 = performance.now();
  (function loop() { render(((performance.now() - t0) / 1000) % DURATION); requestAnimationFrame(loop); })();
});
