// 映像(render.html)と音声(audio.py)が共有するタイムライン。
// 最初の波かっこから最後の波かっこまでは純粋な JSON(audio.py がそのまま読み込む)。
// call = シーン開始からの秒数と読み上げ文、line = 発表の瞬間からの秒数と読み上げ文。
const TIMELINE = {
  "fps": 30,
  "bpm": 140,
  "title": ["絶対に", "勝てない", "誘惑", "ランキング", "TOP5"],
  "scenes": [
    { "id": "intro", "bars": 2, "voice": [[0.12, "絶対に勝てない誘惑ランキングなのだ!"]] },
    { "id": "rank", "rank": 5, "bars": 4, "revealBars": 1 },
    { "id": "rank", "rank": 4, "bars": 4, "revealBars": 1 },
    { "id": "rank", "rank": 3, "bars": 4, "revealBars": 1 },
    { "id": "rank", "rank": 2, "bars": 4, "revealBars": 1 },
    { "id": "rank", "rank": 1, "bars": 6, "revealBars": 2 },
    { "id": "outro", "bars": 3, "voice": [[0.15, "みんなの勝てない誘惑も、教えてほしいのだ!"]] }
  ],
  "items": {
    "5": {
      "prefix": "「本日限り」の", "name": "セール", "comment": "買わなければ0円なのに…",
      "gauge": 88, "colors": ["#FF4D8D", "#FF86B3", "#FFE14D"],
      "call": [[0.1, "第5位!"]], "line": [0.22, "本日限りのセール!買わなければ、ゼロ円なのだ。"]
    },
    "4": {
      "prefix": "深夜の", "name": "ラーメン", "comment": "夜中だと2倍うまい(体感)",
      "gauge": 93, "colors": ["#FF7A1A", "#FFA94D", "#FFF06B"],
      "call": [[0.1, "第4位!"]], "line": [0.22, "深夜のラーメン!夜中だと、二倍うまいのだ。"]
    },
    "3": {
      "prefix": "寝る前の", "name": "スマホ", "comment": "「あと1本だけ」が1時間",
      "gauge": 96, "colors": ["#6C4DFF", "#9B86FF", "#5CF2FF"],
      "call": [[0.1, "第3位!"]], "line": [0.22, "寝る前のスマホ!あと一本が、一時間なのだ。"]
    },
    "2": {
      "prefix": "冬の", "name": "こたつ", "comment": "入ったら最後、出られない",
      "gauge": 99, "colors": ["#12B886", "#5FDDB5", "#FFE14D"],
      "call": [[0.1, "第2位!"]], "line": [0.22, "冬のこたつ!入ったら、二度と出られないのだ。"]
    },
    "1": {
      "prefix": "朝の", "name": "二度寝", "comment": "「あと5分」で勝てた人類はいない",
      "gauge": 100, "colors": ["#FFB300", "#FFD84D", "#FF4D6D"],
      "call": [[0.1, "そして"], [1.0, "第1位は!"]], "line": [0.22, "朝の二度寝!あと五分で勝てた人類は、いないのだ!"]
    }
  }
};
