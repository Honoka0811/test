#version 300 es
// 深夜2時のチャイム: the dark genkan, seen from the hallway, looking at the front door.
// Door inner face at z = 0, the room is z < 0. Genkan floor y = 0, hallway floor y = 0.15 behind the step at z = -0.9.
// Output: linear HDR radiance.
precision highp float;
uniform vec2 uRes;
uniform int iSPP;
uniform vec3 uCamPos;
uniform vec3 uCamTarget;
uniform float uCamRoll;     // rad
uniform float uFov;         // vertical field of view (rad)
uniform float uPeep;        // brightness of the peephole lens (0 = covered from outside)
uniform vec3 uPeepColor;    // average colour of what the lens shows
uniform float uStrip;       // brightness of the corridor light leaking under the door
uniform vec2 uBlock;        // feet standing in the light under the door: x centre, distance between the two feet (m)
uniform float uLever;       // lever handle angle (rad, + = pushed down)
uniform float uDoorShake;   // door slab offset along z (m)
uniform float uLed;         // intercom LED (0..1)
out vec4 outColor;

const float PI = 3.14159265;

float hash13(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float noise3(vec3 p) {
  vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(mix(hash13(i), hash13(i + vec3(1, 0, 0)), f.x), mix(hash13(i + vec3(0, 1, 0)), hash13(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(hash13(i + vec3(0, 0, 1)), hash13(i + vec3(1, 0, 1)), f.x), mix(hash13(i + vec3(0, 1, 1)), hash13(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { float a = 0.5, s = 0.; for (int i = 0; i < 4; i++) { s += a * noise3(p); p *= 2.03; a *= 0.5; } return s; }
float sdBox(vec3 p, vec3 b) { vec3 q = abs(p) - b; return length(max(q, 0.)) + min(max(q.x, max(q.y, q.z)), 0.); }
float sdCapsule(vec3 p, vec3 a, vec3 b, float r) { vec3 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / dot(ba, ba), 0., 1.); return length(pa - ba * h) - r; }
float sdCylZ(vec3 p, float r, float h) { vec2 d = abs(vec2(length(p.xy), p.z)) - vec2(r, h); return min(max(d.x, d.y), 0.) + length(max(d, 0.)); }
float sdEllipsoid(vec3 p, vec3 r) { float k0 = length(p / r); float k1 = length(p / (r * r)); return k0 * (k0 - 1.) / k1; }
vec2 rot(vec2 v, float a) { float c = cos(a), s = sin(a); return vec2(c * v.x - s * v.y, s * v.x + c * v.y); }

const float M_TILE = 1., M_WOOD = 2., M_WALL = 3., M_CEIL = 4., M_DOOR = 5., M_METAL = 6., M_LENS = 7., M_CAB = 8.,
            M_SHOE = 9., M_SHOE2 = 10., M_STEP = 11., M_GAP = 12., M_UNIT = 13., M_LED = 14., M_FRAME = 15.;

const float DW = 0.43, DH = 2.02, GAP = 0.018;

vec2 map(vec3 p) {
  // room shell (air): genkan + hallway
  float room = sdBox(p - vec3(0., 1.2, -2.0), vec3(0.66, 1.2, 2.0));
  float stepCut = sdBox(p - vec3(0., -0.5, -2.45), vec3(1.0, 0.65, 1.55));      // hallway floor block, top at y = 0.15
  // the doorway is cut out of the end wall above the sill, so what shows there is the steel door slab, not the wall
  float doorway = sdBox(p - vec3(0., GAP + (DH - GAP) * 0.5, 0.), vec3(DW, (DH - GAP) * 0.5, 0.05));
  vec2 r = vec2(max(-room, -doorway), M_WALL);
  if (p.y < 0.02 && p.z > -0.9) r.y = M_TILE;
  if (p.y > 2.38) r.y = M_CEIL;
  // raised hallway floor
  if (stepCut < r.x) r = vec2(stepCut, p.z > -0.92 && p.y < 0.155 ? M_STEP : M_WOOD);
  // door frame (casing) around the opening
  float casing = sdBox(p - vec3(0., DH * 0.5 + 0.02, -0.012), vec3(DW + 0.06, DH * 0.5 + 0.04, 0.012));
  float opening = sdBox(p - vec3(0., DH * 0.5, -0.012), vec3(DW, DH * 0.5, 0.05));
  casing = max(casing, -opening);
  if (casing < r.x) r = vec2(casing, M_FRAME);
  // door slab (inner face at z = 0), sitting above a gap at the floor
  vec3 dp = p - vec3(0., 0., uDoorShake);
  float slab = sdBox(dp - vec3(0., GAP + (DH - GAP) * 0.5, 0.03), vec3(DW - 0.004, (DH - GAP) * 0.5, 0.03));
  // pressed panel lines on the steel door
  float panel = sdBox(dp - vec3(0., 1.05, -0.0005), vec3(DW - 0.07, 0.80, 0.002));
  slab = max(slab, -max(panel, -sdBox(dp - vec3(0., 1.05, -0.001), vec3(DW - 0.074, 0.796, 0.01))) + 0.0);
  if (slab < r.x) r = vec2(slab, M_DOOR);
  // the gap under the door, filled with corridor light (emissive surface just outside)
  float gap = sdBox(p - vec3(0., GAP * 0.5, 0.07), vec3(DW, GAP * 0.5, 0.005));
  if (gap < r.x) r = vec2(gap, M_GAP);
  // lever handle (rose + lever pointing toward the hinge side, turning about z) and the thumb-turn above it
  vec3 hp = dp - vec3(0.32, 0.98, 0.0);
  float rose = sdCylZ(hp - vec3(0., 0., -0.008), 0.028, 0.008);
  vec3 lp = hp; lp.xy = rot(lp.xy, -uLever);                 // + turns the free end down
  float lever = sdCapsule(lp, vec3(0., 0., -0.045), vec3(-0.12, -0.004, -0.05), 0.0095);
  float neck = sdCapsule(hp, vec3(0., 0., -0.01), vec3(0., 0., -0.045), 0.010);
  vec3 tp = dp - vec3(0.32, 1.17, 0.0);
  float thumbRose = sdCylZ(tp - vec3(0., 0., -0.006), 0.024, 0.006);
  float thumb = sdBox(tp - vec3(0., 0., -0.018), vec3(0.006, 0.019, 0.008)) - 0.002;
  float metal = min(min(rose, lever), min(neck, min(thumbRose, thumb)));
  // door guard bar near the top hinge side and the peephole housing
  float guard = sdBox(dp - vec3(0.36, 1.42, -0.012), vec3(0.012, 0.05, 0.010));
  metal = min(metal, guard);
  vec3 pp = dp - vec3(0., 1.50, 0.0);
  float peepHousing = sdCylZ(pp - vec3(0., 0., -0.008), 0.0115, 0.008);
  metal = min(metal, max(peepHousing, -sdCylZ(pp - vec3(0., 0., -0.016), 0.0075, 0.004)));
  if (metal < r.x) r = vec2(metal, M_METAL);
  float lens = sdCylZ(pp - vec3(0., 0., -0.012), 0.0075, 0.002);
  if (lens < r.x) r = vec2(lens, M_LENS);
  // shoe cabinet on the left of the genkan
  float cab = sdBox(p - vec3(-0.52, 0.38, -0.46), vec3(0.14, 0.38, 0.20)) - 0.004;
  if (cab < r.x) r = vec2(cab, M_CAB);
  // shoes on the genkan floor: a pair of trainers and a pair of pumps
  float s1 = min(sdEllipsoid(p - vec3(-0.12, 0.035, -0.55), vec3(0.045, 0.04, 0.13)), sdEllipsoid(p - vec3(-0.01, 0.035, -0.58), vec3(0.045, 0.04, 0.13)));
  float s2 = min(sdEllipsoid(p - vec3(0.17, 0.028, -0.45), vec3(0.037, 0.03, 0.11)), sdEllipsoid(p - vec3(0.26, 0.028, -0.43), vec3(0.037, 0.03, 0.11)));
  if (s1 < r.x) r = vec2(s1, M_SHOE);
  if (s2 < r.x) r = vec2(s2, M_SHOE2);
  // intercom indoor unit on the left wall of the hallway, with a small LED
  float unit = sdBox(p - vec3(-0.645, 1.42, -1.25), vec3(0.02, 0.09, 0.07)) - 0.006;
  if (unit < r.x) r = vec2(unit, M_UNIT);
  float led = length(p - vec3(-0.622, 1.47, -1.22)) - 0.0035;
  if (led < r.x) r = vec2(led, M_LED);
  return r;
}

vec3 calcNormal(vec3 p) {
  vec2 e = vec2(1.0, -1.0) * 0.0004;
  return normalize(e.xyy * map(p + e.xyy).x + e.yyx * map(p + e.yyx).x + e.yxy * map(p + e.yxy).x + e.xxx * map(p + e.xxx).x);
}

float march(vec3 ro, vec3 rd, float tmax, out float mat) {
  float t = 0.005; mat = 0.;
  for (int i = 0; i < 200; i++) {
    vec2 h = map(ro + rd * t);
    if (h.x < 0.0002 * (1. + t)) { mat = h.y; return t; }
    t += h.x * 0.85;
    if (t > tmax) break;
  }
  return -1.;
}

float softShadow(vec3 ro, vec3 rd, float tmax) {
  float res = 1.0, t = 0.01;
  for (int i = 0; i < 48; i++) {
    float h = map(ro + rd * t).x;
    res = min(res, 14.0 * h / t);
    t += clamp(h, 0.005, 0.2);
    if (res < 0.002 || t > tmax) break;
  }
  return clamp(res, 0., 1.);
}

vec3 albedo(float m, vec3 p) {
  float g = fbm(p * 9.0);
  if (m == M_TILE) {
    vec2 c = fract(p.xz / 0.30);
    float seam = step(0.985, max(c.x, c.y)) + step(max(c.x, c.y), 0.015);
    return vec3(0.22, 0.21, 0.20) * (0.75 + 0.5 * g) * (1. - 0.5 * min(seam, 1.));
  }
  if (m == M_WOOD) return vec3(0.30, 0.22, 0.15) * (0.8 + 0.4 * noise3(vec3(p.x * 2., p.y * 2., p.z * 40.)));
  if (m == M_STEP) return vec3(0.36, 0.27, 0.18);
  if (m == M_WALL) return vec3(0.62, 0.61, 0.58) * (0.9 + 0.15 * g);
  if (m == M_CEIL) return vec3(0.6);
  if (m == M_DOOR) return vec3(0.30, 0.29, 0.27) * (0.92 + 0.12 * g);
  if (m == M_FRAME) return vec3(0.26, 0.25, 0.24);
  if (m == M_METAL) return vec3(0.55, 0.55, 0.56);
  if (m == M_CAB) return vec3(0.34, 0.26, 0.19) * (0.85 + 0.3 * noise3(vec3(p.x * 30., p.y * 3., p.z * 30.)));
  if (m == M_SHOE) return vec3(0.55, 0.55, 0.57);
  if (m == M_SHOE2) return vec3(0.06, 0.05, 0.05);
  if (m == M_UNIT) return vec3(0.75, 0.75, 0.73);
  return vec3(0.5);
}

const vec3 TUBE = vec3(0.86, 1.0, 0.90);

// is the strip lit at x? Two feet stand right outside the door: centres uBlock.y apart around uBlock.x,
// each about 9 cm solid with a soft edge out to about 13 cm, and a hand's width of light between them
float stripMask(float x) {
  float d = abs(abs(x - uBlock.x) - 0.5 * uBlock.y);
  float blocked = smoothstep(0.065, 0.045, d);
  return 1.0 - 0.97 * blocked;
}

vec3 emission(float m, vec3 p) {
  if (m == M_GAP) return TUBE * uStrip * 6.0 * stripMask(p.x);
  if (m == M_LENS) return uPeepColor * uPeep * 9.0;
  if (m == M_LED) return vec3(0.15, 1.0, 0.35) * (0.15 + 3.0 * uLed);
  return vec3(0.);
}

vec3 light(vec3 p, vec3 n, vec3 rd, float m) {
  vec3 a = albedo(m, p);
  vec3 col = vec3(0.);
  // corridor light leaking under the door: a row of small sources just outside the gap, shining into the room
  for (int i = 0; i < 17; i++) {
    float x = -0.40 + 0.05 * float(i) + 0.05 * (hash13(vec3(float(i), p.xz * 53.1)) - 0.5);
    float on = stripMask(x);
    if (on < 0.02) continue;
    vec3 lp = vec3(x, 0.009, 0.02);
    vec3 L = lp - p; float d2 = dot(L, L); L *= inversesqrt(d2);
    float ndl = max(dot(n, L), 0.);
    if (ndl <= 0.) continue;
    float dirC = max(dot(-L, vec3(0., 0.25, -1.0) / 1.03), 0.);           // mostly into the room, a little upward
    float sh = softShadow(p + n * 0.002, L, sqrt(d2) - 0.03);
    float spec = (m == M_TILE) ? 0.25 : (m == M_METAL) ? 0.8 : (m == M_DOOR) ? 0.1 : 0.03;
    vec3 H = normalize(L - rd);
    float sp = spec * pow(max(dot(n, H), 0.), 40.) * 5.0;
    col += TUBE * uStrip * on * 0.0053 * dirC * ndl * sh / d2 * (a / PI + sp);
  }
  // the LED barely lights the wall around it
  vec3 Ll = vec3(-0.622, 1.47, -1.22) - p; float dl = dot(Ll, Ll);
  col += vec3(0.15, 1.0, 0.35) * uLed * 0.00004 / dl * max(dot(n, normalize(Ll)), 0.) * a;
  // a faint cold spill from a window somewhere behind (keeps silhouettes just readable)
  col += a * vec3(0.55, 0.62, 0.75) * 0.0035 * (0.6 + 0.4 * n.y) * (0.5 + 0.5 * smoothstep(-3.0, 0.0, -p.z - 1.0));
  // the chrome (lever, thumb-turn, guard, peephole housing) mirrors that dim window: a cold glint that keeps the handle readable
  if (m == M_METAL) {
    vec3 R = reflect(rd, n);
    float fres = 0.04 + 0.96 * pow(1.0 - max(dot(n, -rd), 0.), 5.);
    col += vec3(0.55, 0.62, 0.75) * 0.010 * (0.35 + 0.65 * smoothstep(-0.2, 0.6, R.y)) * (0.5 + fres);
  }
  return col;
}

vec3 render(vec3 ro, vec3 rd) {
  float m;
  float t = march(ro, rd, 12.0, m);
  if (t < 0.) return vec3(0.);
  vec3 p = ro + rd * t;
  vec3 e = emission(m, p);
  if (dot(e, e) > 0.) return e;
  vec3 n = calcNormal(p);
  return light(p, n, rd, m);
}

void main() {
  vec3 fw = normalize(uCamTarget - uCamPos);
  vec3 up0 = vec3(sin(uCamRoll), cos(uCamRoll), 0.);
  vec3 rt = normalize(cross(up0, fw));
  vec3 up = cross(fw, rt);
  float f = 1.0 / tan(0.5 * uFov);
  vec3 acc = vec3(0.);
  int n = max(iSPP, 1);
  for (int s = 0; s < 16; s++) {
    if (s >= n) break;
    float fs = float(s);
    vec2 off = n == 1 ? vec2(0.) : vec2(fract(0.5 + fs * 0.618034), fract(0.5 + fs * 0.381966 + 0.25)) - 0.5;
    vec2 uv = ((gl_FragCoord.xy + off) - 0.5 * uRes) / (0.5 * uRes.y);
    vec3 rd = normalize(fw * f + uv.x * rt + uv.y * up);
    acc += render(uCamPos, rd);
  }
  outColor = vec4(acc / float(n), 1.0);
}
