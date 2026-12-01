// 環境: 団地の内廊下 + 404号室の玄関
import * as THREE from 'three';

export const W = 1.7, H = 2.35, Z0 = 10, Z1 = -38;
export const DOOR_Z = -16, DOOR_W = 0.8, DOOR_H = 1.95;
export const XI0 = W / 2 + 0.12, XI1 = 6.5, ZI0 = -16.65, ZI1 = -15.35, HI = 2.3, STEP_X = 2.0, STEP_H = 0.12;
export const LIGHT_Z = [-3, -8, -13, -18, -23, -28, -33]; // L1..L7

export function rng(a) {
  return function () {
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

function canvasTex(w, h, fn, srgb = true) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'); fn(g, w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8;
  return t;
}
function blotches(g, w, h, R, n, color, rMin, rMax, aMax, yMin = 0, yMax = 1) {
  for (let i = 0; i < n; i++) {
    const x = R() * w, y = (yMin + R() * (yMax - yMin)) * h, r = rMin + R() * (rMax - rMin);
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    const a = R() * aMax;
    gr.addColorStop(0, `rgba(${color},${a})`); gr.addColorStop(1, `rgba(${color},0)`);
    g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
  }
}
function streaks(g, w, R, n, y0, lenMin, lenMax, color, aMax) {
  for (let i = 0; i < n; i++) {
    const x = R() * w, len = lenMin + R() * (lenMax - lenMin), ww = 2 + R() * 14;
    const gr = g.createLinearGradient(0, y0, 0, y0 + len);
    gr.addColorStop(0, `rgba(${color},${R() * aMax})`); gr.addColorStop(1, `rgba(${color},0)`);
    g.fillStyle = gr; g.fillRect(x, y0, ww, len);
  }
}
function speckle(g, w, h, R, amt) {
  const im = g.getImageData(0, 0, w, h), d = im.data;
  for (let i = 0; i < d.length; i += 4) {
    const n = (R() - 0.5) * amt;
    d[i] += n; d[i + 1] += n; d[i + 2] += n;
  }
  g.putImageData(im, 0, 0);
}
function cracks(g, w, h, R, n, color) {
  g.strokeStyle = color; g.lineWidth = 1;
  for (let i = 0; i < n; i++) {
    let x = R() * w, y = R() * h; g.beginPath(); g.moveTo(x, y);
    const k = 6 + R() * 14 | 0; let a = R() * 6.28;
    for (let j = 0; j < k; j++) { a += (R() - 0.5) * 1.2; x += Math.cos(a) * 14; y += Math.sin(a) * 14; g.lineTo(x, y); }
    g.stroke();
  }
}

function wallTexture(seed) {
  return canvasTex(2048, 1024, (g, w, h) => {
    const R = rng(seed); const split = h * 0.6;
    g.fillStyle = '#a19c86'; g.fillRect(0, 0, w, split);
    g.fillStyle = '#56645b'; g.fillRect(0, split, w, h - split);
    blotches(g, w, h, R, 260, '70,62,44', 30, 220, 0.16);
    blotches(g, w, h, R, 120, '210,205,180', 20, 120, 0.10);
    streaks(g, w, R, 90, 0, 60, 420, '50,42,28', 0.30);
    streaks(g, w, R, 70, split, 40, 300, '20,26,22', 0.35);
    g.fillStyle = '#2b312c'; g.fillRect(0, split - 4, w, 6);
    // 天井際のカビ・床際の汚れ
    let gr = g.createLinearGradient(0, 0, 0, 120); gr.addColorStop(0, 'rgba(30,34,24,0.55)'); gr.addColorStop(1, 'rgba(30,34,24,0)');
    g.fillStyle = gr; g.fillRect(0, 0, w, 120);
    gr = g.createLinearGradient(0, h - 150, 0, h); gr.addColorStop(0, 'rgba(16,14,10,0)'); gr.addColorStop(1, 'rgba(16,14,10,0.7)');
    g.fillStyle = gr; g.fillRect(0, h - 150, w, 150);
    blotches(g, w, h, R, 60, '18,20,14', 20, 90, 0.4, 0, 0.1);
    blotches(g, w, h, R, 60, '14,12,8', 20, 80, 0.45, 0.9, 1);
    cracks(g, w, h, R, 14, 'rgba(30,26,20,0.55)');
    // 剥がれた貼り紙の跡
    for (let i = 0; i < 3; i++) {
      const x = R() * (w - 200), y = 120 + R() * 260;
      g.fillStyle = 'rgba(200,196,176,0.35)'; g.fillRect(x, y, 110 + R() * 50, 150 + R() * 40);
      g.fillStyle = 'rgba(60,50,30,0.35)'; g.fillRect(x, y, 14, 8); g.fillRect(x + 100, y, 14, 8);
    }
    speckle(g, w, h, R, 22);
  });
}
function floorTexture() {
  return canvasTex(1024, 1024, (g, w, h) => {
    const R = rng(11);
    g.fillStyle = '#4c5249'; g.fillRect(0, 0, w, h);
    const n = 4, s = w / n;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      const v = 70 + R() * 22 | 0;
      g.fillStyle = `rgb(${v - 4},${v + 4},${v - 6})`; g.fillRect(i * s + 1, j * s + 1, s - 2, s - 2);
    }
    blotches(g, w, h, R, 200, '20,20,14', 10, 110, 0.3);
    blotches(g, w, h, R, 80, '150,150,130', 10, 60, 0.12);
    g.strokeStyle = 'rgba(15,15,12,0.8)'; g.lineWidth = 2;
    for (let i = 0; i <= n; i++) { g.beginPath(); g.moveTo(i * s, 0); g.lineTo(i * s, h); g.stroke(); g.beginPath(); g.moveTo(0, i * s); g.lineTo(w, i * s); g.stroke(); }
    g.strokeStyle = 'rgba(20,18,14,0.35)';
    for (let i = 0; i < 70; i++) { const x = R() * w, y = R() * h; g.lineWidth = 1 + R() * 2; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (R() - 0.5) * 50, y + (R() - 0.5) * 240); g.stroke(); }
    speckle(g, w, h, R, 26);
  });
}
function roughTexture(seed, base, spread) {
  return canvasTex(512, 512, (g, w, h) => {
    const R = rng(seed);
    g.fillStyle = `rgb(${base},${base},${base})`; g.fillRect(0, 0, w, h);
    blotches(g, w, h, R, 90, '0,0,0', 20, 120, spread);
    blotches(g, w, h, R, 60, '255,255,255', 20, 100, spread);
    speckle(g, w, h, R, 30);
  }, false);
}
function ceilingTexture() {
  return canvasTex(1024, 1024, (g, w, h) => {
    const R = rng(21);
    g.fillStyle = '#8a887c'; g.fillRect(0, 0, w, h);
    blotches(g, w, h, R, 120, '60,50,30', 30, 200, 0.22);
    for (let i = 0; i < 9; i++) { // 雨漏りの輪染み
      const x = R() * w, y = R() * h, r = 40 + R() * 120;
      g.strokeStyle = `rgba(70,50,22,${0.25 + R() * 0.3})`; g.lineWidth = 3 + R() * 5;
      g.beginPath(); g.ellipse(x, y, r, r * (0.6 + R() * 0.5), R() * 3, 0, 6.3); g.stroke();
      blotches(g, w, h, rng(i + 5), 1, '80,60,30', r, r, 0.3);
    }
    speckle(g, w, h, R, 20);
  });
}
function doorTexture(num, base, seed) {
  return canvasTex(256, 640, (g, w, h) => {
    const R = rng(seed);
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    blotches(g, w, h, R, 50, '0,0,0', 20, 120, 0.25);
    blotches(g, w, h, R, 30, '255,255,255', 10, 70, 0.07);
    // 下部のサビ
    blotches(g, w, h, R, 90, '96,48,18', 6, 40, 0.5, 0.82, 1);
    streaks(g, w, R, 16, 0, 80, 500, '10,10,8', 0.25);
    // 郵便受け
    g.fillStyle = '#17191a'; g.fillRect(58, 300, 140, 26);
    g.strokeStyle = 'rgba(190,190,180,0.5)'; g.lineWidth = 2; g.strokeRect(54, 296, 148, 34);
    // 表札と部屋番号
    g.fillStyle = '#c9c6b4'; g.fillRect(84, 70, 88, 40);
    g.fillStyle = '#1a1a1a'; g.font = 'bold 30px sans-serif'; g.textAlign = 'center'; g.fillText(String(num), 128, 101);
    g.fillStyle = 'rgba(205,200,180,0.75)'; g.fillRect(84, 120, 88, 22);
    // ドアスコープ
    g.fillStyle = '#0a0a0a'; g.beginPath(); g.arc(128, 190, 7, 0, 6.3); g.fill();
    g.strokeStyle = '#8a8672'; g.lineWidth = 3; g.beginPath(); g.arc(128, 190, 9, 0, 6.3); g.stroke();
    speckle(g, w, h, R, 18);
  });
}
function doorInnerTexture() {
  return canvasTex(256, 640, (g, w, h) => {
    const R = rng(404);
    g.fillStyle = '#8f8a78'; g.fillRect(0, 0, w, h);
    blotches(g, w, h, R, 60, '40,34,20', 20, 120, 0.2);
    streaks(g, w, R, 14, 0, 80, 500, '30,24,12', 0.2);
    // 新聞受け
    g.fillStyle = '#6f6b5c'; g.fillRect(40, 290, 176, 120);
    g.strokeStyle = 'rgba(20,20,16,0.7)'; g.lineWidth = 3; g.strokeRect(40, 290, 176, 120);
    // ドアスコープ
    g.fillStyle = '#0a0a0a'; g.beginPath(); g.arc(128, 190, 8, 0, 6.3); g.fill();
    g.strokeStyle = '#b5b09a'; g.lineWidth = 3; g.beginPath(); g.arc(128, 190, 11, 0, 6.3); g.stroke();
    // 鍵・ドアガード
    g.fillStyle = '#b9b5a2'; g.fillRect(18, 250, 34, 46); g.fillRect(18, 150, 60, 14);
    g.fillStyle = '#55524a'; g.fillRect(30, 262, 10, 22);
    blotches(g, w, h, R, 50, '90,46,18', 5, 30, 0.4, 0.88, 1);
    speckle(g, w, h, R, 16);
  });
}
function exitTexture() {
  return canvasTex(256, 96, (g, w, h) => {
    g.fillStyle = '#0c7a3c'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#e8fff0'; g.fillRect(14, 12, 76, 72);
    g.fillStyle = '#0c7a3c';
    g.beginPath(); g.arc(56, 30, 8, 0, 6.3); g.fill();
    g.lineWidth = 8; g.strokeStyle = '#0c7a3c'; g.lineCap = 'round';
    g.beginPath(); g.moveTo(56, 40); g.lineTo(48, 58); g.lineTo(34, 72); g.moveTo(48, 58); g.lineTo(64, 66); g.lineTo(66, 78); g.moveTo(54, 44); g.lineTo(70, 50); g.moveTo(54, 44); g.lineTo(38, 48); g.stroke();
    g.fillStyle = '#e8fff0'; g.font = 'bold 44px sans-serif'; g.fillText('EXIT', 110, 64);
  });
}
function wallpaperTexture() {
  return canvasTex(1024, 1024, (g, w, h) => {
    const R = rng(77);
    g.fillStyle = '#b3ad9c'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 5000; i++) { g.fillStyle = `rgba(${R() < 0.5 ? '255,255,240' : '60,55,40'},${R() * 0.08})`; g.fillRect(R() * w, R() * h, 2 + R() * 5, 1 + R() * 2); }
    blotches(g, w, h, R, 80, '70,58,34', 30, 200, 0.14);
    streaks(g, w, R, 16, 0, 100, 500, '60,48,26', 0.14);
    let gr = g.createLinearGradient(0, h - 120, 0, h); gr.addColorStop(0, 'rgba(20,16,10,0)'); gr.addColorStop(1, 'rgba(20,16,10,0.5)');
    g.fillStyle = gr; g.fillRect(0, h - 120, w, 120);
    speckle(g, w, h, R, 14);
  });
}
function woodTexture() {
  return canvasTex(1024, 1024, (g, w, h) => {
    const R = rng(88);
    const n = 8, s = h / n; // 板は u 方向に走る
    for (let j = 0; j < n; j++) {
      const v = 70 + R() * 30;
      g.fillStyle = `rgb(${v + 22 | 0},${v - 8 | 0},${v - 34 | 0})`; g.fillRect(0, j * s, w, s);
      g.strokeStyle = 'rgba(30,16,6,0.25)'; g.lineWidth = 1;
      for (let k = 0; k < 14; k++) { const y = j * s + R() * s; g.beginPath(); g.moveTo(0, y); g.bezierCurveTo(w * 0.3, y + (R() - 0.5) * 12, w * 0.6, y + (R() - 0.5) * 12, w, y + (R() - 0.5) * 8); g.stroke(); }
      g.fillStyle = 'rgba(12,6,2,0.9)'; g.fillRect(0, j * s, w, 2);
      const x = R() * w; g.fillRect(x, j * s, 2, s);
    }
    blotches(g, w, h, R, 50, '10,6,2', 20, 140, 0.25);
    speckle(g, w, h, R, 14);
  });
}
function tileTexture() {
  return canvasTex(512, 512, (g, w, h) => {
    const R = rng(99);
    g.fillStyle = '#3d3d3a'; g.fillRect(0, 0, w, h);
    const n = 4, s = w / n;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const v = 52 + R() * 20 | 0; g.fillStyle = `rgb(${v},${v},${v - 4})`; g.fillRect(i * s + 3, j * s + 3, s - 6, s - 6); }
    blotches(g, w, h, R, 80, '10,10,8', 10, 80, 0.35);
    speckle(g, w, h, R, 26);
  });
}
function shojiTexture() {
  return canvasTex(512, 1024, (g, w, h) => {
    const R = rng(55);
    g.fillStyle = '#2a1d12'; g.fillRect(0, 0, w, h);
    for (let half = 0; half < 2; half++) for (let j = 0; j < 4; j++) {
      const x = 22 + half * 250, y = 30 + j * 180;
      const gr = g.createLinearGradient(x, y, x + 218, y + 160);
      gr.addColorStop(0, '#4d5454'); gr.addColorStop(1, '#3a4040');
      g.fillStyle = gr; g.fillRect(x, y, 218, 160);
    }
    g.fillStyle = '#3a2a1a'; g.fillRect(0, 760, w, 264);
    blotches(g, w, h, R, 40, '0,0,0', 20, 120, 0.3);
    speckle(g, w, h, R, 12);
  });
}

function quad(a, b, c, d, uvs, mat) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute([...a, ...b, ...c, ...a, ...c, ...d], 3));
  const [ua, ub, uc, ud] = uvs;
  g.setAttribute('uv', new THREE.Float32BufferAttribute([...ua, ...ub, ...uc, ...ua, ...uc, ...ud], 2));
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, mat); m.receiveShadow = true; m.castShadow = true;
  return m;
}
const wallX = (x, zA, zB, yA, yB, mat, us = 4, vs = H) =>
  quad([x, yA, zA], [x, yA, zB], [x, yB, zB], [x, yB, zA], [[zA / us, yA / vs], [zB / us, yA / vs], [zB / us, yB / vs], [zA / us, yB / vs]], mat);
const wallZ = (z, xA, xB, yA, yB, mat, us = 4, vs = H) =>
  quad([xA, yA, z], [xB, yA, z], [xB, yB, z], [xA, yB, z], [[xA / us, yA / vs], [xB / us, yA / vs], [xB / us, yB / vs], [xA / us, yB / vs]], mat);
const planeY = (y, xA, xB, zA, zB, mat, us = 1.2, vs = 1.2) =>
  quad([xA, y, zA], [xA, y, zB], [xB, y, zB], [xB, y, zA], [[xA / us, zA / vs], [xA / us, zB / vs], [xB / us, zB / vs], [xB / us, zA / vs]], mat);

function box(w, h, d, mat, x, y, z) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; return m;
}

export function buildEnvironment(scene) {
  const env = { tubes: [], lights: [] };
  const std = (o) => new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, ...o });

  const wallMatL = std({ map: wallTexture(1), roughness: 0.86 });
  const wallMatR = std({ map: wallTexture(2), roughness: 0.86 });
  const floorMat = std({ map: floorTexture(), roughness: 0.55, roughnessMap: roughTexture(3, 120, 0.5), metalness: 0.0 });
  const ceilMat = std({ map: ceilingTexture(), roughness: 0.95, color: 0x777777 });
  const metal = std({ color: 0x5a5d5c, roughness: 0.45, metalness: 0.7 });
  const darkMetal = std({ color: 0x2a2c2c, roughness: 0.5, metalness: 0.6 });
  const frameMat = std({ color: 0x3a3d3a, roughness: 0.6, metalness: 0.3 });

  const g = new THREE.Group(); scene.add(g);
  // 廊下
  g.add(wallX(-W / 2, Z0, Z1, 0, H, wallMatL));
  const dz0 = DOOR_Z - DOOR_W / 2, dz1 = DOOR_Z + DOOR_W / 2;
  g.add(wallX(W / 2, Z0, dz1, 0, H, wallMatR));
  g.add(wallX(W / 2, dz0, Z1, 0, H, wallMatR));
  g.add(wallX(W / 2, dz0, dz1, DOOR_H, H, wallMatR));
  g.add(planeY(0, -W / 2, W / 2, Z1, Z0, floorMat));
  g.add(planeY(H, -W / 2, W / 2, Z1, Z0, ceilMat, 2.4, 2.4));
  g.add(wallZ(Z1, -W / 2, W / 2, 0, H, wallMatL));
  g.add(wallZ(Z0, -W / 2, W / 2, 0, H, wallMatL));
  // 巾木
  g.add(box(0.015, 0.09, Z0 - Z1, darkMetal, -W / 2 + 0.008, 0.045, (Z0 + Z1) / 2));
  // 天井の配管
  const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, Z0 - Z1, 8), std({ color: 0x6e6d62, roughness: 0.6, metalness: 0.4 }));
  pipe.rotation.x = Math.PI / 2; pipe.position.set(-W / 2 + 0.12, H - 0.08, (Z0 + Z1) / 2); pipe.castShadow = true; g.add(pipe);
  const pipe2 = pipe.clone(); pipe2.scale.set(0.5, 1, 0.5); pipe2.position.set(-W / 2 + 0.2, H - 0.05, (Z0 + Z1) / 2); g.add(pipe2);
  for (let z = Z0 - 1; z > Z1; z -= 2.5) g.add(box(0.14, 0.02, 0.03, darkMetal, -W / 2 + 0.14, H - 0.02, z));

  // 蛍光灯
  const housingMat = std({ color: 0x9a988c, roughness: 0.7 });
  LIGHT_Z.forEach((z, i) => {
    g.add(box(0.14, 0.05, 1.28, housingMat, 0, H - 0.025, z));
    const tubeMat = new THREE.MeshStandardMaterial({ color: 0x222222, emissive: 0xdfe8d8, emissiveIntensity: 6 });
    const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 1.2, 8), tubeMat);
    tube.rotation.x = Math.PI / 2; tube.position.set(0, H - 0.07, z); g.add(tube);
    const L = new THREE.PointLight(0xdfead2, 0, 16, 2); L.position.set(0, H - 0.5, z); g.add(L);
    env.tubes.push(tubeMat); env.lights.push(L);
  });
  // 電球切れの照明(手前側、カメラ背後)
  for (const z of [2, 7]) {
    g.add(box(0.14, 0.05, 1.28, housingMat, 0, H - 0.025, z));
    const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 1.2, 8), std({ color: 0x55554c, roughness: 0.3 }));
    tube.rotation.x = Math.PI / 2; tube.position.set(0, H - 0.07, z); g.add(tube);
  }

  // 非常口の誘導灯(突き当たり)
  const exitMat = new THREE.MeshStandardMaterial({ map: exitTexture(), emissiveMap: exitTexture(), emissive: 0xffffff, emissiveIntensity: 1.6 });
  const exit = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.16, 0.05), [housingMat, housingMat, housingMat, housingMat, exitMat, housingMat]);
  exit.position.set(0, H - 0.2, Z1 + 0.05); g.add(exit);
  env.exitMat = exitMat;
  const exitL = new THREE.PointLight(0x2cff88, 0.55, 12, 2); exitL.position.set(0, H - 0.3, Z1 + 0.5); g.add(exitL);
  env.exitLight = exitL;
  // 突き当たりの鉄扉
  g.add(box(0.9, 2.0, 0.04, std({ map: doorTexture('', '#4a4f4c', 900), roughness: 0.6, metalness: 0.3 }), 0, 1.0, Z1 + 0.03));
  g.add(box(0.9, 2.0, 0.04, std({ map: doorTexture('', '#3f4644', 901), roughness: 0.6, metalness: 0.3 }), 0, 1.0, Z0 - 0.03));

  // 火災報知器の赤ランプ
  const redMat = new THREE.MeshStandardMaterial({ color: 0x300000, emissive: 0xff1a08, emissiveIntensity: 3.0 });
  const red = new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 8), redMat); red.position.set(-W / 2 + 0.03, 1.95, -10.2); g.add(red);
  g.add(box(0.04, 0.22, 0.22, std({ color: 0x7a1c14, roughness: 0.5 }), -W / 2 + 0.02, 1.62, -10.2));
  // 消火器
  const ext = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.42, 12), std({ color: 0x8c1510, roughness: 0.35 }));
  ext.position.set(-W / 2 + 0.11, 0.21, -10.2); ext.castShadow = true; g.add(ext);
  const extTop = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.04, 0.1, 8), darkMetal); extTop.position.set(-W / 2 + 0.11, 0.47, -10.2); g.add(extTop);

  // 各戸のドア
  const doorColors = ['#3c4a50', '#46403a', '#3a4840', '#4a3a34', '#3c4450'];
  const addDoor = (side, z, num, k) => {
    const x = side * (W / 2 - 0.012);
    const mat = std({ map: doorTexture(num, doorColors[k % doorColors.length], 100 + k), roughness: 0.55, metalness: 0.25 });
    const leaf = new THREE.Mesh(new THREE.BoxGeometry(0.03, DOOR_H, DOOR_W), [mat, mat, frameMat, frameMat, frameMat, frameMat]);
    leaf.position.set(x, DOOR_H / 2, z); leaf.castShadow = true; leaf.receiveShadow = true; g.add(leaf);
    const fx = side * (W / 2 - 0.03);
    g.add(box(0.07, DOOR_H + 0.06, 0.06, frameMat, fx, DOOR_H / 2 + 0.03, z - DOOR_W / 2 - 0.03));
    g.add(box(0.07, DOOR_H + 0.06, 0.06, frameMat, fx, DOOR_H / 2 + 0.03, z + DOOR_W / 2 + 0.03));
    g.add(box(0.07, 0.06, DOOR_W + 0.12, frameMat, fx, DOOR_H + 0.03, z));
    const knob = new THREE.Mesh(new THREE.SphereGeometry(0.032, 12, 10), metal); knob.position.set(side * (W / 2 - 0.08), 0.98, z + 0.3); knob.castShadow = true; g.add(knob);
    // メーターボックス
    g.add(box(0.03, 0.5, 0.36, std({ color: 0x565b55, roughness: 0.6, metalness: 0.3 }), side * (W / 2 - 0.016), 1.1, z - 0.85));
  };
  let k = 0;
  for (let z = 6, n = 409; z > Z1 + 2; z -= 5, n--) if (Math.abs(z - (DOOR_Z)) > 0.5) addDoor(-1, z - 2.5, n + 10, k++);
  for (let z = 9, n = 409; z > Z1 + 2; z -= 5, n--) { if (Math.abs(z - DOOR_Z) > 0.5) addDoor(1, z, n, k++); }

  // 小物
  const umb = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.03, 0.85, 8), std({ color: 0x1a2030, roughness: 0.5 }));
  umb.position.set(W / 2 - 0.08, 0.42, -6.5); umb.rotation.z = -0.12; umb.castShadow = true; g.add(umb);
  const bag = new THREE.Mesh(new THREE.SphereGeometry(0.19, 10, 8), std({ color: 0x8f9396, roughness: 0.35, transparent: false }));
  bag.scale.set(1, 0.85, 1); bag.position.set(-W / 2 + 0.22, 0.16, -21.3); bag.castShadow = true; g.add(bag);
  const trike = box(0.3, 0.42, 0.5, std({ color: 0x374a5a, roughness: 0.6 }), W / 2 - 0.2, 0.21, -26.6); g.add(trike);

  // ---- 404号室
  const hero = new THREE.Group(); hero.position.set(W / 2 + 0.02, 0, DOOR_Z - DOOR_W / 2); g.add(hero);
  const outMat = std({ map: doorTexture(404, '#3f484c', 404), roughness: 0.55, metalness: 0.25 });
  const inMat = std({ map: doorInnerTexture(), roughness: 0.6, metalness: 0.2 });
  const leaf = new THREE.Mesh(new THREE.BoxGeometry(0.04, DOOR_H, DOOR_W), [inMat, outMat, frameMat, frameMat, frameMat, frameMat]);
  leaf.position.set(0, DOOR_H / 2, DOOR_W / 2); leaf.castShadow = true; leaf.receiveShadow = true; hero.add(leaf);
  const knobO = new THREE.Mesh(new THREE.SphereGeometry(0.032, 12, 10), metal); knobO.position.set(-0.06, 0.98, DOOR_W - 0.1); hero.add(knobO);
  const lever = box(0.05, 0.03, 0.13, metal, 0.06, 0.98, DOOR_W - 0.14); hero.add(lever);
  env.heroDoor = hero;
  // ドア枠
  const jx = W / 2 + 0.06;
  g.add(box(0.14, DOOR_H + 0.05, 0.05, frameMat, jx, DOOR_H / 2, dz0 - 0.025));
  g.add(box(0.14, DOOR_H + 0.05, 0.05, frameMat, jx, DOOR_H / 2, dz1 + 0.025));
  g.add(box(0.14, 0.05, DOOR_W + 0.1, frameMat, jx, DOOR_H + 0.025, DOOR_Z));

  const paper = std({ map: wallpaperTexture(), roughness: 0.9 });
  const wood = std({ map: woodTexture(), roughness: 0.38, roughnessMap: roughTexture(8, 150, 0.35) });
  const tile = std({ map: tileTexture(), roughness: 0.7 });
  const white = std({ color: 0x8d8b82, roughness: 0.95 });
  g.add(wallZ(ZI0, XI0, XI1, 0, HI, paper, 2.4, HI));
  g.add(wallZ(ZI1, XI0, XI1, 0, HI, paper, 2.4, HI));
  g.add(wallX(XI0, ZI0, dz0, 0, HI, paper, 2.4, HI));
  g.add(wallX(XI0, dz1, ZI1, 0, HI, paper, 2.4, HI));
  g.add(wallX(XI0, dz0, dz1, DOOR_H, HI, paper, 2.4, HI));
  g.add(planeY(HI, XI0, XI1, ZI0, ZI1, white));
  g.add(planeY(0, W / 2, STEP_X, ZI0, ZI1, tile, 0.8, 0.8));
  g.add(planeY(STEP_H, STEP_X, XI1, ZI0, ZI1, wood, 2.0, 1.0));
  g.add(wallX(STEP_X, ZI0, ZI1, 0, STEP_H, std({ color: 0x3a2414, roughness: 0.5 })));
  g.add(wallX(XI1, ZI0, ZI1, STEP_H, HI, std({ map: shojiTexture(), roughness: 0.6 }), ZI1 - ZI0, HI - STEP_H).translateY(0));
  // 下駄箱と小物
  const cab = std({ color: 0x4d3826, roughness: 0.55 });
  g.add(box(0.95, 0.92, 0.3, cab, 1.5, 0.46, ZI1 - 0.15));
  g.add(box(0.99, 0.03, 0.33, std({ color: 0x35261a, roughness: 0.4 }), 1.5, 0.935, ZI1 - 0.16));
  g.add(box(0.012, 0.8, 0.005, darkMetal, 1.5, 0.46, ZI1 - 0.302));
  const vase = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 0.16, 10), std({ color: 0x5c6d7a, roughness: 0.25 })); vase.position.set(1.25, 1.03, ZI1 - 0.16); vase.castShadow = true; g.add(vase);
  g.add(box(0.16, 0.02, 0.11, std({ color: 0x23201c, roughness: 0.5 }), 1.72, 0.96, ZI1 - 0.16));
  const shoeMat = [std({ color: 0x18181a, roughness: 0.4 }), std({ color: 0x4a3524, roughness: 0.5 }), std({ color: 0x8f8d86, roughness: 0.6 })];
  const shoe = (x, z, rot, m) => { const s = new THREE.Mesh(new THREE.SphereGeometry(0.5, 10, 8), shoeMat[m]); s.scale.set(0.1, 0.085, 0.27); s.position.set(x, 0.04, z); s.rotation.y = rot; s.castShadow = true; g.add(s); };
  shoe(1.25, ZI0 + 0.2, 1.5, 0); shoe(1.25, ZI0 + 0.33, 1.62, 0);
  shoe(1.72, ZI0 + 0.22, 1.2, 1); shoe(1.6, ZI0 + 0.42, 1.9, 1);
  shoe(1.12, -15.75, 1.55, 2); shoe(1.16, -15.6, 1.5, 2);
  // 壁の額縁とスイッチ
  g.add(box(0.36, 0.48, 0.02, std({ color: 0x1c1712, roughness: 0.4 }), 4.4, 1.6, ZI1 - 0.012));
  g.add(box(0.3, 0.42, 0.022, std({ color: 0x6f6a58, roughness: 0.8 }), 4.4, 1.6, ZI1 - 0.013));
  g.add(box(0.07, 0.12, 0.012, std({ color: 0xb0ac9c, roughness: 0.5 }), 2.2, 1.25, ZI1 - 0.007));
  // フックに掛かった黒いコート(見間違いの影)
  const coatPts = [[0.0, 0], [0.09, -0.02], [0.2, -0.1], [0.19, -0.5], [0.22, -0.9], [0.24, -1.12], [0.0, -1.12]].map(p => new THREE.Vector2(p[0], p[1]));
  const coat = new THREE.Mesh(new THREE.LatheGeometry(coatPts, 14), std({ color: 0x101216, roughness: 0.8 }));
  coat.scale.set(1, 1, 0.38); coat.position.set(3.15, 1.72, ZI0 + 0.1); coat.castShadow = true; g.add(coat);
  const hood = new THREE.Mesh(new THREE.SphereGeometry(0.1, 10, 8), std({ color: 0x0e1014, roughness: 0.8 })); hood.scale.set(1, 1.1, 0.6); hood.position.set(3.15, 1.78, ZI0 + 0.09); g.add(hood);
  g.add(box(0.04, 0.03, 0.08, metal, 3.15, 1.86, ZI0 + 0.04));
  return env;
}
