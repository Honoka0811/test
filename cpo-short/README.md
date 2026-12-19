# 光電融合とCPO 解説ショート動画（ずんだもん）

- `cpo_zundamon_short.mp4` … 完成動画（1080×1920 縦型, 約2分58秒, 30fps）
- `script.py` … 台本（字幕と読み）
- `tts.py` … VOICEVOX エンジン（localhost:50021）でナレーション生成
- `bgm.py` … オリジナルBGMを numpy で合成
- `render.py` … 斜視図（アイソメトリック）アニメーションを cairo で描画
- `lib.py` … 斜視図描画の共通ヘルパー
- `mix.py` … ナレーション配置 + BGM ダッキング

## 再生成
```sh
docker run -d -p 50021:50021 voicevox/voicevox_engine:cpu-latest
python3 tts.py build && python3 render.py build && python3 mix.py build
ffmpeg -i build/video_noaudio.mp4 -i build/mix.wav -c:v copy -af loudnorm=I=-15:TP=-1.5 -c:a aac -shortest out.mp4
```

クレジット: VOICEVOX:ずんだもん
