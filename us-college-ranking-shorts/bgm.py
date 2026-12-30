"""オリジナルBGMと効果音をMIDIで作り、FluidSynth(FluidR3_GM)でWAVにする。

  python bgm.py   # assets/audio/bgm.wav, sfx_rank.wav, sfx_first.wav

曲は自作なので利用にクレジットは不要。
"""
import os
import subprocess

import mido

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "assets", "audio")
SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
TPB = 480
BPM = 108

CH = {  # コード: (ベース音, エレピのボイシング)
    "F": (41, [53, 57, 60, 64]), "G": (43, [55, 59, 62, 67]), "Em": (40, [52, 55, 59, 62]),
    "Am": (45, [57, 60, 64, 67]), "C": (36, [52, 55, 60, 64]), "Dm": (38, [50, 53, 57, 60]),
}
SEC_A = ["F", "G", "Em", "Am", "F", "G", "C", "C"]
SEC_B = ["Am", "F", "C", "G", "Dm", "G", "C", "G"]
# メロディ: 小節ごとの (拍, 音高, 長さ[拍])
MEL_A = [
    [(1, 69, 1), (2.5, 72, .5), (3, 69, 1), (4, 67, 1)],
    [(1, 67, 1.5), (2.5, 71, .5), (3, 74, 2)],
    [(1, 76, 1), (2, 74, .5), (2.5, 71, 1), (3.5, 67, 1.5)],
    [(1, 69, 1.5), (2.5, 72, .5), (3, 76, 2)],
    [(1, 69, 1), (2, 72, 1), (3, 77, 1), (4, 76, 1)],
    [(1, 74, 1.5), (2.5, 71, .5), (3, 67, 1), (4, 71, 1)],
    [(1, 72, 2), (3, 76, 1), (4, 79, 1)],
    [(1, 76, 1), (2, 72, 2)],
]
MEL_B = [
    [(1, 72, 1), (2, 76, 1), (3, 69, 2)],
    [(1, 69, 1), (2, 72, 1), (3, 77, 2)],
    [(1, 76, 1.5), (2.5, 74, .5), (3, 72, 1), (4, 67, 1)],
    [(1, 71, 1), (2, 74, 1), (3, 79, 2)],
    [(1, 77, 1), (2, 74, 1), (3, 69, 2)],
    [(1, 67, 1), (2, 71, 1), (3, 74, 1), (4, 71, 1)],
    [(1, 72, 1), (2, 76, 1), (3, 79, 2)],
    [(1, 74, 2), (3, 67, 2)],
]


class Track:
    def __init__(self, channel, program=None, volume=100):
        self.ch, self.ev = channel, []
        if program is not None:
            self.ev.append((0, mido.Message("program_change", channel=channel, program=program)))
        self.ev.append((0, mido.Message("control_change", channel=channel, control=7, value=volume)))

    def note(self, beat, pitch, dur, vel):
        t0, t1 = int(beat * TPB), int((beat + dur) * TPB) - 10
        self.ev.append((t0, mido.Message("note_on", channel=self.ch, note=pitch, velocity=vel)))
        self.ev.append((t1, mido.Message("note_off", channel=self.ch, note=pitch, velocity=0)))

    def build(self):
        tr, last = mido.MidiTrack(), 0
        for t, msg in sorted(self.ev, key=lambda e: (e[0], e[1].type != "note_off")):
            tr.append(msg.copy(time=t - last))
            last = t
        return tr


def save(tracks, path, bpm=BPM):
    mid = mido.MidiFile(ticks_per_beat=TPB)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    mid.tracks.append(meta)
    for t in tracks:
        mid.tracks.append(t.build())
    mid.save(path)


def render(mid_path, wav_path, gain=0.7):
    subprocess.run(["fluidsynth", "-ni", "-g", str(gain), "-r", "48000", "-F", wav_path, SF2, mid_path],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def make_bgm(n_loops=3):
    ep, bass, mar, mel, drums = (Track(0, 4, 92), Track(1, 33, 100), Track(2, 12, 78), Track(3, 11, 84),
                                 Track(9, None, 96))
    form = ["A", "A2", "B", "A2"]
    bar = 0
    for loop in range(n_loops):
        for sec in form:
            chords = SEC_B if sec == "B" else SEC_A
            melody = MEL_B if sec == "B" else (MEL_A if sec == "A2" else None)
            for i, name in enumerate(chords):
                b0 = bar * 4
                root, voic = CH[name]
                for beat, dur, vel in ((0, 1.5, 58), (1.5, 1.5, 48), (3, 1, 46)):  # エレピ
                    for p in voic:
                        ep.note(b0 + beat, p, dur, vel)
                for beat, p, dur in ((0, root, 1.0), (1.5, root, .5), (2, root + 7, 1.0), (3.5, root, .5)):
                    bass.note(b0 + beat, p, dur, 84)
                tones = [p + 12 for p in voic]  # マリンバのアルペジオ
                for k, idx in enumerate([0, 2, 1, 2, 3, 2, 1, 2]):
                    mar.note(b0 + k * .5, tones[idx], .45, 56 if k % 2 == 0 else 42)
                if melody:
                    for beat, p, dur in melody[i]:
                        mel.note(b0 + beat - 1, p, dur, 60)
                for k in range(8):  # ドラム
                    drums.note(b0 + k * .5, 42, .2, 46 if k % 2 == 0 else 30)
                drums.note(b0, 36, .3, 84)
                drums.note(b0 + 2, 36, .3, 76)
                if i % 2 == 1:
                    drums.note(b0 + 2.5, 36, .3, 60)
                drums.note(b0 + 1, 37, .2, 58)
                drums.note(b0 + 3, 37, .2, 62)
                if sec == "B":
                    drums.note(b0 + 1, 39, .2, 40)
                    drums.note(b0 + 3, 39, .2, 44)
                if i == 7:  # セクション終わりのフィル
                    for k, v in enumerate((44, 52, 60, 70)):
                        drums.note(b0 + 3 + k * .25, 38, .2, v)
                if i == 0 and bar > 0:
                    drums.note(b0, 49, 1.5, 52)
                bar += 1
    # 終止
    b0 = bar * 4
    for p in CH["C"][1]:
        ep.note(b0, p, 4, 58)
    bass.note(b0, 36, 4, 84)
    mel.note(b0, 72, 4, 60)
    drums.note(b0, 49, 2, 56)
    drums.note(b0, 36, .3, 84)
    save([ep, bass, mar, mel, drums], os.path.join(OUT, "bgm.mid"))
    render(os.path.join(OUT, "bgm.mid"), os.path.join(OUT, "bgm.wav"))
    return (bar + 1) * 4 * 60 / BPM


def make_sfx():
    g = Track(0, 9, 110)  # グロッケン: 順位発表のきらめき
    for k, p in enumerate((79, 84, 88, 91)):
        g.note(k * .25, p, 1.2, 84)
    save([g], os.path.join(OUT, "sfx_rank.mid"), bpm=150)
    render(os.path.join(OUT, "sfx_rank.mid"), os.path.join(OUT, "sfx_rank.wav"))

    br, gl, dr = Track(0, 61, 105), Track(1, 9, 110), Track(9, None, 100)  # 1位のファンファーレ
    for beat, notes, dur in ((0, (60, 64, 67), .5), (.5, (60, 64, 67), .5), (1, (64, 67, 72), .5),
                             (1.5, (67, 72, 76), 2.5)):
        for p in notes:
            br.note(beat, p, dur, 92)
    for k, p in enumerate((84, 88, 91, 96)):
        gl.note(1.5 + k * .25, p, 1.5, 80)
    dr.note(1.5, 49, 2.5, 82)
    dr.note(1.5, 36, .4, 90)
    save([br, gl, dr], os.path.join(OUT, "sfx_first.mid"), bpm=132)
    render(os.path.join(OUT, "sfx_first.mid"), os.path.join(OUT, "sfx_first.wav"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    print("bgm length: %.1fs" % make_bgm())
    make_sfx()
    for f in ("bgm.wav", "sfx_rank.wav", "sfx_first.wav"):
        print(f, os.path.getsize(os.path.join(OUT, f)))
