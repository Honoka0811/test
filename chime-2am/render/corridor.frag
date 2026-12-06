#version 300 es
// 深夜2時のチャイム: the corridor seen through the door peephole (equidistant fisheye).
// Output: linear HDR radiance; the compositor does exposure, tone curve, grade, bloom and grain.
precision highp float;
uniform vec2 uRes;          // render target (square; the lens circle touches its edges)
uniform int iSPP;           // samples per pixel
uniform float uLights[6];   // 1 = on; index 0 is the light just outside our door, 5 the farthest
uniform vec4 uFig;          // x: figure z, y: head pitch (rad, + = bowed), z: head roll (rad), w: visible
uniform float uFigX;        // figure x
uniform float uTheta;       // half field of view (rad) at the lens edge
out vec4 outColor;

const float PI = 3.14159265;
const float CW = 0.80;      // corridor half width
const float CH = 2.40;      // corridor height
const float CL = 18.6;      // far wall
const float LZ0 = 1.2, LDZ = 3.2;
const float LY = 2.33;      // underside of the light diffusers (bottom of the housing)
const vec3 CAM = vec3(0.0, 1.50, 0.03);

// ---------------------------------------------------------------- noise
float hash13(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float noise3(vec3 p) {
  vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(mix(hash13(i), hash13(i + vec3(1, 0, 0)), f.x), mix(hash13(i + vec3(0, 1, 0)), hash13(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(hash13(i + vec3(0, 0, 1)), hash13(i + vec3(1, 0, 1)), f.x), mix(hash13(i + vec3(0, 1, 1)), hash13(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { float a = 0.5, s = 0.; for (int i = 0; i < 4; i++) { s += a * noise3(p); p *= 2.03; a *= 0.5; } return s; }

// ---------------------------------------------------------------- SDF helpers
float sdBox(vec3 p, vec3 b) { vec3 q = abs(p) - b; return length(max(q, 0.)) + min(max(q.x, max(q.y, q.z)), 0.); }
float sdCapsule(vec3 p, vec3 a, vec3 b, float r) { vec3 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / dot(ba, ba), 0., 1.); return length(pa - ba * h) - r; }
float sdEllipsoid(vec3 p, vec3 r) { float k0 = length(p / r); float k1 = length(p / (r * r)); return k0 * (k0 - 1.) / k1; }
float sdRoundCone(vec3 p, vec3 a, vec3 b, float r1, float r2) {
  vec3 ba = b - a; float l2 = dot(ba, ba); float rr = r1 - r2; float a2 = l2 - rr * rr; float il2 = 1.0 / l2;
  vec3 pa = p - a; float y = dot(pa, ba); float z = y - l2; vec3 xv = pa * l2 - ba * y; float x2 = dot(xv, xv);
  float y2 = y * y * l2; float z2 = z * z * l2; float k = sign(rr) * rr * rr * x2;
  if (sign(z) * a2 * z2 > k) return sqrt(x2 + z2) * il2 - r2;
  if (sign(y) * a2 * y2 < k) return sqrt(x2 + y2) * il2 - r1;
  return (sqrt(x2 * a2 * il2) + y * rr) * il2 - r1;
}
float smin(float a, float b, float k) { float h = clamp(0.5 + 0.5 * (b - a) / k, 0., 1.); return mix(b, a, h) - k * h * (1. - h); }
vec2 rot(vec2 v, float a) { float c = cos(a), s = sin(a); return vec2(c * v.x - s * v.y, s * v.x + c * v.y); }

// materials
const float M_FLOOR = 1., M_WALL = 2., M_CEIL = 3., M_DOOR = 4., M_HOUSING = 5., M_DIFFUSER = 6.,
            M_DRESS = 7., M_HAIR = 8., M_SKIN = 9., M_BOX = 10., M_PIPE = 11., M_DARK = 12., M_FRAME = 13.;

float lightZ(int k) { return LZ0 + LDZ * float(k); }

// ---------------------------------------------------------------- the figure (faces -z, toward us)
vec3 headLocal(vec3 q) {
  // q relative to the neck pivot; undo roll (about z) then pitch (about x)
  vec3 h = q;
  h.xy = rot(h.xy, -uFig.z);
  h.yz = rot(h.yz, uFig.y);
  return h;
}
vec3 headToWorld(vec3 h) {  // inverse of headLocal (direction / offset only)
  h.yz = rot(h.yz, -uFig.y);
  h.xy = rot(h.xy, uFig.z);
  return h;
}
vec2 figure(vec3 p) {
  if (uFig.w < 0.5) return vec2(1e3, 0.);
  vec3 q = p - vec3(uFigX, 0., uFig.x);
  float bound = sdBox(q - vec3(0., 0.85, 0.), vec3(0.42, 0.95, 0.32));
  if (bound > 0.25) return vec2(bound, 0.);
  // dress: a long, slightly flared shift from the shoulders to just above the floor
  float sway = 0.006 * sin(q.y * 9.0 + q.x * 13.0);
  float dress = sdRoundCone(q, vec3(0.0, 0.10, 0.0), vec3(0.0, 1.16, 0.0), 0.225, 0.135) + sway;
  float torso = sdCapsule(q, vec3(0., 1.02, 0.0), vec3(0., 1.31, 0.01), 0.125);
  float shoulders = sdCapsule(q, vec3(-0.155, 1.33, 0.01), vec3(0.155, 1.33, 0.01), 0.052);
  float body = smin(smin(dress, torso, 0.07), shoulders, 0.05);
  float armL = sdCapsule(q, vec3(-0.185, 1.31, 0.01), vec3(-0.212, 0.80, -0.012), 0.036);
  float armR = sdCapsule(q, vec3(0.185, 1.31, 0.01), vec3(0.204, 0.79, 0.004), 0.036);
  body = min(body, min(armL, armR));
  // hands (long, thin, hanging)
  float hands = min(sdEllipsoid(q - vec3(-0.216, 0.735, -0.012), vec3(0.030, 0.075, 0.022)),
                    sdEllipsoid(q - vec3(0.207, 0.725, 0.004), vec3(0.030, 0.075, 0.022)));
  // feet under the hem
  float feet = min(sdEllipsoid(q - vec3(-0.07, 0.03, -0.05), vec3(0.04, 0.03, 0.09)), sdEllipsoid(q - vec3(0.075, 0.03, -0.03), vec3(0.04, 0.03, 0.09)));
  // neck and head
  vec3 piv = vec3(0.0, 1.40, 0.0);
  vec3 h = headLocal(q - piv);
  float neck = sdCapsule(h, vec3(0., -0.03, 0.0), vec3(0., 0.07, -0.005), 0.042);
  float head = sdEllipsoid(h - vec3(0., 0.13, -0.01), vec3(0.074, 0.103, 0.088));
  float skin = min(min(hands, feet), min(neck, head));
  // hair: a cap over the skull, a curtain that hangs (with gravity) in front of the face, and hair down the back
  float cap = sdEllipsoid(h - vec3(0., 0.138, 0.006), vec3(0.084, 0.113, 0.097));
  vec3 front = piv + headToWorld(vec3(0., 0.15, -0.085));          // forehead, in figure space
  vec3 back = piv + headToWorld(vec3(0., 0.12, 0.085));
  // strands: irregular vertical grooves, finer toward the ends
  float sn = noise3(vec3(q.x * 95.0, q.y * 3.5, q.z * 95.0));
  float strands = 0.0035 * (sn - 0.5) + 0.0018 * sin(q.x * 320.0 + 7.0 * sn);
  // curtain in front of the face: narrow at the crown, wider at the chest, ragged lower edge
  float below = clamp((front.y - q.y) / 0.42, 0., 1.);
  float halfW = mix(0.068, 0.098, below);
  float ragged = 0.05 * noise3(vec3(q.x * 60.0, 0.0, q.z * 60.0));
  float curtainTop = front.y + 0.04, curtainBot = front.y - 0.40 + ragged;
  float cy = 0.5 * (curtainTop + curtainBot), chh = 0.5 * (curtainTop - curtainBot);
  float curtain = sdBox(q - vec3(front.x, cy, front.z - 0.006 - 0.02 * below), vec3(halfW, chh, 0.018)) - 0.010;
  // side locks hanging over the front of the shoulders
  vec3 sideL = piv + headToWorld(vec3(-0.07, 0.11, -0.03)), sideR = piv + headToWorld(vec3(0.07, 0.11, -0.03));
  float locks = min(sdCapsule(q, sideL, vec3(sideL.x - 0.03, sideL.y - 0.36 + ragged, sideL.z - 0.03), 0.028),
                    sdCapsule(q, sideR, vec3(sideR.x + 0.03, sideR.y - 0.33 + ragged, sideR.z - 0.03), 0.028));
  float backHair = sdBox(q - vec3(back.x, back.y - 0.22, back.z + 0.01), vec3(0.10, 0.24, 0.03)) - 0.015;
  float hair = smin(cap, min(min(curtain, locks), backHair), 0.035) + strands;
  // pick the nearest
  vec2 r = vec2(body, M_DRESS);
  if (skin < r.x) r = vec2(skin, M_SKIN);
  if (hair < r.x) r = vec2(hair, M_HAIR);
  return r;
}

// ---------------------------------------------------------------- the corridor
vec2 map(vec3 p) {
  // air volume: the corridor plus door recesses on the left; the solid is everything outside it
  float air = sdBox(p - vec3(0., CH * 0.5, CL * 0.5), vec3(CW, CH * 0.5, CL * 0.5));
  float dz = mod(p.z - 2.8 + 1.6, 3.2) - 1.6;                  // doors at z = 2.8, 6.0, 9.2, 12.4, 15.6
  float doorIdx = floor((p.z - 2.8 + 1.6) / 3.2);
  bool hasDoor = doorIdx >= 0. && doorIdx <= 4.;
  float recess = hasDoor ? sdBox(vec3(p.x + 0.88, p.y - 1.03, dz), vec3(0.08, 1.03, 0.46)) : 1e3;
  // far end: a dark doorway to the stairwell in the middle of the far wall
  float stair = sdBox(p - vec3(0.0, 1.05, CL + 0.6), vec3(0.46, 1.05, 0.62));
  air = min(min(air, recess), stair);
  vec2 r = vec2(-air, M_WALL);
  // classify the surface we are near
  float dFloor = p.y, dCeil = CH - p.y;
  if (dFloor < 0.02) r.y = M_FLOOR;
  else if (dCeil < 0.02) r.y = M_CEIL;
  else if (hasDoor && p.x < -0.955 && abs(dz) < 0.46 && p.y < 2.06) r.y = M_DOOR;
  else if (p.z > CL + 0.05 && abs(p.x) < 0.47 && p.y < 2.1) r.y = M_DARK;
  // door frames (a thin raised border around each recess)
  if (hasDoor) {
    float fr = sdBox(vec3(p.x + 0.80, p.y - 1.04, dz), vec3(0.012, 1.06, 0.50));
    float hole = sdBox(vec3(p.x + 0.80, p.y - 1.03, dz), vec3(0.05, 1.03, 0.46));
    fr = max(fr, -hole);
    if (fr < r.x) r = vec2(fr, M_FRAME);
    // lever handle and a meter box beside each door
    float lever = sdBox(vec3(p.x + 0.935, p.y - 1.0, dz - 0.33), vec3(0.02, 0.012, 0.06));
    if (lever < r.x) r = vec2(lever, M_FRAME);
    float box = sdBox(vec3(p.x + 0.78, p.y - 1.62, dz + 0.86), vec3(0.03, 0.24, 0.17)) - 0.004;
    if (box < r.x) r = vec2(box, M_BOX);
  }
  // light fixtures
  for (int k = 0; k < 6; k++) {
    float z = lightZ(k);
    float hous = sdBox(p - vec3(0., CH - 0.035, z), vec3(0.075, 0.035, 0.64));
    if (hous < r.x) r = vec2(hous, (p.y < LY + 0.004 && abs(p.x) < 0.066 && abs(p.z - z) < 0.62) ? M_DIFFUSER : M_HOUSING);
  }
  // a pipe along the right upper corner and a switch panel on the right wall
  float pipe = sdCapsule(p, vec3(0.73, 2.30, 0.0), vec3(0.73, 2.30, CL), 0.035);
  if (pipe < r.x) r = vec2(pipe, M_PIPE);
  float panel = sdBox(p - vec3(0.785, 1.35, 8.6), vec3(0.02, 0.22, 0.17));
  if (panel < r.x) r = vec2(panel, M_BOX);
  vec2 f = figure(p);
  if (f.x < r.x) r = f;
  return r;
}

vec3 calcNormal(vec3 p) {
  vec2 e = vec2(1.0, -1.0) * 0.0007;
  return normalize(e.xyy * map(p + e.xyy).x + e.yyx * map(p + e.yyx).x + e.yxy * map(p + e.yxy).x + e.xxx * map(p + e.xxx).x);
}

float march(vec3 ro, vec3 rd, float tmax, out float mat) {
  float t = 0.01; mat = 0.;
  for (int i = 0; i < 160; i++) {
    vec2 h = map(ro + rd * t);
    if (h.x < 0.0004 * t) { mat = h.y; return t; }
    t += h.x * 0.9;
    if (t > tmax) break;
  }
  return -1.;
}

float softShadow(vec3 ro, vec3 rd, float tmax) {
  if (tmax <= 0.05) return 1.0;
  float res = 1.0, t = 0.03, ph = 1e10;
  for (int i = 0; i < 80; i++) {
    float h = map(ro + rd * t).x;
    // improved soft shadow (fewer banding artefacts on grazing rays)
    float y = h * h / (2.0 * ph);
    float d = sqrt(max(h * h - y * y, 0.));
    res = min(res, 12.0 * d / max(0.0, t - y));
    ph = h;
    t += clamp(h, 0.015, 0.5);
    if (res < 0.002 || t > tmax) break;
  }
  return clamp(res, 0., 1.);
}

float ao(vec3 p, vec3 n) {
  float occ = 0., sca = 1.;
  for (int i = 0; i < 5; i++) {
    float h = 0.02 + 0.11 * float(i);
    occ += (h - map(p + n * h).x) * sca; sca *= 0.75;
  }
  return clamp(1. - 1.6 * occ, 0., 1.);
}

vec3 albedo(float m, vec3 p) {
  float grime = fbm(p * vec3(3., 6., 3.));
  if (m == M_FLOOR) {
    float tile = step(0.494, abs(fract(p.z / 0.45) - 0.5)) + step(0.494, abs(fract((p.x + 0.8) / 0.45) - 0.5));
    return vec3(0.30, 0.32, 0.29) * (0.80 + 0.35 * fbm(p * 7.0)) * (1.0 - 0.35 * min(tile, 1.0));
  }
  if (m == M_WALL) {
    float skirting = step(p.y, 0.09);                             // dark baseboard
    float low = smoothstep(0.45, 0.09, p.y);                      // dirt above it
    float stain = smoothstep(0.55, 0.85, fbm(vec3(p.x * 2.0, p.y * 0.35, p.z * 2.0)));   // long vertical water stains
    float blot = smoothstep(0.6, 0.9, fbm(p * 1.3 + 7.0));
    vec3 c = vec3(0.50, 0.50, 0.46) * (0.84 + 0.26 * grime) * (1.0 - 0.40 * low) * (1.0 - 0.25 * stain) * (1.0 - 0.18 * blot);
    return mix(c, vec3(0.10, 0.10, 0.10), skirting);
  }
  if (m == M_CEIL) return vec3(0.55, 0.55, 0.52) * (0.9 + 0.15 * grime);
  if (m == M_DOOR) return vec3(0.21, 0.20, 0.19) * (0.85 + 0.25 * grime);
  if (m == M_FRAME) return vec3(0.16, 0.16, 0.16);
  if (m == M_HOUSING) return vec3(0.45);
  if (m == M_DIFFUSER) return vec3(0.55, 0.57, 0.55);
  if (m == M_DRESS) return vec3(0.95, 0.95, 0.91) * (0.92 + 0.12 * noise3(p * 30.0));   // the brightest thing in the lens after the tubes
  if (m == M_HAIR) return vec3(0.018, 0.017, 0.016);
  if (m == M_SKIN) return vec3(0.78, 0.77, 0.74);
  if (m == M_BOX) return vec3(0.40, 0.41, 0.39) * (0.9 + 0.2 * grime);
  if (m == M_PIPE) return vec3(0.42, 0.42, 0.40);
  if (m == M_DARK) return vec3(0.04);
  return vec3(0.5);
}

const vec3 TUBE = vec3(0.86, 1.0, 0.90);   // cold, slightly green fluorescent

vec3 emission(float m, vec3 p) {
  if (m != M_DIFFUSER) return vec3(0.);
  int k = int(floor((p.z - LZ0 + LDZ * 0.5) / LDZ));
  k = clamp(k, 0, 5);
  float on = uLights[k];
  float end = smoothstep(0.62, 0.50, abs(p.z - lightZ(k)));      // darker tube ends
  return TUBE * 14.0 * on * (0.55 + 0.45 * end);
}

vec3 directLight(vec3 p, vec3 n, vec3 rd, float m, bool shadows) {
  vec3 col = vec3(0.);
  vec3 a = albedo(m, p);
  // painted walls and ceiling are matte; steel doors, boxes and the pipe have a soft sheen; wet hair a tight one
  float spec = (m == M_DOOR || m == M_FRAME || m == M_BOX || m == M_PIPE) ? 0.12 : (m == M_HAIR) ? 0.06 : 0.0;
  float shin = (m == M_HAIR) ? 45.0 : 60.0;
  for (int k = 0; k < 6; k++) {
    if (uLights[k] < 0.5) continue;
    float z = lightZ(k);
    for (int s = -1; s <= 1; s++) {
      vec3 lp = vec3(0., LY - 0.025, z + 0.42 * float(s));
      vec3 L = lp - p; float d2 = dot(L, L); L *= inversesqrt(d2);
      float ndl = max(dot(n, L), 0.);
      if (ndl <= 0.) continue;
      // stop the shadow ray 30 cm short of the tube: the tube is long and its own housing must not count as an occluder
      float sh = shadows ? softShadow(p + n * 0.004, L, sqrt(d2) - 0.30) : 1.0;
      // the diffuser emits downward: cosine falloff about -y
      float emitCos = max(dot(-L, vec3(0., -1., 0.)), 0.);
      float I = 0.55 * (0.35 + 0.65 * emitCos);
      vec3 H = normalize(L - rd);
      float sp = spec * pow(max(dot(n, H), 0.), shin) * (shin + 2.) / 8.;
      col += TUBE * I * ndl * sh / d2 * (a / PI + sp);
    }
  }
  return col;
}

vec3 ambient(vec3 p) {
  float s = 0.;
  for (int k = 0; k < 6; k++) {
    float dz = (p.z - lightZ(k)) / 2.6;
    s += uLights[k] * 0.030 / (1. + dz * dz);
  }
  return TUBE * s;
}

vec3 shadeSimple(vec3 p, vec3 rd, float m) {
  vec3 e = emission(m, p);
  if (dot(e, e) > 0.) return e;
  vec3 n = calcNormal(p);
  return directLight(p, n, rd, m, false) + albedo(m, p) * ambient(p);
}

vec3 render(vec3 ro, vec3 rd, float seed) {
  float m;
  float t = march(ro, rd, 40.0, m);
  if (t < 0.) return vec3(0.);
  vec3 p = ro + rd * t;
  vec3 e = emission(m, p);
  if (dot(e, e) > 0.) return e;
  vec3 n = calcNormal(p);
  vec3 col = directLight(p, n, rd, m, true);
  col += albedo(m, p) * ambient(p) * ao(p, n);
  if (m == M_FLOOR) {
    // glossy vinyl: three jittered reflection rays per sample
    float fres = 0.05 + 0.95 * pow(1. - max(dot(-rd, n), 0.), 5.);
    vec3 rc = vec3(0.);
    for (int i = 0; i < 3; i++) {
      float fi = float(i);
      vec2 j = vec2(hash13(vec3(seed + fi * 7.1, p.xz * 91.)), hash13(vec3(p.zx * 77., seed + 3. + fi * 5.3))) - 0.5;
      vec3 nr = normalize(n + vec3(j.x, 0., j.y) * 0.25);   // worn, blurry gloss (sharp tube reflections read as road markings)
      vec3 rr = reflect(rd, nr);
      float mr;
      float tr = march(p + n * 0.004, rr, 30.0, mr);
      rc += tr > 0. ? shadeSimple(p + n * 0.004 + rr * tr, rr, mr) : vec3(0.);
    }
    rc /= 3.0;
    float wear = 0.55 + 0.45 * fbm(p * vec3(2., 1., 0.7));   // scuffed, uneven gloss
    col = col * (1. - 0.25 * fres) + rc * (0.04 + 0.22 * fres) * wear;
  }
  return col;
}

void main() {
  vec2 frag = gl_FragCoord.xy;
  vec3 acc = vec3(0.);
  float cover = 0.;
  int n = max(iSPP, 1);
  for (int s = 0; s < 16; s++) {
    if (s >= n) break;
    // rotated-grid sub-pixel offsets
    float fs = float(s);
    vec2 off = vec2(fract(0.5 + fs * 0.618034), fract(0.5 + fs * 0.381966 + 0.25)) - 0.5;
    if (n == 1) off = vec2(0.);
    vec2 uv = ((frag + off) - 0.5 * uRes) / (0.5 * uRes.y);        // -1..1, y up
    float r = length(uv);
    if (r > 1.0) continue;
    float th = r * uTheta, ph = atan(uv.y, uv.x);
    vec3 rd = normalize(vec3(sin(th) * cos(ph), sin(th) * sin(ph), cos(th)));
    acc += render(CAM, rd, fs + 1.);
    cover += 1.;
  }
  outColor = vec4(acc / float(n), cover / float(n));
}
