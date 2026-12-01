// 地下道のシーン構築と、時刻 t のフレーム描画
import * as THREE from 'three';
import * as TL from './timeline.mjs';
import * as TX from './textures.mjs';

const { W, H, T, LAMP_Z, SHUTTER_Z, clamp, lerp, sm, hash } = TL;
const PI = Math.PI;
const CW = 3.2, CH = 2.6;            // 通路の幅・高さ
const HX = CW / 2;

export async function createFilm(out) {
  const glc = document.createElement('canvas'); glc.width = W; glc.height = H;
  const renderer = new THREE.WebGLRenderer({ canvas: glc, antialias: false, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false);
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const QS = (new URLSearchParams(location.search));
  const SCALE = +(QS.get('scale') || 1);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x030605, 0.03);
  scene.background = new THREE.Color(0x000000);
  const cam = new THREE.PerspectiveCamera(62, W / H, 0.04, 200);
  cam.rotation.order = 'YXZ';

  // ================= マテリアル =================
  const wallL = TX.wallTextures(11, 28), wallR = TX.wallTextures(29, 28);
  wallR.map.offset.x = wallR.normalMap.offset.x = wallR.roughnessMap.offset.x = 0.37;
  const mWallL = new THREE.MeshStandardMaterial({ ...wallL, roughness: 1, metalness: 0, normalScale: new THREE.Vector2(1, 1) });
  const mWallR = new THREE.MeshStandardMaterial({ ...wallR, roughness: 1, metalness: 0 });
  const fl = TX.floorTextures(7, 84 / CW);
  const mFloor = new THREE.MeshStandardMaterial({ ...fl, roughness: 0.7, metalness: 0.0 });
  const mCeil = new THREE.MeshStandardMaterial({ map: TX.concreteTexture(3, 1, 26, '#4c4d47'), roughness: 0.95 });
  const mConc = new THREE.MeshStandardMaterial({ map: TX.concreteTexture(5, 2, 1, '#5c5d56'), roughness: 0.9 });
  const mConcWall = new THREE.MeshStandardMaterial({ map: TX.concreteTexture(8, 4, 2, '#63645c'), roughness: 0.92 });
  const mStepTop = new THREE.MeshStandardMaterial({ map: TX.concreteTexture(9, 2, 0.3, '#585950'), roughness: 0.45 });
  const mMetal = new THREE.MeshStandardMaterial({ color: 0x3a3d3c, roughness: 0.55, metalness: 0.6 });
  const mPipe = new THREE.MeshStandardMaterial({ color: 0x6d6f66, roughness: 0.6, metalness: 0.3 });
  const mRail = new THREE.MeshStandardMaterial({ color: 0x8a8d86, roughness: 0.35, metalness: 0.7 });
  const mDark = new THREE.MeshStandardMaterial({ color: 0x101110, roughness: 0.9 });
  const glowTex = TX.glowTexture();

  const add = (geo, mat, x, y, z, rx = 0, ry = 0, rz = 0, parent = scene) => {
    const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.set(rx, ry, rz); parent.add(m); return m;
  };

  // ================= 通路(z: 0 → -84)=================
  const L = 84, ZC = -L / 2;
  const floor = add(new THREE.PlaneGeometry(CW, L), mFloor, 0, 0, ZC, -PI / 2); floor.receiveShadow = true;
  add(new THREE.PlaneGeometry(CW, L), mCeil, 0, CH, ZC, PI / 2);
  const wl = add(new THREE.PlaneGeometry(L, CH), mWallL, -HX, CH / 2, ZC, 0, PI / 2); wl.receiveShadow = true;
  const wr = add(new THREE.PlaneGeometry(L, CH), mWallR, HX, CH / 2, ZC, 0, -PI / 2); wr.receiveShadow = true;
  // 点字ブロック
  const tact = add(new THREE.PlaneGeometry(0.3, L), new THREE.MeshStandardMaterial({ map: TX.tactileTexture(L / 0.3), roughness: 0.6 }), -0.55, 0.006, ZC, -PI / 2);
  tact.receiveShadow = true;
  // 排水溝
  add(new THREE.PlaneGeometry(0.16, L), mDark, HX - 0.1, 0.004, ZC, -PI / 2);
  // 梁と柱型(6m ごと)
  for (let z = -6; z > -80; z -= 6) {
    add(new THREE.BoxGeometry(CW, 0.24, 0.32), mConc, 0, CH - 0.12, z);
    add(new THREE.BoxGeometry(0.1, CH, 0.32), mConc, -HX + 0.05, CH / 2, z);
    add(new THREE.BoxGeometry(0.1, CH, 0.32), mConc, HX - 0.05, CH / 2, z);
  }
  // 配管
  for (const [px, py, r] of [[HX - 0.22, CH - 0.34, 0.045], [HX - 0.36, CH - 0.3, 0.028], [-HX + 0.2, CH - 0.32, 0.035]])
    add(new THREE.CylinderGeometry(r, r, L, 10), mPipe, px, py, ZC, PI / 2);
  // 手すり
  add(new THREE.CylinderGeometry(0.022, 0.022, 76, 8), mRail, -HX + 0.09, 0.92, -39, PI / 2);
  for (let z = -2; z > -77; z -= 2) add(new THREE.BoxGeometry(0.09, 0.02, 0.02), mRail, -HX + 0.045, 0.9, z);

  // ================= 蛍光灯 =================
  const lamps = [];
  const tubeGeo = new THREE.CylinderGeometry(0.019, 0.019, 1.2, 8);
  const LAMP_COLOR = new THREE.Color(0xd2ecdc);
  LAMP_Z.forEach((z, i) => {
    add(new THREE.BoxGeometry(0.2, 0.05, 1.32), mMetal, 0, CH - 0.025, z);
    const tubeMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    const tube = add(tubeGeo, tubeMat, 0, CH - 0.075, z, PI / 2);
    const light = new THREE.PointLight(LAMP_COLOR, 0, 17, 1.9); light.position.set(0, CH - 0.55, z); scene.add(light);
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xbfe6d0, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
    glow.position.set(0, CH - 0.12, z); glow.scale.set(2.2, 1.1, 1); scene.add(glow);
    lamps.push({ tube, tubeMat, light, glow, z });
  });
  // 影を落とす灯り(lamp 6 の位置から前方へ)
  const spot = new THREE.SpotLight(LAMP_COLOR, 0, 30, 1.02, 0.6, 1.0);
  spot.position.set(0, CH - 0.12, LAMP_Z[6]); spot.target.position.set(0, 0, LAMP_Z[6] - 4.6);
  spot.castShadow = true; spot.shadow.mapSize.set(2048, 2048); spot.shadow.camera.near = 0.2; spot.shadow.camera.far = 30; spot.shadow.bias = -0.0015; spot.shadow.radius = 2.5;
  scene.add(spot, spot.target);
  scene.add(new THREE.HemisphereLight(0x10201a, 0x050505, 0.12));
  const fill = new THREE.PointLight(0xbfd8d0, 0, 7, 1.6); scene.add(fill);

  // ================= 入口の階段(z: 0 → 8)=================
  const stepMats = [mConc, mConc, mStepTop, mConc, mConc, mConc];
  for (let i = 0; i < 20; i++) {
    const h = (i + 1) * 0.18; const s = add(new THREE.BoxGeometry(CW, h, 0.4), stepMats, 0, h / 2, i * 0.4 + 0.2);
    add(new THREE.BoxGeometry(CW, 0.012, 0.05), new THREE.MeshStandardMaterial({ color: 0x9a7d18, roughness: 0.6 }), 0, h + 0.004, i * 0.4 + 0.03);
  }
  add(new THREE.PlaneGeometry(CW, 4), mConc, 0, 3.6, 10, -PI / 2);
  add(new THREE.PlaneGeometry(11, 8), mConcWall, -HX, 4, 5.5, 0, PI / 2);
  add(new THREE.PlaneGeometry(11, 8), mConcWall, HX, 4, 5.5, 0, -PI / 2);
  const slope = Math.atan(0.45);
  add(new THREE.PlaneGeometry(CW, 12), mCeil, 0, CH + 5.5 * 0.45, 5.5, PI / 2 - slope);
  add(new THREE.CylinderGeometry(0.022, 0.022, 9.2, 8), mRail, 0, 0.92 + 4.1 * 0.45, 4.1, PI / 2 - slope);
  const stairLight = new THREE.PointLight(0xcfe6ff, 0, 12, 1.8); stairLight.position.set(0, CH + 2.2 * 0.45 - 0.4, 2.2); scene.add(stairLight);
  const stairTubeMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  add(tubeGeo, stairTubeMat, 0, CH + 2.2 * 0.45 - 0.08, 2.2, PI / 2 - slope);
  const entryBlue = new THREE.PointLight(0x4a6cc0, 0, 16, 1.6); entryBlue.position.set(0.5, 6.4, 9.5); scene.add(entryBlue);

  // ================= 出口(シャッターの向こう)=================
  for (let i = 0; i < 18; i++) {
    const h = (i + 1) * 0.18; add(new THREE.BoxGeometry(CW, h, 0.4), stepMats, 0, h / 2, -84 - i * 0.4 - 0.2);
    add(new THREE.BoxGeometry(CW, 0.012, 0.05), new THREE.MeshStandardMaterial({ color: 0x9a7d18, roughness: 0.6 }), 0, h + 0.004, -84 - i * 0.4 - 0.03);
  }
  add(new THREE.PlaneGeometry(CW + 8, 8), mConc, 0, 3.24, -95.2, -PI / 2);
  add(new THREE.PlaneGeometry(12, 4.4), mConcWall, -HX, 2.2, -90, 0, PI / 2);
  add(new THREE.PlaneGeometry(12, 4.4), mConcWall, HX, 2.2, -90, 0, -PI / 2);
  add(new THREE.PlaneGeometry(CW, 3.9), mCeil, 0, CH + 1.7 * 0.45, -85.7, PI / 2 + slope);
  add(new THREE.CylinderGeometry(0.022, 0.022, 8.6, 8), mRail, 0, 0.95 + 3.6 * 0.45, -87.7, PI / 2 + slope);
  for (const z of [-84.3, -87.7, -91]) add(new THREE.CylinderGeometry(0.018, 0.018, 0.95, 6), mRail, 0, 0.47 + Math.max(0, (-84 - z)) * 0.45, z);
  const sky = add(new THREE.PlaneGeometry(90, 60), new THREE.MeshBasicMaterial({ map: TX.skyTexture(), fog: false, color: 0x888888 }), 0, 22, -150);
  // 街灯
  add(new THREE.CylinderGeometry(0.05, 0.06, 5, 8), mMetal, 2.4, 5.7, -93.2);
  add(new THREE.BoxGeometry(0.9, 0.08, 0.2), mMetal, 2.0, 8.2, -93.2);
  const streetMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(6, 3.2, 1.2) });
  add(new THREE.BoxGeometry(0.4, 0.05, 0.16), streetMat, 1.7, 8.14, -93.2);
  const street = new THREE.PointLight(0xffa24a, 110, 40, 1.7); street.position.set(1.6, 7.9, -93.0); scene.add(street);
  const streetGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xffa050, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, fog: false, opacity: 0.9 }));
  streetGlow.position.set(1.7, 8.1, -93.2); streetGlow.scale.set(5, 5, 1); scene.add(streetGlow);
  // 出口の裸電球
  const bulbMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  add(new THREE.SphereGeometry(0.045, 12, 8), bulbMat, 0, CH - 0.18, -80.8);
  add(new THREE.CylinderGeometry(0.008, 0.008, 0.14, 6), mDark, 0, CH - 0.07, -80.8);
  const bulb = new THREE.PointLight(0xffc48c, 0, 14, 1.9); bulb.position.set(0, CH - 0.22, -80.8); scene.add(bulb);
  const bulbGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xffb070, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
  bulbGlow.position.set(0, CH - 0.18, -80.8); bulbGlow.scale.set(1.3, 1.3, 1); scene.add(bulbGlow);
  // 雨
  const NR = 900, rainPos = new Float32Array(NR * 6), rainSeed = [];
  for (let i = 0; i < NR; i++) rainSeed.push([hash(i * 1.1) * 9 - 4.5, hash(i * 2.3 + 5), -85.6 - hash(i * 3.7 + 9) * 14, 8 + hash(i * 5.1) * 4]);
  const rainGeo = new THREE.BufferGeometry(); rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3));
  const rain = new THREE.LineSegments(rainGeo, new THREE.LineBasicMaterial({ color: new THREE.Color(1.6, 1.1, 0.7), transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false }));
  rain.frustumCulled = false; scene.add(rain);

  // ================= シャッター =================
  add(new THREE.BoxGeometry(CW, 0.34, 0.34), mMetal, 0, CH - 0.17, SHUTTER_Z);
  add(new THREE.BoxGeometry(0.08, CH, 0.12), mMetal, -HX + 0.04, CH / 2, SHUTTER_Z);
  add(new THREE.BoxGeometry(0.08, CH, 0.12), mMetal, HX - 0.04, CH / 2, SHUTTER_Z);
  const shT = TX.shutterTextures(17);
  const SH_H = 2.7, shGeo = new THREE.PlaneGeometry(CW, SH_H, 32, 36);
  const shBase = shGeo.attributes.position.array.slice();
  const shutter = add(shGeo, new THREE.MeshStandardMaterial({ ...shT, roughness: 0.55, metalness: 0.25, side: THREE.DoubleSide, color: 0xb0b4b4 }), 0, 0, SHUTTER_Z);
  const shBar = add(new THREE.BoxGeometry(CW, 0.07, 0.06), mMetal, 0, -SH_H / 2 + 0.03, 0, 0, 0, 0, shutter);
  const paper2 = add(new THREE.PlaneGeometry(0.4, 0.56), new THREE.MeshStandardMaterial({ map: TX.paperSign2(), roughness: 0.9 }), 0.16, 0, -0.045, 0, PI, 0.05, shutter);

  // 警告灯(シャッターが降りるあいだ点滅)
  const beaconMat = new THREE.MeshBasicMaterial({ color: 0x110500 });
  add(new THREE.SphereGeometry(0.07, 12, 8), beaconMat, -1.15, CH - 0.42, SHUTTER_Z + 0.26);
  const beacon = new THREE.PointLight(0xff7a10, 0, 22, 1.6); beacon.position.set(-1.1, CH - 0.5, SHUTTER_Z + 0.45); scene.add(beacon);
  const beaconGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xff7a10, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0 }));
  beaconGlow.position.set(-1.15, CH - 0.42, SHUTTER_Z + 0.3); beaconGlow.scale.set(1.6, 1.6, 1); scene.add(beaconGlow);

  // ================= 貼り紙・ポスター・出口サイン =================
  add(new THREE.PlaneGeometry(0.42, 0.59), new THREE.MeshStandardMaterial({ map: TX.paperSign1(), roughness: 0.9 }), HX - 0.012, 1.5, -4.75, 0, -PI / 2, -0.035);
  add(new THREE.PlaneGeometry(0.6, 0.8), new THREE.MeshStandardMaterial({ map: TX.poster(0), roughness: 0.8 }), -HX + 0.012, 1.55, -1.7, 0, PI / 2, 0.01);
  add(new THREE.PlaneGeometry(0.6, 0.8), new THREE.MeshStandardMaterial({ map: TX.poster(1), roughness: 0.8 }), -HX + 0.012, 1.55, -40.2, 0, PI / 2, -0.02);
  add(new THREE.PlaneGeometry(0.6, 0.8), new THREE.MeshStandardMaterial({ map: TX.poster(0), roughness: 0.8 }), HX - 0.012, 1.55, -61.5, 0, -PI / 2, 0.015);
  const exitSign = add(new THREE.BoxGeometry(0.62, 0.24, 0.06), [mMetal, mMetal, mMetal, mMetal, new THREE.MeshBasicMaterial({ map: TX.exitSignTexture(), color: new THREE.Color(2.2, 2.2, 2.2) }), mMetal], 0.75, CH - 0.42, -72.2);
  const exitLight = new THREE.PointLight(0x30ff90, 1.6, 6, 2); exitLight.position.set(0.75, CH - 0.5, -71.8); scene.add(exitLight);

  // ================= 怪異 =================
  const mSkin = new THREE.MeshStandardMaterial({ color: 0x4d5751, roughness: 0.85 });
  const mHair = new THREE.MeshLambertMaterial({ color: 0x030303, side: THREE.DoubleSide });
  const hairTex = TX.hairTexture();
  const mStrand = new THREE.MeshLambertMaterial({ color: 0x030303, side: THREE.DoubleSide, alphaMap: hairTex, alphaTest: 0.35, transparent: false });
  const mDress = new THREE.MeshStandardMaterial({ map: TX.dressTexture(), roughness: 0.95, side: THREE.DoubleSide });
  const faceCv = TX.cv(384, 480), faceG = faceCv.getContext('2d');
  TX.drawFace(faceG, 384, 480, 0, 0);
  const faceTex = new THREE.CanvasTexture(faceCv); faceTex.colorSpace = THREE.SRGBColorSpace;
  const mFace = new THREE.MeshStandardMaterial({ map: faceTex, color: 0x8a8a8a, emissiveMap: faceTex, emissive: 0xffffff, emissiveIntensity: 0.05, roughness: 0.8 });

  function makeArm(side) {
    const sh = new THREE.Group();
    const upper = add(new THREE.CylinderGeometry(0.03, 0.024, 0.36, 8), mSkin, 0, -0.18, 0, 0, 0, 0, sh);
    const el = new THREE.Group(); el.position.y = -0.36; sh.add(el);
    add(new THREE.CylinderGeometry(0.024, 0.018, 0.44, 8), mSkin, 0, -0.22, 0, 0, 0, 0, el);
    const hand = new THREE.Group(); hand.position.y = -0.44; el.add(hand);
    add(new THREE.SphereGeometry(0.04, 12, 8), mSkin, 0, -0.045, 0, 0, 0, 0, hand).scale.set(0.95, 1.25, 0.34);
    const fingers = [];
    for (let f = 0; f < 5; f++) {
      const fg = new THREE.Group(); fg.position.set((f - 2) * 0.017 * (f === 0 ? 1.7 : 1), f === 0 ? -0.03 : -0.085, 0);
      fg.rotation.z = (f - 2) * 0.13 * side + (f === 0 ? 0.55 * side : 0);
      const len = f === 0 ? 0.085 : 0.155 + (f === 2 ? 0.02 : 0) - (f === 4 ? 0.03 : 0);
      add(new THREE.CylinderGeometry(0.0095, 0.008, len * 0.55, 8), mSkin, 0, -len * 0.275, 0, 0, 0, 0, fg);
      const kn = new THREE.Group(); kn.position.y = -len * 0.55; kn.rotation.x = -0.4; fg.add(kn);      // 節くれだった指
      add(new THREE.SphereGeometry(0.0095, 6, 5), mSkin, 0, 0, 0, 0, 0, 0, kn);
      add(new THREE.CylinderGeometry(0.008, 0.0035, len * 0.5, 8), mSkin, 0, -len * 0.25, 0, 0, 0, 0, kn);
      hand.add(fg); fingers.push(fg);
    }
    sh.traverse(o => { if (o.isMesh) o.castShadow = true; });
    return { sh, el, hand, fingers };
  }
  function makeCreature() {
    const root = new THREE.Group();
    const hip = new THREE.Group(); root.add(hip);
    const skirtPts = [[0.33, -0.97], [0.3, -0.85], [0.24, -0.55], [0.19, -0.25], [0.155, 0]].map(p => new THREE.Vector2(p[0], p[1]));
    const skirt = add(new THREE.LatheGeometry(skirtPts, 20), mDress, 0, 0, 0, 0, 0, 0, hip);
    skirt.scale.z = 0.72;
    const torsoPts = [[0.155, 0], [0.13, 0.18], [0.145, 0.36], [0.17, 0.46], [0.12, 0.52], [0.045, 0.55]].map(p => new THREE.Vector2(p[0], p[1]));
    const chest = new THREE.Group(); hip.add(chest);
    const torso = add(new THREE.LatheGeometry(torsoPts, 20), mDress, 0, 0, 0, 0, 0, 0, chest);
    torso.scale.set(1.12, 1, 0.66);
    // スカートの UV は下ほど汚く(v: 0 = 裾)
    const L_ = makeArm(1), R_ = makeArm(-1);
    L_.sh.position.set(0.19, 0.47, 0); R_.sh.position.set(-0.19, 0.47, 0); chest.add(L_.sh, R_.sh);
    const neck = new THREE.Group(); neck.position.set(0, 0.53, 0); chest.add(neck);
    add(new THREE.CylinderGeometry(0.03, 0.036, 0.12, 8), mSkin, 0, 0.04, 0, 0, 0, 0, neck);
    const head = new THREE.Group(); head.position.set(0, 0.085, 0); neck.add(head);
    const skull = add(new THREE.SphereGeometry(0.1, 20, 16), mSkin, 0, 0.11, 0, 0, 0, 0, head); skull.scale.set(0.9, 1.18, 0.98);
    // 顔: 球の前面(phi = π/2 が +z)
    const face = add(new THREE.SphereGeometry(0.1015, 24, 20, PI / 2 - 0.85, 1.7, 0.5, 2.1), mFace, 0, 0.11, 0.002, 0, 0, 0, head);
    face.scale.set(0.9, 1.18, 1.0);
    // UV を左右反転(球は内側から見た向きなので)
    const uv = face.geometry.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setX(i, 1 - uv.getX(i));
    const cap = add(new THREE.SphereGeometry(0.108, 20, 14, PI - 0.55, PI + 1.1, 0, 2.0), mHair, 0, 0.115, -0.006, 0, 0, 0, head); cap.scale.set(0.94, 1.2, 1.02);
    add(new THREE.SphereGeometry(0.1085, 20, 8, 0, PI * 2, 0, 1.0), mHair, 0, 0.115, 0, 0, 0, 0, head).scale.set(0.94, 1.2, 1.02);
    // 髪の束
    const strands = [];
    const NS = 52;
    const hairRoot = new THREE.Group(); hairRoot.position.set(0, 0.215, 0); head.add(hairRoot);
    for (let i = 0; i < NS; i++) {
      const a = (i / NS) * 2 * PI + 0.09;                 // 0 = 正面(+z)
      const front = Math.abs(Math.atan2(Math.sin(a), Math.cos(a))) < 0.95;
      const len = 0.62 + hash(i * 3.3) * 0.38 - (front ? 0.12 : 0);
      const geo = new THREE.PlaneGeometry(0.06, len, 1, 6); geo.translate(0, -len / 2, 0);
      const pivot = new THREE.Group(); hairRoot.add(pivot);
      const arm = new THREE.Group(); pivot.add(arm);
      const m = add(geo, mStrand, 0, 0, 0.1, 0, 0, 0, arm); m.userData.r = 0.094 + (i % 3) * 0.008;
      m.castShadow = true;
      strands.push({ pivot, arm, m, a, front, len, sgn: Math.sin(a) >= 0 ? 1 : -1 });
    }
    root.traverse(o => { if (o.isMesh) o.castShadow = true; });
    return { root, hip, chest, skirt, torso, L: L_, R: R_, neck, head, face, strands, hairRoot };
  }
  const cr = makeCreature(); scene.add(cr.root);
  const allCrMeshes = []; cr.root.traverse(o => { if (o.isMesh) allCrMeshes.push(o); });
  const qh = new THREE.Quaternion(), qy = new THREE.Quaternion(), eTmp = new THREE.Euler();
  function poseCreature(c, t) {
    const fr = Math.floor(t * TL.FPS);
    cr.root.visible = c.vis;
    if (!c.vis) return;
    cr.root.position.set(c.x, c.y, c.z); cr.root.rotation.y = c.face; cr.root.scale.setScalar(c.scale || 1);
    const hipH = lerp(1.0, 0.42, c.crouch);
    cr.hip.position.y = hipH; cr.hip.rotation.x = c.lean * 0.4;
    cr.skirt.scale.y = (hipH - 0.03) / 0.97; cr.skirt.scale.x = 1 + 0.5 * c.crouch; cr.skirt.scale.z = 0.72 + 0.5 * c.crouch;
    cr.chest.rotation.x = c.lean * 0.6 + 0.5 * c.crouch; cr.chest.rotation.z = 0.04 * Math.sin(fr * 1.3);
    cr.L.sh.rotation.set(c.armL[0], 0, c.armL[1]); cr.L.el.rotation.x = -c.armL[2];
    cr.R.sh.rotation.set(c.armR[0], 0, -c.armR[1]); cr.R.el.rotation.x = -c.armR[2];
    for (const A of [cr.L, cr.R]) A.fingers.forEach((f, i) => { f.rotation.x = -0.25 - 0.5 * hash(fr * 0.7 + i * 2.1) * (c.jaw + 0.2); });
    cr.neck.rotation.set(c.headPitch - c.lean * 0.6 - 0.5 * c.crouch, c.headYaw, c.headTilt);
    cr.head.scale.set(1, 1 + 0.22 * c.jaw, 1);
    // 髪は頭の傾きに関係なく重力方向に垂れる(走るときは後ろへなびく)
    cr.root.updateMatrixWorld(true);
    cr.head.getWorldQuaternion(qh);
    qy.setFromEuler(eTmp.set(0.95 * (c.fly || 0), c.face, 0, 'YXZ'));
    cr.hairRoot.quaternion.copy(qh).invert().multiply(qy).slerp(qh.identity(), 0.12);
    for (const s of cr.strands) {
      const part = s.front ? c.hair : 0;
      s.pivot.rotation.y = s.a + s.sgn * part * 0.75;
      // 髪のなびき・ゆれ
      const wob = 0.06 * Math.sin(t * 2.1 + s.a * 3) + (hash(fr * 0.9 + s.a * 11) - 0.5) * 0.08 * (c.jaw + 0.1);
      s.arm.rotation.x = -0.05 + wob;
      s.m.position.z = s.m.userData.r + part * 0.02;
    }
    mDress.color.setHex(c.final ? 0x5a5a5a : c.peek ? 0x707070 : 0xffffff);
    mFace.emissiveIntensity = c.final ? 0.75 : c.peek ? 0.8 : (c.jaw > 0.5 ? 0.22 : 0.05);
    if (c.jaw !== poseCreature.lastJaw || c.final) {
      TX.drawFace(faceG, 384, 480, c.jaw, c.final ? fr : 0); faceTex.needsUpdate = true; poseCreature.lastJaw = c.jaw;
    }
    // 影だけの存在: カメラには映らず、影だけ落とす
    const seen = !c.shadowOnly;
    for (const m of allCrMeshes) { m.material.colorWrite = seen; m.material.depthWrite = seen; }
  }
  // シャッターの隙間から出てくる腕
  const gapArms = [makeArm(1), makeArm(-1)];
  gapArms.forEach((a, i) => { scene.add(a.sh); a.sh.visible = false; });

  // 主人公の影を落とすための見えない体
  const mProxy = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });
  const proxy = new THREE.Group();
  add(new THREE.CapsuleGeometry(0.15, 0.42, 6, 12), mProxy, 0, 1.1, 0, 0, 0, 0, proxy).scale.set(1.0, 1, 0.7);
  add(new THREE.CapsuleGeometry(0.07, 0.3, 6, 10), mProxy, 0, 1.4, 0, 0, 0, PI / 2, proxy);
  add(new THREE.CapsuleGeometry(0.07, 0.74, 6, 10), mProxy, -0.09, 0.42, 0, 0, 0, 0, proxy);
  add(new THREE.CapsuleGeometry(0.07, 0.74, 6, 10), mProxy, 0.09, 0.42, 0, 0, 0, 0, proxy);
  add(new THREE.SphereGeometry(0.1, 12, 10), mProxy, 0, 1.64, 0, 0, 0, 0, proxy);
  add(new THREE.CapsuleGeometry(0.042, 0.56, 4, 8), mProxy, -0.215, 1.08, 0, 0, 0, 0, proxy);
  add(new THREE.CapsuleGeometry(0.042, 0.56, 4, 8), mProxy, 0.215, 1.08, 0, 0, 0, 0, proxy);
  proxy.traverse(o => { if (o.isMesh) o.castShadow = true; }); scene.add(proxy);

  // ================= 火花 =================
  const pops = [];
  TL.HOOK_OUTS.forEach((t, k) => pops.push({ t, z: LAMP_Z[6 - k], hook: true }));
  T.outs.forEach((t, k) => pops.push({ t, z: LAMP_Z[k] }));
  pops.push({ t: T.lastOut, z: LAMP_Z[6] });
  for (const i of [9, 10, 11, 12]) pops.push({ t: TL.RUN_POPS[i], z: LAMP_Z[i] });
  const NP = 46, sparkPos = new Float32Array(pops.length * NP * 3), sparkCol = new Float32Array(pops.length * NP * 3);
  const sparkGeo = new THREE.BufferGeometry();
  sparkGeo.setAttribute('position', new THREE.BufferAttribute(sparkPos, 3)); sparkGeo.setAttribute('color', new THREE.BufferAttribute(sparkCol, 3));
  const sparks = new THREE.Points(sparkGeo, new THREE.PointsMaterial({ size: 0.045, vertexColors: true, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, map: glowTex, sizeAttenuation: true }));
  sparks.frustumCulled = false; scene.add(sparks);

  // ================= ポストプロセス =================
  const RW = Math.round(W * SCALE), RH = Math.round(H * SCALE);
  const rtScene = new THREE.WebGLRenderTarget(RW, RH, { type: THREE.HalfFloatType, samples: 4 });
  const bw = W / 4, bh = H / 4;
  const mkRT = () => new THREE.WebGLRenderTarget(bw, bh, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
  const rtA = mkRT(), rtB = mkRT();
  const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const quadGeo = new THREE.PlaneGeometry(2, 2);
  const VS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
  const mBright = new THREE.ShaderMaterial({ uniforms: { tex: { value: null }, px: { value: new THREE.Vector2(1 / RW, 1 / RH) } }, vertexShader: VS, fragmentShader: `
    uniform sampler2D tex; uniform vec2 px; varying vec2 vUv;
    void main(){ vec3 c = vec3(0.0);
      for (int i=0;i<4;i++){ vec2 o = vec2(float(i/2)*2.0-1.0, mod(float(i),2.0)*2.0-1.0) * px * 1.5; c += texture2D(tex, vUv+o).rgb; }
      c *= 0.25; float l = dot(c, vec3(0.3,0.6,0.1)); c *= smoothstep(0.75, 1.9, l); gl_FragColor = vec4(min(c, vec3(12.0)), 1.0); }` });
  const mBlur = new THREE.ShaderMaterial({ uniforms: { tex: { value: null }, dir: { value: new THREE.Vector2() } }, vertexShader: VS, fragmentShader: `
    uniform sampler2D tex; uniform vec2 dir; varying vec2 vUv;
    void main(){ vec3 c = texture2D(tex, vUv).rgb * 0.196;
      c += (texture2D(tex, vUv+dir*1.41).rgb + texture2D(tex, vUv-dir*1.41).rgb) * 0.297;
      c += (texture2D(tex, vUv+dir*3.29).rgb + texture2D(tex, vUv-dir*3.29).rgb) * 0.0945;
      c += (texture2D(tex, vUv+dir*5.18).rgb + texture2D(tex, vUv-dir*5.18).rgb) * 0.0104;
      gl_FragColor = vec4(c, 1.0); }` });
  const mFinal = new THREE.ShaderMaterial({
    uniforms: { tScene: { value: rtScene.texture }, tBloom: { value: null }, uTime: { value: 0 }, uGrain: { value: 1 }, uFade: { value: 1 }, uFlash: { value: 0 },
      uGlitch: { value: 0 }, uBlur: { value: 0 }, uHBlur: { value: 0 }, uExposure: { value: 1 }, uSat: { value: 1 }, uAspect: { value: W / H } },
    vertexShader: VS, fragmentShader: `
    uniform sampler2D tScene, tBloom; uniform float uTime, uGrain, uFade, uFlash, uGlitch, uBlur, uHBlur, uExposure, uSat, uAspect; varying vec2 vUv;
    float h1(float n){ return fract(sin(n*127.1+311.7)*43758.5453); }
    float h2(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)))*43758.5453); }
    vec2 lens(vec2 uv, float k){ vec2 c = uv-0.5; c.x *= uAspect; float r2 = dot(c,c); c *= 1.0 + k*r2; c.x /= uAspect; return c*0.965+0.5; }
    vec3 aces(vec3 x){ return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14), 0.0, 1.0); }
    void main(){
      vec2 uv = vUv;
      float fr = floor(uTime*30.0);
      // グリッチ: 走査線ごとの横ずれ
      float row = floor(uv.y*46.0);
      float n = h1(row*1.7 + fr*13.3);
      if (n > 1.0 - uGlitch*0.33) uv.x += (h1(row*3.1 + fr*7.7)-0.5) * 0.16 * uGlitch;
      uv.y += uGlitch * 0.012 * (h1(fr*3.3)-0.5);
      float ca = 0.012 + 0.05*uGlitch;
      vec3 col = vec3(0.0);
      vec2 toC = (uv-0.5);
      for (int i=0;i<7;i++){
        float f = float(i)/6.0 - 0.5;
        vec2 o = toC * f * uBlur * 0.16 + vec2(f * uHBlur * 0.16, 0.0);
        col.r += texture2D(tScene, lens(uv+o, 0.07+ca)).r;
        col.g += texture2D(tScene, lens(uv+o, 0.07)).g;
        col.b += texture2D(tScene, lens(uv+o, 0.07-ca)).b;
      }
      col /= 7.0;
      col += texture2D(tBloom, lens(uv, 0.07)).rgb * 0.55;
      col *= uExposure * 1.25;
      col = aces(col);
      // グレーディング: 緑がかった冷たい影、彩度を落とす
      float l = dot(col, vec3(0.3,0.6,0.1));
      col = mix(vec3(l), col, 0.82*uSat);
      col *= vec3(0.96, 1.02, 0.97);
      col += vec3(0.0, 0.012, 0.008) * (1.0 - l);
      col = pow(col, vec3(1.08));
      // ビネット
      vec2 v = vUv-0.5; float vig = smoothstep(0.95, 0.25, length(v*vec2(1.25,1.0)));
      col *= mix(0.25, 1.0, vig);
      col = mix(col, vec3(1.0, 0.95, 0.9), uFlash);
      col *= uFade;
      // フィルムグレイン
      float g = (h2(gl_FragCoord.xy*0.71 + fr*17.0) + h2(gl_FragCoord.xy*0.37 + fr*5.0) - 1.0);
      col += g * 0.055 * uGrain * (1.0 - 0.5*l);
      // 走査線ノイズ
      col += uGlitch * 0.06 * (h1(row*9.1 + fr) - 0.5);
      gl_FragColor = vec4(pow(clamp(col,0.0,1.0), vec3(1.0/2.2)), 1.0);
    }` });
  const quad = new THREE.Mesh(quadGeo, mBright); const quadScene = new THREE.Scene(); quadScene.add(quad);
  const pass = (mat, target) => { quad.material = mat; renderer.setRenderTarget(target); renderer.render(quadScene, quadCam); };

  // ================= 文字(2D オーバーレイ)=================
  const ctx = out.getContext('2d');
  const MIN = '"Shippori Mincho", serif';
  function textLines(str, x, y, size, lh, opt = {}) {
    const lines = str.split('\n');
    ctx.font = `${opt.weight || 700} ${size}px ${MIN}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    if ('letterSpacing' in ctx) ctx.letterSpacing = (opt.ls || 0) + 'px';
    lines.forEach((ln, i) => {
      const yy = y + (i - (lines.length - 1) / 2) * lh;
      ctx.lineJoin = 'round'; ctx.lineWidth = opt.stroke ?? size * 0.2; ctx.strokeStyle = opt.strokeColor || 'rgba(0,0,0,0.85)';
      ctx.shadowColor = opt.glow || 'rgba(0,0,0,0.9)'; ctx.shadowBlur = opt.glowBlur ?? 18;
      ctx.strokeText(ln, x, yy);
      ctx.shadowBlur = 0; ctx.fillStyle = opt.color || '#f2efe8'; ctx.fillText(ln, x, yy);
    });
  }
  function overlay(t) {
    const fr = Math.floor(t * TL.FPS);
    // 冒頭フック
    if (t < T.hook1) {
      const words = [['この地下道では', 0.14, 92, '#f2efe8'], ['絶対に', 0.46, 150, '#f2efe8'], ['振り返るな', 0.76, 186, '#c2161b']];
      let y = 640;
      for (const [w, t0, size, color] of words) {
        if (t >= t0) {
          const k = 1 + 0.35 * (1 - sm(t0, t0 + 0.09, t));
          ctx.save(); ctx.translate(W / 2 + (hash(fr + size) - 0.5) * 8, y + (hash(fr * 2 + size) - 0.5) * 8); ctx.scale(k, k);
          textLines(w, 0, 0, size, size, { weight: 800, color, stroke: size * 0.16 });
          ctx.restore();
        }
        y += size * 1.25 + 30;
      }
    }
    // 字幕
    for (const [a, b, txt, style] of TL.CAPTIONS) {
      if (t < a || t >= b) continue;
      const al = Math.min(sm(a, a + 0.12, t), 1 - sm(b - 0.12, b, t));
      ctx.save(); ctx.globalAlpha = al;
      if (style === 'shout') {
        ctx.translate((hash(fr * 1.3) - 0.5) * 10, (hash(fr * 2.1) - 0.5) * 10);
        textLines(txt, W / 2, 1300, 84, 108, { weight: 800, color: '#fff3ee', glow: 'rgba(200,20,20,0.9)', glowBlur: 30 });
      } else if (style === 'her') {
        ctx.translate((hash(fr * 1.3) - 0.5) * 6, (hash(fr * 2.1) - 0.5) * 6);
        textLines(txt, W / 2, 1300, 88, 100, { weight: 500, color: '#c2161b', ls: 22, glow: 'rgba(120,0,0,0.9)', glowBlur: 26 });
      } else if (style === 'whisper') {
        textLines(txt, W / 2, 1330, 62, 80, { weight: 500, color: '#b9b4ac', ls: 10 });
      } else {
        textLines(txt, W / 2, 1300, 64, 88, { weight: 700 });
      }
      ctx.restore();
    }
    // タイトル
    if (t >= T.title0) {
      const a = sm(T.title0, T.title0 + 0.9, t) * (1 - sm(T.end - 0.6, T.end - 0.1, t));
      const fl = hash(fr * 3.7) > 0.93 ? 0.55 : 1;
      ctx.save(); ctx.globalAlpha = a * fl;
      ctx.translate(W / 2 + (hash(fr) - 0.5) * 3, 800); const k = 1 + 0.04 * (t - T.title0); ctx.scale(k, k);
      textLines('振り返るな', 0, 0, 196, 200, { weight: 800, color: '#b3131a', glow: 'rgba(160,0,0,0.75)', glowBlur: 60, stroke: 0 });
      ctx.restore();
      ctx.save(); ctx.globalAlpha = a * 0.55;
      textLines('音声 VOICEVOX:青山龍星 / VOICEVOX:小夜/SAYO', W / 2, 1500, 28, 36, { weight: 500, color: '#8c8780', stroke: 0, glowBlur: 0 });
      ctx.restore();
      // タイトルにもグレインを乗せる
      for (let i = 0; i < 2600; i++) { const v = hash(i * 1.37 + fr * 7.1) > 0.5 ? 255 : 0; ctx.fillStyle = `rgba(${v},${v},${v},0.05)`; ctx.fillRect(hash(i + fr * 3.3) * W, hash(i * 2.7 + fr * 1.9) * H, 2, 2); }
    }
  }

  // ================= フレーム描画 =================
  const tmpColor = new THREE.Color();
  function render(t) {
    const c = TL.camera(t), f = TL.fx(t);
    cam.position.set(c.x, c.y, c.z); cam.rotation.set(c.pitch, c.yaw, c.roll); cam.fov = c.fov; cam.updateProjectionMatrix();

    // 灯り
    lamps.forEach((lp, i) => {
      const v = TL.lamp(i, t);
      const I = (i === 6 && t < T.turn1) ? 5 : 17;
      lp.light.intensity = I * v;
      lp.tubeMat.color.setRGB(0.02 + 5.0 * v * 0.82, 0.02 + 5.0 * v, 0.02 + 5.0 * v * 0.88);
      lp.glow.material.opacity = Math.min(1, 0.55 * v); lp.glow.visible = v > 0.01;
    });
    spot.intensity = t < T.turn1 ? 70 * TL.lamp(6, t) : 0;
    const bc = t >= T.shutter0 && t < T.slam ? (Math.sin((t - T.shutter0) * 2 * PI * 2.4) > 0 ? 1 : 0.04) : 0;
    beacon.intensity = 26 * bc; beaconMat.color.setRGB(0.1 + 9 * bc, 0.04 + 3.4 * bc, 0.01); beaconGlow.material.opacity = 0.85 * bc;
    const sv = TL.stairLamp(t);
    stairLight.intensity = 16 * sv; stairTubeMat.color.setRGB(0.02 + 4 * sv * 0.85, 0.02 + 4 * sv * 0.95, 0.02 + 4 * sv);
    entryBlue.intensity = t < T.cut2 ? 22 : 0;
    const bv = TL.exitBulb(t);
    bulb.intensity = 11 * bv * (t > T.slam ? 1 + 3.0 * (1 - sm(37.3, 38.6, t)) : 1); bulbMat.color.setRGB(0.05 + 6 * bv, 0.05 + 3.6 * bv, 0.05 + 1.6 * bv); bulbGlow.material.opacity = Math.min(1, 0.7 * bv);

    // シャッター
    const gap = TL.shutterGap(t);
    shutter.position.y = gap + SH_H / 2;
    const P = shGeo.attributes.position.array;
    let dirty = false;
    if (t >= T.bangs[0] - 0.05 || t > T.slam) {
      for (let i = 0; i < P.length; i += 3) {
        const x = shBase[i], y = shBase[i + 1] + SH_H / 2;   // 床からの高さ
        let d = 0;
        T.bangs.forEach((tb, k) => {
          if (t < tb) return;
          const cx = [-0.55, 0.6, -0.15][k], cy = [0.95, 0.8, 1.15][k];
          const r2 = (x - cx) ** 2 + (y - cy) ** 2;
          const e = Math.exp(-(t - tb) * 9) * Math.cos((t - tb) * 55);
          d += Math.exp(-r2 / 0.1) * (0.07 + 0.2 * e) + 0.02 * e * Math.sin(y * 9 + k);
        });
        // 落ちた直後の全体の揺れ
        const s = t - T.slam; if (s > 0 && s < 1) d += 0.03 * Math.exp(-s * 7) * Math.sin(s * 70 + y * 5);
        P[i + 2] = -d;
      }
      dirty = true;
    } else if (P[2] !== 0 || P[5] !== 0) { for (let i = 2; i < P.length; i += 3) P[i] = 0; dirty = true; }
    if (dirty) { shGeo.attributes.position.needsUpdate = true; shGeo.computeVertexNormals(); }
    paper2.visible = t >= T.paperIn - 0.07;
    paper2.position.y = 1.55 - SH_H / 2;

    // 怪異
    const cs = TL.creature(t);
    poseCreature(cs, t);
    gapArms.forEach((a, i) => {
      a.sh.visible = cs.gapArms > 0.01;
      if (!a.sh.visible) return;
      const fr = Math.floor(t * TL.FPS), sgn = i ? -1 : 1;
      a.sh.position.set(0.15 + sgn * 0.34 + (hash(fr + i * 9) - 0.5) * 0.05, 0.05, SHUTTER_Z + 1.3 - 0.8 * cs.gapArms);
      a.sh.rotation.set(PI / 2 - 0.05, 0, sgn * (0.12 + 0.1 * hash(fr * 1.9 + i)));
      a.el.rotation.x = 0.1 + 0.25 * hash(fr * 2.3 + i * 5);
      a.hand.rotation.x = -0.5; a.fingers.forEach((fg, k) => { fg.rotation.x = 0.9 + 0.5 * hash(fr * 1.1 + k + i * 7); });
    });

    // 怪異をうっすら見せる補助光(カメラ位置)
    let fv = 0;
    if (t >= T.outs[5] && t < T.lastOut) fv = (0.5 + 2.2 * sm(T.lunge, T.lastOut, t)) * (TL.lamp(6, t) > 0.5 ? 1 : 0.3);
    if (t >= T.glance0 - 0.1 && t < T.glance1) fv = 0.6 * (hash(Math.floor(t * 30) * 4.3) > 0.3 ? 1 : 0.3);
    if (t < T.hook1) fv = 0.8;
    fill.intensity = fv; fill.position.set(c.x, c.y - 0.2, c.z);

    // 主人公の影
    proxy.visible = t >= T.cut2 && t < T.turn1;
    proxy.position.set(c.x * 0.5, 0, c.z + 0.05);

    // 雨
    for (let i = 0; i < NR; i++) {
      const s = rainSeed[i]; const y = 11 - ((s[1] * 12 + t * s[3]) % 9.5);
      rainPos.set([s[0], y, s[2], s[0] + 0.02, y - 0.3, s[2] + 0.015], i * 6);
    }
    rainGeo.attributes.position.needsUpdate = true;

    // 火花
    let n = 0;
    for (const p of pops) for (let k = 0; k < NP; k++, n++) {
      const tau = t - p.t, life = 0.35 + hash(n * 1.7) * 0.75;
      if (tau < 0 || tau > life) { sparkPos[n * 3 + 1] = -99; continue; }
      const a = hash(n * 2.9) * 6.283, sp = 0.6 + hash(n * 4.1) * 2.8;
      const vx = Math.cos(a) * sp * 0.6, vz = Math.sin(a) * sp, vy = -0.4 - hash(n * 5.3) * 2.2;
      sparkPos[n * 3] = vx * tau; sparkPos[n * 3 + 1] = Math.max(0.02, CH - 0.1 + vy * tau - 4.9 * tau * tau); sparkPos[n * 3 + 2] = p.z + (hash(n * 7.7) - 0.5) * 1.1 + vz * tau;
      const b = (1 - tau / life) * 7;
      sparkCol[n * 3] = b; sparkCol[n * 3 + 1] = b * 0.62; sparkCol[n * 3 + 2] = b * 0.25;
    }
    sparkGeo.attributes.position.needsUpdate = true; sparkGeo.attributes.color.needsUpdate = true;

    // --- 3D → ブルーム → 合成 ---
    const black = f.fade <= 0;
    if (!black) {
      renderer.setRenderTarget(rtScene); renderer.render(scene, cam);
      mBright.uniforms.tex.value = rtScene.texture; pass(mBright, rtA);
      for (let k = 0; k < 2; k++) {
        mBlur.uniforms.tex.value = rtA.texture; mBlur.uniforms.dir.value.set((1 + k * 1.6) / bw, 0); pass(mBlur, rtB);
        mBlur.uniforms.tex.value = rtB.texture; mBlur.uniforms.dir.value.set(0, (1 + k * 1.6) / bh); pass(mBlur, rtA);
      }
      const u = mFinal.uniforms;
      u.tBloom.value = rtA.texture; u.uTime.value = t; u.uGrain.value = f.grain; u.uFade.value = f.fade; u.uFlash.value = f.flash;
      u.uGlitch.value = f.glitch; u.uBlur.value = c.blur; u.uHBlur.value = c.hblur; u.uExposure.value = f.exposure; u.uSat.value = f.sat;
      pass(mFinal, null);
      ctx.drawImage(glc, 0, 0);
    } else {
      ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
    }
    overlay(t);
  }
  return { render, renderer };
}
