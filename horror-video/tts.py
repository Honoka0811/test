import json, time, urllib.request, urllib.parse, sys
lines = json.load(open("script.json"))
for i, t in enumerate(lines):
    q = urllib.parse.urlencode({"text": t, "speaker": 2})
    r = json.load(urllib.request.urlopen("https://api.tts.quest/v3/voicevox/synthesis?" + q, timeout=30))
    if not r.get("success"): print(i, r); sys.exit(1)
    for _ in range(60):
        st = json.load(urllib.request.urlopen(r["audioStatusUrl"], timeout=30))
        if st.get("isAudioReady"): break
        time.sleep(1.5)
    urllib.request.urlretrieve(r["wavDownloadUrl"], f"audio/{i}.wav")
    print(i, r["speakerName"], "ok")
    time.sleep(1)
