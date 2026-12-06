#!/usr/bin/env python3
"""Relit height-field scare face (numpy only).

A face height map is built from analytic bumps/hollows in *head source coordinates* (u, v):
units of 500 px, origin at the midpoint between the eyes, u to the right, v down.
Each frame evaluates the field at warped coordinates (jaw drop with a mouth cut, lip lift,
mouth widening, head roll + jitter), derives normals, and lights it with one hard point light
above / slightly in front (Lambert + Blinn specular, column horizon-scan cast shadows, multi-scale
occlusion).  Eyes, mouth cavity + teeth are shaded analytically on top, then long wet hair strands
are drawn with PIL (Kajiya-Kay shading) and composited.  Output: premultiplied-correct RGBA PNG.

usage: python3 render.py [scale] [frame ...]      (scale 1.0 = 1600x2000; default all frames)
"""
import os, sys, math, time
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.interpolate import PchipInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
FW, FH = 1600, 2000
EX, EY = 800.0, 850.0
UNIT = 500.0
NFR = 24
f32 = np.float32

LIGHT = np.array([0.06, -3.8, 3.3], f32)      # point light (image units, rel. eye midpoint): above, toward camera
LREF = float(np.linalg.norm(LIGHT - np.array([0, -0.6, 0.9], f32)))


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def G(u, v, cu, cv, su, sv):
    return np.exp(-0.5 * (((u - cu) / su) ** 2 + ((v - cv) / sv) ** 2))


# head outline half-width w(v) and midline depth d(v)
_W = PchipInterpolator([-1.47, -1.40, -1.30, -1.15, -0.95, -0.70, -0.40, -0.10, 0.20, 0.45, 0.70, 0.95, 1.15, 1.30, 1.42, 1.52],
                       [0.00, 0.36, 0.56, 0.72, 0.83, 0.90, 0.94, 0.96, 1.00, 0.97, 0.88, 0.71, 0.55, 0.40, 0.23, 0.00])
_D = PchipInterpolator([-1.47, -1.38, -1.20, -0.95, -0.60, -0.30, 0.00, 0.30, 0.60, 0.90, 1.15, 1.30, 1.40, 1.47, 1.52],
                       [0.00, 0.40, 0.62, 0.76, 0.86, 0.90, 0.88, 0.88, 0.87, 0.85, 0.82, 0.78, 0.66, 0.42, 0.00])


def head_w(v):
    return np.maximum(_W(np.clip(v, -1.47, 1.52)), 1e-3).astype(f32)


def head_d(v):
    return np.maximum(_D(np.clip(v, -1.47, 1.52)), 0).astype(f32)


def base_height(u, v):
    w, d = head_w(v), head_d(v)
    r = np.clip(np.abs(u) / w, 0, 1)
    ins = (v > -1.47) & (v < 1.52) & (np.abs(u) < w)
    return np.where(ins, d * np.clip(1 - r ** 2.6, 0, 1) ** 0.42, 0).astype(f32)


# ---------------------------------------------------------------- textures (source space)
TU0, TV0, TPX = -1.6, -1.7, 500.0
TW, TH = 1600, 2200
TEX = None


def build_textures():
    rng = np.random.default_rng(1234)

    def octave(cy, cx=None):
        cx = cx or cy
        n = rng.standard_normal((TH // cy + 4, TW // cx + 4)).astype(f32)
        z = ndimage.zoom(n, (cy, cx), order=3, prefilter=False)[:TH, :TW]
        return (z - z.mean()) / (z.std() + 1e-6)

    pore = 0.6 * octave(2) + 0.4 * octave(4)
    lump = 0.6 * octave(16) + 0.4 * octave(40)
    mot = 0.5 * octave(28) + 0.5 * octave(90)
    blot = 0.6 * octave(70) + 0.4 * octave(170)
    vn = octave(22)
    vein = np.exp(-(vn / 0.18) ** 2) * (0.5 + 0.5 * octave(120))
    crack = octave(26, 3)
    return np.stack([pore, lump, mot, blot, vein, crack]).astype(f32)


def samp(k, us, vs):
    r = (vs - TV0) * TPX
    c = (us - TU0) * TPX
    return ndimage.map_coordinates(TEX[k], [r, c], order=1, mode='nearest').astype(f32)


# ---------------------------------------------------------------- per-frame parameters
class P:
    pass


def params(i):
    p = P()
    p.i = i
    Js = [0.03, 0.22, 0.52, 0.74, 0.86, 0.82]
    eu = [0.092, 0.108, 0.124, 0.132, 0.137, 0.135]
    el = [0.060, 0.066, 0.076, 0.082, 0.086, 0.084]
    rl = [1.5, 0.3, -2.8, -5.2, -6.4, -5.8]
    dxs = [0, 4, 9, 13, 10, 11]
    dys = [0, -7, -15, -21, -17, -16]
    if i < 6:
        p.J, p.eu, p.el, p.roll, p.dx, p.dy = Js[i], eu[i], el[i], rl[i], dxs[i], dys[i]
    else:
        k = (i - 6) / 17.0
        p.J = 0.82 + 0.08 * k + 0.012 * math.sin(i * 2.7) + 0.008 * math.sin(i * 5.3 + 1)
        p.eu = 0.135 + 0.005 * k + 0.0025 * math.sin(i * 3.1)
        p.el = 0.084 + 0.003 * k + 0.0015 * math.sin(i * 4.3)
        p.roll = -5.8 + 0.9 * math.sin(i * 2.1) + 0.5 * math.sin(i * 4.7 + 0.5)
        p.dx = 11 + 4 * math.sin(i * 3.3)
        p.dy = -16 + 3 * math.sin(i * 2.9 + 1)
    jn = min(p.J / 0.75, 1.0)
    p.mw = 0.255 + 0.06 * jn
    p.uc = 0.012 + 0.035 * jn
    p.vm = 0.85
    p.tilt = 0.05 * jn
    p.brow = 0.012 + 0.03 * jn
    p.fear = 0.45 + 0.55 * jn
    # eyes: viewer-left wider
    p.eyes = [dict(s=-1, x=-0.405, y=0.000, hw=0.205, up=p.eu * 0.98, lo=p.el * 1.12, gx=0.010, gy=-0.030),
              dict(s=1, x=0.400, y=0.012, hw=0.196, up=p.eu * 0.86, lo=p.el, gx=-0.004, gy=-0.036)]
    return p


# ---------------------------------------------------------------- jaw warp
def jaw_T(us, v, p, lower):
    a = (us - p.uc) / p.mw
    o = np.clip(1 - np.abs(a) ** 3, 0, 1) ** 0.6
    c = 0.45 * (1 - o)
    lat = 1 - 0.35 * sstep(0.3, 1.0, np.abs(us))
    vl = p.vm + p.tilt * (us - p.uc)
    if lower:
        return p.J * lat * (c + (1 - c) * (o + (1 - o) * sstep(vl, vl + 0.45, v)))
    return p.J * lat * c * sstep(vl - 0.45, vl, v) - p.J * 0.05 * o * sstep(vl - 0.34, vl - 0.02, v)


def solve_branch(us, v, p, lower):
    lo = v - p.J * 1.05 - 0.01
    hi = v + 0.12 * p.J + 0.01
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        f = mid + jaw_T(us, mid, p, lower) - v
        big = f > 0
        hi = np.where(big, mid, hi)
        lo = np.where(big, lo, mid)
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------- the face field
def eye_shape(us, vs, E, pxu):
    a = (us - E['x']) / E['hw']
    b = vs - E['y']
    k = np.clip(1 - a * a, 0, 1)
    side = E['s']
    yu = -E['up'] * k ** 0.62 * (1 - 0.12 * a * side)
    yl = E['lo'] * k ** 0.85 * (1 + 0.10 * a * side)
    du, dl = (b - yu), (yl - b)
    m = np.clip(np.minimum(du, dl) * pxu / 1.2 + 0.5, 0, 1) * (np.abs(a) < 1)
    return m, a, b, k, yu, yl


def render_skin(p, S):
    Hh, Ww = int(FH * S), int(FW * S)
    pxu = UNIT * S
    y, x = np.mgrid[0:Hh, 0:Ww].astype(f32)
    X = (x / S - EX - p.dx) / UNIT
    Y = (y / S - EY - p.dy) / UNIT
    th = math.radians(p.roll)
    ct, st = math.cos(th), math.sin(th)
    u = ct * X + st * Y
    v = -st * X + ct * Y

    # mouth widening (horizontal stretch about the mouth)
    us = p.uc + (u - p.uc) * (1 - 0.13 * p.J * G(u, v, p.uc, p.vm + 0.15, 0.5, 0.35))
    # jaw warp: solve both branches only where needed
    vs = v.copy()
    need = v > 0.4
    g_up = np.full_like(v, 1.0)
    g_lo = np.full_like(v, -1.0)
    vsu = v.copy(); vsl = v.copy()
    if p.J > 0:
        uu, vv = us[need], v[need]
        su_ = solve_branch(uu, vv, p, False)
        sl_ = solve_branch(uu, vv, p, True)
        vl_ = p.vm + p.tilt * (uu - p.uc)
        vsu[need] = su_; vsl[need] = sl_
        g_up[need] = vl_ - su_
        g_lo[need] = sl_ - vl_
        vs[need] = np.where(g_up[need] >= 0, su_, np.where(g_lo[need] >= 0, sl_, vl_))
    cav = np.clip(np.minimum(-g_up, -g_lo) * pxu * 1.2, 0, 1)
    vl = p.vm + p.tilt * (us - p.uc)

    au = np.abs(us)
    base = base_height(us, vs)
    h = base.copy()
    J = p.J
    # forehead / brow
    h += 0.025 * (G(us, vs, -0.32, -0.62, 0.22, 0.22) + G(us, vs, 0.32, -0.62, 0.22, 0.22))
    vb = -0.215 + 0.09 * (au - 0.33) ** 2
    h += 0.062 * np.exp(-0.5 * ((vs - vb) / 0.052) ** 2) * sstep(0.03, 0.2, au) * (1 - sstep(0.52, 0.8, au))
    h += 0.028 * G(us, vs, 0, -0.2, 0.1, 0.07)
    h -= 0.06 * (G(us, vs, -0.86, -0.38, 0.12, 0.22) + G(us, vs, 0.86, -0.38, 0.12, 0.22))
    # forehead wrinkles (raised brows)
    lump = samp(1, us, vs)
    wr = np.sin(2 * np.pi * (vs + 0.012 * lump + 0.03 * us * us) / 0.068)
    h += 0.0014 * p.fear * (0.6 + 0.4 * np.clip(samp(2, us * 0.5, vs), -1, 1)) * wr * sstep(-0.82, -0.7, vs) * (1 - sstep(-0.42, -0.33, vs)) * (1 - sstep(0.35, 0.62, au))
    # cheekbones, under-eye, hollows
    for s in (-1, 1):
        h += 0.07 * G(us, vs, s * 0.56, 0.2, 0.21, 0.14)
        h -= 0.02 * G(us, vs, s * 0.36, 0.18, 0.14, 0.03)
        h += 0.006 * G(us, vs, s * 0.42, 0.135, 0.15, 0.035)
        h -= (0.035 + 0.045 * J) * G(us, vs, s * 0.55, 0.68, 0.17, 0.22)
    # eyes: sockets, eyeballs, lids
    eyeinfo = []
    eyemask = np.zeros_like(h)
    for E in p.eyes:
        ex, ey = E['x'], E['y']
        rr = ((us - ex) / 0.205) ** 2 + ((vs - ey + 0.012) / 0.155) ** 2
        h -= 0.215 * np.exp(-rr ** 1.3)
        R = 0.155
        r2 = (us - ex) ** 2 + (vs - ey) ** 2
        dome = 0.118 * np.exp(-r2 / (2 * 0.072 ** 2)) * (1 + 0.15 * np.exp(-r2 / (2 * 0.04 ** 2)))
        m, a, b, k, yu, yl = eye_shape(us, vs, E, pxu)
        lid = 0.006 * (1 - m) * sstep(R, 0.7 * R, np.sqrt(r2))
        h += dome + lid
        eyemask = np.maximum(eyemask, m)
        eyeinfo.append((E, m, a, b, k, yu, yl))
    # nose
    hb = np.interp(vs, [-0.22, -0.075, 0.095, 0.265, 0.393, 0.461, 0.516, 0.563], [0.0, 0.045, 0.092, 0.14, 0.168, 0.172, 0.105, 0.0]).astype(f32)
    sb = np.interp(vs, [-0.2, 0.1, 0.4, 0.6], [0.075, 0.060, 0.072, 0.085]).astype(f32)
    h += hb * np.exp(-0.5 * (np.abs(us) / sb) ** 2.3)
    h += 0.034 * G(us, vs, 0.004, 0.445, 0.058, 0.047)
    for s in (-1, 1):
        h += 0.05 * G(us, vs, s * 0.105, 0.49, 0.047, 0.042)
        h -= 0.022 * G(us, vs, s * 0.172, 0.49, 0.02, 0.045)          # alar crease
        h -= 0.03 * G(us, vs, s * 0.062, 0.532, 0.024, 0.011)       # nostril
    # philtrum, muzzle
    h += 0.012 * (G(us, vs, -0.04, 0.69, 0.015, 0.06) + G(us, vs, 0.04, 0.69, 0.015, 0.06)) - 0.006 * G(us, vs, 0, 0.70, 0.02, 0.05)
    h += 0.07 * G(us, vs, 0, 0.83, 0.33, 0.26)
    # nasolabial folds
    for s in (-1, 1):
        p0 = np.array([s * 0.16, 0.5]); p1 = np.array([s * (0.36 + 0.05 * J), 0.98 + 0.12 * J])
        dvec = p1 - p0; L2 = float(dvec @ dvec)
        t = np.clip(((us - p0[0]) * dvec[0] + (vs - p0[1]) * dvec[1]) / L2, 0, 1)
        sd = ((us - p0[0]) * dvec[1] - (vs - p0[1]) * dvec[0]) / math.sqrt(L2) * (-s)
        sd = -sd if s < 0 else sd
        env = np.clip(np.sin(np.pi * t), 0, None) ** 0.5 * (1 + 0.9 * J)
        h += (-0.02 * np.exp(-(sd / 0.018) ** 2) + 0.032 * np.exp(-((sd - 0.06) / 0.045) ** 2)) * env
    # lips
    a = (us - p.uc) / p.mw
    lat = np.clip(1 - a * a, 0, 1)
    lu = 0.055 * (1 - 0.3 * np.exp(-((us - p.uc) ** 2) / 0.0008)) * (1 - 0.35 * J)
    tu = np.clip((vl - vs) / lu, 0, 1)
    uplip = np.clip(np.sin(np.pi * tu), 0, None) ** 0.7 * lat ** 0.5 * (vs < vl)
    ll = 0.08 * (1 - 0.3 * J)
    tl = np.clip((vs - vl) / ll, 0, 1)
    lolip = np.clip(np.sin(np.pi * tl), 0, None) ** 0.6 * lat ** 0.6 * (vs >= vl)
    h += 0.032 * uplip + 0.048 * lolip
    h -= 0.012 * np.exp(-((vs - vl) / 0.008) ** 2) * lat
    h -= 0.025 * G(us, vs, p.uc, vl + 0.14 + 0.0, 0.2, 0.03)
    crack = samp(5, us, vs)
    h -= 0.0015 * crack * (uplip + lolip)
    # chin
    h += 0.06 * G(us, vs, 0, 1.25, 0.17, 0.1)
    # skin micro relief
    pore = samp(0, us, vs)
    h += 0.0009 * pore + 0.0016 * lump
    head_a = sstep(0.0, 0.03, base)

    # ---- neck (image space, follows body less)
    Xn = (x / S - EX - 0.4 * p.dx) / UNIT
    Yn = (y / S - EY - 0.4 * p.dy) / UNIT
    wn = 0.40 + 0.1 * sstep(1.7, 2.4, Yn)
    rn = np.clip(np.abs(Xn) / wn, 0, 1)
    hn = 0.34 * np.clip(1 - rn ** 2, 0, 1) ** 0.5 * sstep(0.9, 1.1, Yn)
    for s in (-1, 1):
        q0 = np.array([s * 0.33, 1.15]); q1 = np.array([s * 0.07, 2.3])
        dvec = q1 - q0; L2 = float(dvec @ dvec)
        t = np.clip(((Xn - q0[0]) * dvec[0] + (Yn - q0[1]) * dvec[1]) / L2, 0, 1)
        px_ = q0[0] + t * dvec[0]; py_ = q0[1] + t * dvec[1]
        dd = np.sqrt((Xn - px_) ** 2 + (Yn - py_) ** 2)
        hn += (0.025 + 0.03 * J) * np.exp(-(dd / 0.05) ** 2) * (rn < 1)
    hn += 0.0035 * samp(1, Xn, Yn) * (rn < 1) * sstep(0.95, 1.15, Yn)
    neck_a = sstep(0.0, 0.02, hn) * (1 - sstep(1.75, 2.3, Yn))

    hh = h - 0.38 * cav
    head_on = head_a > 0.5
    htot = np.where(hh > hn, hh, hn)
    htot = np.where(head_on | (hn > 0), htot, 0)
    is_head = (hh >= hn) & (head_a > 0.01)
    alpha = np.where(is_head, head_a, neck_a)
    alpha = np.maximum(alpha, np.minimum(head_a, 1.0) * (hh >= hn))

    # ---- normals
    hnorm = np.where(head_on | (hn > 0), np.where(h > hn, h, hn), 0)
    hp = ndimage.gaussian_filter(hnorm * pxu, 0.6)
    gy, gx = np.gradient(hp)
    nrm = 1.0 / np.sqrt(gx * gx + gy * gy + 1)
    Nx, Ny, Nz = -gx * nrm, -gy * nrm, nrm
    hpb = ndimage.gaussian_filter(hnorm * pxu, 5 * S + 1)
    gyb, gxb = np.gradient(hpb)
    nrb = 1.0 / np.sqrt(gxb * gxb + gyb * gyb + 1)

    # ---- light
    Lx, Ly, Lz = LIGHT[0] - X, LIGHT[1] - Y, LIGHT[2] - htot
    dist = np.sqrt(Lx * Lx + Ly * Ly + Lz * Lz)
    Lx, Ly, Lz = Lx / dist, Ly / dist, Lz / dist
    fall = (LREF / dist) ** 2 * (1 - 0.35 * sstep(0.7, 2.0, Y)) * (1 - 0.45 * sstep(0.6, 1.0, np.abs(X) / np.maximum(head_w(v), 0.3)))
    ndl = np.clip(Nx * Lx + Ny * Ly + Nz * Lz, 0, None)
    ndlb = np.clip((-gxb * Lx - gyb * Ly + Lz) * nrb, 0, None)
    diff = 0.6 * ndl + 0.4 * ndlb

    # ---- cast shadows (scan up the column toward the light)
    kslope = (LIGHT[2] - htot) / np.maximum(Y - LIGHT[1], 0.5)
    hpx = htot * pxu
    hsm = ndimage.gaussian_filter(hpx, 3 * S + 0.5)
    lit = np.ones_like(hpx)
    for dpx in np.unique(np.round(np.geomspace(1, 380 * S, 44)).astype(int)):
        sh = np.full_like(hpx, -1e9)
        sh[dpx:] = hsm[:-dpx]
        occ = sh - hsm - kslope * dpx
        lit = np.minimum(lit, np.clip(0.5 - occ / (0.12 * dpx + 1.5), 0, 1))
    lit = ndimage.gaussian_filter(lit, (1.2 * S + 0.3, 9 * S + 0.5))
    lit = 0.05 + 0.95 * lit
    PHIL = None
    # ---- multi-scale occlusion
    ao = np.ones_like(hpx)
    for sg, kk in ((6, 1.2), (20, 1.4), (60, 1.8)):
        dd = ndimage.gaussian_filter(hpx, sg * S) - hpx
        ao *= np.clip(1 - dd / (kk * sg * S * 1.0), 0.15, 1)

    # ---- albedo (linear)
    mot = samp(2, us, vs); blot = samp(3, us, vs); vein = samp(4, us, vs)
    alb = np.empty(h.shape + (3,), f32)
    skin = np.array([0.54, 0.56, 0.585], f32)
    alb[:] = skin
    alb *= (1 + 0.11 * mot + 0.05 * pore * 0.5)[..., None]
    vbr = -0.19 + 0.09 * (au - 0.33) ** 2 - 0.012 * p.fear
    brm = np.exp(-((vs - vbr) / 0.028) ** 2) * sstep(0.07, 0.18, au) * (1 - sstep(0.46, 0.64, au)) * np.clip(0.55 + 0.6 * samp(2, us * 3, vs * 3) + 0.3 * pore, 0, 1)
    wbr = (0.5 * brm)[..., None]
    alb = alb * (1 - wbr) + np.array([0.07, 0.07, 0.08], f32) * wbr
    wb = (0.22 * sstep(0.2, 1.6, blot))[..., None]
    alb = alb * (1 - wb) + np.array([0.42, 0.40, 0.50], f32) * wb
    vm_ = ((sstep(0.45, 0.65, au) * (1 - sstep(0.85, 1.0, au)) * sstep(-0.9, -0.6, vs) * (1 - sstep(0.0, 0.3, vs))) +
           0.6 * sstep(0.5, 1.1, Yn) * (rn < 1))
    wv = (0.22 * vein * np.clip(vm_, 0, 1))[..., None]
    alb = alb * (1 - wv) + np.array([0.33, 0.38, 0.50], f32) * wv
    for E in p.eyes:
        ex, ey = E['x'], E['y']
        q = ((us - ex) / 0.26) ** 2 + ((vs - ey - 0.045) / (0.21 if E['s'] < 0 else 0.195)) ** 2
        ws = (np.clip(1.15 * np.exp(-q ** 1.6), 0, 1) * 0.88)[..., None]
        alb = alb * (1 - ws) + np.array([0.17, 0.145, 0.145], f32) * ws
    lipm = np.clip(uplip * 1.6, 0, 1) + np.clip(lolip * 1.6, 0, 1)
    wl = (0.75 * lipm)[..., None]
    alb = alb * (1 - wl) + np.array([0.36, 0.27, 0.30], f32) * wl
    alb *= (1 - 0.12 * np.clip(crack, 0, None) * lipm)[..., None]
    nos = sum(G(us, vs, s * 0.064, 0.537, 0.022, 0.0095) for s in (-1, 1))
    alb *= (1 - 0.7 * np.clip(nos, 0, 1))[..., None]

    # ---- specular maps
    tz = np.clip(G(us, vs, 0, -0.55, 0.45, 0.25) + G(us, vs, 0, 0.35, 0.09, 0.35), 0, 1)
    ks = 0.05 + 0.07 * tz + 0.18 * lipm
    wet = 0.55 * np.clip(lolip * 1.5, 0, 1) + 0.15 * np.clip(uplip * 1.5, 0, 1)
    Hx, Hy, Hz = Lx, Ly, Lz + 1
    hn_ = 1 / np.sqrt(Hx * Hx + Hy * Hy + Hz * Hz)
    ndh = np.clip((Nx * Hx + Ny * Hy + Nz * Hz) * hn_, 0, 1)
    spec = (ks * ndh ** 28 + wet * ndh ** 220) * lit * fall

    I0 = 1.45
    light = I0 * diff * lit * fall * np.sqrt(ao)
    col = alb * light[..., None] + spec[..., None] * np.array([0.95, 0.98, 1.0], f32) + 0.0025 * alb
    hlip = np.exp(-((tl - 0.3) / 0.16) ** 2) * lat ** 1.5 * (vs >= vl) * (1 - cav) * np.clip(0.6 + 0.5 * samp(2, us * 4, vs * 4), 0, 1.2)
    col += (0.22 * hlip * fall * lit)[..., None] * np.array([0.95, 0.97, 1.0], f32)
    bnc = np.clip(Ny, 0, 1) ** 1.2 * (0.012 + 0.07 * G(us, vs, 0, 0.5, 0.12, 0.07)) * np.sqrt(ao)
    col += alb * bnc[..., None]

    # ---- eyes
    for (E, m, a_, b, k, yu, yl) in eyeinfo:
        cx, cy = E['x'] + E['gx'], E['y'] + E['gy']
        r = np.sqrt((us - cx) ** 2 + (vs - cy) ** 2)
        ri, rp = 0.066, 0.030
        fr = np.clip((b - yu) / np.maximum(yl - yu, 1e-4), 0, 1)
        # light on the eyeball: upper part in lid/brow shadow, lower part catches the light, corners fall off
        El = (0.006 + 0.19 * sstep(0.35, 1.0, fr) ** 1.6) * (0.15 + 0.85 * k ** 1.8)
        scl = np.array([0.56, 0.50, 0.47], f32)[None, None, :] * np.ones_like(El)[..., None]
        wvn = np.clip(0.25 * np.abs(a_) ** 1.5 + 0.5 * np.abs(a_) ** 2.5 * np.clip(vein * 2.5, 0, 1), 0, 0.8)[..., None]
        scl = scl * (1 - wvn) + np.array([0.50, 0.30, 0.29], f32) * wvn
        ang = np.arctan2(vs - cy, us - cx)
        fib = 1 + 0.45 * np.sin(ang * 31 + 4 * mot) * np.sin(ang * 7 + 2.0) * sstep(rp, ri, r)
        ilit = 0.4 + 0.9 * sstep(cy - 0.03, cy + ri, vs)          # light enters from above: lower iris glows
        iris = np.array([0.0065, 0.0052, 0.0048], f32)[None, None, :] * (fib * ilit)[..., None]
        iris = iris * (1 - 0.75 * sstep(0.78 * ri, ri, r))[..., None]
        wi = np.clip((ri - r) * pxu / 2.2 + 0.5, 0, 1)
        wp = np.clip((rp - r) * pxu / 1.5 + 0.5, 0, 1)
        kk = (0.2 + 0.8 * k ** 1.6)[..., None]
        ecol = scl * El[..., None] * (1 - wi[..., None]) + iris * kk * wi[..., None]
        ecol = ecol * (1 - wp[..., None]) + 0.0015 * wp[..., None]
        # caruncle (inner corner) and wet lower waterline
        car = np.exp(-(((a_ + E['s'] * 0.9) / 0.09) ** 2 + ((b - 0.01) / 0.025) ** 2))
        ecol = ecol * (1 - car[..., None] * 0.8) + (car * 0.5 * El)[..., None] * np.array([0.9, 0.5, 0.5], f32)
        # catchlights (tube reflection) - sharp
        for (ox, oy, rx, ry, inten) in ((0.018, -0.026, 0.012, 0.0055, 4.0), (-0.016, 0.022, 0.0035, 0.0025, 0.25)):
            dq = np.sqrt(((us - cx - ox) / rx) ** 2 + ((vs - cy - oy) / ry) ** 2)
            wc = np.clip((1 - dq) * ry * pxu * 1.3 + 0.5, 0, 1)
            ecol += (inten * wc)[..., None]
        col = col * (1 - m[..., None]) + ecol * m[..., None]
        sock = np.exp(-(((us - E['x']) / 0.23) ** 2 + ((vs - E['y'] + 0.085) / 0.075) ** 2) ** 1.5) * (1 - m)
        col *= (1 - 0.82 * np.clip(sock, 0, 1))[..., None]
        # lash line just above the upper lid edge, wet glint along lower lid margin
        lash = sstep(-0.016, -0.002, b - yu) * (1 - sstep(-0.002, 0.003, b - yu)) * (np.abs(a_) < 1) * (1 - m)
        col *= (1 - 0.75 * lash)[..., None]
        wl_ = np.exp(-((b - yl - 0.007) / 0.009) ** 2) * k * (1 - m)
        col = col * (1 - 0.7 * wl_[..., None]) + (wl_ * 0.7)[..., None] * np.array([0.22, 0.08, 0.075], f32)
        glint = np.exp(-((b - yl - 0.003) / 0.0028) ** 2) * k ** 2 * np.clip(0.4 + 0.8 * mot, 0, 1)
        col += (0.16 * glint)[..., None]

    # ---- mouth cavity + teeth
    if cav.max() > 0:
        q = vsu - (vl)                       # below upper lip edge (source units)
        ua = np.arcsin(np.clip((us - 0.0) / 0.43, -0.999, 0.999)) * 0.43
        bounds = np.array([0, 0.115, 0.205, 0.29, 0.36, 0.425, 0.49])
        lens = np.array([0.105, 0.088, 0.100, 0.074, 0.066, 0.060])
        jit = np.array([0.010, -0.012, 0.014, -0.006, 0.008, 0.0, -0.004, -0.016, 0.006, 0.015, -0.004, 0.0])
        aa = np.abs(ua)
        idx = np.clip(np.searchsorted(bounds, aa.ravel()).reshape(aa.shape) - 1, 0, 5)
        left = (ua < 0).astype(int)
        b0, b1 = bounds[idx], bounds[idx + 1]
        xl = (aa - b0) / (b1 - b0)
        Lt = lens[idx] + jit[idx + 6 * left]
        Lt = Lt * (1 - 0.18 * (2 * xl - 1) ** 6) - 0.006 * np.abs(np.sin(xl * 9 + idx * 2.1))
        tooth = sstep(Lt + 0.003, Lt - 0.003, q) * sstep(0.0, 0.05, xl) * sstep(1.0, 0.95, xl)
        shade = (sstep(0.0, 0.07, q) ** 1.5) * (0.5 + 0.5 * np.sin(np.pi * xl)) * np.exp(-(aa / 0.27) ** 2)
        shade *= (1 - 0.35 * sstep(Lt - 0.02, Lt, q))
        tcol = np.array([0.50, 0.45, 0.34], f32) * (0.62 * shade * fall * (0.8 + 0.4 * np.clip(mot, -1, 1)))[..., None]
        tg = np.exp(-(((xl - 0.38) / 0.12) ** 2 + ((q - 0.055) / 0.012) ** 2)) * (idx < 2)
        tcol += (0.5 * tg * tooth)[..., None]
        # lower teeth tips peeking over the lower lip
        q2 = vl - vsl
        lens2 = 0.05 + 0.01 * np.cos(aa * 30)
        tooth2 = sstep(lens2 + 0.004, lens2 - 0.004, q2) * (q2 > 0) * sstep(0.0, 0.1, np.abs(np.sin(aa / 0.075 * np.pi)))
        t2col = np.array([0.5, 0.47, 0.4], f32) * (0.35 * sstep(0.0, 0.05, lens2 - q2) * np.exp(-(aa / 0.2) ** 2))[..., None]
        tng = np.exp(-((ua / 0.17) ** 4)) * sstep(0.2, 0.03, q2) * (q2 > 0)
        inner = np.array([0.0015, 0.001, 0.001], f32) + (tng * 0.028 * fall)[..., None] * np.array([1.0, 0.33, 0.33], f32)
        ccol = inner * (1 - tooth2[..., None]) + t2col * tooth2[..., None]
        ccol = ccol * (1 - tooth[..., None]) + tcol * tooth[..., None]
        col = col * (1 - cav[..., None]) + ccol * cav[..., None]

    return col, alpha, X, Y


# ---------------------------------------------------------------- hair
HAIR = None
DBG = {}


def _bezier_chain(pts, n):
    pts = np.asarray(pts, float)
    # Catmull-Rom through points
    P = np.vstack([pts[0] * 2 - pts[1], pts, pts[-1] * 2 - pts[-2]])
    out = []
    seg = len(pts) - 1
    for i in range(seg):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        for t in np.linspace(0, 1, n, endpoint=(i == seg - 1)):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


def hair_shade(pts, tang3, z, normal_mode, s):
    """Kajiya-Kay + dim diffuse; pts in head units."""
    P3 = np.column_stack([pts[:, 0], pts[:, 1], z])
    L = LIGHT[None, :] - P3
    dist = np.linalg.norm(L, axis=1, keepdims=True)
    L = L / dist
    fall = (LREF / dist[:, 0]) ** 2
    if normal_mode == 'crown':
        e = 0.01
        zz = lambda uu, vv: base_height(uu, vv)
        dzu = (zz(pts[:, 0] + e, pts[:, 1]) - zz(pts[:, 0] - e, pts[:, 1])) / (2 * e)
        dzv = (zz(pts[:, 0], pts[:, 1] + e) - zz(pts[:, 0], pts[:, 1] - e)) / (2 * e)
        N = np.column_stack([-dzu, -dzv, np.ones(len(pts))])
    else:
        N = np.column_stack([np.full(len(pts), 0.35 * s), np.full(len(pts), -0.12), np.ones(len(pts))])
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    V = np.array([0, 0, 1.0])
    Hh = L + V
    Hh /= np.linalg.norm(Hh, axis=1, keepdims=True)
    th = np.sum(tang3 * Hh, axis=1)
    sinth = np.sqrt(np.clip(1 - th * th, 0, 1))
    ndl = np.clip(np.sum(N * L, axis=1), 0, 1)
    vis = np.clip(ndl * 2.5, 0, 1)
    spec = 0.05 * sinth ** 160 + 0.006 * sinth ** 10
    return (0.006 * ndl + spec * vis) * fall


def build_hair():
    rng = np.random.default_rng(99)
    strands = []
    x_in = lambda vv: np.interp(vv, [-0.32, 0.0, 0.5, 1.0, 1.5, 2.5], [0.57, 0.67, 0.71, 0.62, 0.52, 0.55])

    def add(pts, t_hang, w, alpha, gain, s, mode_split, kind):
        pts = np.asarray(pts, f32)
        d = np.gradient(pts, axis=0)
        z = np.where(np.arange(len(pts)) < mode_split, base_height(pts[:, 0], pts[:, 1]) + 0.035, 0.6).astype(f32)
        dz = np.gradient(z)
        T3 = np.column_stack([d[:, 0], d[:, 1], dz])
        T3 /= np.linalg.norm(T3, axis=1, keepdims=True) + 1e-9
        br = np.empty(len(pts), f32)
        if mode_split > 0:
            br[:mode_split] = hair_shade(pts[:mode_split], T3[:mode_split], z[:mode_split], 'crown', s)
        if mode_split < len(pts):
            br[mode_split:] = hair_shade(pts[mode_split:], T3[mode_split:], z[mode_split:], 'hang', s)
        nz = ndimage.gaussian_filter1d(rng.standard_normal(len(pts)), 2.5, mode='nearest')
        br = br * np.exp(1.6 * nz / (nz.std() + 1e-6) * 0.6).astype(f32)
        strands.append(dict(pts=pts, th=np.asarray(t_hang, f32), w=w, a=alpha, br=br * gain, kind=kind, s=s))

    # crown clumps
    nclump = 150
    for ci in range(nclump):
        s = -1 if ci % 2 == 0 else 1
        f = rng.random() ** 0.8
        v0c = -1.43 + 0.63 * f
        Ru_c = 1.0 - 0.47 * f + rng.normal(0, 0.03)
        vc = -0.25 - 0.06 * f
        Lh = rng.uniform(1.6, 2.7)
        ph = rng.uniform(0, 2 * np.pi, 3)
        amp = rng.uniform(0.01, 0.035)
        cgain = rng.lognormal(0, 0.35)
        nstr = rng.integers(8, 18)
        tipx = rng.normal(0, 0.01)
        for si in range(nstr):
            v0 = v0c + rng.normal(0, 0.025)
            Ru = Ru_c + rng.normal(0, 0.018)
            u0 = 0.022 * math.sin(v0 * 7.0 + 1.3) + 0.01 * math.sin(v0 * 19.0) + s * (-0.006 + 0.02 * rng.random())
            phi = np.linspace(0, np.pi / 2, 34)
            ua = u0 + s * Ru * np.sin(phi) ** 0.64 + s * 0.012 * np.sin(phi * 2) * np.sin(phi * 5 + ph[2] + si * 0.7)
            va = vc + (min(v0, vc - 0.05) - vc) * np.cos(phi)
            nh = 60
            vv = np.linspace(vc, vc + Lh * rng.uniform(0.9, 1.05), nh)
            tt = (vv - vc) / (vv[-1] - vc)
            spread = rng.normal(0, 0.022) * (1 - 0.85 * tt ** 0.8)
            wob = amp * tt * (np.sin(vv * 3.1 + ph[0]) + 0.5 * np.sin(vv * 7.3 + ph[1])) + 0.006 * tt * np.sin(vv * 13 + ph[2] + si)
            ux = s * (x_in(vv) + (Ru - 0.52) + spread + wob) + tipx * tt
            ux[0] = ua[-1]
            blend = sstep(0.0, 0.12, tt)
            ux = ua[-1] * (1 - blend) + ux * blend
            pts = np.vstack([np.column_stack([ua, va]), np.column_stack([ux[1:], vv[1:]])])
            th = np.concatenate([np.zeros(34), tt[1:]])
            w = rng.uniform(1.6, 3.6)
            add(pts, th, w, rng.uniform(0.75, 0.95), cgain * rng.lognormal(-0.2, 0.85) * (0.4 + 0.6 * f), s, 34, 'crown')
    # stray clumps across the face
    strays = [[(-0.02, -0.97), (-0.12, -0.62), (-0.24, -0.28), (-0.29, 0.02), (-0.26, 0.4), (-0.2, 0.9), (-0.21, 1.5), (-0.25, 2.1)],
              [(0.02, -0.95), (0.24, -0.6), (0.43, -0.22), (0.54, 0.14), (0.52, 0.58), (0.43, 1.05), (0.4, 1.6), (0.44, 2.2)],
              [(-0.01, -0.99), (-0.2, -0.75), (-0.45, -0.45), (-0.58, -0.05), (-0.6, 0.5), (-0.5, 1.2), (-0.45, 2.0)],
              [(0.04, -0.97), (0.08, -0.55), (0.13, -0.1), (0.17, 0.35), (0.19, 0.85), (0.22, 1.35), (0.27, 2.0)],
              [(0.03, -0.96), (0.33, -0.58), (0.6, -0.12), (0.69, 0.38), (0.62, 0.9), (0.57, 1.6), (0.6, 2.2)],
              [(-0.03, -0.98), (-0.08, -0.6), (-0.12, -0.2), (-0.1, 0.25), (-0.06, 0.7), (-0.09, 1.2), (-0.14, 1.9)]]
    for k, ctrl in enumerate(strays):
        base_c = _bezier_chain(ctrl, 14)
        n = len(base_c)
        tt = np.linspace(0, 1, n)
        nstr = [30, 30, 36, 14, 26, 9][k]
        csp = [0.03, 0.03, 0.034, 0.012, 0.03, 0.01][k]
        for si in range(nstr):
            off = rng.normal(0, csp) * (1 - 0.8 * tt ** 0.7) + rng.normal(0, 0.6 * csp) * np.sin(np.pi * tt) + 0.004 * np.sin(tt * rng.uniform(8, 25) + si)
            pts = base_c + np.column_stack([off, np.zeros(n)])
            split = int(n * 0.12)
            add(pts, np.clip((tt - 0.12) / 0.88, 0, 1), rng.uniform(0.55, 1.15), rng.uniform(0.35, 0.85), rng.lognormal(-1.0, 0.6),
                1 if ctrl[2][0] > 0 else -1, split, 'stray')
    # flyaways
    for k in range(0):
        s = -1 if k % 2 else 1
        v0 = rng.uniform(-1.4, -0.85)
        ang = rng.uniform(-0.3, 0.3)
        pts = [(s * 0.02, v0)]
        dirv = np.array([s * 0.9, 0.4])
        for j in range(40):
            dirv = dirv + rng.normal(0, 0.25, 2) + np.array([0, 0.08])
            dirv /= np.linalg.norm(dirv)
            pts.append((pts[-1][0] + 0.03 * dirv[0], pts[-1][1] + 0.03 * dirv[1]))
        pts = np.array(pts)
        bw = base_height(pts[:, 0], pts[:, 1])
        # keep them near the skull surface / sides
        pts[:, 0] = np.where(np.abs(pts[:, 0]) < 0.5, pts[:, 0] * 1.6, pts[:, 0])
        add(pts, np.linspace(0, 1, len(pts)), 1.0, 0.22, rng.lognormal(-0.5, 0.5), s, len(pts) // 2, 'fly')
    # eyebrows: short strokes, drawn as hair (dark)
    for s in ():
        for k in range(230):
            uu = rng.uniform(0.11, 0.62)
            vb = -0.200 - 0.05 * np.sin(np.clip((uu - 0.1) / 0.55, 0, 1) * np.pi) * 0.8 + 0.03 * (uu - 0.35) + rng.normal(0, 0.012)
            vb += 0.04 * (uu < 0.2) * (0.2 - uu) / 0.1 * 0.3
            ang = np.interp(uu, [0.1, 0.3, 0.62], [-1.2, -0.35, 0.25]) + rng.normal(0, 0.15)
            Lb = rng.uniform(0.02, 0.04)
            pts = np.array([(s * uu, vb), (s * (uu + Lb * np.cos(ang)), vb + Lb * np.sin(ang))])
            pts = np.vstack([pts[0], (pts[0] + pts[1]) / 2, pts[1]])
            strands.append(dict(pts=pts.astype(f32), th=np.zeros(3, f32), w=1.4, a=0.5, br=np.full(3, 0.004, f32), kind='brow', s=s, u0=uu))
    order = sorted(range(len(strands)), key=lambda i: {'crown': 0, 'fly': 1, 'brow': 2, 'stray': 3}[strands[i]['kind']])
    return [strands[i] for i in order]


def to_srgb(c):
    c = np.clip(c, 0, None)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def head_xform(p):
    th = math.radians(p.roll)
    return (math.cos(th), math.sin(th), p.dx, p.dy)


def apply_xform(pts, xf):
    ct, st, dx, dy = xf
    u, v = pts[:, 0], pts[:, 1]
    X = ct * u - st * v
    Y = st * u + ct * v
    return np.column_stack([EX + dx + X * UNIT, EY + dy + Y * UNIT])


def render_hair(p, S, SS=2):
    Wc, Hc = int(FW * S * SS), int(FH * S * SS)
    colimg = Image.new('RGB', (Wc, Hc), (0, 0, 0))
    covimg = Image.new('RGB', (Wc, Hc), (255, 255, 255))
    dc = ImageDraw.Draw(colimg, 'RGBA')
    dv = ImageDraw.Draw(covimg, 'RGBA')
    xf = head_xform(p)
    xp = head_xform(params(max(p.i - 1, 0)))
    sc = S * SS
    tsec = p.i / 30.0
    for st in HAIR:
        pts = st['pts'].copy()
        th = st['th']
        if st['kind'] == 'brow':
            uu = abs(float(pts[0, 0]))
            pts[:, 1] -= p.brow * (1.25 - uu) + 0.0
            pts[:, 0] -= st['s'] * p.brow * 0.25 * (0.62 - uu)
        else:
            ph = (hash((round(float(pts[0, 1]), 3), st['s'])) % 1000) / 1000 * 6.28
            sway = 0.012 * th ** 1.5 * math.sin(2 * math.pi * 2.2 * tsec + ph) + 0.006 * th * math.sin(2 * math.pi * 5.1 * tsec + ph * 2)
            pts[:, 0] += sway
        P1 = apply_xform(pts, xf)
        if st['kind'] != 'brow':
            P0 = apply_xform(pts, xp)
            wl = (0.55 * th ** 1.3)[:, None]
            P1 = P1 * (1 - wl) + P0 * wl
        yfade = 1 - sstep(1780.0, 1985.0, P1[:, 1])
        tipf = 1 - sstep(0.82, 1.0, th) if st['kind'] in ('crown', 'stray') else np.ones(len(th))
        al = st['a'] * yfade * tipf
        br = np.clip(to_srgb(st['br'] * np.array(1.0)), 0, 1)
        P1 = P1 * sc
        w = max(1, int(round(st['w'] * sc)))
        n = len(P1)
        step = 4
        for j in range(0, n - 1, step):
            seg = P1[j:min(j + step + 1, n)]
            if len(seg) < 2:
                continue
            a = float(al[j:j + step + 1].mean())
            if a < 0.01:
                continue
            c = float(br[j:j + step + 1].mean())
            ai = int(a * 255)
            ci = int(c * 255)
            dc.line([tuple(q) for q in seg], fill=(int(ci * 0.93), int(ci * 0.97), ci, ai), width=w, joint='curve')
            dv.line([tuple(q) for q in seg], fill=(0, 0, 0, ai), width=w, joint='curve')
    Wf, Hf = int(FW * S), int(FH * S)
    colimg = colimg.resize((Wf, Hf), Image.BOX)
    covimg = covimg.resize((Wf, Hf), Image.BOX)
    C = np.asarray(colimg).astype(f32) / 255
    A = 1 - np.asarray(covimg)[..., 0].astype(f32) / 255
    return C, A


def render_frame(i, S):
    p = params(i)
    col, alpha, X, Y = render_skin(p, S)
    hC, hA = render_hair(p, S)
    # hair casts shadow on the skin below it
    shA = ndimage.gaussian_filter(hA, 3 * S + 0.5)
    sh = int(round(0.022 * UNIT * S))
    shd = np.zeros_like(shA)
    shd[sh:] = shA[:-sh]
    col = col * (1 - 0.8 * np.clip(shd, 0, 1))[..., None]
    sk = to_srgb(col / (1 + 0.12 * col))          # gentle shoulder
    sk = np.clip(sk, 0, 1)
    pre = hC + sk * (alpha * (1 - hA))[..., None]
    A = hA + alpha * (1 - hA)
    # border safety
    Hh, Ww = A.shape
    bw = max(2, int(12 * S))
    win = np.ones_like(A)
    ramp = np.linspace(0, 1, bw)
    win[:, :bw] *= ramp[None, :]
    win[:, -bw:] *= ramp[::-1][None, :]
    win[:bw, :] *= ramp[:, None]
    A2 = A * win
    rgb = np.where(A[..., None] > 1e-4, pre / np.maximum(A[..., None], 1e-4), 0)
    out = np.dstack([np.clip(rgb, 0, 1), A2])
    img = Image.fromarray((out * 255 + 0.5).astype(np.uint8), 'RGBA')
    if img.size != (FW, FH):
        img = img.resize((FW, FH), Image.LANCZOS)
    return img


def _work(args):
    i, S = args
    t = time.time()
    img = render_frame(i, S)
    img.save(os.path.join(HERE, 'frames', f'anim_{i:02d}.png'))
    return i, time.time() - t


def main():
    global TEX, HAIR
    S = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    frames = [int(a) for a in sys.argv[2:]] or list(range(NFR))
    os.makedirs(os.path.join(HERE, 'frames'), exist_ok=True)
    t0 = time.time()
    TEX = build_textures()
    HAIR = build_hair()
    print(f'setup {time.time() - t0:.1f}s', flush=True)
    nproc = int(os.environ.get('NPROC', '3'))
    if nproc > 1 and len(frames) > 1:
        import multiprocessing as mp
        ctx = mp.get_context('fork')
        with ctx.Pool(nproc) as pool:
            for i, dt in pool.imap_unordered(_work, [(i, S) for i in frames]):
                print(f'frame {i:02d} {dt:.1f}s', flush=True)
    else:
        for i in frames:
            print(f'frame {i:02d} {_work((i, S))[1]:.1f}s', flush=True)
    print(f'total {time.time() - t0:.1f}s')


if __name__ == '__main__':
    main()
