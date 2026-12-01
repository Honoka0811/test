import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { buildEnvironment, W, H, LIGHT_Z, STEP_H } from './env.js';
import { Figure } from './figure.js';

const qs = new URLSearchParams(location.search);
const RW = +(qs.get('w') || 720), RH = +(qs.get('h') || 1280);
const TL = await (await fetch('./timeline.json')).json();
const FPS = TL.fps, PI = Math.PI;
const V3 = THREE.Vector3;

const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); };
const hash = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const vnoise = (x) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return (hash(i) * (1 - u) + hash(i + 1) * u) * 2 - 1; };
const fbm = (x, seed) => vnoise(x + seed * 17.31) * 0.6 + vnoise(x * 2.3 + seed * 31.7) * 0.3 + vnoise(x * 5.1 + seed * 7.9) * 0.1;
function track(keys) {
  return (t) => {
    if (t <= keys[0][0]) return keys[0][1];
    for (let i = 1; i < keys.length; i++) if (t < keys[i][0]) {
      const [t0, v0] = keys[i - 1], [t1, v1, e] = keys[i];
      let u = (t - t0) / (t1 - t0);
      if (e === 'lin') { } else if (e === 'in') u = u * u; else if (e === 'out') u = 1 - (1 - u) * (1 - u); else if (e === 'step') u = 0; else u = u * u * (3 - 2 * u);
      return v0 + (v1 - v0) * u;
    }
    return keys[keys.length - 1][1];
  };
}

// ---------------------------------------------------------------- renderer
const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(1); renderer.setSize(RW, RH);
renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x000000);
scene.fog = new THREE.FogExp2(0x020403, 0.028);
const camera = new THREE.PerspectiveCamera(68, RW / RH, 0.04, 80);
camera.rotation.order = 'YXZ'; scene.add(camera);

const env = buildEnvironment(scene);
const fig = new Figure(scene);
const hemi = new THREE.HemisphereLight(0xc8d2c0, 0x30342c, 0.0); scene.add(hemi);
const figLight = new THREE.PointLight(0xdfead2, 0, 5, 2); scene.add(figLight); // 遠くの人影を読ませるための補助光

// スマホのライト
const cookie = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d');
  const gr = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  gr.addColorStop(0, '#fff'); gr.addColorStop(0.3, '#ededed'); gr.addColorStop(0.6, '#b4b4b4'); gr.addColorStop(0.85, '#6a6a6a'); gr.addColorStop(1, '#2a2a2a');
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
})();
const flash = new THREE.SpotLight(0xe6efff, 0, 0, 0.98, 0.45, 1.1);
flash.map = cookie; flash.castShadow = true;
flash.shadow.mapSize.set(1024, 1024); flash.shadow.camera.near = 0.08; flash.shadow.camera.far = 40;
flash.shadow.bias = -0.0008; flash.shadow.normalBias = 0.012;
flash.position.set(0.035, 0.07, 0); camera.add(flash);
flash.target.position.set(0.035, 0.05, -1); camera.add(flash.target);

// 光に浮かぶ埃
const dustMat = new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  uniforms: { uCam: { value: new V3() }, uDir: { value: new V3() }, uSpot: { value: 0 }, uAmb: { value: 0 }, uTime: { value: 0 }, uPx: { value: RH / 1280 } },
  vertexShader: `uniform vec3 uCam,uDir; uniform float uSpot,uAmb,uTime,uPx; attribute float seed; varying float vI;
    void main(){ vec3 box=vec3(3.0,2.4,6.0); vec3 p=position*box; p+=vec3(sin(uTime*0.11+seed*40.),cos(uTime*0.07+seed*23.)-uTime*0.012,sin(uTime*0.09+seed*61.))*0.18;
      p=mod(p-uCam+box*0.5,box)-box*0.5+uCam; vec3 d=p-uCam; float l=length(d); float c=dot(d/l,uDir);
      float cone=smoothstep(0.82,0.97,c); vI=(uSpot*cone/(l*l+0.15)*0.012+uAmb*0.05)*smoothstep(0.12,0.4,l);
      vec4 mv=viewMatrix*vec4(p,1.); gl_Position=projectionMatrix*mv; gl_PointSize=clamp(uPx*(1.6+seed*2.2)/max(0.2,-mv.z),1.,7.*uPx); }`,
  fragmentShader: `varying float vI; void main(){ vec2 c=gl_PointCoord-0.5; float a=smoothstep(0.5,0.1,length(c)); gl_FragColor=vec4(vec3(1.0,0.97,0.9)*vI*a,1.); }`,
});
{
  const n = 900, p = new Float32Array(n * 3), s = new Float32Array(n);
  for (let i = 0; i < n; i++) { p[i * 3] = hash(i * 3.1); p[i * 3 + 1] = hash(i * 5.7 + 1); p[i * 3 + 2] = hash(i * 9.3 + 2); s[i] = hash(i * 1.7 + 9); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('seed', new THREE.BufferAttribute(s, 1));
  const pts = new THREE.Points(g, dustMat); pts.frustumCulled = false; scene.add(pts);
}

// ---------------------------------------------------------------- post
const composer = new EffectComposer(renderer);
composer.renderToScreen = false; composer.setSize(RW, RH);
composer.addPass(new RenderPass(scene, camera));
composer.addPass(new UnrealBloomPass(new THREE.Vector2(RW, RH), 0.22, 0.5, 2.2));

const accumRT = new THREE.WebGLRenderTarget(RW, RH, { type: THREE.HalfFloatType, depthBuffer: false });
const orthoCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
const fsGeo = new THREE.PlaneGeometry(2, 2);
const accMat = new THREE.ShaderMaterial({
  uniforms: { t: { value: null }, w: { value: 1 } }, depthTest: false, depthWrite: false,
  blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation,
  vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }`,
  fragmentShader: `uniform sampler2D t; uniform float w; varying vec2 vUv; void main(){ gl_FragColor=vec4(texture2D(t,vUv).rgb*w,1.); }`,
});
const accScene = new THREE.Scene(); accScene.add(new THREE.Mesh(fsGeo, accMat));
const postMat = new THREE.ShaderMaterial({
  depthTest: false, depthWrite: false,
  uniforms: { t: { value: accumRT.texture }, uTime: { value: 0 }, uExp: { value: 1 }, uNoise: { value: 1 }, uGlitch: { value: 0 }, uFade: { value: 1 }, uSoft: { value: 0 }, uCA: { value: 0.004 }, uRes: { value: new THREE.Vector2(RW, RH) } },
  vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }`,
  fragmentShader: `
    uniform sampler2D t; uniform float uTime,uExp,uNoise,uGlitch,uFade,uSoft,uCA; uniform vec2 uRes; varying vec2 vUv;
    vec3 aces(vec3 x){ return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.,1.); }
    float h21(vec2 p){ vec3 p3=fract(vec3(p.xyx)*.1031); p3+=dot(p3,p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z); }
    vec3 samp(vec2 uv){ vec2 c=uv-0.5; vec2 d=c*uCA*(0.4+dot(c,c)*3.0);
      return vec3(texture2D(t,uv+d).r, texture2D(t,uv).g, texture2D(t,uv-d).b); }
    void main(){
      vec2 uv=vUv; float fr=floor(uTime*30.);
      if(uGlitch>0.){
        float row=floor(uv.y*28.); float n=h21(vec2(row,fr));
        if(n<uGlitch*0.7) uv.x+= (h21(vec2(row+3.,fr))-0.5)*0.5*uGlitch;
        float blk=h21(vec2(floor(uv.x*9.),floor(uv.y*16.))+fr);
        if(blk<uGlitch*0.25) uv=floor(uv*vec2(18.,32.))/vec2(18.,32.)+vec2(0.02,h21(vec2(fr,blk))*0.3);
        uv=fract(uv);
      }
      vec2 c=uv-0.5; vec2 ca=c*vec2(uRes.x/uRes.y,1.); float r2=dot(ca,ca);
      vec2 duv=0.5+c*(1.0+0.07*r2)*0.965;
      vec3 col=samp(duv);
      if(uSoft>0.){ vec2 px=uSoft/uRes; col=(col+samp(duv+px*vec2(1.,.4))+samp(duv+px*vec2(-.6,1.))+samp(duv+px*vec2(-.8,-.9))+samp(duv+px*vec2(.7,-.8)))/5.; }
      col*=uExp;
      col=aces(col);
      float l=dot(col,vec3(.299,.587,.114));
      col=mix(vec3(l),col,0.82); col*=vec3(0.96,1.0,0.92);
      col=pow(col,vec3(1.06));
      vec2 p=gl_FragCoord.xy;
      vec2 fo=vec2(mod(fr*37.,1013.),mod(fr*59.,977.));
      float n1=h21(p+fo)-.5, n2=h21(floor(p/2.)+fo*1.7+3.)-.5;
      vec3 nc=vec3(h21(floor(p/3.)+fo+11.),h21(floor(p/3.)+fo*1.3+57.),h21(floor(p/3.)+fo*0.7+91.))-.5;
      float amt=uNoise*(0.012+0.055*(1.-smoothstep(0.,0.35,l)));
      col+=amt*(n1*1.1+n2*0.9)+nc*amt*0.7;
      col+=0.004*uNoise;
      col*=1.-0.55*r2;
      if(uGlitch>0.3){ col=mix(col,vec3(h21(p*0.1+fr)),step(0.97-uGlitch*0.1,h21(vec2(floor(uv.y*90.),fr)))*0.6); }
      col*=uFade;
      col=max(col,0.);
      gl_FragColor=vec4(pow(col,vec3(1./2.2)),1.);
    }`,
});
const postScene = new THREE.Scene(); postScene.add(new THREE.Mesh(fsGeo, postMat));

// ---------------------------------------------------------------- timeline
const T = TL; const OFF = T.lightsOff;
const Y0 = -3.5 * PI; // ドアを向いた時のヨー
const COAT_YAW = Y0 - PI / 2 - 0.92;
const camT = {
  x: track([[0, 0.06], [6.2, -0.05], [20.5, 0], [21.5, 0.12], [23.9, 0.12], [24.05, 0.1], [24.45, 1.2], [24.85, 2.3], [25.0, 2.25], [25.25, 1.95], [25.4, 1.92], [25.8, 2.3], [34.3, 2.25], [34.6, 2.08], [35.0, 2.08, 'step'], [35.01, 2.45, 'step']]),
  y: track([[0, 1.5], [24.4, 1.5], [24.85, 1.6], [25.25, 1.53], [25.8, 1.6], [34.3, 1.6], [34.62, 1.52], [35.0, 1.52, 'step'], [35.01, STEP_H + 0.075, 'step']]),
  z: track([[0, 2.0], [5.2, -3.9, 'lin'], [6.2, -4.5, 'out'], [11.6, -4.5], [11.95, -3.9, 'out'], [19.5, -3.9], [20.3, -3.95], [20.7, -4.6], [21.2, -5.7, 'in'], [23.75, -14.7, 'lin'], [24.05, -15.4, 'lin'], [24.5, -15.95, 'out'], [24.85, -16.0], [35.0, -16.0, 'step'], [35.01, -15.96, 'step']]),
  yaw: track([[0, 0], [16.8, 0], [17.25, -PI], [20.45, -PI], [20.85, -2 * PI], [21.8, -2 * PI], [22.08, -2 * PI + 3.0], [22.5, -2 * PI + 2.95], [22.82, -2 * PI], [24.0, -2 * PI], [24.42, -2.5 * PI], [24.62, -2.5 * PI], [25.02, Y0], [30.5, Y0], [31.25, COAT_YAW + 0.2], [31.36, COAT_YAW], [31.9, COAT_YAW + 0.02], [32.6, Y0 - PI], [34.3, Y0 - PI], [34.6, Y0 - PI + 0.04], [35.0, Y0 - PI, 'step'], [35.01, -PI / 2 + 0.2, 'step']]),
  pitch: track([[0, -0.03], [6.2, -0.03], [7.3, -0.012], [11.6, -0.012], [12.0, -0.04], [16.8, -0.04], [17.3, -0.12], [19.1, -0.12], [20.0, 0.36], [20.45, 0.36], [20.75, -0.18], [21.8, -0.1], [22.08, 0.3], [22.5, 0.27], [22.82, -0.1], [24.9, -0.05], [30.5, -0.08], [31.36, -0.1], [31.9, -0.12], [32.6, -0.8], [33.1, -0.8], [33.9, 0.1], [34.3, 0.1], [34.6, 0.2], [35.0, 0.2, 'step'], [35.01, 0.03, 'step']]),
  roll: track([[0, 0], [34.3, 0], [34.62, 0.35], [35.0, 0.35, 'step'], [35.01, PI / 2 - 0.06, 'step']]),
  fov: track([[0, 68], [6.2, 68], [7.3, 17], [8.0, 17], [9.2, 20], [9.5, 26], [10.2, 27], [10.5, 38], [11.0, 40], [11.3, 56], [11.6, 60], [11.9, 68]]),
  bob: track([[0, 1], [5.2, 1], [6.2, 0], [20.7, 0], [21.0, 2.6], [24.0, 2.6], [24.9, 0.6], [25.3, 0]]),
  shake: track([[0, 1], [6.2, 1], [7.5, 0.6], [11.6, 0.8], [11.7, 2.2], [12.4, 1.4], [16.6, 1.3], [16.8, 2.5], [17.4, 1.3], [19.8, 1.2], [20.0, 3.2], [20.45, 3.0], [20.6, 6], [24.9, 5], [25.4, 3], [27.2, 2.2], [29.8, 1.0], [31.25, 1.0], [31.36, 3.0], [31.8, 1.2], [32.55, 1.0], [32.7, 1.8], [33.9, 1.4], [34.0, 2.4], [34.3, 2.4], [34.35, 9], [34.64, 9], [35.0, 9, 'step'], [35.01, 0, 'step']]),
};
function stepPhase(t) {
  if (t < T.walkEnd) return t * T.stepRate;
  if (t >= T.run[0] && t < T.run[1] + 0.6) return (t - T.run[0]) * T.runStepRate;
  return 0;
}
function bangImpulse(t) { // ドアを叩く衝撃
  let v = 0; for (const b of T.bangs) if (t >= b) v += Math.exp(-(t - b) * 9) * Math.cos((t - b) * 60);
  if (t >= T.doorSlam) v += 1.3 * Math.exp(-(t - T.doorSlam) * 8) * Math.cos((t - T.doorSlam) * 50);
  return v;
}
function setCamera(t) {
  const sh = camT.shake(t), bob = camT.bob(t), ph = stepPhase(t), fov = camT.fov(t);
  const zoomK = Math.pow(fov / 68, 0.6);
  let yaw = camT.yaw(t), pitch = camT.pitch(t), roll = camT.roll(t);
  let x = camT.x(t), y = camT.y(t), z = camT.z(t);
  // 手ブレ
  yaw += sh * 0.011 * zoomK * fbm(t * 1.3, 1) + sh * 0.003 * zoomK * fbm(t * 7.0, 2);
  pitch += sh * 0.010 * zoomK * fbm(t * 1.1, 3) + sh * 0.003 * zoomK * fbm(t * 8.0, 4);
  roll += sh * 0.012 * fbm(t * 0.9, 5) + sh * 0.002 * fbm(t * 6.0, 6);
  x += sh * 0.006 * fbm(t * 0.8, 7); y += sh * 0.006 * fbm(t * 0.9, 8);
  // 序盤のゆっくりした視線の揺れ
  if (t < 6.2) { yaw += 0.05 * fbm(t * 0.35, 9); pitch += 0.02 * fbm(t * 0.3, 10); }
  // ライトで周囲を探る
  if (t > T.flashOn && t < T.whip[0]) { const u = sstep(T.flashOn + 0.2, T.flashOn + 0.6, t) * (1 - sstep(16.4, 16.7, t)); yaw += u * 0.26 * Math.sin((t - T.flashOn - 0.2) * 2.6); pitch += u * 0.05 * Math.sin((t - T.flashOn) * 3.3); }
  if (t > 17.3 && t < 19.0) { yaw += 0.1 * Math.sin((t - 17.3) * 2.2) * (1 - sstep(18.3, 18.9, t)); }
  // 歩行・走行の揺れ
  y += bob * 0.028 * Math.sin(ph * 2 * PI); x += bob * 0.018 * Math.sin(ph * PI);
  pitch += bob * 0.012 * Math.sin(ph * 2 * PI + 1.0); roll += bob * 0.012 * Math.sin(ph * PI + 0.4); yaw += bob * 0.01 * Math.sin(ph * PI + 2.0);
  // ドアを叩かれた衝撃
  const bi = bangImpulse(t); pitch += bi * 0.02; roll += bi * 0.012; x += Math.abs(bi) * 0.03 * (t < 30 ? 1 : 0);
  camera.position.set(x, y, z); camera.rotation.set(pitch, yaw, roll);
  if (t >= T.floor) { // 床に落ちたスマホ: 横倒しのまま廊下の奥を写す
    camera.up.set(0.06, 0.12, 1).normalize(); camera.lookAt(3.5, 0.47, -15.93); camera.up.set(0, 1, 0);
  }
  camera.fov = fov; camera.updateProjectionMatrix(); camera.updateMatrixWorld(true);
}

function lightState(i, t) { // i: 1..7
  const off = OFF[i]; if (t >= off) return 0.9 * Math.exp(-(t - off) * 40) * (t - off < 0.08 ? 1 : 0);
  let v = 1;
  const f = Math.floor(t * 30);
  if (i === 3) { v = 0.82 + 0.18 * hash(f * 1.3 + 3); if (hash(Math.floor(t * 9) * 3.7) < 0.16) v *= 0.25 + 0.5 * hash(f * 2.9); }
  if (i === 7 && t > 3.3 && t < 4.6) v = hash(f * 7.1) < 0.5 ? 0.15 : 1;
  if (i === 5 && t > 9.0) v = 0.6 + 0.4 * hash(f * 5.3);
  if (off - t < 0.22) v *= hash(f * 3.3 + i) < 0.5 ? 0.3 : 1; // 消える直前のちらつき
  if (i === 2 && t > 11.6) v = hash(f * 6.7) < 0.45 ? 0.12 : 1;
  if (i === 1 && t > 12.3) v = (0.7 + 0.3 * hash(f * 4.1)) * (hash(Math.floor(t * 12) * 9.1) < 0.2 ? 0.2 : 1);
  return v;
}
function flashState(t) {
  if (t < T.flashOn) return 0;
  let v = 1;
  if (t > 27.9 && t < 28.5) v = hash(Math.floor(t * 30) * 3.3) < 0.4 ? 0.25 : 1;       // 接触不良
  if (t > T.tiltFace[1] - 0.1 && t < T.lunge) v = 0.75 + 0.25 * hash(Math.floor(t * 30) * 5.1);
  if (t >= T.lunge && t < T.black) v = [1, 1, 0.1, 1, 1.2, 0.1, 1.2, 1.2, 1.2, 0.2, 1][Math.floor((t - T.lunge) * 30)] ?? 1;
  if (t >= T.floor) v = 0.85 * (hash(Math.floor(t * 30) * 6.1) < 0.12 ? 0.3 : 1);
  return v;
}

const flashExp = track([[14.9, 3.0], [15.35, 1.0], [17.3, 1.0], [17.7, 0.7], [18.2, 0.6], [18.7, 0.2], [19.1, 0.2], [19.9, 0.075], [20.45, 0.06], [20.8, 1.0], [24.4, 1.0], [24.9, 0.5], [25.4, 0.3], [30.5, 0.3], [31.3, 0.32], [32.6, 0.3], [33.1, 0.3], [33.9, 0.36], [34.3, 0.36], [34.45, 0.14], [34.6, 0.06], [35.0, 0.06, 'step'], [35.01, 0.3, 'step'], [35.9, 0.28], [36.7, 0.1]]);
const doorT = track([[0, 0], [24.0, 0], [24.4, -1.9, 'out'], [24.95, -1.85], [25.35, 0, 'in'], [99, 0]]);
// 怪異の配置
const STANDS = [[0, -33.9, 0.02], [8.0, -28.9, -0.1], [9.2, -23.9, 0.08], [10.2, -18.9, -0.05], [11.0, -13.9, 0.1], [11.6, -8.85, 0.0]];
const STAND_POSE = [
  { tilt: 0.18, hunch: 0.3, arm: [0, 0] }, { tilt: 0.3, hunch: 0.4, arm: [0, 0] }, { tilt: -0.5, hunch: 0.5, arm: [0, 0.06] },
  { tilt: 0.75, hunch: 0.7, arm: [0.08, 0] }, { tilt: -0.95, hunch: 0.9, arm: [0.12, 0.2], knee: 0.4 }, { tilt: 1.15, hunch: 1.0, arm: [0.42, 0.25], knee: 0.8, step: 0.12 },
];
const qYaw = (a) => new THREE.Quaternion().setFromAxisAngle(new V3(0, 1, 0), a);
const qRoll = (a) => new THREE.Quaternion().setFromAxisAngle(new V3(0, 0, 1), a);
const chaseGap = track([[20.6, 1.4], [21.6, 4.6], [22.0, 3.9], [22.6, 2.1], [24.2, 1.9]]);
let hairLen = 1;

function poseFigure(t, camPos) {
  fig.setVisible(true); fig.mouth = 0; hairLen = 1;
  const jt = Math.floor(t * 12) / 12; // コマ落ちしたような動き
  if (t < OFF[2]) {
    let k = 0; for (let i = 0; i < STANDS.length; i++) if (t >= STANDS[i][0]) k = i;
    const [t0, z, x] = STANDS[k]; const P = STAND_POSE[k];
    const tw = (hash(Math.floor(t * 8) * 1.9 + k) < 0.12 ? 0.25 : 0) * (k > 1 ? 1 : 0.4);
    let tilt = P.tilt + tw * Math.sign(P.tilt);
    if (k === 0 && t > 7.5) tilt = -0.55; // ズーム中に首がカクッと倒れる
    fig.root.position.set(x, 0, z + (k === 5 ? -(t - t0) * 0.0 : 0)); fig.root.quaternion.copy(qYaw(0));
    fig.setStand({ ...P, tilt, headPitch: 0.3 });
    if (k >= 4) fig.lookAt(camPos, -tilt * 0.9, 0.7);
  } else if (t < 17.0) {
    fig.setVisible(false);
  } else if (t < T.run[0] - 0.1) { // 天井に張り付いている
    const drop = sstep(T.hairDrop, T.hairDrop + 0.9, t) * 0.2 + sstep(T.ceilLunge, T.ceilLunge + 0.15, t) * 0.5;
    hairLen = 0.22 + 0.78 * sstep(T.hairDrop, T.hairDrop + 0.8, t);
    const lz = sstep(T.ceilLunge, T.ceilLunge + 0.15, t) * 0.5;
    fig.root.position.set(0.03, H, -3.0 - lz); fig.root.quaternion.copy(qYaw(PI).multiply(qRoll(PI)));
    const creep = Math.floor(t * 3) * 0.07;
    fig.setCrawl({ phase: 0.3 + creep * 0.3, pelvisY: 0.34, neckY: 0.34 + drop, stride: 0.05 });
    const twitch = hash(Math.floor(t * 10) * 2.3) < 0.2 ? 0.25 : 0;
    fig.lookAt(camPos, PI * 0.82 + twitch + 0.2 * Math.sin(jt * 9), 1);
    fig.mouth = 0.3 + sstep(T.sting + 0.1, T.ceilLunge, t) * 0.5 + sstep(T.ceilLunge, T.ceilLunge + 0.1, t) * 0.2;
  } else if (t < 24.25) { // 天井を這って追ってくる
    const cz = camT.z(t) + chaseGap(t);
    fig.root.position.set(0.1 * Math.sin(t * 5), H, cz); fig.root.quaternion.copy(qYaw(PI).multiply(qRoll(PI + 0.12 * Math.sin(t * 7))));
    fig.setCrawl({ phase: jt * 3.4, stride: 0.26, pelvisY: 0.38, neckY: 0.36 });
    fig.lookAt(camPos, PI * 0.9 + 0.5 * Math.sin(jt * 13), 1); fig.mouth = 1;
  } else if (t < 25.0) {
    fig.setVisible(false);
  } else if (t < 25.45) { // 閉まるドアの隙間に飛び込んでくる
    const u = clamp((t - 25.03) / 0.32, 0, 1);
    const px = lerp(-0.45, 0.5, u), pz = lerp(-14.7, -15.82, u);
    fig.root.position.set(px, 0, pz); fig.root.quaternion.copy(qYaw(Math.atan2(camPos.x - px, camPos.z - pz)));
    fig.setStand({ tilt: 0.7 * Math.sin(jt * 40), hunch: 1.0, arm: [0.95, 0.8], knee: 0.9, step: 0.25 * Math.sin(t * 30) });
    fig.lookAt(camPos, 0.6, 1); fig.mouth = 1;
  } else if (t < 31.0) {
    fig.setVisible(false);
  } else if (t < T.black) { // 部屋の中に立っている
    const lu = clamp((t - T.lunge) / 0.3, 0, 1), l2 = lu * lu * (3 - 2 * lu);
    fig.root.position.set(lerp(3.72, 2.5, l2), STEP_H, -15.97 + 0.03 * Math.sin(jt * 31) * lu); fig.root.quaternion.copy(qYaw(-PI / 2));
    const raise = sstep(T.tiltFace[1] - 0.2, T.lunge, t);
    const tw = hash(Math.floor(t * 9) * 4.7) < 0.14 ? 0.12 : 0;
    fig.setStand({ tilt: 0.42 + tw + lu * 0.5 * Math.sin(jt * 40), hunch: 0.8 - 0.5 * lu, arm: [l2 * 0.95, l2 * 0.8 + raise * 0.05], knee: 0.2 + 0.5 * lu, headPitch: 0.55 });
    fig.lookAt(camPos, -0.38 - tw - lu * 0.6 * Math.sin(jt * 37), sstep(T.tiltFace[0] + 0.3, T.tiltFace[1] + 0.1, t));
    fig.mouth = raise * 0.3 + l2 * 0.7;
  } else if (t < T.floor) {
    fig.setVisible(false);
  } else { // 倒れたスマホの横に立ち、屈み込んで覗き込む
    const b = sstep(T.bend[0], T.bend[1], Math.floor(t * 14) / 14);
    fig.root.position.set(3.3, STEP_H, -15.93); fig.root.quaternion.copy(qYaw(-PI / 2));
    fig.setCrawl({ phase: 0.15, stride: 0.0, pelvisY: lerp(0.99, 0.8, b), pelvisZ: lerp(-0.02, -0.12, b), neckY: lerp(1.5, 0.2, b), neckZ: lerp(0.06, 0.36, b), handX: 0.26, handZ: lerp(0.1, 0.42, b), footX: 0.1, footZ: -0.05 });
    if (b < 0.02) { fig.setStand({ tilt: 0.42, hunch: 0.8, headPitch: 0.6 }); fig.blob.visible = false; }
    else { fig.footFlat = true; fig.dressLen = lerp(1, 0.8, b); fig.lookAt(camPos, PI / 2 - 0.35 + 0.15 * Math.sin(jt * 23), sstep(0.2, 0.7, b)); }
    fig.mouth = b * 0.9;
  }
  fig.apply();
}

const _headPrev = new V3(), _head = new V3(), _vel = new V3();
function update(t) {
  setCamera(t);
  const camPos = camera.position;
  // 髪の慣性用に少し前の頭位置を取る
  poseFigure(t - 1 / 30, camPos); fig.head.getWorldPosition(_headPrev);
  poseFigure(t, camPos); fig.head.getWorldPosition(_head);
  _vel.subVectors(_head, _headPrev).multiplyScalar(30); if (_vel.length() > 8) _vel.setLength(8);
  if (fig.root.visible) fig.updateHair(camPos, _vel, t, hairLen);

  let lit = 0;
  for (let i = 1; i <= 7; i++) { const s = lightState(i, t); lit += s; env.lights[i - 1].intensity = 7.5 * s; env.lights[i - 1].visible = t < OFF[i] + 0.1; env.tubes[i - 1].emissiveIntensity = 9 * s + 0.02; }
  hemi.intensity = 0.012 * lit + 0.0015;
  { let k = 0; for (let i = 0; i < STANDS.length; i++) if (t >= STANDS[i][0]) k = i;
    figLight.position.set(0, 1.75, STANDS[k][1] + 1.3); figLight.intensity = t < OFF[2] ? 3.2 * lightState(Math.max(2, 7 - k), t) : 0; figLight.visible = t < OFF[2] + 0.1; }
  const fs = flashState(t); flash.visible = t >= T.flashOn - 0.1; flash.intensity = 30 * fs * flashExp(t); fig.shineMat.color.setScalar(fs > 0.5 ? 2.6 : 0.0);
  env.heroDoor.rotation.y = doorT(t) + bangImpulse(t) * 0.012;
  const dir = new V3(); camera.getWorldDirection(dir);
  dustMat.uniforms.uCam.value.copy(camPos); dustMat.uniforms.uDir.value.copy(dir);
  dustMat.uniforms.uSpot.value = flash.intensity; dustMat.uniforms.uAmb.value = lit * 0.25; dustMat.uniforms.uTime.value = t;
}

const expT = track([[0, 1.15], [12.1, 1.15], [12.7, 1.5], [13.6, 1.6], [13.75, 3.0], [14.88, 5.0], [14.9, 1.0, 'step'], [99, 1.0]]);
const noiseT = track([[0, 1.0], [6.2, 1.0], [7.3, 1.3], [9.5, 1.2], [11.6, 1.0], [13.6, 1.4], [13.75, 2.4], [14.9, 2.6], [15.4, 1.3], [99, 1.3]]);
const glitchT = track([[0, 0], [20.4, 0], [20.5, 0.5], [20.75, 0], [34.3, 0], [34.4, 0.12], [34.58, 0.3], [34.65, 1.0], [35.0, 1.0], [35.12, 0.0], [36.7, 0], [36.8, 1, 'step'], [36.9, 1]]);
const fadeT = track([[0, 0], [0.5, 1], [34.64, 1], [34.66, 0.0, 'step'], [35.0, 0, 'step'], [35.02, 1, 'step'], [36.8, 1], [36.83, 0, 'step'], [99, 0]]);
function subframes(t) {
  if ((t > 16.7 && t < 17.4) || (t > 20.3 && t < 25.5) || (t > 34.25 && t < 34.7)) return 5;
  if (t > 13.7 && t < 14.9) return 1;
  return 2;
}

function renderFrame(f) {
  const t = f / FPS, N = subframes(t), shutter = 0.75;
  renderer.setRenderTarget(accumRT); renderer.setClearColor(0x000000, 1); renderer.clear();
  for (let i = 0; i < N; i++) {
    update(t + (i / N) * shutter / FPS);
    composer.render();
    accMat.uniforms.t.value = composer.readBuffer.texture; accMat.uniforms.w.value = 1 / N;
    renderer.setRenderTarget(accumRT); renderer.autoClear = false; renderer.render(accScene, orthoCam); renderer.autoClear = true;
  }
  const u = postMat.uniforms;
  u.uTime.value = t; u.uExp.value = expT(t); u.uNoise.value = noiseT(t); u.uGlitch.value = glitchT(t); u.uFade.value = fadeT(t);
  u.uSoft.value = Math.max(0, (68 / camera.fov - 1) * 0.9) * RH / 1280; u.uCA.value = 0.004 + glitchT(t) * 0.03;
  renderer.setRenderTarget(null); renderer.render(postScene, orthoCam);
}
window.renderFrame = (f) => { renderFrame(f); return renderer.domElement.toDataURL('image/jpeg', 0.93); };
window.TOTAL_FRAMES = Math.round(TL.duration * FPS);
window.DBG = { flash, renderer, scene, camera, fig, env };
window.READY = true;
if (qs.get('t')) renderFrame(Math.round(+qs.get('t') * FPS));
