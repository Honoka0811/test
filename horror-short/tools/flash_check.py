# -*- coding: utf-8 -*-
"""光過敏(点滅)安全チェック。WCAG 2.3.1 / ITU-R BT.1702 の一般フラッシュ基準に沿った簡易解析。

基準: 相対輝度が 10% 以上(最大輝度比)変化し、暗い側が 0.80 未満である「逆向きの変化の組」を 1 フラッシュとし、
画面の 25% 以上の領域で 1 秒間に 3 回を超えないこと。赤の飽和フラッシュも同様に数える。

使い方: python3 tools/flash_check.py video.mp4 [--json out.json]
終了コード: 0 = 合格, 1 = 不合格
"""
import json
import subprocess
import sys

import numpy as np

GW, GH = 18, 32          # 解析グリッド(各ブロック 60x60px 相当)
AREA = 0.25              # 同時に点滅する面積のしきい値
LIMIT = 3                # 1 秒あたりの許容フラッシュ数


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=r_frame_rate,nb_frames,width,height', '-of', 'json', path], capture_output=True, text=True, check=True).stdout
    st = json.loads(out)['streams'][0]
    a, b = st['r_frame_rate'].split('/')
    return float(a) / float(b), int(st['width']), int(st['height'])


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def frames(path, w, h):
    """全フレームを原寸で読み、ブロックごとの (線形輝度の平均, ガンマ RGB の平均) を返す。

    黒地に細く明るい線や文字がある画では、縮小(= ガンマ値のまま平均)してから線形化すると輝度を半分以下に
    見積もってしまう。必ず画素ごとに線形化してから平均する。
    """
    bw, bh = w // GW, h // GH
    lut = lin(np.arange(256) / 255.0).astype(np.float32)
    proc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-i', path, '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    Ls, Cs = [], []
    n = w * h * 3
    while True:
        buf = proc.stdout.read(n)
        if len(buf) < n:
            break
        f = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)[:bh * GH, :bw * GW]
        L = 0.2126 * lut[f[..., 0]] + 0.7152 * lut[f[..., 1]] + 0.0722 * lut[f[..., 2]]
        Ls.append(L.reshape(GH, bh, GW, bw).mean(axis=(1, 3)))
        Cs.append(f.reshape(GH, bh, GW, bw, 3).mean(axis=(1, 3), dtype=np.float32) / 255.0)
    if proc.wait() != 0:
        raise RuntimeError('ffmpeg failed while decoding ' + path)
    return np.array(Ls, dtype=np.float64), np.array(Cs, dtype=np.float64)


def transitions(series, thresh, dark_limit=None):
    """ヒステリシス付きで極値を追い、thresh 以上の変化が完了したフレーム番号と向き(+1/-1)を返す。"""
    out = []
    lo = hi = series[0]   # 直近の遷移以降の最小値 / 最大値
    direction = 0         # 0 = 未確定, +1 = 直近が上昇, -1 = 直近が下降
    for i in range(1, len(series)):
        v = series[i]
        if direction <= 0:                      # 上昇を待つ(直近の最小値から thresh 以上)
            lo = min(lo, v)
            if v - lo >= thresh and (dark_limit is None or lo < dark_limit):
                out.append((i, +1)); direction = 1; hi = v
                continue
        if direction >= 0:                      # 下降を待つ(直近の最大値から thresh 以上)
            hi = max(hi, v)
            if hi - v >= thresh and (dark_limit is None or v < dark_limit):
                out.append((i, -1)); direction = -1; lo = v
    return out


def analyse(path):
    fps, w, h = probe(path)
    L, f = frames(path, w, h)
    n = len(f)
    # 飽和赤: R が支配的な度合い
    red = np.clip(f[..., 0] - np.maximum(f[..., 1], f[..., 2]), 0, 1) * (f[..., 0] / (f.sum(axis=-1) + 1e-6) >= 0.8)
    win = int(round(fps))
    res = {}
    for name, data, th, dark in (('luminance', L, 0.10, 0.80), ('red', red, 0.20, None)):
        counts = np.zeros((n, GH * GW), dtype=np.int32)   # 各フレームで完了した遷移
        flat = data.reshape(n, -1)
        for b in range(flat.shape[1]):
            for (i, _d) in transitions(flat[:, b], th, dark):
                counts[i, b] = 1
        csum = np.concatenate([np.zeros((1, counts.shape[1]), dtype=np.int32), np.cumsum(counts, axis=0)])
        worst = (0, 0)
        for s in range(0, max(1, n - win + 1)):
            tr = csum[min(n, s + win)] - csum[s]          # ブロックごとの 1 秒内遷移数
            flashes = tr // 2
            # 面積 25% 以上のブロックが同時に持つフラッシュ数 = 上位 25% 分位
            k = int(np.sort(flashes)[::-1][int(np.ceil(AREA * len(flashes))) - 1])
            if k > worst[0]:
                worst = (k, s)
        res[name] = {'max_flashes_per_second': int(worst[0]), 'worst_window_start_s': round(worst[1] / fps, 3)}
    # 参考: 全画面平均輝度の最大フレーム間変化
    g = L.reshape(n, -1).mean(axis=1)
    d = np.abs(np.diff(g))
    top = np.argsort(d)[::-1][:8]
    res['biggest_global_luminance_jumps'] = [{'t': round((int(i) + 1) / fps, 3), 'delta': round(float(d[i]), 3),
                                              'from': round(float(g[i]), 3), 'to': round(float(g[i + 1]), 3)} for i in sorted(top)]
    res['fps'] = fps
    res['frames'] = int(n)
    res['mean_luminance'] = round(float(g.mean()), 4)
    res['pass'] = bool(res['luminance']['max_flashes_per_second'] <= LIMIT and res['red']['max_flashes_per_second'] <= LIMIT)
    return res


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    r = analyse(sys.argv[1])
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if '--json' in sys.argv:
        with open(sys.argv[sys.argv.index('--json') + 1], 'w') as fp:
            json.dump(r, fp, ensure_ascii=False, indent=1)
    print('RESULT:', 'PASS' if r['pass'] else 'FAIL', f"(輝度 {r['luminance']['max_flashes_per_second']} 回/秒, 赤 {r['red']['max_flashes_per_second']} 回/秒, 許容 {LIMIT} 回/秒)")
    sys.exit(0 if r['pass'] else 1)
