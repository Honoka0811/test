// 時間軸・カメラ・照明・怪異の状態を「時刻 t の純粋関数」として定義する。
// ブラウザ(scene.mjs)と Node(export_events.mjs → sound.py)の両方から読み込む。
export const FPS = 30, W = 1080, H = 1920, DURATION = 58;

export const LAMP_Z = Array.from({ length: 13 }, (_, i) => -3 - 6 * i); // 天井の蛍光灯 13 本
export const SHUTTER_Z = -78;
export const STOP_Z = -42.4;
export const EYE = 1.6;

export const T = {
  hook1: 1.4,                 // 冒頭フック終了
  entry0: 1.4, corr0: 6.6,    // 階段を降りる → 通路
  cut2: 11.6,                 // 通路の奥へカット
  stop: 16.4, extraStep: 16.98,
  shadowIn: 19.2, shadowUp: 21.6,
  turn0: 23.2, turn1: 23.75,  // 振り返る
  outs: [25.0, 25.8, 26.5, 27.2, 27.8, 28.3], // 奥から灯りが消えていく
  lunge: 28.75, lastOut: 29.1,
  whipA0: 29.1, run0: 29.3,
  shutter0: 30.0,
  glance0: 32.5, glance1: 33.25,
  slide0: 34.0, under: 34.51, slideEnd: 35.4,
  handsOut: 34.95, handsBack: 35.36, slam: 35.5,
  bangs: [36.0, 36.35, 36.85],
  paperIn: 40.95, rise0: 37.7, rise1: 40.6,
  push0: 41.2, push1: 43.6,
  stepBehind: 45.2,
  turnB0: 45.9, turnB1: 47.8,
  whisper: 48.45,
  whipB0: 49.4, face0: 49.62, black: 50.7,
  title0: 52.0, end: 58,
};

// 冒頭フックで蛍光灯が消える時刻(奥 → 手前)
export const HOOK_OUTS = [0.14, 0.30, 0.46, 0.61, 0.76, 0.90, 1.04]; // lamp 6,5,4,3,2,1,0

// ナレーション開始時刻
export const VOICE = { n1: 1.7, n2: 7.0, n3: 11.9, n4: 16.0, n5: 21.3, n6: 29.4, n7: 33.4, n8: 38.0, n9: 41.2, her: 48.45, n10: 53.7 };

// 字幕 [開始, 終了, テキスト, スタイル]
export const CAPTIONS = [
  [1.7, 3.38, '終電を逃した夜。', ''],
  [3.38, 6.45, '近道のつもりで、\nあの地下道に降りた。', ''],
  [7.0, 9.25, '壁に、貼り紙があった。', ''],
  [9.25, 11.0, '「振り返らないでください」', ''],
  [11.9, 13.45, '足音が響く。', ''],
  [13.45, 15.7, '自分のと、もうひとつ。', ''],
  [16.0, 17.05, '立ち止まる。', ''],
  [17.12, 20.5, '足音は、一歩、多かった。', ''],
  [21.3, 23.5, '俺は、振り返ってしまった。', ''],
  [29.4, 30.3, '走った。', 'shout'],
  [30.3, 32.6, '出口のシャッターが、\n降りてくる!', 'shout'],
  [33.4, 34.3, '間に合え!', 'shout'],
  [38.0, 39.1, '助かった。', ''],
  [39.1, 40.8, 'そう、思った。', ''],
  [41.2, 43.8, 'シャッターに、貼り紙が一枚。', ''],
  [48.45, 49.35, 'こっち。', 'her'],
  [53.7, 56.2, '次は、あなたの後ろ。', 'whisper'],
];

// ---------- 数学ユーティリティ ----------
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, u) => a + (b - a) * u;
export const sm = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
export const hash = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
export const noise1 = (x) => { const i = Math.floor(x), f = x - i; const u = f * f * (3 - 2 * f); return lerp(hash(i), hash(i + 1), u); };
const snoise = (x) => noise1(x) * 2 - 1;
const PI = Math.PI;

// ---------- 足音 ----------
// 歩行区間 [開始, 終了, 歩/秒]
export const WALKS = [[1.4, 6.6, 1.75], [6.6, 10.3, 1.7], [11.6, 16.4, 1.7], [29.35, 34.0, 3.5]];
function stepPhase(t) {
  for (const [a, b, hz] of WALKS) if (t >= a && t < b) return { ph: (t - a) * hz, hz, a, b };
  return null;
}
export function footsteps() {
  const out = [];
  WALKS.forEach(([a, b, hz], si) => {
    for (let k = 0; ; k++) { const ts = a + (k + 0.5) / hz; if (ts >= b - 0.05) break; out.push({ t: +ts.toFixed(3), run: si === 3, stair: si === 0, k }); }
  });
  return out;
}

// ---------- 走りの距離 ----------
const RUN_START_Z = STOP_Z - 0.6;
const RUN_V = 7.46;
function runDist(t) {
  const tau = Math.max(0, t - T.run0);
  let d = tau < 1 ? RUN_V / 2 * tau * tau : RUN_V / 2 + RUN_V * (tau - 1);
  if (t > 34.5) { const s = Math.min(t - 34.5, 0.5); d = RUN_V / 2 + RUN_V * (34.5 - T.run0 - 1) + RUN_V * s - RUN_V * s * s; }
  return d;
}
export const REST_Z = RUN_START_Z - runDist(40); // スライディング後に止まる位置

// ---------- カメラ ----------
// yaw=0 で -z(通路の奥)を向く。yaw 正 = 左回り。
export function camera(t) {
  let x = 0, y = EYE, z = 0, yaw = 0, pitch = 0, roll = 0, fov = 62, shake = 0, blur = 0, hblur = 0;
  const sp = stepPhase(t);
  let bob = 0, sway = 0;
  if (sp) {
    const run = sp.hz > 3;
    const edge = Math.min(sm(sp.a, sp.a + 0.5, t), 1 - sm(sp.b - 0.35, sp.b, t));
    const amp = (run ? 0.075 : 0.032) * (run ? 1 : edge);
    bob = amp * Math.cos(2 * PI * sp.ph);
    sway = (run ? 0.05 : 0.022) * Math.sin(PI * sp.ph) * (run ? 1 : edge);
    roll = (run ? 0.03 : 0.008) * Math.sin(PI * sp.ph);
  }
  if (t < T.hook1) {
    // フック: 通路の入口付近から奥を見る。灯りが奥から迫ってくる
    z = -1.2; y = 1.35; fov = 58 - 10 * sm(0, 1.2, t); pitch = 0.02;
    shake = 0.006 + 0.02 * hookPunch(t);
  } else if (t < T.corr0) {
    const u = (t - T.entry0) / (T.corr0 - T.entry0);
    z = lerp(6.4, -0.2, u);
    y = Math.max(0, z * 0.45) + EYE + bob;
    x = sway + 0.35 * (1 - u);
    pitch = lerp(-0.47, -0.05, sm(4.2, 6.6, t));
    fov = 64;
  } else if (t < T.cut2) {
    const tt = t - T.corr0;
    const walk = tt < 2.0 ? 1.3 * tt : 2.6 + (1.3 * (Math.min(tt, 3.7) - 2.0) - 0.382 * (Math.min(tt, 3.7) - 2.0) ** 2);
    z = -0.2 - walk;                          // ≒ -4.3 で止まる
    const look = sm(8.5, 9.8, t);
    x = sway - 0.55 * look;
    y = EYE + bob;
    const sx = 1.57, sy = 1.26, sz = -4.75;    // 貼り紙の位置
    const ty = -Math.atan2(sx - x, -(sz - z)); // 右を向く = 負
    yaw = ty * look;
    pitch = lerp(-0.03, Math.atan2(sy - y, Math.hypot(sx - x, sz - z)), look);
    fov = lerp(62, 34, sm(8.7, 10.2, t)) - 3.5 * sm(10.2, 11.6, t);
    shake = 0.002;
  } else if (t < T.turn0) {
    const u = sm(T.cut2 - 0.6, T.stop + 0.1, t);   // 終盤で減速して止まる
    const lin = clamp((t - T.cut2) / (T.stop - T.cut2));
    z = lerp(-36.9, STOP_Z, lerp(lin, u, 0.25));
    y = EYE + bob; x = sway;
    pitch = -0.52 * sm(13.4, 16.2, t) + 0.05 * sm(21.4, 23.2, t);
    fov = 62 - 6 * sm(18.5, 22.5, t);
    shake = 0.0015 + 0.004 * sm(19, 23, t);
  } else if (t < T.whipA0) {
    z = STOP_Z - 0.6 * sm(T.lunge, T.lastOut, t); y = EYE - 0.05 * sm(T.lunge, T.lastOut, t);
    const u = sm(T.turn0, T.turn1, t);
    yaw = PI * u;
    hblur = Math.sin(PI * clamp((t - T.turn0) / (T.turn1 - T.turn0))) * 0.9;
    pitch = -0.47 * (1 - u) + 0.0;
    fov = lerp(56, 62, u) - 25 * sm(24.6, 28.3, t) + 6 * sm(T.lunge, T.lastOut, t);
    shake = 0.003 + 0.006 * sm(26.5, 28.3, t) + 0.03 * sm(T.lunge, T.lastOut, t);
  } else if (t < T.rise0) {
    // ---- 走る → スライディング → 振り返ってシャッターを見る ----
    z = RUN_START_Z - runDist(t);
    const whip = sm(T.whipA0, T.run0 + 0.05, t);
    yaw = PI + PI * whip;
    hblur = Math.sin(PI * clamp((t - T.whipA0) / (T.run0 + 0.05 - T.whipA0))) * 1.0;
    const g = sm(T.glance0, T.glance0 + 0.2, t) * (1 - sm(T.glance1 - 0.2, T.glance1, t));
    yaw -= PI * g;                                                   // 走りながら一瞬だけ後ろを見る
    hblur += Math.sin(PI * g) * 0.9;
    const sl = sm(T.slide0, T.slide0 + 0.42, t);
    y = lerp(EYE + bob, 0.42, sl);
    x = sway * (1 - sl) + 0.15 * sl;
    roll = roll * (1 - sl) + 0.2 * sl * (1 - sm(T.under + 0.1, T.slideEnd, t)) + 0.07 * sl;
    const spin = sm(T.under + 0.12, T.under + 0.62, t);
    yaw += PI * spin;
    hblur += Math.sin(PI * spin) * 0.8;
    pitch = -0.04 + 0.1 * sl + 0.0 * spin - 0.06 * g + 0.1 * sm(35.55, 35.95, t);
    const speed = sm(T.run0, T.run0 + 1.2, t) * (1 - sm(34.5, 35.0, t));
    fov = 62 + 16 * speed - 18 * spin * (1 - sm(35.6, 36.0, t));
    blur = 0.55 * speed * (1 - g) * (1 - spin);
    shake = 0.004 + 0.012 * speed + bangPunch(t) * 0.035 + 0.05 * punch(t, T.slam, 0.25);
  } else if (t < T.whipB0) {
    const r = sm(T.rise0, T.rise1, t);
    const p = sm(T.push0, T.push1, t);
    z = lerp(REST_Z, REST_Z + 0.5, r); z = lerp(z, SHUTTER_Z - 1.55, p);
    y = lerp(0.42, 1.56, r) - 0.03 * p;
    x = lerp(0.15, 0.05, r); x = lerp(x, 0.16, p);
    roll = 0.08 * (1 - r);
    const tb = sm(T.turnB0, T.turnB1, t);
    yaw = 3 * PI + PI * tb;
    pitch = lerp(0.16, 0.0, r) * (1 - tb) + 0.06 * tb - 0.02 * p * (1 - tb);
    fov = lerp(62, 40, p); fov = lerp(fov, 58, tb);
    // 肩で息をする揺れ
    const breath = (1 - sm(40, 45, t) * 0.6);
    y += 0.012 * breath * Math.sin(2 * PI * 0.9 * (t - T.rise0));
    shake = 0.003 + 0.004 * breath + 0.006 * sm(48.3, 49.4, t);
  } else {
    const wb = sm(T.whipB0, T.face0, t);
    yaw = 4 * PI - PI * wb;
    hblur = Math.sin(PI * clamp((t - T.whipB0) / (T.face0 - T.whipB0))) * 1.0;
    const f = sm(T.face0, T.black, t);
    z = SHUTTER_Z - 1.55 - 0.5 * f; x = 0.16; y = 1.53 - 0.22 * f;
    pitch = 0.06 * (1 - wb) + 0.16 * f;
    roll = 0.1 * f;
    fov = 58 + 8 * sm(T.face0, T.face0 + 0.15, t);
    shake = 0.01 + 0.05 * sm(T.face0 - 0.05, T.face0 + 0.1, t);
  }
  // 手持ちカメラの揺れ
  const sx_ = snoise(t * 7.3 + 11) * shake * 0.6 + snoise(t * 23.1 + 5) * shake * 0.4;
  const sy_ = snoise(t * 6.1 + 37) * shake * 0.6 + snoise(t * 27.7 + 71) * shake * 0.4;
  yaw += sx_; pitch += sy_; roll += snoise(t * 5.3 + 91) * shake * 0.5;
  // 呼吸のゆらぎ(常時)
  pitch += 0.004 * Math.sin(t * 1.9); yaw += 0.003 * Math.sin(t * 1.3 + 1);
  return { x, y, z, yaw, pitch, roll, fov, blur, hblur };
}
function punch(t, t0, d) { return t >= t0 && t < t0 + d ? (1 - (t - t0) / d) ** 2 : 0; }
function bangPunch(t) { let v = 0; for (const b of T.bangs) v = Math.max(v, punch(t, b, 0.3)); return v; }
function hookPunch(t) { let v = 0; for (const b of HOOK_OUTS) v = Math.max(v, punch(t, b, 0.14)); return v; }

// ---------- 蛍光灯 ----------
// 走っている間、カメラが通過した直後に灯りが割れて消える時刻
export const RUN_POPS = {};
for (const i of [9, 10, 11, 12]) {
  // カメラ z が LAMP_Z[i] を通過する時刻を探す
  let tp = T.run0; while (RUN_START_Z - runDist(tp) > LAMP_Z[i] && tp < 36) tp += 0.005;
  RUN_POPS[i] = +(tp + (i === 12 ? 0.42 : 0.22)).toFixed(3);
}
export function lampOutTime(i) {      // 本編でその灯りが消える時刻(消えない場合は null)
  if (i <= 5) return T.outs[i];
  if (i === 6) return T.lastOut;
  if (i >= 9) return RUN_POPS[i];
  return null;
}
function flick(t, seed, rate, depth) { // ちらつき
  const n = noise1(t * rate + seed * 17.3);
  const n2 = hash(Math.floor(t * 30) + seed * 91.7);
  return 1 - depth * (n > 0.62 ? (n2 > 0.4 ? 1 : 0.4) : 0);
}
export function lamp(i, t) {
  if (t < T.hook1) {              // フック: 奥から順に消える
    const to = HOOK_OUTS[6 - i];
    if (i > 6) return 0;
    if (t >= to) return 0;
    return (to - t < 0.05 ? 2.2 : 1) * (0.75 + 0.25 * hash(Math.floor(t * 30) + i));
  }
  if (i === 7 || i === 8) return 0;                                   // 切れている
  if (i === 9 && t < 29) return 0.5 * flick(t, 3, 9, 1.0);           // 死にかけ
  let v = 1;
  if (i === 2) v = flick(t, 5, 5, 0.6);
  if (i === 5) v = flick(t, 8, 2.5, 0.25);
  if (i === 6) {
    v = flick(t, 2, 1.6, 0.18);
    if (t > 18.6 && t < T.turn0) v *= flick(t, 4, 6, 0.3);
    if (t > T.outs[5] && t < T.lastOut) v = hash(Math.floor(t * 30) * 1.7) > 0.42 ? 1.0 : 0.1;   // 激しく明滅
  }
  if (i >= 9 && t > T.run0) v *= flick(t, i, 12, 0.5);
  const to = lampOutTime(i);
  if (to !== null) {
    if (t >= to) return 0;
    if (to - t < 0.07) return 2.4;      // 消える直前に一瞬だけ強く光る
    if (to - t < 0.45 && i <= 6) v *= hash(Math.floor(t * 30) + i * 3.1) > 0.5 ? 1 : 0.3;
  }
  return v;
}
// 階段の灯り / 出口の電球
export function stairLamp(t) { return t < T.hook1 ? 0 : flick(t, 12, 3, 0.5) * sm(1.4, 1.7, t); }
export function exitBulb(t) {
  let v = 0.92 + 0.08 * noise1(t * 9);
  if (t > T.slam && t < 37.3) v *= hash(Math.floor(t * 30) * 2.3) > 0.35 ? 1 : 0.4;
  if (t > 40.5 && t < T.paperIn) v *= hash(Math.floor(t * 30) * 2.9) > 0.5 ? 1 : 0.25;
  if (t > T.paperIn - 0.14 && t < T.paperIn) v = 0;                     // 一瞬の暗転のあいだに貼り紙が現れる
  if (t > 45.0 && t < T.whipB0) v *= flick(t, 21, 5, 0.5 + 0.4 * sm(48, 49.4, t));
  if (t >= T.whipB0) v = hash(Math.floor(t * 30) * 3.3) > 0.3 ? 1.5 : 0.35;
  return v;
}

// ---------- シャッター ----------
export function shutterGap(t) {         // 床からシャッター下端までの高さ
  const OPEN = 2.3;
  if (t < T.shutter0) return OPEN;
  if (t < 34.6) return lerp(OPEN, 0.78, (t - T.shutter0) / (34.6 - T.shutter0));
  if (t < T.slam) { const u = (t - 34.6) / (T.slam - 34.6); return 0.78 * (1 - u * u * 0.55 - u * 0.45); }
  return 0;
}

// ---------- 怪異 ----------
// 返り値: { vis, x, y, z, face(向き yaw), pose..., }
export function creature(t) {
  const fr = Math.floor(t * FPS);
  const j = (k, a) => (hash(fr * 1.37 + k * 7.7) - 0.5) * 2 * a;   // フレームごとの痙攣
  const base = { vis: false, x: 0, y: 0, z: 0, face: PI, crouch: 0, lean: 0, headTilt: 0.35, headYaw: 0, headPitch: 0.1,
    armL: [0.05, 0.08, 0.1], armR: [0.05, 0.08, 0.1], hair: 0, jaw: 0, shadowOnly: false, gapArms: 0 };
  if (t < T.hook1) {
    // フック: 灯りが消える直前の光の中に、ほんの一瞬だけ立っている
    if (t > HOOK_OUTS[4] - 0.2 && t < HOOK_OUTS[4]) return { ...base, vis: true, z: LAMP_Z[2] - 0.3, face: 0, headTilt: 0.5 };
    if (t > HOOK_OUTS[6] - 0.13 && t < HOOK_OUTS[6]) return { ...base, vis: true, z: LAMP_Z[0] + 0.2, face: 0, headTilt: -0.6, armL: [-1.2, 0.2, 0.3], armR: [-1.0, 0.2, 0.5], lean: 0.2 };
    return base;
  }
  if (t >= T.shadowIn - 0.5 && t < T.turn0 + 0.25) {
    // 影だけ: 背後でゆっくり立ち上がり、手を伸ばしてくる
    const up = sm(T.shadowIn, T.shadowUp, t);
    const reach = sm(21.6, 23.1, t);
    return { ...base, vis: true, shadowOnly: true, x: 0.33, z: STOP_Z + 0.45, face: PI, crouch: 1 - up,
      headTilt: 0.15 + 0.5 * sm(20.6, 22.2, t) + j(1, 0.02), armL: [0.05, 0.1, 0.1],
      armR: [-1.15 * reach, -0.5 * reach, 0.35 * reach], lean: 0.05 };
  }
  if (t >= T.outs[2] && t < T.run0) {
    // 灯りが消えるたびに、ひとつ手前の灯りの下にいる
    let k = 3; for (let n = 3; n <= 5; n++) if (t >= T.outs[n]) k = n + 1;
    let fly = 0; let z = LAMP_Z[k] + 0.75, lean = 0, armL = [0.05, 0.08, 0.1], armR = [0.05, 0.08, 0.1], tilt = 0.3, jaw = 0, hair = 0;
    if (k === 4) { tilt = -0.55; }
    if (k === 5) { tilt = 0.75; armR = [-0.5, 0.25, 0.4]; }
    if (k === 6) {
      const lu = sm(T.lunge, T.lastOut, t);
      z = LAMP_Z[6] + 0.8 - 3.9 * lu * lu;
      tilt = -0.9 + j(2, 0.25); lean = 0.15 + 0.3 * lu;
      armL = [-0.9 - 0.8 * lu + j(3, 0.2), 0.3, 0.5 + j(4, 0.2)]; armR = [-1.2 - 0.6 * lu + j(5, 0.2), 0.25, 0.3 + j(6, 0.2)];
      jaw = lu; hair = 0.5 * lu; fly = 0.6 * lu;
    }
    if (t >= T.lastOut) return base;
    return { ...base, vis: true, x: j(7, 0.015) + (k === 5 ? -0.3 : k === 4 ? 0.35 : 0), z, face: PI, headTilt: tilt, lean, armL, armR, jaw, hair, fly, headPitch: 0.15 };
  }
  if (t >= T.glance0 - 0.1 && t < T.glance1) {
    // 走りながら振り返ると、すぐ後ろに
    const cz = RUN_START_Z - runDist(t);
    return { ...base, vis: true, x: 0.05 + j(1, 0.04), z: cz + 1.9 - 0.75 * sm(T.glance0, T.glance1, t), face: PI, lean: 0.5, crouch: 0.22,
      headTilt: 0.5 + j(2, 0.3), headPitch: -0.5, armL: [-1.25 + j(3, 0.25), 0.25, 0.75 + j(5, 0.2)], armR: [-1.55 + j(4, 0.25), 0.15, 0.5 + j(6, 0.2)], jaw: 1, hair: 0.8, fly: 1 };
  }
  if (t >= T.handsOut - 0.02 && t < T.slam) {
    // シャッターの隙間から伸びてくる腕
    const out = sm(T.handsOut, T.handsOut + 0.1, t) * (1 - sm(T.handsBack, T.slam - 0.03, t));
    // 隙間の向こう、床すれすれに顔がのぞく
    return { ...base, gapArms: out, vis: true, x: 0.15 + j(1, 0.01), y: -1.5, z: SHUTTER_Z + 0.5, face: PI, headTilt: 0.5 + j(2, 0.06), headPitch: -0.1,
      armL: [0.3, 0.1, 0], armR: [0.3, 0.1, 0], jaw: 0.9, hair: 0.6, peek: true };
  }
  if (t >= T.whipB0 + 0.1) {
    const f = sm(T.face0, T.face0 + 0.45, t);
    const cam = camera(t);
    return { ...base, vis: true, x: 0.16 + j(1, 0.006), y: -0.2 - 0.02 * f, z: cam.z + lerp(0.72, 0.42, f) , face: PI, lean: 0.12,
      headTilt: lerp(0.5, 0.2, f) + j(2, 0.05), headPitch: -0.12, headYaw: j(8, 0.04),
      armL: [-1.3 + j(3, 0.1), 0.5, 0.5], armR: [-1.3 + j(4, 0.1), 0.5, 0.5], jaw: sm(T.face0 - 0.05, T.face0 + 0.55, t), hair: 0.55, final: true };
  }
  return base;
}

// ---------- 画面効果 ----------
export function fx(t) {
  let fade = 1, flash = 0, glitch = 0, grain = 1, exposure = 1, sat = 1;
  if (t < 0.04) fade = 0;
  if (t > HOOK_OUTS[6] && t < T.hook1) fade = 0;
  fade *= sm(T.hook1, T.hook1 + 0.5, t) + (t < T.hook1 ? 1 : 0);
  if (t >= T.cut2 - 0.07 && t < T.cut2 + 0.07) fade *= 0.0;       // カットの瞬間の暗転
  for (const o of T.outs) glitch = Math.max(glitch, 0.5 * punch(t, o, 0.18));
  for (const o of HOOK_OUTS) glitch = Math.max(glitch, 0.6 * punch(t, o, 0.1));
  glitch = Math.max(glitch, 0.9 * sm(T.lunge, T.lastOut, t) * (t < T.lastOut + 0.2 ? 1 : 0));
  glitch = Math.max(glitch, 0.22 * (t > T.glance0 && t < T.glance1 ? 1 : 0));
  glitch = Math.max(glitch, 0.7 * punch(t, T.slam, 0.3));
  for (const b of T.bangs) glitch = Math.max(glitch, 0.35 * punch(t, b, 0.2));
  glitch = Math.max(glitch, 0.3 * punch(t, T.paperIn - 0.14, 0.3));
  if (t >= T.face0 - 0.02 && t < T.black) { glitch = 0.16 + 0.84 * sm(T.black - 0.3, T.black, t); flash = hash(Math.floor(t * 30) * 5.1) > 0.8 ? 0.22 : 0; exposure = 1.25; }
  if (t >= T.black) fade = 0;
  if (t > 44.5 && t < T.whipB0) sat = 1 - 0.3 * sm(44.5, 49, t);
  grain = 1 + 0.6 * sm(24, 29, t) * (t < 37 ? 1 : 0) + (t >= T.face0 && t < T.black ? 1.5 : 0);
  return { fade, flash, glitch, grain, exposure, sat };
}

// ---------- 効果音用のイベント ----------
export function events() {
  const ev = [];
  for (const s of footsteps()) ev.push({ type: s.run ? 'step_run' : s.stair ? 'step_stair' : 'step', t: s.t, k: s.k });
  HOOK_OUTS.forEach((t, k) => ev.push({ type: 'hook_out', t, k }));
  T.outs.forEach((t, k) => ev.push({ type: 'light_out', t, k, dist: Math.abs(LAMP_Z[k] - STOP_Z) }));
  ev.push({ type: 'light_out', t: T.lastOut, k: 6, dist: 4 });
  for (const i of [9, 10, 11, 12]) ev.push({ type: 'light_pop', t: RUN_POPS[i], k: i });
  T.bangs.forEach((t, k) => ev.push({ type: 'bang', t, k }));
  for (const k of ['extraStep', 'turn0', 'whipA0', 'run0', 'shutter0', 'glance0', 'glance1', 'slide0', 'under', 'handsOut', 'slam', 'paperIn', 'stepBehind', 'turnB0', 'whisper', 'whipB0', 'face0', 'black', 'title0', 'cut2', 'stop', 'shadowIn', 'lunge'])
    ev.push({ type: k, t: T[k] });
  return ev.sort((a, b) => a.t - b.t);
}
