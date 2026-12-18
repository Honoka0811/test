# Build narration track + original procedural BGM with ducking; write audio.wav
import json, wave, numpy as np
SR = 48000
tl = json.load(open('timeline.json')); T = tl['total']; N = int(T * SR) + SR
def readwav(p):
    w = wave.open(p); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768; return x
voice = np.zeros(N, np.float32); duck = np.zeros(N, np.float32)
for sc in tl['scenes']:
    x = readwav(f"narr/{sc['key']}.wav"); i = int(sc['voice'] * SR)
    voice[i:i + len(x)] += x; duck[i:i + len(x)] = 1
# smooth ducking envelope (~0.25s)
k = int(.25 * SR); ker = np.ones(k) / k
duck = np.clip(np.convolve(np.pad(duck, (k, k), mode='edge'), ker, 'same')[k:-k] * 1.6, 0, 1)

t = np.arange(N) / SR
BPM = 96; beat = 60 / BPM; bar = 4 * beat
mid = lambda m: 440 * 2 ** ((m - 69) / 12)
prog = [[48, 55, 59, 62, 64], [45, 52, 55, 59, 60], [41, 48, 52, 55, 57], [43, 50, 55, 57, 62]]  # Cmaj9 Am9 Fmaj9 G6/9
bgm = np.zeros(N, np.float32)
def add(start, dur, f, amp, kind):
    a = int(start * SR); n = int(dur * SR)
    if a >= N: return
    n = min(n, N - a); tt = np.arange(n) / SR
    if kind == 'pad':
        env = np.minimum(1, tt / .6) * np.minimum(1, (dur - tt) / .8)
        sig = sum(np.sin(2 * np.pi * f * d * tt) for d in (1, 1.004, .996)) / 3 + .15 * np.sin(4 * np.pi * f * tt)
    elif kind == 'pluck':
        env = np.exp(-tt / .18) * np.minimum(1, tt / .004)
        sig = np.sin(2 * np.pi * f * tt) + .3 * np.sin(4 * np.pi * f * tt) * np.exp(-tt / .05)
    elif kind == 'bass':
        env = np.minimum(1, tt / .01) * np.exp(-tt / .5)
        sig = np.sin(2 * np.pi * f * tt) + .2 * np.sin(4 * np.pi * f * tt)
    elif kind == 'kick':
        env = np.exp(-tt / .12); sig = np.sin(2 * np.pi * (45 * tt + 60 * .03 * (1 - np.exp(-tt / .03))))
    elif kind == 'hat':
        rng = np.random.default_rng(int(start * 1000)); sig = np.diff(rng.standard_normal(n + 1)); env = np.exp(-tt / .03)
    bgm[a:a + n] += (amp * env * sig).astype(np.float32)
nbars = int(T / bar) + 2
for b in range(nbars):
    ch = prog[b % 4]; s0 = b * bar
    for m in ch[1:]: add(s0, bar + .6, mid(m + 12), .05, 'pad')
    add(s0, bar, mid(ch[0] - 12 + 12), .16, 'bass'); add(s0 + 2.5 * beat, bar, mid(ch[0]), .10, 'bass')
    if b >= 2:  # arpeggio
        seq = [ch[1], ch[2], ch[3], ch[4], ch[3], ch[2], ch[4] , ch[3]]
        for j, m in enumerate(seq): add(s0 + j * beat / 2, .6, mid(m + 24), .045, 'pluck')
    if b >= 4:
        for j in range(4): add(s0 + j * beat, .4, 0, .22, 'kick'); add(s0 + j * beat + beat / 2, .1, 0, .035, 'hat')
# simple echo on BGM
d = int(beat * .75 * SR); echo = np.zeros_like(bgm); echo[d:] = bgm[:-d] * .25; bgm += echo
# fades
fi = np.minimum(1, t / 1.5); fo = np.clip((T - t) / 3.0, 0, 1)
bgm *= fi * fo
bgm = bgm / np.abs(bgm).max() * 0.28 * (1 - .62 * duck)
mixv = voice * 0.95 + bgm
mixv = np.tanh(mixv * 1.1) / np.tanh(1.1)
mixv = mixv[:int(T * SR)]
w = wave.open('audio.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((np.clip(mixv, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
print('audio sec', len(mixv) / SR)
