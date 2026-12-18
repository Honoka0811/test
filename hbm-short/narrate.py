# -*- coding: utf-8 -*-
"""ずんだもん(VOICEVOX)のナレーションを合成し、BGM(bgm.py)をダッキングしながらミックスする。
音声の長さからシーンの尺を決め、映像側(render.html)が読む timeline_<ep>.js を書き出す。
使い方: python3 narrate.py [process|stacking]
環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVM   0.vvm のパス(ずんだもんを含むモデル)
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ
"""
import os, sys, io, json, wave
import numpy as np
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SR = 48000
FPS = 30
STYLE = 3            # ずんだもん ノーマル
SPEED = 1.16
LEAD, GAP, TAIL = 0.30, 0.16, 0.45   # シーン頭の間 / 文間 / シーン末の間
END_CARD = 2.6                       # 最後のクレジット表示

# シーンごとの原稿。speech は読み上げ用(「|」は字幕の切り替え位置で、直前の読点のポーズに合わせる)、
# caps は画面字幕(「|」と同じ数+1 個)。
EPISODES = {
    # 製造プロセス全体
    'process': {
        'title': 'HBMのつくりかた', 'prefix': 'hbm_short', 'bgm': {},
        'scenes': [
            ('hook', [
                ('エーアイに欠かせないメモリ、エイチビーエム。', ['AIに欠かせないメモリ、\nHBM。']),
                ('どうやって作るか、知ってるのだ？', ['どうやって作るか、\n知ってるのだ？']),
            ]),
            ('what', [
                ('エイチビーエムは、ディーラムチップを縦に積み上げた、|超高速メモリなのだ。',
                 ['HBMは、DRAMチップを\n縦に積み上げた、', '超高速メモリなのだ。']),
            ]),
            ('tsv', [
                ('ステップいち。', ['ステップ1']),
                ('チップに細い穴をあけて、|銅を埋めるのだ。', ['チップに細い穴をあけて、', '銅を埋めるのだ。']),
                ('これが、ティーエスブイ。', ['これがTSV。']),
                ('電気の通り道なのだ。', ['電気の通り道なのだ。']),
            ]),
            ('thin', [
                ('ステップに。', ['ステップ2']),
                ('ウェハを、髪の毛より薄く削るのだ。', ['ウェハを、髪の毛より\n薄く削るのだ。']),
            ]),
            ('stack', [
                ('ステップさん。', ['ステップ3']),
                ('良品チップだけを選んで、|一枚ずつ積み上げるのだ。', ['良品チップだけを選んで、', '1枚ずつ積み上げるのだ。']),
            ]),
            ('mold', [
                ('ステップよん。', ['ステップ4']),
                ('すき間を樹脂で埋めて、|しっかり固めるのだ。', ['すき間を樹脂で埋めて、', 'しっかり固めるのだ。']),
            ]),
            ('pkg', [
                ('最後に、ジーピーユーのとなりに載せて、|完成なのだ！', ['最後に、GPUのとなりに\n載せて、', '完成なのだ！']),
            ]),
            ('yield', [
                ('いちだんでも接合に失敗すると、|全部ダメになりかねない。', ['1段でも接合に失敗すると、', '全部ダメになりかねない。']),
                ('だからエイチビーエムは、難しいのだ。', ['だからHBMは、\n難しいのだ。']),
            ]),
        ],
    },
    # 積み上げ(スタッキング)工程
    'stacking': {
        'title': 'HBMの積み上げ方', 'prefix': 'hbm_stacking', 'bgm': {'transpose': -2, 'variant': 1},
        'scenes': [
            ('hook', [
                ('エイチビーエムのチップは、どうやって積み上げるのだ？', ['HBMのチップは、\nどうやって積み上げるのだ？']),
            ]),
            ('wafer', [
                ('土台は、ベースダイが並んだウェハなのだ。', ['土台は、ベースダイが\n並んだウェハなのだ。']),
            ]),
            ('pick', [
                ('ステップいち。', ['ステップ1']),
                ('装置が、良品チップを一枚つかむのだ。', ['装置が、良品チップを\n1枚つかむのだ。']),
            ]),
            ('align', [
                ('ステップに。', ['ステップ2']),
                ('カメラで見ながら、位置をぴったり合わせるのだ。', ['カメラで見ながら、\n位置をぴったり合わせるのだ。']),
                ('許されるずれは、髪の毛の数十分の一なのだ。', ['許されるずれは、\n髪の毛の数十分の1なのだ。']),
            ]),
            ('bond', [
                ('ステップさん。', ['ステップ3']),
                ('熱で、はんだを溶かして、|くっつけるのだ。', ['熱で、はんだを溶かして、', 'くっつけるのだ。']),
            ]),
            ('repeat', [
                ('これを、はちだんからじゅうろくだん、くり返すのだ。', ['これを8〜16段、\nくり返すのだ。']),
            ]),
            ('methods', [
                ('くっつけ方は、主に二種類。', ['くっつけ方は、主に2種類。']),
                ('一枚ずつ押しつける方式と、', ['1枚ずつ押しつける方式と、']),
                ('まとめて加熱する方式なのだ。', ['まとめて加熱する方式なのだ。']),
            ]),
            ('hybrid', [
                ('次の世代に向けて、|銅どうしを直接貼り合わせる方式も、|開発中なのだ。',
                 ['次の世代に向けて、', '銅どうしを\n直接貼り合わせる方式も、', '開発中なのだ。']),
            ]),
            ('warp', [
                ('薄いチップは反りやすいから、|まっすぐ積むのが難しいのだ。', ['薄いチップは\n反りやすいから、', 'まっすぐ積むのが\n難しいのだ。']),
            ]),
        ],
    },
    # 2本を再構成した完全版。絵は両方のシーンを流用し、章立てとナレーションを組み直している(scenes_full.js)
    'full': {
        'title': 'HBMのつくりかた 完全版', 'prefix': 'hbm_full', 'bgm': {'transpose': 2}, 'end_card': 3.6,
        'scenes': [
            ('hook', [
                ('エーアイに欠かせないメモリ、エイチビーエム。', ['AIに欠かせないメモリ、\nHBM。']),
                ('どうやって作るか、知ってるのだ？', ['どうやって作るか、\n知ってるのだ？']),
            ]),
            ('what', [
                ('エイチビーエムは、ディーラムチップを縦に積み上げた、|超高速メモリなのだ。',
                 ['HBMは、DRAMチップを\n縦に積み上げた、', '超高速メモリなのだ。']),
            ]),
            ('roadmap', [
                ('作り方は、大きく、ごステップ。', ['作り方は、大きく5ステップ。']),
                ('回路をつくって、穴をあけて、|削って、積んで、固めるのだ。', ['回路をつくって、穴をあけて、', '削って、積んで、固めるのだ。']),
            ]),
            ('fab', [
                ('ステップいち。', ['ステップ1']),
                ('まずは、シリコンのウェハに、|ディーラムの回路をつくるのだ。', ['まずは、シリコンのウェハに、', 'DRAMの回路をつくるのだ。']),
                ('スイッチになるトランジスタと、|電気をためるキャパシタ。', ['スイッチになる\nトランジスタと、', '電気をためるキャパシタ。']),
                ('膜をつけて、模様を写して、削る。|これを何百工程もくり返すのだ。', ['膜をつけて、模様を写して、\n削る。', 'これを何百工程も\nくり返すのだ。']),
            ]),
            ('tsv', [
                ('ステップに。', ['ステップ2']),
                ('トランジスタやキャパシタができたら、|細い穴をあけて、|銅を埋めるのだ。', ['トランジスタやキャパシタが\nできたら、', '細い穴をあけて、', '銅を埋めるのだ。']),
                ('これが、ティーエスブイ。', ['これがTSV。']),
                ('電気の通り道なのだ。', ['電気の通り道なのだ。']),
                ('そのあと、上に配線を重ねるのだ。', ['そのあと、上に\n配線を重ねるのだ。']),
            ]),
            ('thin', [
                ('ステップさん。', ['ステップ3']),
                ('ウェハを、髪の毛より薄く削るのだ。', ['ウェハを、髪の毛より\n薄く削るのだ。']),
            ]),
            ('base', [
                ('ステップよんは、積み上げ。', ['ステップ4は、積み上げ。']),
                ('土台になるのが、ベースダイなのだ。', ['土台になるのが、\nベースダイなのだ。']),
                ('いちばん下で、ディーラムとジーピーユーをつなぐ、|まとめ役なのだ。', ['いちばん下で、\nDRAMとGPUをつなぐ、', 'まとめ役なのだ。']),
                ('ベースダイは、ディーラムとは別のウェハでつくるのだ。', ['ベースダイは、DRAMとは\n別のウェハでつくるのだ。']),
                ('最新世代では、ロジック半導体の工場で、つくることも増えているのだ。', ['最新世代では、\nロジック半導体の工場でつくる\nことも増えているのだ。']),
            ]),
            ('wafer', [
                ('ベースダイが並んだ、このベースウェハを、|切り分けずに土台にするのだ。', ['ベースダイが並んだ、\nこのベースウェハを、', '切り分けずに土台にするのだ。']),
            ]),
            ('pick', [
                ('検査に合格した良品チップだけを、|装置が一枚つかむのだ。', ['検査に合格した\n良品チップだけを、', '装置が1枚つかむのだ。']),
            ]),
            ('align', [
                ('カメラで見ながら、|位置をぴったり合わせるのだ。', ['カメラで見ながら、', '位置をぴったり合わせるのだ。']),
                ('許されるずれは、髪の毛の数十分の一なのだ。', ['許されるずれは、\n髪の毛の数十分の1なのだ。']),
            ]),
            ('bond', [
                ('重ねたら、|熱で、はんだを溶かして、|くっつけるのだ。', ['重ねたら、', '熱で、はんだを溶かして、', 'くっつけるのだ。']),
            ]),
            ('repeat', [
                ('これを、はちだんからじゅうろくだん、くり返すのだ。', ['これを8〜16段、\nくり返すのだ。']),
            ]),
            ('methods', [
                ('くっつけ方は、主に二種類。', ['くっつけ方は、主に2種類。']),
                ('一枚ずつ押しつける方式と、', ['1枚ずつ押しつける方式と、']),
                ('まとめて加熱する方式なのだ。', ['まとめて加熱する方式なのだ。']),
            ]),
            ('mold', [
                ('ステップご。', ['ステップ5']),
                ('すき間を樹脂で埋めて、|しっかり固めるのだ。', ['すき間を樹脂で埋めて、', 'しっかり固めるのだ。']),
            ]),
            ('pkg', [
                ('最後に、ジーピーユーのとなりに載せて、|完成なのだ！', ['最後に、GPUのとなりに\n載せて、', '完成なのだ！']),
            ]),
            ('yield', [
                ('いちだんでも接合に失敗すると、|全部ダメになりかねない。', ['1段でも接合に失敗すると、', '全部ダメになりかねない。']),
                ('段数が増えるほど、成功率は下がるのだ。', ['段数が増えるほど、\n成功率は下がるのだ。']),
            ]),
            ('warp', [
                ('しかも、薄いチップは反りやすいから、|まっすぐ積むのが難しいのだ。', ['しかも、薄いチップは\n反りやすいから、', 'まっすぐ積むのが\n難しいのだ。']),
            ]),
            ('hybrid', [
                ('次の世代に向けて、|銅どうしを直接貼り合わせる方式も、|開発中なのだ。',
                 ['次の世代に向けて、', '銅どうしを\n直接貼り合わせる方式も、', '開発中なのだ。']),
            ]),
        ],
    },
}

def make_synth():
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
    ort = Onnxruntime.load_once(filename=os.environ['VOICEVOX_ORT'])
    s = Synthesizer(ort, OpenJtalk(os.environ['VOICEVOX_DICT']))
    with VoiceModelFile.open(os.environ['VOICEVOX_VVM']) as m:
        s.load_voice_model(m)
    return s

def resample(x, sr):
    if sr == SR: return x
    n = int(len(x) * SR / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)

def speak(synth, speech):
    """1文を合成し、(波形, 字幕切り替え時刻のリスト) を返す。"""
    marks = [speech[:i].count('、') + speech[:i].count('。') for i, c in enumerate(speech) if c == '|']
    text = speech.replace('|', '')
    q = synth.create_audio_query(text, STYLE)
    q.speed_scale = SPEED
    q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.08
    # ポーズ(読点)の時刻をクエリのモーラ長から求める
    g = lambda o, k: o.get(k) if isinstance(o, dict) else getattr(o, k)
    t = q.pre_phoneme_length; pauses = []
    for ap in q.accent_phrases:
        for m in g(ap, 'moras'):
            t += ((g(m, 'consonant_length') or 0) + g(m, 'vowel_length')) / SPEED
        if g(ap, 'pause_mora') is not None:
            d = g(g(ap, 'pause_mora'), 'vowel_length') / SPEED
            pauses.append(t + d * 0.5); t += d
    wav = synth.synthesis(q, STYLE)
    with wave.open(io.BytesIO(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    x = resample(x, sr)
    cuts = []
    for k in marks:
        cuts.append(pauses[k - 1] if 0 < k <= len(pauses) else None)
    if any(c is None for c in cuts):   # ポーズが取れなければ文字数で按分
        parts = speech.split('|'); tot = sum(map(len, parts)); acc = 0; cuts = []
        for p in parts[:-1]:
            acc += len(p); cuts.append(len(x) / SR * acc / tot)
    print(f'  {len(x)/SR:4.2f}s  {q.kana}')
    return x, cuts

def main():
    ep = sys.argv[1] if len(sys.argv) > 1 else 'process'
    E = EPISODES[ep]; pre = os.path.join(OUT, E['prefix'])
    os.makedirs(OUT, exist_ok=True)
    synth = make_synth()
    clips = []; t = 0.0; scenes = []
    for sid, lines in E['scenes']:
        start = t; t += LEAD; out_lines = []
        for speech, caps in lines:
            x, cuts = speak(synth, speech)
            f = 300; x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
            dur = len(x) / SR
            bounds = [0.0] + cuts + [dur]
            assert len(caps) == len(bounds) - 1, (speech, caps)
            for i, c in enumerate(caps):
                out_lines.append({'start': round(t + bounds[i], 3), 'end': round(t + bounds[i + 1], 3), 'text': c})
            clips.append((t, x)); t += dur + GAP
        t += TAIL - GAP
        scenes.append({'id': sid, 'start': round(start, 3), 'end': round(t, 3), 'lines': out_lines})
    end_card = E.get('end_card', END_CARD)
    scenes.append({'id': 'end', 'start': round(t, 3), 'end': round(t + end_card, 3), 'lines': []})
    total = round(np.ceil((t + end_card) * FPS) / FPS, 3)
    scenes[-1]['end'] = total

    n = int(total * SR)
    voice = np.zeros(n, dtype=np.float32)
    for st, x in clips:
        s = int(st * SR); voice[s:s + len(x)] += x[:n - s]
    voice = voice / np.max(np.abs(voice)) * 0.9

    # BGM をダッキングしてミックス(ステレオ)
    music = bgm_mod.generate(total, **E['bgm'])[:n]
    h = SR // 20
    r = np.sqrt(np.mean(voice[:n // h * h].reshape(-1, h) ** 2, axis=1))
    e = np.zeros_like(r)
    for i, v in enumerate(r):
        e[i] = max(v, (e[i - 1] if i else 0.0) * 0.88)
    e = np.pad(np.repeat(e, h), (0, n - len(e) * h))
    sp = np.clip(e / 0.10, 0, 1)
    G_SILENT, G_SPEECH = 0.22, 0.075
    gain = G_SILENT - (G_SILENT - G_SPEECH) * sp
    k = SR // 8; gain = np.convolve(gain, np.ones(k) / k, mode='same')
    mix = music * gain[:, None] + voice[:, None]
    mix = mix / max(1.0, np.max(np.abs(mix)) / 0.97)

    bgm_mod.write_wav(pre + '_narration.wav', voice[:, None])
    bgm_mod.write_wav(pre + '_bgm.wav', music)
    bgm_mod.write_wav(pre + '_mix.wav', mix)

    tl = {'title': E['title'], 'fps': FPS, 'duration': total, 'scenes': scenes}
    with open(os.path.join(HERE, f'timeline_{ep}.js'), 'w', encoding='utf-8') as f:
        f.write('// narrate.py が生成(手で編集しない)\nwindow.TIMELINE = ' + json.dumps(tl, ensure_ascii=False) + ';\n')

    def ts(x):
        ms = int(round(x * 1000)); return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}'
    with open(pre + '_subtitles_ja.srt', 'w', encoding='utf-8') as f:
        i = 1
        for sc in scenes:
            for ln in sc['lines']:
                f.write(f"{i}\n{ts(ln['start'])} --> {ts(ln['end'])}\n{ln['text'].replace(chr(10), '')}\n\n"); i += 1
    print(f'total {total}s')
    for sc in scenes: print(f"  {sc['id']:6s} {sc['start']:6.2f} – {sc['end']:6.2f}")

if __name__ == '__main__':
    main()
