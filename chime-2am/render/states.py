#!/usr/bin/env python3
"""Write the render job lists (states.json files) for the corridor and the genkan.

  python3 render/states.py      writes output/jobs/corridor.json, head.json, interior.json and output/jobs/camera.json

The corridor is rendered once per lighting state (it is seen through a fixed peephole), plus the
far figure's head lift as small patches. The genkan is rendered for every frame it is on screen.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import timeline as T  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'output', 'jobs')

THETA = 0.96          # half field of view of the peephole lens (55 degrees)
FIG_X = 0.05
BOW = 0.55            # head bowed (rad)
LIFT = (0.33, 0.13)   # head pitch and roll at the end of the lift (face still under the hair)

# far figure position per state: in the stairwell doorway, then under light 4, 3, 2, 1
FIG_Z = [18.95, T.LIGHT_Z[4] - 0.25, T.LIGHT_Z[3] - 0.25, T.LIGHT_Z[2] - 0.25, T.LIGHT_Z[1] - 0.25]

LENS_PX = 940         # rendered lens diameter (the film shows the lens at radius 470)
HEAD_RECT = [400, 405, 140, 190]   # x, y, w, h (lens image pixels) that the head lift touches

# ---------------------------------------------------------------- genkan camera
F_PX = 960 / math.tan(math.radians(35))      # full-resolution focal length, 70 degree vertical field of view
LENS_R = 0.0075                              # radius of the peephole lens (m)
D_END = F_PX * LENS_R / 470.0                # distance at which the lens fills the film's circle
P0 = dict(h=1.62, d=1.95, ypx=690.0, roll=0.0)
P_END = dict(h=1.50, d=D_END, ypx=820.0, roll=0.0)
P_FALL = dict(h=0.42, d=2.45, ypx=760.0, roll=math.radians(6.0))


def ease_push(u):
    """Already drifting at frame 0, accelerating into the peephole."""
    return 0.15 * u + 0.85 * u ** 2.4


def lerp(a, b, u):
    return a + (b - a) * u


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def push_pose(t):
    """Camera pose during the opening push-in (also extrapolated slightly before t = 0 for the loop)."""
    u = t / T.PUSH_END
    e = ease_push(u) if u >= 0 else 0.15 * u
    ld = lerp(math.log(P0['d']), math.log(P_END['d']), e)
    return dict(h=lerp(P0['h'], P_END['h'], max(e, 0) ** 0.7 if e >= 0 else e), d=math.exp(ld),
                ypx=lerp(P0['ypx'], P_END['ypx'], max(e, 0)), roll=0.0)


def after_pose(t):
    """Fallen, then righting itself and creeping back so that the last frame flows into frame 0."""
    if t < T.RISE[0]:
        return dict(P_FALL)
    u = (t - T.RISE[0]) / (T.DUR - T.RISE[0])
    s = smooth(u / 0.85)                                   # rises over the first 85 %
    pose = {k: lerp(P_FALL[k], P0[k] if k != 'd' else 2.04, s) for k in P_FALL}
    # the last 0.6 s joins the push-in curve extrapolated backwards, so the loop seam has no jolt
    tail = T.DUR - t
    if tail < 0.6:
        w = smooth(1 - tail / 0.6)
        q = push_pose(-tail)
        pose = {k: lerp(pose[k], q[k], w) for k in pose}
    return pose


Z_LENS = -0.014       # front face of the peephole lens in interior.frag (the door's inner face is z = 0)


def cam_uniforms(p, x=0.0):
    """Camera p['d'] metres in front of the lens face, aimed so that the lens centre lands on row p['ypx']."""
    pitch = math.atan2(1.5 - p['h'], p['d']) - math.atan((960 - p['ypx']) / F_PX)
    tgt = [x, p['h'] + math.tan(pitch) * p['d'], Z_LENS]
    return {'uCamPos': [x, p['h'], Z_LENS - p['d']], 'uCamTarget': tgt, 'uCamRoll': p['roll'], 'uFov': math.radians(70)}


def main():
    os.makedirs(OUT, exist_ok=True)
    tl = json.load(open(os.path.join(ROOT, 'timeline.json')))
    hits = tl.get('rattle_hits', [])
    # ---- corridor states
    corridor = []
    for i in range(5):
        lights = [1] * 6
        for k in range(i):
            lights[5 - k] = 0
        corridor.append({'name': f'S{i}', 'uniforms': {'uLights': lights, 'uFig': [FIG_Z[i], BOW, 0.0, 1.0], 'uFigX': FIG_X, 'uTheta': THETA}})
    json.dump(corridor, open(os.path.join(OUT, 'corridor.json'), 'w'), indent=1)
    # ---- head lift patches (state 4), one per frame from the 4th click to the hit
    head = []
    f0, f1 = round(T.HEAD_LIFT[0] * T.FPS), round(T.HEAD_LIFT[1] * T.FPS)
    for f in range(f0, f1 + 1):
        u = (f - f0) / (f1 - f0)
        s = u * u * (3 - 2 * u) * 0.6 + u * 0.4               # slow, steady, no discrete start
        head.append({'name': f'H{f:03d}', 'uniforms': {'uLights': [1, 1, 0, 0, 0, 0], 'uFig': [FIG_Z[4], lerp(BOW, LIFT[0], s), lerp(0.0, LIFT[1], s), 1.0],
                                                       'uFigX': FIG_X, 'uTheta': THETA}})
    json.dump(head, open(os.path.join(OUT, 'head.json'), 'w'), indent=1)
    # ---- genkan frames
    interior, cams = [], {}
    corr_color = [0.30, 0.36, 0.31]
    for f in range(T.NFRAMES):
        t = f / T.FPS
        if T.PUSH_END <= t < T.CUT:
            continue
        if t < T.PUSH_END:
            pose = push_pose(t)
            peep = 1.0
        else:
            pose = after_pose(t)
            peep = 0.0 if t < T.PEEP_RELIGHT else min(1.0, (t - T.PEEP_RELIGHT) / 0.08)
        # the shadow in the light strip: shifts at the start, still there after the scare, shifts once near the end
        bx = -0.02
        if T.SHADOW_SHIFT[0] <= t:
            bx = lerp(-0.02, 0.07, smooth((t - T.SHADOW_SHIFT[0]) / (T.SHADOW_SHIFT[1] - T.SHADOW_SHIFT[0])))
        if t >= T.CUT:
            bx = 0.04
        if t >= 14.8:
            bx = lerp(0.04, -0.02, smooth((t - 14.8) / 0.5))      # ends where frame 0 starts
        # lever: jerks at each rattle hit, springs back in between; the door shudders with it
        lever, shake = 0.0, 0.0
        for h in hits:
            dt = t - h
            if 0 <= dt < 0.12:
                lever = max(lever, 0.55 * math.sin(math.pi * min(dt / 0.05, 1.0) * 0.5) * math.exp(-max(dt - 0.05, 0) / 0.03))
                shake = 0.004 * math.exp(-dt / 0.03) * math.cos(2 * math.pi * dt / 0.04)
        led = 1.0 if T.CHIME1 <= t < T.CHIME1 + 1.6 else 0.0
        u = {'uPeep': peep, 'uPeepColor': corr_color, 'uStrip': 1.0, 'uBlock': [bx, 0.13], 'uLever': lever, 'uDoorShake': shake, 'uLed': led}
        u.update(cam_uniforms(pose))
        interior.append({'name': f'I{f:03d}', 'uniforms': u})
        cams[f] = pose
    json.dump(interior, open(os.path.join(OUT, 'interior.json'), 'w'), indent=1)
    json.dump({'F_PX': F_PX, 'LENS_R': LENS_R, 'D_END': D_END, 'poses': cams, 'theta': THETA, 'lens_px': LENS_PX,
               'head_rect': HEAD_RECT, 'fig_z': FIG_Z}, open(os.path.join(OUT, 'camera.json'), 'w'), indent=1)
    print(f'{len(corridor)} corridor states, {len(head)} head patches, {len(interior)} genkan frames; D_END = {D_END * 100:.2f} cm')


if __name__ == '__main__':
    main()
