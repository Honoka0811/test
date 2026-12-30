"""VOICEVOX(四国めたん・ノーマル)でナレーションを合成し、字幕タイミングを作る。

  python tts.py check   # 読み(カナ)だけ表示して誤読を確認
  python tts.py         # 合成して build/<video>/narration.json と wav を出力

事前に VOICEVOX エンジンを 127.0.0.1:50021 で起動しておく。
"""
import io
import json
import os
import re
import sys
import wave

import requests

import content

ROOT = os.path.dirname(os.path.abspath(__file__))
ENGINE = "http://127.0.0.1:50021"
SPEAKER = 2  # 四国めたん(ノーマル)
SPEED = float(os.environ.get("VV_SPEED", "1.22"))
S = requests.Session()
S.trust_env = False  # ローカルのエンジンにはプロキシを通さない
DELIMS = "、。!?"

# 誤読・不自然な区切りを直すユーザー辞書: (表記, 読み, アクセント核の位置)
USER_DICT = [
    ("ハーバード", "ハーバード", 3), ("ノースウェスタン", "ノースウェスタン", 4),
    ("ウェルズリー", "ウェルズリー", 3), ("ボウディン", "ボウディン", 1), ("カルテック", "カルテック", 3),
    ("ハーヴェイマッド", "ハーベイマッド", 5), ("リベラルアーツ", "リベラルアーツ", 5),
    ("ピチャイ", "ピチャイ", 1), ("特化", "トッカ", 0), ("日本", "ニホン", 2),
    ("MIT", "エムアイティー", 5), ("SQL", "エスキューエル", 5), ("KKR", "ケーケーアール", 5),
    ("USニューズ", "ユーエスニューズ", 5),
]


def reading(line):
    """読み上げ用テキスト。かぎ括弧と中黒は余計なポーズになるので外す。"""
    return re.sub(r"[「」『』・]", "", line["y"])


def register_dict():
    cur = S.get(f"{ENGINE}/user_dict", timeout=30).json()
    for uuid in cur:
        S.delete(f"{ENGINE}/user_dict_word/{uuid}", timeout=30)
    for surface, pron, accent in USER_DICT:
        r = S.post(f"{ENGINE}/user_dict_word", timeout=30, params=dict(
            surface=surface, pronunciation=pron, accent_type=accent, word_type="PROPER_NOUN", priority=10))
        r.raise_for_status()


def split_keep(text):
    """句読点で区切り、区切り文字は前の断片に付ける。"""
    parts, cur = [], ""
    for ch in text:
        cur += ch
        if ch in DELIMS:
            parts.append(cur)
            cur = ""
    if cur:
        parts.append(cur)
    return parts


def query(text):
    r = S.post(f"{ENGINE}/audio_query", params={"text": text, "speaker": SPEAKER}, timeout=60)
    r.raise_for_status()
    q = r.json()
    q.update(speedScale=SPEED, intonationScale=1.15, prePhonemeLength=0.04, postPhonemeLength=0.06,
             outputSamplingRate=48000, outputStereo=False, volumeScale=1.0)
    if "pauseLengthScale" in q:
        q["pauseLengthScale"] = 0.75
    return q


def segment_ends(q):
    """読点などのポーズ位置(速度1.0基準の秒)と全体長を返す。"""
    t = q["prePhonemeLength"] * q["speedScale"]
    ends = []
    for ap in q["accent_phrases"]:
        for m in ap["moras"]:
            t += (m.get("consonant_length") or 0) + (m.get("vowel_length") or 0)
        pm = ap.get("pause_mora")
        if pm:
            ends.append(t)
            t += (pm.get("vowel_length") or 0) * q.get("pauseLengthScale", 1.0)
    t += q["postPhonemeLength"] * q["speedScale"]
    return ends, t


def subtitle_chunks(line, q, dur):
    """字幕の断片 [(text, start, end)] を作る。ポーズ数が合えば実測、合わなければ文字数で按分。"""
    tp, yp = split_keep(line["t"]), split_keep(reading(line))
    ends, total = segment_ends(q)
    if len(tp) == len(yp) and len(ends) == len(yp) - 1:
        bounds = [e / total * dur for e in ends] + [dur]
    else:
        tp = split_keep(line["t"])
        n = sum(len(p) for p in tp)
        acc, bounds = 0, []
        for p in tp:
            acc += len(p)
            bounds.append(dur * acc / n)
    # 短い断片は前後とまとめる(最大 26 文字)
    merged = []
    for text, end in zip(tp, bounds):
        if merged and len(merged[-1][0]) + len(text) <= 26 and (len(merged[-1][0]) < 9 or len(text) < 9):
            merged[-1] = (merged[-1][0] + text, end)
        else:
            merged.append((text, end))
    out, start = [], 0.0
    for text, end in merged:
        out.append(dict(text=text.rstrip("、。"), start=round(start, 3), end=round(end, 3)))
        start = end
    return out


def kana(q):
    return " / ".join("".join(m["text"] for m in ap["moras"]) + f"[{ap['accent']}]" + ("、" if ap.get("pause_mora") else "")
                      for ap in q["accent_phrases"])


def segments(video):
    yield "intro", None, video["intro"]
    for s in video["schools"]:
        yield s["key"], s, s["lines"]
    yield "outro", None, video["outro"]


def main():
    check = len(sys.argv) > 1 and sys.argv[1] == "check"
    register_dict()
    for video in content.VIDEOS:
        out_dir = os.path.join(ROOT, "build", video["id"])
        os.makedirs(os.path.join(out_dir, "audio"), exist_ok=True)
        result, total = [], 0.0
        for seg, school, lines in segments(video):
            for i, line in enumerate(lines):
                q = query(reading(line))
                if check:
                    print(f"[{video['id']}:{seg}:{i}] {line['t']}\n    {kana(q)}")
                    continue
                r = S.post(f"{ENGINE}/synthesis", params={"speaker": SPEAKER}, json=q, timeout=300)
                r.raise_for_status()
                path = os.path.join(out_dir, "audio", f"{seg}_{i}.wav")
                with open(path, "wb") as f:
                    f.write(r.content)
                with wave.open(io.BytesIO(r.content)) as w:
                    dur = w.getnframes() / w.getframerate()
                total += dur
                result.append(dict(seg=seg, idx=i, wav=os.path.relpath(path, ROOT), dur=round(dur, 3),
                                   chunks=subtitle_chunks(line, q, dur)))
        if not check:
            json.dump(result, open(os.path.join(out_dir, "narration.json"), "w"), ensure_ascii=False, indent=1)
            print(video["id"], "lines:", len(result), "speech total: %.1fs" % total)


if __name__ == "__main__":
    main()
