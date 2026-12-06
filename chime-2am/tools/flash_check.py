# -*- coding: utf-8 -*-
"""光過敏(点滅)安全チェック。WCAG 2.3.1(一般フラッシュ・赤色フラッシュの基準)に沿って、動画を画素単位で調べる。

基準(WCAG 2.3.1 / ITU-R BT.1702):
  - 一般フラッシュ: 相対輝度が最大輝度の 10% 以上変わる「逆向きの変化の組」(暗い側の相対輝度が 0.80 未満のもの)。
  - 赤色フラッシュ: 飽和した赤(線形 RGB で R/(R+G+B) >= 0.8)を含む逆向きの変化の組で、max(0, R-G-B) x 320 の変化が 20 を超えるもの。
  - 視野 10 度のどこかで、その 25% 以上の面積が、1 秒間に 3 回を超えて点滅してはいけない。

数え方(判定は厳しい側に倒してある):
  1. 画素ごとに、線形化した値の極値を追い、基準以上の変化(上がる / 下がる)が完了したコマを記録する。
     面積は画素数で数える(ブロックの平均値では数えない: 細い縞や小さな図形の面積を取り違えるため)。
  2. 事象の数: 視野 10 度の枠ごとに、あるコマ(前後 1 コマまでは同じ変化とみなす)で枠の 25% 以上の画素が同じ向きに
     変化したら、それを 1 つの変化と数える。上がる変化と下がる変化は別々に数え、1 秒間の (上がる + 下がる) / 2 を
     フラッシュ数とする。枠の左半分と右半分が交互に光る映像は、どの画素も毎秒 3 回しか光らなくても、6 回と数える。
     同じコマの中で、向きを問わない合計が 25% 以上になる変化も別に数え、多いほうを採る。
  3. 画素の数: 1 秒間に 3 回を超えて点滅した画素(変化 7 回以上)が、枠の 25% 以上を占めたら不合格
     (ばらばらの時刻に点滅していて、2 では事象にならない場合のため)。
  - 視野 10 度は、スマホを顔から約 20 cm で見る想定で、画面の短辺の 55%(1080x1920 なら約 600 px 四方)とする
    (離して見るほど 10 度の範囲は広くなり、同じ画でも基準はゆるくなる。近い側で判定しておく)。
  - ループ再生される動画なので、末尾から先頭へ続く 1 秒も数える。
  - WCAG が例外とする「細かく均等な模様(0.1 度未満の市松や砂嵐)」は例外にしない。そういう映像は不合格になりうる。
  - 速く横切る大きな明るい帯など、点滅ではない動きを点滅と数えることがある(安全側の誤り)。

この作品では、暗い廊下から顔が飛び出す一回の明転(暗→明)と、叫びの頂点で暗い玄関へ切り替わる一回の暗転が、基準内に収まることを確かめるために使う。放送用の検査機(Harding FPA など)の代わりではない。

使い方: python3 tools/flash_check.py video.mp4 [--json out.json]
終了コード: 0 = 合格, 1 = 不合格
"""
import json
import subprocess
import sys

import numpy as np

GRID = 54                # 面積を集計するブロックの数(短辺方向)。1080 px なら 20 px 四方。画素の判定そのものは原寸で行う
FIELD = 0.55             # 視野 10 度に当たる範囲(画面の短辺に対する比)
AREA = 0.25              # その範囲のうち、同時に点滅してはいけない面積の割合
LIMIT = 3                # 1 秒あたりの許容フラッシュ数
LUM_STEP, LUM_DARK = 0.10, 0.80
RED_STEP, RED_RATIO = 20.0 / 320.0, 0.8


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=r_frame_rate,width,height', '-of', 'json', path], capture_output=True, text=True, check=True).stdout
    st = json.loads(out)['streams'][0]
    a, b = st['r_frame_rate'].split('/')
    return float(a) / float(b), int(st['width']), int(st['height'])


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def read_frames(path, w, h, limit=None):
    """原寸のフレームを 1 枚ずつ、画素ごとに 1 つの uint32(R | G<<8 | B<<16)にして返す。"""
    cmd = ['ffmpeg', '-loglevel', 'error', '-i', path] + (['-frames:v', str(limit)] if limit else []) + ['-pix_fmt', 'rgb0', '-f', 'rawvideo', '-']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w * h * 4
    while True:
        buf = proc.stdout.read(n)
        if len(buf) < n:
            break
        yield np.frombuffer(buf, dtype='<u4') & 0x00FFFFFF
    proc.stdout.close()
    if proc.wait() != 0:
        raise RuntimeError('ffmpeg failed while decoding ' + path)


class Tracker:
    """画素ごとに極値を追い、step 以上の変化が完了した画素を返す(ヒステリシス付き)。

    dark: 暗い側がこの値未満の変化だけを数える(一般フラッシュ)。
    saturated を渡すと、変化の前後どちらかが「飽和した赤」である変化だけを数える(赤色フラッシュ)。
    """

    def __init__(self, first, step, dark=None, saturated=None):
        self.step, self.dark = step, dark
        self.lo = first.astype(np.float32).copy()
        self.hi = self.lo.copy()
        self.dir = np.zeros(len(first), dtype=np.int8)      # 0 = 未確定, +1 = 直近が上昇, -1 = 直近が下降
        self.use_sat = saturated is not None
        if self.use_sat:
            self.sat_lo = saturated.copy()
            self.sat_hi = saturated.copy()

    def update(self, idx, v, sat=None):
        """idx: 値が変わった画素の番号, v: その新しい値。戻り値: (上がる変化が完了した画素, 下がる変化が完了した画素)。"""
        d, lo, hi = self.dir[idx], self.lo[idx], self.hi[idx]
        up = d <= 0                                         # 上昇を待つ(直近の最小値から step 以上)
        new_lo = up & (v < lo)
        lo = np.where(new_lo, v, lo)
        rise = up & (v - lo >= self.step)
        if self.dark is not None:
            rise &= lo < self.dark
        if self.use_sat:
            s_lo = np.where(new_lo, sat, self.sat_lo[idx])
            rise &= sat | s_lo
        dn = (d >= 0) & ~rise                               # 下降を待つ(直近の最大値から step 以上)
        new_hi = rise | (dn & (v > hi))
        hi = np.where(new_hi, v, hi)
        fall = dn & (hi - v >= self.step)
        if self.dark is not None:
            fall &= v < self.dark
        if self.use_sat:
            s_hi = np.where(new_hi, sat, self.sat_hi[idx])
            fall &= sat | s_hi
            self.sat_lo[idx] = np.where(fall, sat, s_lo)
            self.sat_hi[idx] = s_hi
        lo = np.where(fall, v, lo)
        self.lo[idx], self.hi[idx] = lo, hi
        self.dir[idx] = np.where(rise, 1, np.where(fall, -1, d))
        return idx[rise], idx[fall]


class Tally:
    """1 種類のフラッシュ(一般 / 赤)について、コマごとの変化をブロック単位の画素数にして溜める。"""

    def __init__(self, npix, nblocks, win):
        self.nblocks, self.win = nblocks, win
        self.up, self.down, self.hot, self.once = [], [], [], []
        self.count = np.zeros(npix, dtype=np.uint8)         # 直近 1 秒に、その画素で完了した変化の数
        self.recent = []

    def add(self, block_of, rise, fall):
        self.up.append(np.bincount(block_of[rise], minlength=self.nblocks).astype(np.uint32))
        self.down.append(np.bincount(block_of[fall], minlength=self.nblocks).astype(np.uint32))
        both = np.concatenate([rise, fall])                 # 1 コマの中で同じ画素が 2 度変化することはない(番号は重複しない)
        self.count[both] += 1
        self.recent.append(both)
        if len(self.recent) > self.win:
            self.count[self.recent.pop(0)] -= 1
        if both.size or self.count.any():
            hot = np.flatnonzero(self.count > 2 * LIMIT)    # 1 秒に 3 回を超えて点滅した画素
            once = np.flatnonzero(self.count >= 2)          # 1 秒に 1 回以上点滅した画素(参考値)
            self.hot.append(np.bincount(block_of[hot], minlength=self.nblocks).astype(np.uint32))
            self.once.append(np.bincount(block_of[once], minlength=self.nblocks).astype(np.uint32))
        else:
            self.hot.append(np.zeros(self.nblocks, dtype=np.uint32))
            self.once.append(self.hot[-1])


def window_sums(blocks, gh, gw, fld):
    """blocks: (コマ数, gh*gw)。視野の枠(fld x fld ブロック)をずらしながら合計した (コマ数, 枠の数) を返す。"""
    b = np.asarray(blocks, dtype=np.float64).reshape(-1, gh, gw)
    c = np.zeros((b.shape[0], gh + 1, gw + 1))
    c[:, 1:, 1:] = b.cumsum(axis=1).cumsum(axis=2)
    s = c[:, fld:, fld:] - c[:, :-fld, fld:] - c[:, fld:, :-fld] + c[:, :-fld, :-fld]
    return s.reshape(b.shape[0], -1)


def events(share):
    """share: (コマ数, 枠の数) = そのコマで変化が完了した面積の割合。面積が AREA 以上になったコマに 1 を立てる。

    1 つの変化が 2〜3 コマに分かれて完了することがある(画素によって 1 コマずれる)。手前のコマの面積を足して判定し、
    事象と数えたコマの次のコマは同じ事象の続きとして数えない。同じ画素が 2 コマ続けて同じ向きに変化することはないので、
    1 コマおきより速い点滅を数え落とすことはない。
    """
    n, m = share.shape
    ev = np.zeros((n, m), dtype=np.int32)
    carry = np.zeros(m)
    skip = np.zeros(m, dtype=bool)
    for f in range(n):
        e = (share[f] + carry >= AREA) & ~skip
        ev[f] = e
        carry = np.where(e | skip, 0.0, share[f])
        skip = e
    return ev


def judge(tally, n, win, gh, gw, fld, block_px):
    """n: 動画のコマ数(tally には、ループの続きとして先頭の win コマがもう一度足してある)。"""
    px = window_sums([block_px], gh, gw, fld)[0]                         # 枠ごとの画素数
    up = window_sums(tally.up, gh, gw, fld) / px
    down = window_sums(tally.down, gh, gw, fld) / px
    e_dir = events(up) + events(down)
    # 向きを問わない合計は、同じコマの中だけで足す(上がる画素と下がる画素は別の画素)。前後のコマまで足すと、
    # 1 コマだけ光った画素を「上がる」と「下がる」で 2 度数えて、面積を 2 倍に見積もってしまう
    e_any = (up + down >= AREA).astype(np.int32)

    def per_second(e):                                                   # 1 秒の窓ごとの事象数(窓の終わりのコマで表す)
        c = np.concatenate([np.zeros((1, e.shape[1]), dtype=np.int64), np.cumsum(e, axis=0)])
        return c[win:] - c[:-win]

    # ループの継ぎ目をまたぐ窓まで見る。最初の通しの冒頭(手前のコマを知らない)は、2 周目で数え直される
    rate = np.maximum(per_second(e_dir), per_second(e_any)) / 2.0
    f, _ = np.unravel_index(int(np.argmax(rate)), rate.shape)
    hot = window_sums(tally.hot, gh, gw, fld)[win - 1:] / px             # 直近 1 秒がそろったコマから
    once = window_sums(tally.once, gh, gw, fld)[win - 1:] / px
    return {
        'max_flashes_per_second': float(rate.max()),
        'worst_window_start_frame': int(f % n),
        'largest_area_changing_in_one_frame': round(float((up + down).max()), 4),
        'largest_area_flashing_over_limit': round(float(hot.max()), 4),
        'largest_area_flashing_at_all': round(float(once.max()), 4),
    }


def analyse(path):
    fps, w, h = probe(path)
    win = int(round(fps))
    g = max(1, int(round(min(w, h) / GRID)))                              # ブロックの一辺 [px]
    gh, gw = -(-h // g), -(-w // g)
    block_of = ((np.arange(h) // g)[:, None] * gw + (np.arange(w) // g)[None, :]).reshape(-1).astype(np.int32)
    block_px = np.bincount(block_of, minlength=gh * gw)
    fld = max(1, min(int(round(FIELD * min(w, h) / g)), gh, gw))

    lut = lin(np.arange(256) / 255.0).astype(np.float32)
    lum = red = None
    t_lum, t_red = Tally(w * h, gh * gw, win), Tally(w * h, gh * gw, win)
    means, prev, n = [], None, 0
    cur_l = total = None

    def split(px):
        return lut[px & 0xFF], lut[(px >> 8) & 0xFF], lut[(px >> 16) & 0xFF]

    def step(frame):
        nonlocal lum, red, prev, cur_l, total
        if prev is None:
            r, gr, b = split(frame)
            cur_l = 0.2126 * r + 0.7152 * gr + 0.0722 * b
            s = r + gr + b
            lum = Tracker(cur_l, LUM_STEP, dark=LUM_DARK)
            red = Tracker(np.maximum(r - gr - b, 0), RED_STEP, saturated=(s > 1e-6) & (r >= RED_RATIO * s))
            total = float(cur_l.sum(dtype=np.float64))
            empty = np.zeros(0, dtype=np.int32)
            t_lum.add(block_of, empty, empty)
            t_red.add(block_of, empty, empty)
        else:
            idx = np.flatnonzero(frame != prev).astype(np.int32)
            r, gr, b = split(frame[idx])
            l_new = 0.2126 * r + 0.7152 * gr + 0.0722 * b
            total += float((l_new - cur_l[idx]).sum(dtype=np.float64))
            cur_l[idx] = l_new
            s = r + gr + b
            t_lum.add(block_of, *lum.update(idx, l_new))
            t_red.add(block_of, *red.update(idx, np.maximum(r - gr - b, 0), (s > 1e-6) & (r >= RED_RATIO * s)))
        prev = frame

    for frame in read_frames(path, w, h):
        step(frame)
        means.append(total / (w * h))
        n += 1
    if n == 0:
        raise RuntimeError('no frames in ' + path)
    for frame in read_frames(path, w, h, limit=win):                      # ループ: 先頭の 1 秒を、末尾の続きとしてもう一度流す
        step(frame)

    res = {}
    for name, tally in (('luminance', t_lum), ('red', t_red)):
        r = judge(tally, n, win, gh, gw, fld, block_px)
        r['worst_window_start_s'] = round(r.pop('worst_window_start_frame') / fps, 3)
        r['pass'] = bool(r['max_flashes_per_second'] <= LIMIT and r['largest_area_flashing_over_limit'] < AREA)
        res[name] = r
    # 参考: 全画面平均輝度の最大フレーム間変化(ループの継ぎ目を含む)
    gm = np.array(means)
    d = np.abs(np.diff(np.concatenate([gm, gm[:1]])))
    top = np.argsort(d)[::-1][:8]
    res['biggest_global_luminance_jumps'] = [{'t': round((int(i) + 1) / fps, 3), 'delta': round(float(d[i]), 4),
                                              'from': round(float(gm[i]), 4), 'to': round(float(gm[(i + 1) % n]), 4)} for i in sorted(top)]
    res['fps'] = fps
    res['frames'] = int(n)
    res['mean_luminance'] = round(float(gm.mean()), 4)
    res['field_px'] = int(fld * g)
    res['block_px'] = int(g)
    res['pass'] = bool(res['luminance']['pass'] and res['red']['pass'])
    return res


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    r = analyse(sys.argv[1])
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if '--json' in sys.argv:
        with open(sys.argv[sys.argv.index('--json') + 1], 'w') as fp:
            json.dump(r, fp, ensure_ascii=False, indent=1)
    lm, rd = r['luminance'], r['red']
    print('RESULT:', 'PASS' if r['pass'] else 'FAIL',
          f"(輝度 {lm['max_flashes_per_second']:g} 回/秒, 赤 {rd['max_flashes_per_second']:g} 回/秒, 許容 {LIMIT} 回/秒。"
          f"視野 10 度 = {r['field_px']} px 四方。その中で、1 コマのうちに変化した面積は最大 {max(lm['largest_area_changing_in_one_frame'], rd['largest_area_changing_in_one_frame']) * 100:.1f}%、"
          f"1 秒に 3 回を超えて点滅した面積は最大 {max(lm['largest_area_flashing_over_limit'], rd['largest_area_flashing_over_limit']) * 100:.1f}%(25% 以上で数える)。ループの継ぎ目を含む)")
    sys.exit(0 if r['pass'] else 1)
