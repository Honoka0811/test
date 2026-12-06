"""深夜2時のチャイム: the one time table that both the sound and the picture follow.

All times in seconds; the film loops (the last frame hands over to the first).
"""
FPS = 30
SR = 48000
DUR = 15.6                       # 468 frames
NFRAMES = round(DUR * FPS)

# ---------------------------------------------------------------- opening, inside the door
CHIME1 = 0.10                    # first chime (ピンポーン)
SHADOW_SHIFT = (0.40, 0.80)      # the shadow in the light under the door slides sideways
PUSH_END = 1.30                  # the push-in reaches the peephole: corridor view from here
HOOK_TEXT = (0.0, 1.30)          # 深夜2時、チャイムが鳴った。

# ---------------------------------------------------------------- the corridor through the peephole
NOBODY_TEXT = (1.80, 3.30)       # のぞいた。だれもいない。
CHIME2 = 3.60                    # second chime while the corridor is visibly empty
FLINCH = (3.60, 3.667)           # the view jolts for two frames
HUMP_BOB = (3.60, 3.90)          # the black hump at the bottom rim bobs up (its arm reaching for the button)
PINPON_TEXT = (3.65, 4.15)       # ピンポーン (for muted viewers)
WHO_TEXT = (4.30, 5.60)          # ……じゃあ今、だれが押した？
CLICKS = (5.90, 7.20, 8.50, 9.80)          # light-outs on a strict 1.3 s grid (the 5th would be 11.1, zero at 12.4)
STANDING_TEXT = (7.20, 8.40)     # 奥に、なにか立ってる。 (on the click frame)
THREE_TEXT = (8.50, 9.70)        # あと、3つ。
TWO_TEXT = (9.80, None)          # あと、2つ。 stays until the face tears it away
HEAD_LIFT = (9.80, 10.50)        # the far figure's bowed head begins to lift (face stays under the hair)
QUIET = (9.85, 10.50)            # nothing may start, stop or change in sound or picture

# ---------------------------------------------------------------- the scare
HIT = 10.50                      # frame 315: the face slams up into the lens, the sound starts on this sample
LENS_FRAMES = 2                  # frames 315-316 inside the peephole
TEAR_FRAMES = 4                  # frames 317-320 tearing out of the circle
DIVE = (11.20, 11.50)            # into the mouth, to black
CUT = 11.50                      # frame 345: hard cut to the genkan, the scream stops dead

# ---------------------------------------------------------------- aftermath, back inside, and the loop
THUMP = 11.50                    # you land on the floor
RATTLE = (11.80, 12.80)          # the lever handle jerks (ガチャガチャガチャ)
LOCK_TEXT = (13.00, 14.60)       # ……カギ、かけたっけ。
STEP_AWAY = 14.20                # one soft step outside, moving away
PEEP_RELIGHT = 14.60             # the peephole lights up again (whatever covered it moved)
RISE = (12.80, DUR)              # the camera rights itself and creeps back to the opening framing

# lights: index 0 is just outside our door, 5 the farthest; CLICKS[i] turns off light 5 - i
LIGHT_Z = [1.2 + 3.2 * k for k in range(6)]


def lights_on(t):
    """List of six 0/1 values for the corridor lights at time t."""
    n_off = sum(1 for c in CLICKS if t >= c)
    return [1 if k < 6 - n_off else 0 for k in range(6)]


def frame_time(i):
    return i / FPS
