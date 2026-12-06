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
LIFT = (0.12, 0.20)   # head pitch and roll at the end of the lift (it looks up toward the door; the face stays under the hair)

# far figure position per state: in the stairwell doorway, then under light 4, 3, 2, 1
FIG_Z = [18.95, T.LIGHT_Z[4] - 0.25, T.LIGHT_Z[3] - 0.25, T.LIGHT_Z[2] - 0.25, T.LIGHT_Z[1] - 0.25]

LENS_PX = 940         # rendered lens diameter (the film shows the lens at radius 470)
HEAD_RECT = [380, 385, 180, 230]   # x, y, w, h (lens image pixels) that the head lift touches

# ---------------------------------------------------------------- genkan camera
F_PX = 960 / math.tan(math.radians(35))      # full-resolution focal length, 70 degree vertical field of view
LENS_R = 0.0075                              # radius of the peephole lens (m)
D_END = F_PX * LENS_R / 470.0                # distance at which the lens fills the film's circle
P0 = dict(h=1.62, d=2.40, ypx=620.0, roll=0.0)       # far enough back that the light under the door sits above the app's caption area
P_END = dict(h=1.50, d=D_END, ypx=820.0, roll=0.0)
P_FALL = dict(h=0.42, d=2.45, ypx=760.0, roll=math.radians(6.0))
PUSH_SLOPE = 0.06    # the push-in's speed at frame 0 (the loop's tail arrives with the same speed)
LEVER_MAX = 0.75     # how far the lever handle is yanked down from outside (rad)


def ease_push(u):
    """Already drifting at frame 0, accelerating into the peephole."""
    return PUSH_SLOPE * u + (1 - PUSH_SLOPE) * u ** 2.6


def lerp(a, b, u):
    return a + (b - a) * u


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def push_pose(t):
    """Camera pose during the opening push-in (also extrapolated slightly before t = 0 for the loop)."""
    u = t / T.PUSH_END
    e = ease_push(u) if u >= 0 else PUSH_SLOPE * u
    ld = lerp(math.log(P0['d']), math.log(P_END['d']), e)
    return dict(h=lerp(P0['h'], P_END['h'], max(e, 0) ** 0.7 if e >= 0 else e), d=math.exp(ld),
                ypx=lerp(P0['ypx'], P_END['ypx'], max(e, 0)), roll=0.0)


TAIL = 0.6           # the last 0.6 s is the push-in itself, run backwards in time (the loop seam has no jolt)


def after_d(t):
    """Distance to the door while getting up: from the fall it backs away a little, turns once, and leans in again,
    arriving at the start of the tail with the push-in's own position and speed (cubic Hermite)."""
    t0, t1 = T.RISE[0], T.DUR - TAIL
    d1 = push_pose(t1 - T.DUR)['d']
    v1 = d1 * PUSH_SLOPE / T.PUSH_END * (math.log(P_END['d']) - math.log(P0['d']))   # m/s (negative: approaching)
    L = t1 - t0
    u = min(max((t - t0) / L, 0.0), 1.0)
    return (2 * u ** 3 - 3 * u ** 2 + 1) * P_FALL['d'] + (-2 * u ** 3 + 3 * u ** 2) * d1 + (u ** 3 - u ** 2) * L * v1


def after_pose(t):
    """Fallen, then righting itself and creeping back so that the last frame flows into frame 0."""
    if t < T.RISE[0]:
        return dict(P_FALL)
    tail = T.DUR - t
    if tail <= TAIL:
        q = push_pose(-tail)
        s = smooth((t - T.RISE[0]) / (T.DUR - TAIL - T.RISE[0]))
        # height, aim and roll have already settled on the opening framing; only the distance moves now
        return dict(h=q['h'], d=q['d'], ypx=q['ypx'], roll=lerp(P_FALL['roll'], 0.0, s))
    s = smooth((t - T.RISE[0]) / (T.DUR - TAIL - T.RISE[0]))   # rises until the tail begins
    pose = {k: lerp(P_FALL[k], P0[k], s) for k in P_FALL}
    pose['d'] = after_d(t)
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
        # state 0 is the empty corridor (だれもいない): the figure only appears with the first light-out
        corridor.append({'name': f'S{i}', 'uniforms': {'uLights': lights, 'uFig': [FIG_Z[i], BOW, 0.0, 0.0 if i == 0 else 1.0], 'uFigX': FIG_X, 'uTheta': THETA}})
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
        # the two feet in the light strip (someone right outside): they shift on the first chime, are still there after
        # the scare, walk off with the two steps, and after an empty beat slide back in before the loop rings the chime again
        bx = -0.02
        if T.SHADOW_SHIFT[0] <= t:
            bx = lerp(-0.02, 0.07, smooth((t - T.SHADOW_SHIFT[0]) / (T.SHADOW_SHIFT[1] - T.SHADOW_SHIFT[0])))
        if t >= T.CUT:
            bx = 0.04
        if t >= T.STEP_AWAY:
            bx = lerp(0.04, 0.75, smooth((t - T.STEP_AWAY) / 0.6))   # off the strip by 14.65 s (door half width 0.43 + feet 0.175)
        if t >= T.SHADOW_BACK[0]:
            bx = lerp(0.75, -0.02, smooth((t - T.SHADOW_BACK[0]) / (T.SHADOW_BACK[1] - T.SHADOW_BACK[0])))   # ends where frame 0 starts
        # lever: jerks at each rattle hit, springs back in between; the door shudders with it
        lever, shake = 0.0, 0.0
        for h in hits:
            dt = t - h
            if 0 <= dt < 0.12:
                lever = max(lever, LEVER_MAX * math.sin(math.pi * min(dt / 0.05, 1.0) * 0.5) * math.exp(-max(dt - 0.05, 0) / 0.03))
                shake = 0.004 * math.exp(-dt / 0.03) * math.cos(2 * math.pi * dt / 0.04)
        led = 1.0 if T.CHIME1 <= t < T.CHIME1 + 1.6 else 0.0
        u = {'uPeep': peep, 'uPeepColor': corr_color, 'uStrip': 1.0, 'uBlock': [bx, 0.22], 'uLever': lever, 'uDoorShake': shake, 'uLed': led}
        u.update(cam_uniforms(pose))
        interior.append({'name': f'I{f:03d}', 'uniforms': u})
        cams[f] = pose
    json.dump(interior, open(os.path.join(OUT, 'interior.json'), 'w'), indent=1)
    json.dump({'F_PX': F_PX, 'LENS_R': LENS_R, 'D_END': D_END, 'poses': cams, 'theta': THETA, 'lens_px': LENS_PX,
               'head_rect': HEAD_RECT, 'fig_z': FIG_Z}, open(os.path.join(OUT, 'camera.json'), 'w'), indent=1)
    print(f'{len(corridor)} corridor states, {len(head)} head patches, {len(interior)} genkan frames; D_END = {D_END * 100:.2f} cm')


if __name__ == '__main__':
    main()
