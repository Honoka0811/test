# -*- coding: utf-8 -*-
"""光過敏(点滅)安全チェック。WCAG 2.3.1 / ITU-R BT.1702 の一般フラッシュ基準に沿った簡易解析。

基準: 相対輝度が 10% 以上(最大輝度比)変化し、暗い側が 0.80 未満である「逆向きの変化の組」を 1 フラッシュとし、
視野 10 度のどの範囲でも、その 25% 以上の面積が 1 秒間に 3 回を超えて点滅しないこと。赤の飽和フラッシュも同様に数える。

- 視野 10 度は、スマホを顔から約 20 cm で見る想定で画面幅の 55%(1080 px 幅なら約 600 px 四方)とする
  (離して見るほど 10 度の範囲は広くなり、同じ画でも基準はゆるくなる。近い側で判定しておく)。
- ループ再生される動画なので、末尾から先頭へ続く 1 秒も数える。
- 面積は 2 通りの細かさ(60 px と 20 px のブロック)で判定し、悪いほうを採る
  (粗いブロックだけだと、ブロックの一部だけが点滅しているのを平均でならして見逃す)。

使い方: python3 tools/flash_check.py video.mp4 [--json out.json]
終了コード: 0 = 合格, 1 = 不合格
"""
import json
import subprocess
import sys

import numpy as np

FW, FH = 54, 96          # 細かい解析グリッド(1080x1920 なら 20 px 四方)。粗いグリッドはこれを 3x3 ずつまとめたもの
FIELD = 0.55             # 視野 10 度に当たる範囲(画面幅に対する比)
AREA = 0.25              # その範囲のうち、同時に点滅してはいけない面積の割合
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
    """全フレームを原寸で読み、細かいブロックごとの (線形輝度の平均, 飽和赤の度合い) を返す。

    黒地に細く明るい線や文字がある画では、縮小(= ガンマ値のまま平均)してから線形化すると輝度を半分以下に
    見積もってしまう。必ず画素ごとに線形化してから平均する。
    """
    bw, bh = w // FW, h // FH
    lut = lin(np.arange(256) / 255.0).astype(np.float32)
    proc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-i', path, '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    Ls, Rs = [], []
    n = w * h * 3
    while True:
        buf = proc.stdout.read(n)
        if len(buf) < n:
            break
        f = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)[:bh * FH, :bw * FW]
        L = 0.2126 * lut[f[..., 0]] + 0.7152 * lut[f[..., 1]] + 0.0722 * lut[f[..., 2]]
        Ls.append(L.reshape(FH, bh, FW, bw).mean(axis=(1, 3)))
        c = f.reshape(FH, bh, FW, bw, 3).mean(axis=(1, 3), dtype=np.float32) / 255.0
        # 飽和赤: R が支配的な度合い
        Rs.append(np.clip(c[..., 0] - np.maximum(c[..., 1], c[..., 2]), 0, 1) * (c[..., 0] / (c.sum(axis=-1) + 1e-6) >= 0.8))
    if proc.wait() != 0:
        raise RuntimeError('ffmpeg failed while decoding ' + path)
    return np.array(Ls, dtype=np.float32), np.array(Rs, dtype=np.float32)


def transitions(series, thresh, dark_limit=None):
    """ヒステリシス付きで極値を追い、thresh 以上の変化が完了したところに 1 を立てた配列を返す。

    series: (フレーム数, ブロック数)。ブロックごとに独立に、直近の遷移以降の最小値 / 最大値からの変化を見る。
    """
    n, m = series.shape
    counts = np.zeros((n, m), dtype=np.int32)
    lo = series[0].astype(np.float64).copy()
    hi = lo.copy()
    direction = np.zeros(m, dtype=np.int8)        # 0 = 未確定, +1 = 直近が上昇, -1 = 直近が下降
    for i in range(1, n):
        v = series[i].astype(np.float64)
        up = direction <= 0                        # 上昇を待つ(直近の最小値から thresh 以上)
        lo = np.where(up, np.minimum(lo, v), lo)
        rise = up & (v - lo >= thresh)
        if dark_limit is not None:
            rise &= lo < dark_limit
        direction[rise] = 1
        hi = np.where(rise, v, hi)
        dn = (direction >= 0) & ~rise              # 下降を待つ(直近の最大値から thresh 以上)
        hi = np.where(dn, np.maximum(hi, v), hi)
        fall = dn & (hi - v >= thresh)
        if dark_limit is not None:
            fall &= v < dark_limit
        direction[fall] = -1
        lo = np.where(fall, v, lo)
        counts[i] = rise | fall
    return counts


def worst_flash_rate(data, fps, field):
    """data: (フレーム数, 行, 列) のブロック値。field: 視野 10 度に当たる一辺のブロック数。

    1 秒の窓(末尾から先頭へ続く窓も含む)ごとに、視野 10 度のどこかで面積 AREA 以上が共有するフラッシュ数の最大を返す。
    """
    n, gh, gw = data.shape
    win = int(round(fps))
    ext = np.concatenate([data, data[:win]]).reshape(n + win, -1)      # ループ: 先頭の 1 秒を末尾に足す
    return ext, win, gh, gw, min(field, gh, gw)


def count_flashes(data, fps, field, thresh, dark):
    ext, win, gh, gw, fld = worst_flash_rate(data, fps, field)
    n = len(data)
    counts = transitions(ext, thresh, dark)
    csum = np.concatenate([np.zeros((1, counts.shape[1]), dtype=np.int32), np.cumsum(counts, axis=0)])
    need = int(np.ceil(AREA * fld * fld))          # 視野の中でこの数以上のブロックが同時に点滅したら数える
    worst = (0, 0)
    for s in range(n):
        flashes = ((csum[s + win] - csum[s]) // 2).reshape(gh, gw)      # ブロックごとの 1 秒内フラッシュ数
        if flashes.max() <= worst[0]:
            continue
        v = np.lib.stride_tricks.sliding_window_view(flashes, (fld, fld)).reshape(-1, fld * fld)
        k = int(np.partition(v, fld * fld - need, axis=1)[:, fld * fld - need].max())   # 上位 need 個が共有する回数
        if k > worst[0]:
            worst = (k, s)
    return worst


def analyse(path):
    fps, w, h = probe(path)
    L, red = frames(path, w, h)
    n = len(L)
    Lc = L.reshape(n, FH // 3, 3, FW // 3, 3).mean(axis=(2, 4))       # 粗いグリッド(3x3 ブロックの平均)
    Rc = red.reshape(n, FH // 3, 3, FW // 3, 3).mean(axis=(2, 4))
    field_fine = max(1, int(round(FIELD * FW)))
    field_coarse = max(1, int(round(FIELD * FW / 3)))
    res = {}
    for name, fine, coarse, th, dark in (('luminance', L, Lc, 0.10, 0.80), ('red', red, Rc, 0.20, None)):
        a = count_flashes(coarse, fps, field_coarse, th, dark)
        b = count_flashes(fine, fps, field_fine, th, dark)
        worst = max(a, b, key=lambda x: x[0])
        res[name] = {'max_flashes_per_second': int(worst[0]), 'worst_window_start_s': round(worst[1] / fps, 3),
                     'coarse_grid': int(a[0]), 'fine_grid': int(b[0])}
    # 参考: 全画面平均輝度の最大フレーム間変化(ループの継ぎ目を含む)
    g = L.reshape(n, -1).mean(axis=1).astype(np.float64)
    d = np.abs(np.diff(np.concatenate([g, g[:1]])))
    top = np.argsort(d)[::-1][:8]
    res['biggest_global_luminance_jumps'] = [{'t': round((int(i) + 1) / fps, 3), 'delta': round(float(d[i]), 3),
                                              'from': round(float(g[i]), 3), 'to': round(float(g[(i + 1) % n]), 3)} for i in sorted(top)]
    res['fps'] = fps
    res['frames'] = int(n)
    res['mean_luminance'] = round(float(g.mean()), 4)
    res['field_px'] = int(round(FIELD * w))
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
    print('RESULT:', 'PASS' if r['pass'] else 'FAIL', f"(輝度 {r['luminance']['max_flashes_per_second']} 回/秒, 赤 {r['red']['max_flashes_per_second']} 回/秒, 許容 {LIMIT} 回/秒。視野 10 度 = {r['field_px']} px 四方の 25% 以上、ループの継ぎ目を含む)")
    sys.exit(0 if r['pass'] else 1)
