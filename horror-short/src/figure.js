// 怪異: 痩せた長髪の女。IKで四肢を配置し、髪は毎フレーム重力方向に垂らす。
import * as THREE from 'three';
import { rng } from './env.js';

const V3 = THREE.Vector3;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };
const Y = new V3(0, 1, 0);
const HEAD_R = 0.108;

const HX = 0.76, HY = 1.14, HZ = 0.92;
const EYES = [[0.34, 0.11, 0.93, 0.215], [-0.35, 0.135, 0.93, 0.185]]; // 左右で大きさと高さが違う眼窩
function buildHeadGeometry(open) {
  const g = new THREE.SphereGeometry(1, 128, 96);
  const pos = g.attributes.position, col = new Float32Array(pos.count * 3);
  const eyes = EYES.map(e => [new V3(e[0], e[1], e[2]).normalize(), e[3]]);
  const cheeks = [new V3(0.6, -0.3, 0.73).normalize(), new V3(-0.6, -0.3, 0.73).normalize()];
  const temples = [new V3(0.85, 0.28, 0.45).normalize(), new V3(-0.85, 0.28, 0.45).normalize()];
  const n = new V3(), p = new V3();
  for (let i = 0; i < pos.count; i++) {
    n.fromBufferAttribute(pos, i).normalize();
    let r = 1, halo = 0, sock = 0;
    for (const [e, rad] of eyes) { const d = Math.acos(clamp(n.dot(e), -1, 1)); r -= 0.2 * Math.exp(-((d / rad) ** 2)); halo = Math.max(halo, Math.exp(-((d / (rad * 2.1)) ** 2))); sock = Math.max(sock, sstep(rad * 1.12, rad * 0.72, d)); }
    const front = sstep(0.0, 0.5, n.z);
    r += 0.075 * Math.exp(-(((n.y - 0.36) / 0.085) ** 2)) * front * (1 - 0.55 * Math.exp(-((n.x / 0.1) ** 2)));
    r += 0.15 * Math.exp(-((n.x / 0.07) ** 2)) * Math.exp(-(((n.y + 0.1) / 0.15) ** 2)) * front;
    for (const c of cheeks) { const d = Math.acos(clamp(n.dot(c), -1, 1)); r -= 0.115 * Math.exp(-((d / 0.24) ** 2)); }
    for (const c of temples) { const d = Math.acos(clamp(n.dot(c), -1, 1)); r -= 0.05 * Math.exp(-((d / 0.25) ** 2)); }
    const my0 = -0.47 - 0.14 * open, ry = 0.03 + 0.31 * open, rx = 0.3 - 0.07 * open;
    const myy = n.y - my0 + 0.3 * n.x * n.x * (1 - open * 0.5);
    const md = (n.x / rx) ** 2 + (myy / ry) ** 2;
    const mIn = front * sstep(1.0, 0.45, md); r -= mIn * (0.07 + 0.36 * open);
    const mDark = front * sstep(1.25, 0.8, md);
    const mHalo = front * Math.exp(-(((Math.sqrt(md) - 1.0) / 1.6) ** 2));
    p.copy(n).multiplyScalar(r);
    p.x *= HX; p.z *= HZ; p.y *= HY;
    if (n.y < 0) { const j = sstep(0, -1, n.y); p.x *= 1 - 0.4 * Math.pow(j, 1.2); p.z *= 1 - 0.1 * j; }
    p.y -= open * 0.3 * sstep(-0.2, -0.85, n.y);
    p.multiplyScalar(HEAD_R);
    pos.setXYZ(i, p.x, p.y, p.z);
    const nz = 0.84 + 0.16 * Math.sin(n.x * 9 + 1.3) * Math.sin(n.y * 11 + 2.1) * Math.sin(n.z * 7 + 0.7);
    let cr = 0.5 * nz, cg = 0.55 * nz, cb = 0.56 * nz;
    const mix = (tr, tg, tb, a) => { cr += (tr - cr) * a; cg += (tg - cg) * a; cb += (tb - cb) * a; };
    // 目と口のまわりに走る黒ずんだ血管
    const f1 = Math.abs(Math.sin(n.x * 29 + 3.5 * Math.sin(n.y * 15 + 1) + 2 * Math.sin(n.z * 9)));
    const f2 = Math.abs(Math.sin(n.y * 33 + 3 * Math.sin(n.x * 19 + 2)));
    const vein = Math.max(1 - sstep(0, 0.1, f1), 0.8 * (1 - sstep(0, 0.07, f2)));
    mix(0.1, 0.08, 0.14, vein * 0.75 * Math.max(halo, mHalo * 0.8) * front);
    mix(0.09, 0.05, 0.08, halo * 0.8);
    mix(0.14, 0.06, 0.07, mHalo * 0.5 * (1 - mDark));
    mix(0.004, 0.002, 0.002, Math.max(mDark, sock));
    const sc = sstep(0.12, 0.3, n.y * 0.9 - n.z * 0.7 + Math.abs(n.x) * 0.25);
    mix(0.015, 0.015, 0.018, sc);
    col[i * 3] = cr; col[i * 3 + 1] = cg; col[i * 3 + 2] = cb;
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  g.computeVertexNormals();
  return g;
}

// 顔のディテール: まだら・血管・貼りついた濡れ髪 (球のUV: 正面=u0.25)
function faceTexture() {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 512;
  const g = c.getContext('2d'); const R = rng(4242);
  g.fillStyle = '#fff'; g.fillRect(0, 0, 1024, 512);
  for (let i = 0; i < 260; i++) {
    const x = 60 + R() * 400, y = 60 + R() * 400, r = 5 + R() * 34;
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    const c2 = R() < 0.4 ? '70,50,90' : (R() < 0.5 ? '60,50,40' : '110,125,125');
    gr.addColorStop(0, `rgba(${c2},${0.1 + R() * 0.35})`); gr.addColorStop(1, `rgba(${c2},0)`);
    g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
  }
  const vein = (x, y, a, n, w) => { // 枝分かれする血管
    g.lineWidth = w; g.beginPath(); g.moveTo(x, y);
    for (let j = 0; j < n; j++) { a += (R() - 0.5) * 0.9; x += Math.cos(a) * 7; y += Math.sin(a) * 7; g.lineTo(x, y); if (R() < 0.18 && w > 0.5) { g.stroke(); vein(x, y, a + (R() < 0.5 ? 0.7 : -0.7), n * 0.6 | 0, w * 0.65); g.lineWidth = w; g.beginPath(); g.moveTo(x, y); } }
    g.stroke();
  };
  g.strokeStyle = 'rgba(28,22,48,0.7)';
  for (const [ex, ey] of [[313, 240], [199, 234]]) for (let i = 0; i < 16; i++) { const a = R() * 6.28; vein(ex + Math.cos(a) * 24, ey + Math.sin(a) * 26, a, 5 + R() * 9 | 0, 0.7 + R() * 1.4); }
  for (let i = 0; i < 14; i++) { const a = R() * 6.28; vein(256 + Math.cos(a) * 34, 345 + Math.sin(a) * 16, a, 4 + R() * 8 | 0, 0.6 + R() * 1.2); }
  // 貼りついた濡れ髪
  g.strokeStyle = 'rgba(4,4,5,0.96)'; g.lineCap = 'round';
  for (let i = 0; i < 26; i++) {
    let x = 120 + R() * 280, y = 96 + R() * 40; const len = 100 + R() * 330, drift = (R() - 0.5) * 0.5;
    g.lineWidth = 0.8 + R() * R() * 5; g.beginPath(); g.moveTo(x, y);
    for (let yy = 0; yy < len; yy += 10) { x += drift * 10 + Math.sin(yy * 0.03 + i) * 1.8 + (R() - 0.5) * 2; g.lineTo(x, y + yy); }
    g.stroke();
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

function eyeTexture() {
  const c = document.createElement('canvas'); c.width = 256; c.height = 128;
  const g = c.getContext('2d');
  g.fillStyle = '#cfcab8'; g.fillRect(0, 0, 256, 128);
  const R = rng(5);
  g.strokeStyle = 'rgba(150,20,14,0.55)';
  for (let i = 0; i < 46; i++) {
    const a = R() * 6.28; let x = 64 + Math.cos(a) * 16, y = 64 + Math.sin(a) * 16;
    g.lineWidth = 0.6 + R() * 1.2; g.beginPath(); g.moveTo(x, y);
    for (let j = 0; j < 6; j++) { x += Math.cos(a + (R() - 0.5)) * 9; y += Math.sin(a + (R() - 0.5)) * 9; g.lineTo(x, y); }
    g.stroke();
  }
  let gr = g.createRadialGradient(64, 64, 2, 64, 64, 15);
  gr.addColorStop(0, '#000'); gr.addColorStop(0.3, '#050403'); gr.addColorStop(0.75, '#2a2118'); gr.addColorStop(1, '#0a0806');
  g.fillStyle = gr; g.beginPath(); g.arc(64, 64, 15, 0, 6.3); g.fill();
  g.fillStyle = '#000'; g.beginPath(); g.arc(64, 64, 4.5, 0, 6.3); g.fill();
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

function skinTexture() {
  const c = document.createElement('canvas'); c.width = 256; c.height = 256;
  const g = c.getContext('2d'); const R = rng(77);
  g.fillStyle = '#c4cccb'; g.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 140; i++) {
    const x = R() * 256, y = R() * 256, r = 8 + R() * 46;
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    const c2 = R() < 0.3 ? '60,40,70' : (R() < 0.5 ? '40,34,26' : '90,110,110');
    gr.addColorStop(0, `rgba(${c2},${0.12 + R() * 0.4})`); gr.addColorStop(1, `rgba(${c2},0)`);
    g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
  }
  g.strokeStyle = 'rgba(50,60,90,0.35)';
  for (let i = 0; i < 24; i++) { let x = R() * 256, y = R() * 256; g.lineWidth = 0.6 + R(); g.beginPath(); g.moveTo(x, y); for (let j = 0; j < 8; j++) { x += (R() - 0.5) * 30; y += 10 + R() * 26; g.lineTo(x, y); } g.stroke(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

function dressTexture() {
  const c = document.createElement('canvas'); c.width = 512; c.height = 512;
  const g = c.getContext('2d'); const R = rng(31);
  g.fillStyle = '#7d7a6c'; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 60; i++) { // 縦じわ
    const x = R() * 512, w = 3 + R() * 14;
    g.fillStyle = `rgba(${R() < 0.6 ? '30,28,22' : '230,228,214'},${0.05 + R() * 0.16})`; g.fillRect(x, 0, w, 512);
  }
  for (let i = 0; i < 160; i++) { // 汚れ(v=1付近=裾=キャンバス上端)
    const x = R() * 512, y = Math.pow(R(), 1.8) * 512, r = 10 + R() * 70;
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    const dark = R() < 0.35 ? '58,24,14' : '50,44,30';
    gr.addColorStop(0, `rgba(${dark},${0.15 + R() * 0.4})`); gr.addColorStop(1, `rgba(${dark},0)`);
    g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
  }
  // 裾を破く
  g.globalCompositeOperation = 'destination-out';
  for (let x = 0; x < 512;) { const w = 6 + R() * 26, hh = R() * R() * 90; g.fillRect(x, 0, w, hh); x += w; }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

function ik2(A, T, l1, l2, pole, mid, end) {
  const d = new V3().subVectors(T, A); const len = d.length();
  const dist = clamp(len, 0.05, l1 + l2 - 0.002); d.multiplyScalar(1 / (len || 1));
  const a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist);
  const h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
  const p = pole.clone().addScaledVector(d, -pole.dot(d));
  if (p.lengthSq() < 1e-6) p.set(0, 0, 1); p.normalize();
  mid.copy(A).addScaledVector(d, a).addScaledVector(p, h);
  end.copy(A).addScaledVector(d, dist);
}

export class Figure {
  constructor(scene) {
    this.root = new THREE.Group(); scene.add(this.root);
    const skin = this.skin = new THREE.MeshStandardMaterial({ color: 0x7d8686, map: skinTexture(), roughness: 0.7 });
    const segGeo = new THREE.CylinderGeometry(0.78, 1, 1, 10, 1); segGeo.translate(0, 0.5, 0);
    const jGeo = new THREE.SphereGeometry(1, 10, 8);
    const mk = (geo, mat = skin) => { const m = new THREE.Mesh(geo, mat); m.castShadow = true; m.receiveShadow = true; this.root.add(m); return m; };
    this.seg = {}; this.jnt = {};
    for (const k of ['uaL', 'faL', 'uaR', 'faR', 'thL', 'shL', 'thR', 'shR', 'neck']) this.seg[k] = mk(segGeo);
    for (const k of ['elL', 'elR', 'knL', 'knR', 'shoL', 'shoR']) this.jnt[k] = mk(jGeo);
    this.chest = mk(new THREE.SphereGeometry(1, 16, 12));
    this.pelvis = mk(new THREE.SphereGeometry(1, 12, 10));
    // ワンピース
    const prof = [[0.03, 0.03], [0.07, 0.0], [0.168, -0.045], [0.155, -0.25], [0.14, -0.45], [0.172, -0.62], [0.2, -0.9], [0.235, -1.2], [0.255, -1.38]].map(p => new THREE.Vector2(p[0], p[1]));
    const dg = new THREE.LatheGeometry(prof, 40);
    { const p = dg.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i); const th = Math.atan2(z, x); const f = sstep(-0.3, -1.38, y); const k = 1 + f * (0.09 * Math.sin(th * 9 + 1) + 0.05 * Math.sin(th * 17 + 2)); p.setXYZ(i, x * k, y, z * k * 0.62); } dg.computeVertexNormals(); }
    const dtex = dressTexture();
    this.dress = mk(dg, new THREE.MeshStandardMaterial({ map: dtex, roughness: 0.9, side: THREE.DoubleSide, alphaTest: 0.5 }));
    // 頭
    this.head = new THREE.Group(); this.root.add(this.head);
    const headMat = new THREE.MeshStandardMaterial({ vertexColors: true, map: faceTexture(), roughness: 0.58 });
    this.headMeshes = [0, 0.25, 0.5, 0.75, 1].map(o => { const m = new THREE.Mesh(buildHeadGeometry(o), headMat); m.castShadow = true; m.receiveShadow = true; m.visible = false; this.head.add(m); return m; });
    const eyeMat = new THREE.MeshStandardMaterial({ color: 0x020202, roughness: 0.05 });
    this.shineMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    for (const [ex, ey, ez, rad] of EYES) {
      const e = new V3(ex, ey, ez).normalize();
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.019 * rad / 0.2, 20, 14), eyeMat);
      eye.position.set(e.x * HX, e.y * HY, e.z * HZ).multiplyScalar(HEAD_R * 0.74); this.head.add(eye);
      const sh = new THREE.Mesh(new THREE.SphereGeometry(0.0028, 8, 6), this.shineMat);
      sh.position.copy(eye.position); sh.position.z += 0.019 * rad / 0.2 - 0.001; this.head.add(sh);
    }
    this.teeth = new THREE.Group(); this.head.add(this.teeth);
    // 手足
    const hand = () => {
      const g = new THREE.Group();
      const palm = new THREE.Mesh(new THREE.BoxGeometry(0.062, 0.085, 0.02), skin); palm.position.y = 0.04; palm.castShadow = true; g.add(palm);
      for (let i = 0; i < 4; i++) {
        const f = new THREE.Mesh(new THREE.CylinderGeometry(0.0045, 0.0075, 0.125, 6), skin); f.geometry.translate(0, 0.0625, 0);
        f.position.set(-0.026 + i * 0.0175, 0.08, 0); f.rotation.z = 0.2 - i * 0.14; f.rotation.x = 0.35; f.castShadow = true; g.add(f);
      }
      const th = new THREE.Mesh(new THREE.CylinderGeometry(0.005, 0.008, 0.08, 6), skin); th.geometry.translate(0, 0.04, 0); th.position.set(-0.035, 0.02, 0); th.rotation.z = 0.9; g.add(th);
      this.root.add(g); return g;
    };
    this.handL = hand(); this.handR = hand(); this.handR.scale.x = -1;
    const foot = () => {
      const g = new THREE.Group();
      const f = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 8), skin); f.scale.set(0.042, 0.03, 0.105); f.position.set(0, -0.035, 0.065); f.castShadow = true; g.add(f);
      for (let i = 0; i < 5; i++) { const t = new THREE.Mesh(jGeo, skin); const r = 0.013 - i * 0.0015; t.scale.set(r, r * 0.8, r * 1.3); t.position.set(-0.03 + i * 0.016, -0.05, 0.165 - Math.abs(i - 0.5) * 0.008); g.add(t); }
      this.root.add(g); return g;
    };
    this.footL = foot(); this.footR = foot(); this.footR.scale.x = -1;

    // 足元の接地影(蛍光灯は影を落とさないので簡易的に)
    const sc = document.createElement('canvas'); sc.width = sc.height = 128; const sg = sc.getContext('2d');
    const gr = sg.createRadialGradient(64, 64, 4, 64, 64, 62); gr.addColorStop(0, 'rgba(0,0,0,0.85)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
    sg.fillStyle = gr; sg.fillRect(0, 0, 128, 128);
    this.blob = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.9), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false }));
    this.blob.rotation.x = -Math.PI / 2; this.blob.position.y = 0.006; this.root.add(this.blob);

    // 髪
    const R = rng(1234); this.strands = [];
    const NS = 520, NP = 12; this.NP = NP;
    while (this.strands.length < NS) {
      const az = R() * Math.PI * 2, el = 0.05 + R() * 1.3;
      const d = new V3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el));
      if (d.z > 0.3 && el < 0.72) continue;                      // 額より下の顔面には生やさない
      const a = new V3(d.x * HX, d.y * HY, d.z * HZ).multiplyScalar(HEAD_R * 1.03);
      if (a.z > 0.03 && a.x > -0.05 && a.x < 0.012) continue;    // 片目だけ覗く分け目
      const wob = []; for (let j = 0; j < NP; j++) wob.push(new V3((R() - 0.5) * 0.3, 0, (R() - 0.5) * 0.3));
      this.strands.push({ a, len: 0.4 + R() * 0.6, w: 0.005 + R() * R() * 0.02, wob, ph: R() * 6.28, nj: (R() - 0.5) * 2.2 });
    }
    const hg = new THREE.BufferGeometry();
    this.hpos = new Float32Array(NS * NP * 2 * 3); this.hnor = new Float32Array(NS * NP * 2 * 3);
    const idx = [];
    for (let s = 0; s < NS; s++) for (let j = 0; j < NP - 1; j++) { const b = (s * NP + j) * 2; idx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2); }
    hg.setAttribute('position', new THREE.BufferAttribute(this.hpos, 3));
    hg.setAttribute('normal', new THREE.BufferAttribute(this.hnor, 3));
    hg.setIndex(idx);
    this.hair = new THREE.Mesh(hg, new THREE.MeshStandardMaterial({ color: 0x070708, roughness: 0.78, side: THREE.DoubleSide }));
    this.hair.frustumCulled = false; this.hair.castShadow = true; this.hair.receiveShadow = true; scene.add(this.hair);

    this.P = { pel: new V3(), neck: new V3(), headC: new V3(), front: new V3(0, 0, 1), sh: [new V3(), new V3()], hip: [new V3(), new V3()], hand: [new V3(), new V3()], foot: [new V3(), new V3()], elPole: [new V3(), new V3()], knPole: [new V3(), new V3()] };
    this.headQ = new THREE.Quaternion(); this.mouth = 0; this.dressLen = 1; this.footFlat = true;
    this._el = [new V3(), new V3()]; this._kn = [new V3(), new V3()]; this._hd = [new V3(), new V3()]; this._ft = [new V3(), new V3()];
  }

  setVisible(v) { this.root.visible = v; this.hair.visible = v; }

  // 直立。tilt=首の傾き, hunch=猫背, arm=[L,R] 0..1 で前に突き出す
  setStand({ tilt = 0.3, hunch = 0.5, arm = [0, 0], knee = 0, asym = 0.02, headPitch = 0.25, step = 0 }) {
    const P = this.P; const kd = knee * 0.1;
    P.pel.set(0, 0.99 - kd, -0.01); P.neck.set(tilt * 0.03, 1.5 - hunch * 0.05 - kd, 0.02 + 0.1 * hunch);
    P.headC.set(P.neck.x + Math.sin(tilt) * 0.075, P.neck.y + 0.15 - 0.035 * Math.abs(tilt), P.neck.z + 0.035 + 0.03 * hunch);
    P.front.set(0, 0, 1);
    for (let i = 0; i < 2; i++) {
      const s = i ? -1 : 1;
      P.sh[i].set(P.neck.x + s * 0.165, P.neck.y - 0.035 + s * asym, P.neck.z - 0.01);
      P.hip[i].set(s * 0.085, P.pel.y - 0.02, 0);
      const a = arm[i];
      P.hand[i].set(P.sh[i].x + s * 0.045 * (1 - a) - s * 0.05 * a, P.sh[i].y - 0.765 * (1 - a) + 0.02 * a, P.sh[i].z + 0.07 * (1 - a) + 0.74 * a);
      P.elPole[i].set(s * 0.5, -0.4, -1);
      P.foot[i].set(s * 0.09, 0.075, 0.0 + s * step);
      P.knPole[i].set(s * 0.15, 0, 1);
    }
    this.headQ.setFromEuler(new THREE.Euler(headPitch, 0, -tilt, 'YXZ'));
    this.dressLen = 1; this.footFlat = true; this.blob.visible = true;
  }

  // 四つ這い(腹を面に向けた蜘蛛歩き)。root の +Y が面の法線。
  setCrawl({ phase = 0, pelvisY = 0.36, neckY = 0.33, stride = 0.2, pelvisZ = -0.3, neckZ = 0.28, handZ = 0.42, footZ = -0.62, handX = 0.42, footX = 0.4 }) {
    const P = this.P; const bob = Math.sin(phase * Math.PI * 4) * 0.025;
    P.pel.set(0, pelvisY + bob, pelvisZ); P.neck.set(Math.sin(phase * Math.PI * 2) * 0.03, neckY - bob, neckZ);
    P.headC.set(P.neck.x, P.neck.y + 0.03, P.neck.z + 0.15);
    P.front.set(0, -1, 0.15).normalize();
    const gait = (ph) => { const u = ph - Math.floor(ph); if (u < 0.6) return [1 - 2 * (u / 0.6), 0]; const v = (u - 0.6) / 0.4; return [-1 + 2 * v, Math.sin(v * Math.PI)]; };
    for (let i = 0; i < 2; i++) {
      const s = i ? -1 : 1;
      P.sh[i].set(P.neck.x + s * 0.165, P.neck.y, P.neck.z - 0.03);
      P.hip[i].set(s * 0.09, P.pel.y, P.pel.z);
      const [hz, hl] = gait(phase + (i ? 0.5 : 0)); const [fz, fl] = gait(phase + (i ? 0 : 0.5));
      P.hand[i].set(s * handX, 0.02 + hl * 0.13, handZ + hz * stride);
      P.foot[i].set(s * footX, 0.03 + fl * 0.13, footZ + fz * stride);
      P.elPole[i].set(s * 0.75, 1, 0.1); P.knPole[i].set(s * 0.85, 1, 0.35);
    }
    this.headQ.identity(); this.dressLen = 0.58; this.footFlat = false; this.blob.visible = false;
  }

  // 頭をカメラへ向ける (amount 0..1)
  lookAt(camPos, roll = 0, amount = 1) {
    this.root.updateMatrixWorld(true);
    const hw = this.P.headC.clone().applyMatrix4(this.root.matrixWorld);
    const m = new THREE.Matrix4().lookAt(camPos, hw, Y);
    const qw = new THREE.Quaternion().setFromRotationMatrix(m);
    const rq = this.root.getWorldQuaternion(new THREE.Quaternion()).invert();
    const ql = rq.multiply(qw).multiply(new THREE.Quaternion().setFromAxisAngle(new V3(0, 0, 1), roll));
    this.headQ.slerp(ql, amount);
  }

  apply() {
    const P = this.P, S = this.seg, J = this.jnt;
    const seg = (m, A, B, r) => { const d = new V3().subVectors(B, A); const l = d.length(); m.position.copy(A); m.quaternion.setFromUnitVectors(Y, d.multiplyScalar(1 / l)); m.scale.set(r, l, r); };
    const jn = (m, A, r) => { m.position.copy(A); m.scale.setScalar(r); };
    const basis = (obj, up, front) => { const x = new V3().crossVectors(up, front); if (x.lengthSq() < 1e-6) x.set(1, 0, 0); x.normalize(); const z = new V3().crossVectors(x, up).normalize(); obj.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, up, z)); };
    const up = new V3().subVectors(P.neck, P.pel).normalize();
    for (let i = 0; i < 2; i++) {
      ik2(P.sh[i], P.hand[i], 0.39, 0.39, P.elPole[i], this._el[i], this._hd[i]);
      ik2(P.hip[i], P.foot[i], 0.5, 0.5, P.knPole[i], this._kn[i], this._ft[i]);
    }
    seg(S.uaL, P.sh[0], this._el[0], 0.031); seg(S.faL, this._el[0], this._hd[0], 0.026);
    seg(S.uaR, P.sh[1], this._el[1], 0.031); seg(S.faR, this._el[1], this._hd[1], 0.026);
    seg(S.thL, P.hip[0], this._kn[0], 0.052); seg(S.shL, this._kn[0], this._ft[0], 0.04);
    seg(S.thR, P.hip[1], this._kn[1], 0.052); seg(S.shR, this._kn[1], this._ft[1], 0.04);
    jn(J.elL, this._el[0], 0.027); jn(J.elR, this._el[1], 0.027); jn(J.knL, this._kn[0], 0.042); jn(J.knR, this._kn[1], 0.042);
    jn(J.shoL, P.sh[0], 0.04); jn(J.shoR, P.sh[1], 0.04);
    seg(S.neck, P.neck, P.headC, 0.034);
    this.chest.position.lerpVectors(P.pel, P.neck, 0.66); this.chest.scale.set(0.15, 0.2, 0.095); basis(this.chest, up, P.front);
    this.pelvis.position.copy(P.pel); this.pelvis.scale.set(0.13, 0.12, 0.095); basis(this.pelvis, up, P.front);
    this.dress.position.copy(P.neck).addScaledVector(up, 0.01); basis(this.dress, up, P.front); this.dress.scale.set(1, this.dressLen, 1);
    // 手: 前腕の延長
    const hands = [this.handL, this.handR];
    for (let i = 0; i < 2; i++) {
      const d = new V3().subVectors(this._hd[i], this._el[i]).normalize();
      hands[i].position.copy(this._hd[i]); basis(hands[i], d, this.footFlat ? new V3(0, 0, 1) : new V3(0, 1, 0));
    }
    const feet = [this.footL, this.footR];
    for (let i = 0; i < 2; i++) {
      feet[i].position.copy(this._ft[i]);
      if (this.footFlat) feet[i].quaternion.setFromEuler(new THREE.Euler(0, (i ? -1 : 1) * 0.18, 0));
      else { const d = new V3().subVectors(this._ft[i], this._kn[i]).normalize(); basis(feet[i], new V3(0, 0.6, -0.8).normalize(), d.negate().add(new V3(0, 1, 0)).normalize()); }
    }
    this.head.position.copy(P.headC); this.head.quaternion.copy(this.headQ);
    const k = Math.round(clamp(this.mouth, 0, 1) * 4);
    this.headMeshes.forEach((m, i) => m.visible = i === k);
    
    this.root.updateMatrixWorld(true);
  }

  // 髪: 各房を重力方向へ垂らし、頭の楕円体からは押し出す
  updateHair(camPos, vel, t, lenScale = 1) {
    this.head.updateMatrixWorld(true);
    const M = this.head.matrixWorld, Mi = new THREE.Matrix4().copy(M).invert();
    const down = new V3(0, -1, 0).addScaledVector(vel, -0.09); down.normalize();
    const NP = this.NP, hp = this.hpos, hn = this.hnor;
    const p = new V3(), q = new V3(), ql = new V3(), tan = new V3(), side = new V3(), toC = new V3(), prev = new V3();
    const ra = HX * HEAD_R * 1.07, rb = HY * HEAD_R * 1.06, rc = HZ * HEAD_R * 1.09;
    let o = 0;
    for (const s of this.strands) {
      p.copy(s.a).applyMatrix4(M); const sl = s.len * lenScale / (NP - 1);
      const sway = Math.sin(t * 1.7 + s.ph) * 0.035;
      for (let j = 0; j < NP; j++) {
        if (j > 0) {
          q.copy(prev).addScaledVector(down, sl); q.x += (s.wob[j].x + sway) * sl; q.z += (s.wob[j].z + sway * 0.6) * sl;
          ql.copy(q).applyMatrix4(Mi);
          const e = (ql.x / ra) ** 2 + (ql.y / rb) ** 2 + (ql.z / rc) ** 2;
          if (e < 1) { ql.multiplyScalar(1 / Math.sqrt(e)); q.copy(ql).applyMatrix4(M); }
          tan.subVectors(q, prev).normalize(); p.copy(q);
        } else tan.copy(down);
        toC.subVectors(camPos, p).normalize();
        side.crossVectors(tan, toC); if (side.lengthSq() < 1e-8) side.set(1, 0, 0); side.normalize();
        const w = s.w * (1 - 0.75 * j / (NP - 1)) * 0.5;
        hp[o] = p.x - side.x * w; hp[o + 1] = p.y - side.y * w; hp[o + 2] = p.z - side.z * w;
        hp[o + 3] = p.x + side.x * w; hp[o + 4] = p.y + side.y * w; hp[o + 5] = p.z + side.z * w;
        const nx = toC.x + side.x * s.nj, ny = toC.y + side.y * s.nj, nzz = toC.z + side.z * s.nj, nl = 1 / Math.hypot(nx, ny, nzz);
        hn[o] = hn[o + 3] = nx * nl; hn[o + 1] = hn[o + 4] = ny * nl; hn[o + 2] = hn[o + 5] = nzz * nl;
        o += 6; prev.copy(p);
      }
    }
    this.hair.geometry.attributes.position.needsUpdate = true;
    this.hair.geometry.attributes.normal.needsUpdate = true;
  }
}
