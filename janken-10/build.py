# -*- coding: utf-8 -*-
"""10人じゃんけんの確率 — YouTube Shorts (1080x1920 / 30fps / 約45秒) を一括生成する。

  python3 build.py

手順:
  1. VOICEVOX エンジン (http://localhost:50021) で ずんだもん のナレーションを合成
  2. 音声の長さからシーンの長さを決めて build/timeline.json を書き出す
  3. render.html を Playwright で 1 フレームずつ撮影して無音の mp4 にする (capture.js)
  4. BGM (bgm.py・コード生成) をナレーションの下に小さくミックスして mp4 に合成
  5. 字幕 SRT と概要欄テキスト (VOICEVOX:ずんだもん のクレジット入り) を output/ に書き出す

環境変数:
  VOICEVOX_URL   エンジンの URL (既定 http://localhost:50021)
  VOICEVOX_STYLE スタイル ID (既定 3 = ずんだもん ノーマル)
  TARGET_SEC     目標の尺 (既定 45)
"""
import io, json, os, re, subprocess, sys, urllib.parse, urllib.request, wave
import numpy as np

import bgm

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, 'build')
OUT = os.path.join(HERE, 'output')
FONTS = os.path.join(HERE, 'fonts')

ENGINE = os.environ.get('VOICEVOX_URL', 'http://localhost:50021').rstrip('/')
STYLE = int(os.environ.get('VOICEVOX_STYLE', '3'))
TARGET = float(os.environ.get('TARGET_SEC', '45'))

FPS = 30
W, H = 1080, 1920
SR = 48000
LEAD = 0.15      # シーン開始 → 話し始め
GAP = 0.15       # 同じシーン内の文と文の間
TAIL = 0.25      # 話し終わり → シーン終了
OUTRO = 0.7      # 最後のシーンの余韻
SPEED_RANGE = (1.0, 1.15)

# 台本。sub は字幕の行 (seg = どの文に属するか)。{g:..}=決着(緑) {r:..}=間違い(赤) {y:..}=答え(黄)
# kana は読み間違いを直すための AquesTalk 風記法 (VOICEVOX の accent_phrases?is_kana=true)
SCENES = [
    dict(id='hook', segs=[
        dict(text='10人でじゃんけんして、1回で決着がつく確率、知ってるのだ？'),
    ], sub=[(0, '10人でじゃんけんして、'), (0, '1回で{g:決着}がつく確率、'), (0, '知ってるのだ？')]),

    dict(id='two_kinds', segs=[
        dict(text='決着がつくのは、出た手がちょうど2種類のときだけなのだ。'),
    ], sub=[(0, '{g:決着}がつくのは、'), (0, '出た手がちょうど{g:2種類}の'), (0, 'ときだけなのだ。')]),

    dict(id='wrong', segs=[
        dict(text='じゃあ3分の2の10乗？', kana="ジャ'ア/サンブンノ'/ニ'ノ/ジュウジョオ'？"),
        dict(text='それは間違いなのだ！'),
    ], sub=[(0, 'じゃあ3分の2の10乗？'), (1, 'それは{r:間違い}なのだ！')]),

    dict(id='one_pair', segs=[
        dict(text='それは「グーとパーだけ」みたいに、1組しか数えていないのだ。',
             kana="ソレワ'、グ'ウト/パアダケ'、ミ'タイニ、ヒトクミシ'カ/カゾエ'テ/イナイ'/ノダ'"),
    ], sub=[(0, 'それは「グーとパーだけ」'), (0, 'みたいに、1組しか'), (0, '数えていないのだ。')]),

    dict(id='count', segs=[
        dict(text='組は3つあるから3倍。'),
        dict(text='さらに全員同じ手のあいこを引くのだ。'),
    ], sub=[(0, '組は3つあるから3倍。'), (1, 'さらに全員同じ手の'), (1, 'あいこを引くのだ。')]),

    dict(id='fraction', segs=[
        dict(text='全部の出し方は3の10乗、59049通りだから…'),
    ], sub=[(0, '全部の出し方は3の10乗、'), (0, '59049通りだから…')]),

    dict(id='answer', segs=[
        dict(text='答えは約5.2パーセント！'),
        dict(text='約95パーセントはあいこなのだ。'),
    ], sub=[(0, '答えは{y:約5.2パーセント}！'), (1, '約95パーセントは'), (1, 'あいこなのだ。')]),

    dict(id='average', segs=[
        dict(text='決着まで平均19回。', kana="ケッチャクマ'デ/ヘエキン'/ジュウキュ'ウカイ"),
        dict(text='10人じゃんけんは、やめたほうがいいのだ。'),
    ], sub=[(0, '{g:決着}まで平均{y:19回}。'), (1, '10人じゃんけんは、'), (1, 'やめたほうがいいのだ。')]),
]

FONT_URLS = {  # M PLUS Rounded 1c (SIL Open Font License 1.1)
    'MPLUSRounded1c-500.ttf': 'https://fonts.googleapis.com/css2?family=M+PLUS+Rounded+1c:wght@500',
    'MPLUSRounded1c-800.ttf': 'https://fonts.googleapis.com/css2?family=M+PLUS+Rounded+1c:wght@800',
    'MPLUSRounded1c-900.ttf': 'https://fonts.googleapis.com/css2?family=M+PLUS+Rounded+1c:wght@900',
}


# ---------------------------------------------------------------- VOICEVOX
def _post(path, params, body=None):
    url = ENGINE + path + '?' + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else b''
    req = urllib.request.Request(url, data=data, method='POST', headers={'Content-Type': 'application/json'})
    return urllib.request.urlopen(req, timeout=120).read()


def check_engine():
    try:
        ver = json.loads(urllib.request.urlopen(ENGINE + '/version', timeout=5).read())
        speakers = json.loads(urllib.request.urlopen(ENGINE + '/speakers', timeout=10).read())
    except Exception as e:
        sys.exit(f'VOICEVOX エンジンに接続できません ({ENGINE}): {e}\n'
                 'VOICEVOX を起動するか、docker run -p 50021:50021 voicevox/voicevox_engine:cpu-latest を実行してください。')
    name = next((f"{s['name']}({st['name']})" for s in speakers for st in s['styles'] if st['id'] == STYLE), None)
    if name is None:
        sys.exit(f'スタイル ID {STYLE} がエンジンにありません。')
    print(f'VOICEVOX {ver} / {name} / style {STYLE}')
    return ver, name


def make_query(seg):
    q = json.loads(_post('/audio_query', {'text': seg['text'], 'speaker': STYLE}))
    if seg.get('kana'):
        q['accent_phrases'] = json.loads(_post('/accent_phrases', {'text': seg['kana'], 'speaker': STYLE, 'is_kana': 'true'}))
    q['outputSamplingRate'] = SR
    q['outputStereo'] = False
    return q


def synth(q, speed):
    q = dict(q, speedScale=speed)
    raw = _post('/synthesis', {'speaker': STYLE}, q)
    with wave.open(io.BytesIO(raw)) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def layout(durs):
    """各文の長さ(秒) → シーンと文の開始・終了時刻"""
    t, scenes = 0.0, []
    for sc, ds in zip(SCENES, durs):
        start, segs = t, []
        t += LEAD
        for i, d in enumerate(ds):
            if i: t += GAP
            segs.append([t, t + d]); t += d
        t += TAIL
        scenes.append(dict(start=start, end=t, segs=segs))
    scenes[-1]['end'] += OUTRO
    return scenes, t + OUTRO


def narrate():
    queries = [[make_query(s) for s in sc['segs']] for sc in SCENES]
    speed = 1.0
    for _ in range(3):  # 目標尺に合うように話速を合わせる
        audio = [[synth(q, speed) for q in qs] for qs in queries]
        durs = [[len(a) / SR for a in aa] for aa in audio]
        scenes, total = layout(durs)
        speech = sum(map(sum, durs))
        want = min(max(speed * speech / (speech - (total - TARGET)), SPEED_RANGE[0]), SPEED_RANGE[1])
        print(f'  speed {speed:.3f} → 全体 {total:.2f}s')
        if abs(want - speed) < 0.004: break
        speed = round(want, 3)
    total = np.ceil(total * FPS) / FPS
    scenes[-1]['end'] = total
    track = np.zeros(int(round(total * SR)), dtype=np.float32)
    for sc, aa in zip(scenes, audio):
        for (s, _), a in zip(sc['segs'], aa):
            i = int(round(s * SR)); track[i:i + len(a)] += a[:len(track) - i]
    track *= 0.89 / np.abs(track).max()
    return scenes, float(total), speed, track


# ---------------------------------------------------------------- audio mix
def loudness(x):
    """統合ラウドネス (LUFS) を ffmpeg の ebur128 で測る"""
    p = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-f', 'f32le', '-ar', str(SR), '-ac', str(x.shape[1]), '-i', '-',
                        '-af', 'ebur128', '-f', 'null', '-'], input=x.astype('<f4').tobytes(), capture_output=True)
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', p.stderr.decode())[-1])


def smooth(x, sec):
    n = max(int(sec * SR), 1)
    return np.convolve(x, np.ones(n, dtype=np.float32) / n, mode='same')


def limiter(x, ceiling=0.89):
    """先読みつきの簡易リミッター (ステレオ共通ゲイン)"""
    peak = np.abs(x).max(axis=1)
    n = int(0.004 * SR)
    pad = np.pad(peak, n, mode='edge')
    win = np.lib.stride_tricks.sliding_window_view(pad, 2 * n + 1).max(axis=1)
    gain = np.minimum(1.0, ceiling / np.maximum(win, 1e-9))
    return x * smooth(gain.astype(np.float32), 0.003)[:, None]


def mix(voice, scenes, total):
    music = bgm.render(total)                                   # (N, 2)
    n = len(voice)
    music = music[:n]
    speaking = np.zeros(n, dtype=np.float32)
    for sc in scenes:
        for s, e in sc['segs']:
            speaking[int((s - 0.1) * SR):int((e + 0.1) * SR)] = 1
    speaking = smooth(smooth(speaking, 0.25), 0.25)
    lv, lm = loudness(voice[:, None]), loudness(music)
    # BGM は小さめ: 話している間はナレーションより約 20 LU 下、間では約 16 LU 下
    duck = 10 ** ((lv - 16 - 4 * speaking - lm) / 20)
    out = np.stack([voice, voice], axis=1) + music * duck[:, None]
    out *= 10 ** ((-15.5 - loudness(out)) / 20)                 # 仕上がり 約 -16 LUFS
    out = limiter(out)
    print(f'  loudness: voice {lv:.1f} / bgm {lm:.1f} → mix {loudness(out):.1f} LUFS, peak {20 * np.log10(np.abs(out).max()):.1f} dBFS')
    return out, music * duck[:, None]


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1]); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype('<i2').tobytes())


# ---------------------------------------------------------------- text outputs
def plain(s):
    return re.sub(r'\{\w:([^}]*)\}', r'\1', s)


def srt_time(t):
    ms = int(round(t * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def write_srt(path, scenes):
    rows, k = [], 1
    for sc, tl in zip(SCENES, scenes):
        for i, (s, e) in enumerate(tl['segs']):
            nxt = tl['segs'][i + 1][0] if i + 1 < len(tl['segs']) else tl['end']
            rows.append(f"{k}\n{srt_time(s)} --> {srt_time(min(e + 0.2, nxt))}\n{sc['segs'][i]['text']}\n")
            k += 1
    open(path, 'w', encoding='utf-8').write('\n'.join(rows))


DESCRIPTION = '''【タイトル案】
1. 10人じゃんけん、1回で決着する確率は？
2. 「じゃんけんで決めよう」←10人だと95%あいこなのだ
3. 10人じゃんけんは平均19回かかるのだ【確率】
4. 3分の2の10乗は間違い！10人じゃんけんの確率
5. 【ずんだもん解説】10人じゃんけんが終わらない理由

【概要欄】
10人でじゃんけんをして、1回で決着がつく確率は何%か、わかるのだ？
「3分の2の10乗で約1.7%」と答えたくなるけど、それは間違いなのだ。

■ 計算
・決着がつくのは、出た手がちょうど2種類のときだけ
・「グーとパーだけ」など1組ぶんの出し方: 2^10 = 1024通り
・全員同じ手(あいこ)の2通りを引いて、組は3つあるので (1024 − 2) × 3 = 3066通り
・全部の出し方: 3^10 = 59049通り
・決着する確率: 3066 ÷ 59049 ≒ 5.2%(約95%はあいこ)
・決着までの平均回数: 59049 ÷ 3066 ≒ 19回

■ なぜ (2/3)^10 ≒ 1.7% は間違い？
(2/3)^10 = 1024 ÷ 59049 は「全員がグーかパー」のように、3組のうち1組しか数えていないのだ。

■ クレジット
音声: VOICEVOX:ずんだもん
BGM: 自作(プログラムで生成)

#じゃんけん #確率 #数学 #ずんだもん #VOICEVOX #雑学
'''


# ---------------------------------------------------------------- main
def ensure_fonts():
    os.makedirs(FONTS, exist_ok=True)
    for name, css in FONT_URLS.items():
        path = os.path.join(FONTS, name)
        if os.path.exists(path): continue
        try:
            req = urllib.request.Request(css, headers={'User-Agent': 'curl/8'})  # 古い UA には TTF の URL が返る
            url = re.search(r'url\((https://[^)]+\.ttf)\)', urllib.request.urlopen(req, timeout=30).read().decode()).group(1)
            open(path, 'wb').write(urllib.request.urlopen(url, timeout=120).read())
            print('  font:', name)
        except Exception as e:
            print(f'  フォント {name} を取得できませんでした ({e})。システムのフォントで描画します。')


def main():
    os.makedirs(BUILD, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    ver, voice_name = check_engine()
    ensure_fonts()

    print('1/4 ナレーション合成')
    scenes, total, speed, voice = narrate()
    timeline = dict(fps=FPS, width=W, height=H, duration=total, credit='VOICEVOX:ずんだもん', scenes=[
        dict(id=sc['id'], start=round(tl['start'], 4), end=round(tl['end'], 4),
             segs=[[round(s, 4), round(e, 4)] for s, e in tl['segs']],
             sub=[dict(seg=i, text=t) for i, t in sc['sub']])
        for sc, tl in zip(SCENES, scenes)])
    tl_path = os.path.join(BUILD, 'timeline.json')
    json.dump(timeline, open(tl_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for sc in timeline['scenes']:
        print(f"  {sc['start']:6.2f}–{sc['end']:6.2f}  {sc['id']}")

    print('2/4 映像レンダリング')
    silent = os.path.join(BUILD, 'video.mp4')
    subprocess.run(['node', os.path.join(HERE, 'capture.js'), tl_path, silent], check=True)

    print('3/4 BGM 生成とミックス')
    mixed, music = mix(voice, scenes, total)
    write_wav(os.path.join(BUILD, 'narration.wav'), voice)
    write_wav(os.path.join(BUILD, 'bgm.wav'), music)
    write_wav(os.path.join(BUILD, 'mix.wav'), mixed)

    print('4/4 書き出し')
    final = os.path.join(OUT, 'janken10_shorts.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-i', os.path.join(BUILD, 'mix.wav'),
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', str(SR), '-movflags', '+faststart',
                    '-t', f'{total:.4f}', final], check=True)
    write_srt(os.path.join(OUT, 'subtitles_ja.srt'), scenes)
    open(os.path.join(OUT, 'description.txt'), 'w', encoding='utf-8').write(DESCRIPTION)
    print(f'done: {final}  ({total:.2f}s, 話速 {speed})')


if __name__ == '__main__':
    main()
