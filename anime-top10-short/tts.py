"""Synthesize narration with VOICEVOX (speaker: ずんだもん ノーマル, id=3).
Writes build/voice/<id>.wav and build/voice/timing.json (chunk boundaries in seconds)."""
import json, urllib.request, urllib.parse, os, re, wave
BASE = "http://127.0.0.1:50021"; SPK = 3; SPEED = 1.18
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def post(path, params, body=None):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, data=(json.dumps(body).encode() if body is not None else b""),
                                 headers={"Content-Type": "application/json"}, method="POST")
    return opener.open(req, timeout=300).read()
os.makedirs("build/voice", exist_ok=True)
scenes = json.load(open("scenes.json"))
timing = {}
for s in scenes:
    chunks = s["tts"].split("|")
    q = json.loads(post("/audio_query", {"text": "".join(chunks), "speaker": SPK}))
    q.update(speedScale=SPEED, intonationScale=1.25, pitchScale=0.0, volumeScale=1.0,
             prePhonemeLength=0.05, postPhonemeLength=0.05, outputSamplingRate=48000, outputStereo=False)
    wav = post("/synthesis", {"speaker": SPK}, q)
    p = f"build/voice/{s['id']}.wav"
    open(p, "wb").write(wav)
    w = wave.open(p); dur = w.getnframes() / w.getframerate()
    # time at the middle of each pause
    t = q["prePhonemeLength"]; pauses = []
    for ap in q["accent_phrases"]:
        for m in ap["moras"]:
            t += ((m.get("consonant_length") or 0) + m["vowel_length"]) / SPEED
        pm = ap.get("pause_mora")
        if pm:
            pl = pm["vowel_length"] / SPEED
            pauses.append(t + pl / 2); t += pl
    need = [len(re.findall(r"[、。!?!?]", c)) for c in chunks]
    assert sum(need) - 1 == len(pauses), (s["id"], need, len(pauses), q["kana"])
    bounds = [0.0]; k = 0
    for n in need[:-1]:
        k += n; bounds.append(round(pauses[k - 1], 3))
    bounds.append(round(dur, 3))
    timing[s["id"]] = {"dur": round(dur, 3), "bounds": bounds}
    print(s["id"], round(dur, 2), bounds)
json.dump(timing, open("build/voice/timing.json", "w"), indent=1)
