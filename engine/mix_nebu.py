import math
"""Soundtrack for The Richest King Eats Grass (Nebuchadnezzar).
python3 mix_nebu.py <project dir>  ->  mix.wav, music_sfx_only.wav, mix_raw.wav
"""
import os, sys, json, re, subprocess
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt

PROJ = sys.argv[1]
SR = 48000
rng = np.random.default_rng(11)
lines = json.load(open(os.path.join(PROJ, 'voice', 'vo_timing.json')))
segs = json.load(open(os.path.join(PROJ, 'voice', 'vo_words.json')))
WORDS = [(w['start'], w['end'], re.sub(r'[^a-z0-9]', '', w['word'].lower())) for s in segs for w in s['words']]
S = {l['id']: (l['start'], l['end']) for l in lines}
TOTAL = round(lines[-1]['end'] + 1.0, 2)
N = int(TOTAL * SR)

def wt(word, after=0.0, default=None, end=False):
    for a, b, w in WORDS:
        if a >= after - 0.05 and w.startswith(word): return b if end else a
    return default if default is not None else after

vo, sr = sf.read(os.path.join(PROJ, 'voice', 'vo.wav'), always_2d=True); vo = vo.mean(1)
if sr != SR:
    import scipy.signal as ss; vo = ss.resample_poly(vo, SR, sr)
VO = np.zeros(N); VO[:min(N, len(vo))] = vo[:N]

# ------------------------------------------------------------------ dsp helpers
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)
def T(s): return np.arange(int(s * SR)) / SR
def noise(s): return rng.standard_normal(int(s * SR))
def env(n, a, d): t = np.arange(n) / SR; return (1 - np.exp(-t / max(a, 1e-4))) * np.exp(-t / d)
def add(buf, t0, x, g=1.0):
    i = int(t0 * SR)
    if i < 0: x = x[-i:]; i = 0
    j = min(len(buf), i + len(x))
    if i < len(buf): buf[i:j] += g * x[:j - i]
def mf(m): return 440 * 2 ** ((m - 69) / 12)

# ------------------------------------------------------------------ instruments
def pizz(m, d=0.28):
    t = T(d); f = mf(m); x = sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 7))
    return lp(x * np.exp(-t * 14) * np.minimum(1, t / 0.003), 3200) * 0.5
def marimba(m, d=0.6):
    t = T(d); f = mf(m)
    return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t * 18) + 0.12 * np.sin(2 * np.pi * f * 9.9 * t) * np.exp(-t * 30)) * np.exp(-t * 6) * 0.45
def bass(m, d=0.45):
    t = T(d); f = mf(m)
    return lp((np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 3.5) * np.minimum(1, t / 0.005), 600) * 0.8
def organ(ms, d):
    t = T(d); x = np.zeros_like(t)
    for m in ms:
        f = mf(m)
        for h, a in [(1, 1), (2, .5), (4, .25), (0.5, .4)]: x += a * np.sin(2 * np.pi * f * h * t)
    trem = 1 + 0.06 * np.sin(2 * np.pi * 5.5 * t)
    return lp(x * trem * np.minimum(1, t / 0.35) * np.minimum(1, (d - t) / 0.4), 2500) / (len(ms) * 2.2)
def kick(g=1.0):
    n = int(0.35 * SR); t = np.arange(n) / SR; f = 110 * np.exp(-t * 30) + 48
    return g * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.14)
def hat(g=1.0):
    n = int(0.06 * SR); return g * hp(noise(0.06), 7000) * env(n, 0.0005, 0.018) * 0.5
def clap(g=1.0):
    n = int(0.25 * SR); x = bp(noise(0.25), 900, 4500)
    e = sum(env(n, 0.0008, 0.012 if k < 2 else 0.08) * (np.arange(n) >= int(k * 0.011 * SR)) for k in range(3))
    return g * x * e * 0.7
def tom(m=40, g=1.0):
    n = int(0.6 * SR); t = np.arange(n) / SR; f = mf(m) * (1 + 0.5 * np.exp(-t * 25))
    return g * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.22)
def stab(ms, g=1.0):
    x = sum(pizz(m, 0.5) for m in ms) + sum(marimba(m + 12, 0.5) for m in ms) * 0.6
    return g * (x + 0.8 * np.pad(kick(1.2), (0, max(0, len(x) - len(kick())))) [:len(x)])

# ------------------------------------------------------------------ SFX
def gulp(g=1.0):
    n = int(0.3 * SR); t = np.arange(n) / SR; f = 340 * np.exp(-t * 10) + 80
    return g * (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.3) + 0.2 * lp(noise(0.3), 400) * env(n, 0.01, 0.1)) * 0.9
def boing(g=1.0, f0=180, d=0.7):
    t = T(d); f = f0 * (1 + 0.6 * np.exp(-t * 4) * np.sin(2 * np.pi * 9 * t))
    return g * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2) * 0.7
def scratch(g=1.0):
    t = T(0.45); f = 300 + 900 * np.abs(np.sin(2 * np.pi * 3.3 * t))
    return g * bp(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.5 + noise(0.45) * 0.4, 400, 5000) * np.sin(np.pi * t / 0.45) * 0.8
def rip(d=0.55):
    n = int(d * SR); t = np.linspace(0, 1, n); c = (rng.random(n) < 0.004).astype(float); c = np.convolve(c, np.hanning(240), 'same')
    return (bp(noise(d), 800, 9000) * 0.7 * (0.5 + 0.5 * np.sin(t * 90 * np.pi) ** 2) + c * 0.9) * np.minimum(1, t * 12) * np.exp(-t * 2.6)
def whoosh(d=0.6):
    n = int(d * SR); t = np.linspace(0, 1, n)
    return (bp(noise(d), 300, 1800) * (1 - t) + bp(noise(d), 1200, 6000) * t) * np.sin(np.pi * t) ** 1.5 * 0.8
def sizzle(d=0.9):
    n = int(d * SR); x = hp(noise(d), 3000) * (0.6 + 0.4 * (rng.random(n) < 0.02)); return x * env(n, 0.01, 0.35) * 0.6
def slurp(g=1.0):
    t = T(0.45); f = 500 + 700 * t / 0.45
    return g * bp(noise(0.45), 600, 2400) * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(f) / SR / 40)) * np.sin(np.pi * t / 0.45) * 0.8
def sparkle(d=1.2):
    t = T(d); x = sum(np.sin(2 * np.pi * f * t + rng.random() * 6) * (0.5 + 0.5 * np.sin(2 * np.pi * (3 + rng.random() * 5) * t)) for f in [1568, 2093, 2637, 3136, 4186])
    return x * np.exp(-t * 2.5) * np.minimum(1, t / 0.02) * 0.07
def ding():
    t = T(1.5); return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * 2.2) for f in [1046.5, 2093, 3136]) * 0.18
def ticks(d, rate):
    x = np.zeros(int(d * SR)); k = 0.0
    while k < d - 0.02:
        add(x, k, bp(noise(0.03), 1500, 6000) * env(int(0.03 * SR), 0.0005, 0.006) * 0.9); k += 1 / rate; rate = min(26, rate * 1.07)
    return x
def pop(g=1.0):
    t = T(0.14); return g * np.sin(2 * np.pi * (900 - 3000 * t) * t) * np.exp(-t * 35) * 0.8
def creak(d=0.8):
    t = T(d); f = 90 + 40 * np.sin(2 * np.pi * 1.3 * t)
    return bp(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * (rng.random(len(t)) < 0.5), 300, 2500) * np.sin(np.pi * t / d) * 0.35
def snore(d=1.3):
    t = T(d); a = np.sin(np.pi * np.clip(t / (d * 0.6), 0, 1)) ** 2
    return lp(noise(d) * (0.6 + 0.4 * np.sin(2 * np.pi * 28 * t)), 500) * a * 1.6
def fall_whistle(d=1.0):
    t = T(d); f = 1400 * np.exp(-t * 1.4) + 300
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t / 0.05) * np.minimum(1, (d - t) / 0.05) * 0.25
def thud():
    n = int(0.5 * SR); t = np.arange(n) / SR; f = 70 * np.exp(-t * 8) + 40
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.15) + 0.3 * lp(noise(0.5), 300) * env(n, 0.001, 0.05)) * 1.2
def choir(d=1.8):
    t = T(d); x = sum(np.sin(2 * np.pi * mf(m) * t * (1 + 0.003 * np.sin(2 * np.pi * 5 * t))) for m in [72, 76, 79, 84])
    return lp(x, 3000) * np.minimum(1, t / 0.3) * np.minimum(1, (d - t) / 0.5) * 0.08
def tsk():
    n = int(0.08 * SR); return hp(noise(0.08), 2500) * env(n, 0.0005, 0.012) * 0.9
def dark_hit():
    n = int(1.6 * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 41 * t) * env(n, 0.003, 0.6) + 0.5 * lp(noise(1.6), 600) * env(n, 0.001, 0.15) + 0.25 * np.sin(2 * np.pi * 58 * t) * env(n, 0.01, 0.8)) * 1.3
def riser(d):
    t = T(d); f = 200 * 2 ** (3 * t / d)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + hp(noise(d), 2000) * 0.25) * (t / d) ** 2
def baby_cry(d=0.7):
    t = T(d); f = 420 * (1 + 0.25 * np.sin(np.pi * t / d)) * (1 + 0.04 * np.sin(2 * np.pi * 7 * t))
    x = sum(np.sin(2 * np.pi * np.cumsum(f * k) / SR) / k for k in range(1, 5))
    return bp(x, 300, 3500) * np.sin(np.pi * t / d) ** 0.6 * 0.25

def throb():
    n = int(0.28 * SR); t = np.arange(n) / SR; f = 70 * np.exp(-t * 6) + 45
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.004, 0.12) + 0.15 * np.sin(2 * np.pi * 180 * t) * env(n, 0.002, 0.05)) * 1.2
def axe():
    n = int(0.6 * SR); t = np.arange(n) / SR
    return (lp(noise(0.6), 1200) * env(n, 0.0005, 0.05) * 1.2 + np.sin(2 * np.pi * 95 * t) * env(n, 0.001, 0.12) + hp(noise(0.6), 3000) * env(n, 0.0003, 0.02) * 0.8)
def clang_armor():
    n = int(0.8 * SR); t = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * (6 + k * 2)) for k, f in enumerate([880, 1310, 2140, 3020])) * 0.18 + hp(noise(0.8), 2500) * env(n, 0.0004, 0.03) * 0.5
def brass():
    t = T(0.9); x = np.zeros_like(t)
    for m in (62, 66, 69, 74):
        f = mf(m); x += sum(np.sin(2 * np.pi * f * k * t) / k ** 1.2 for k in range(1, 8))
    return lp(x * np.minimum(1, t / 0.03) * np.exp(-t * 2.2), 3500) * 0.08
def wind(d=2.0):
    t = T(d); x = bp(noise(d), 300, 1500) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.7 * t + 1))
    return x * np.sin(np.pi * t / d) * 0.5
def owl():
    def hoot(d):
        t = T(d); return np.sin(2 * np.pi * (380 - 40 * t / d) * t) * np.sin(np.pi * t / d) ** 2
    x = np.zeros(int(1.0 * SR)); add(x, 0.0, hoot(0.22), 0.5); add(x, 0.35, hoot(0.45), 0.5); return lp(x, 1500)
def rune_hum(d=1.0):
    t = T(d); return (np.sin(2 * np.pi * 110 * t) + 0.5 * np.sin(2 * np.pi * 165 * t)) * np.sin(np.pi * t / d) * 0.25

def splash(d=0.8):
    x = noise(d) * env(int(d * SR), 0.004, 0.18); return hp(lp(x, 5000), 300) * 0.9
def stomp():
    x = tom(36, 1.0).copy(); n = lp(noise(0.25) * env(int(0.25 * SR), 0.002, 0.05), 900) * 0.8; x[:len(n)] += n[:len(x)]; return x
def shimmer_down(d=0.9):
    t = T(d); f = 2400 * np.exp(-t * 2.2); return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3) * 0.3
def peek_blip():
    t = T(0.18); return np.sin(2 * np.pi * (900 + 1800 * t) * t) * np.exp(-t * 18) * 0.5

# ------------------------------------------------------------------ story times come from the shot list, so sound always follows picture
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.abspath(PROJ))
import story_eat as Y
def scream(d=1.2, f0=620):
    t = T(d); f = f0 * (1 + .35 * np.exp(-t * 3)) * (1 - .25 * t / d) * (1 + .035 * np.sin(2 * np.pi * 8 * t)); ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * ph) / k for k in range(1, 7)); return (bp(x, 600, 1500) + .5 * bp(x, 2200, 3400)) * np.minimum(1, t / .03) * np.minimum(1, (d - t) / .15) * .3
def slide(a, b, d=.5):
    t = T(d); f = a * (b / a) ** (t / d); return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) ** .5 * .3
def tweet(n=3):
    x = np.zeros(int((.13 * n + .1) * SR))
    for k in range(n): t = T(.09); f = 3300 + 1500 * np.sin(np.pi * t / .09); add(x, k * .13, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / .09) * .3)
    return x
def rocket(d):
    t = T(d); return (lp(noise(d), 900) * 1.3 + bp(noise(d), 900, 3500) * .4) * np.minimum(1, t / .03) * np.minimum(1, (d - t) / .25) * (.8 + .2 * np.sin(2 * np.pi * 21 * t))
def cricket(d):
    t = T(d); return np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 26 * t) > 0) * ((t * 1.6) % 1 < .45) * .08
MUS = np.zeros(N); SFX = np.zeros(N)
def groove(t0, t1, r, step=.25, inst=marimba, pat=(0, 4, 7, 4, 9, 7, 4, 2), g=.55, drums=True):
    t = t0; k = 0
    while t < t1 - .05:
        add(MUS, t, inst(r + 24 + pat[k % len(pat)], .4), g)
        if k % 4 == 0: add(MUS, t, bass(r, .45), .8); drums and add(MUS, t, kick(.8), .5)
        if drums and k % 4 == 2: add(MUS, t, hat(.7), .5); add(MUS, t, bass(r + 7, .3), .5)
        t += step; k += 1
def giggle(d, f0=300, rate=7.6):
    t = T(d); n = np.floor(t * rate); ph = (t * rate) % 1; f = f0 * (1 + .25 * np.sin(n * 1.7)) * (1.12 - .3 * ph); p = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * p) / k for k in range(1, 8)); return (bp(x, 500, 1100) + .5 * bp(x, 1800, 2800)) * np.exp(-5 * ph) * np.minimum(1, ph * 25) * np.minimum(1, (d - t) / .1) * .5
def rattle(n=7):
    x = np.zeros(int(.5 * SR)); r = np.random.default_rng(3)
    for k in range(n): t = T(.05); add(x, k * .045 + r.uniform(0, .015), np.sin(2 * np.pi * r.uniform(900, 1900) * t) * np.exp(-t * 90) * .5)
    return x
def bonk(f=520): t = T(.18); return (np.sin(2 * np.pi * f * t * (1 - .8 * t)) + .4 * np.sin(2 * np.pi * f * 2.7 * t)) * np.exp(-t * 32) * .6
def chirp_monkey(n=4):
    x = np.zeros(int((.11 * n + .1) * SR))
    for k in range(n): t = T(.08); f = 900 + 700 * np.sin(np.pi * t / .08); add(x, k * .11, bp(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)), 700, 3200) * np.sin(np.pi * t / .08) * .3)
    return x
TUNE = (0, 4, 7, 12, 11, 7, 9, 7)

def crunch(d=.16):                                                          # a mouthful of grass
    x = np.zeros(int(d * SR)); r = np.random.default_rng(int(d * 1e4))
    for k in range(9): add(x, r.uniform(0, d * .7), bp(noise(.03), 1800, 7000) * env(int(.03 * SR), .0005, .007), r.uniform(.4, 1))
    return x
def moo(d=.85, f0=150, wob=0.0):
    t = T(d); u = t / d; f = f0 * (1 + .28 * np.sin(np.pi * np.minimum(1, u * 1.25)) - .18 * u + wob * np.sin(2 * np.pi * 6 * t)); ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * ph) / k ** .8 for k in range(1, 14)); o = np.clip(u * 5, 0, 1)
    return (lp(x, 420) * (1 - .4 * o) + bp(x, 480, 900) * o * .9 + bp(x, 900, 1500) * o * .25) * np.minimum(1, t / .06) * np.minimum(1, (d - t) / .18) * .45
def munching(t0, t1, g=.5):
    k = 0
    while (2 * k + .5) * math.pi / Y.CH < t1 - t0: add(SFX, t0 + (2 * k + .5) * math.pi / Y.CH, crunch(), g); k += 1
def horn(ms, d=.5):                                                         # royal fanfare
    t = T(d); x = sum(sum(np.sin(2 * np.pi * mf(m) * k * t) / k ** 1.1 for k in range(1, 9)) for m in ms); return lp(x * np.minimum(1, t / .02) * np.minimum(1, (d - t) / .08), 3000) * .10 / len(ms) * 2
# 1 a fanfare for a king... and chewing
for a, m in ((0, (60, 64, 67)), (.22, (60, 64, 67)), (.33, (60, 64, 67)), (.44, (67, 72, 76))): add(MUS, a, horn(m, .5 if a > .4 else .16), 1.5)
munching(.0, Y.W_GRASS + .3, .6); groove(.55, Y.W_GRASS - .05, 48, .2, pizz, TUNE, .5)
add(SFX, Y.C_EAT, whoosh(.3), .35); add(SFX, Y.W_GRASS + .30, scratch(1.0), .5); add(SFX, Y.W_GRASS + .5, tsk(), .5); add(SFX, Y.W_GRASS + .75, tsk(), .5); add(SFX, Y.W_GRASS + .42, gulp(1.0), .8)
# 2 the dream: music box and snoring; the warning
t = Y.C_DREAM; k = 0
while t < Y.W_DREAM: add(MUS, t, marimba(72 + (0, 4, 7, 11, 9, 7, 4, 2)[k % 8], .8), .75); k % 4 == 0 and add(MUS, t, bass(36 + (0, 5)[k // 4 % 2], .9), .6); t += .25; k += 1
add(MUS, Y.C_DREAM, choir(max(1.2, Y.C_WISE - Y.C_DREAM)), .8); add(SFX, Y.C_DREAM + .1, snore(1.1), .55); add(SFX, Y.W_DREAM + .12, moo(.5, 190), .55); add(SFX, Y.W_DREAM + .18, pop(1.0), .5)
groove(Y.C_WISE, Y.C_COW, 43, .22, pizz, (0, 3, 7, 3, 8, 7, 3, 2), .55); add(SFX, Y.C_WISE + .1, whoosh(.3), .4)
for i in range(5): add(SFX, Y.W_WARN + .12 + .34 * i, tsk(), .4)
add(MUS, Y.C_COW, riser(max(.3, Y.W_COW - Y.C_COW - .1)), .5); add(SFX, Y.W_COW - .42, slide(300, 900, .3), .4); add(SFX, Y.W_COW - .10, boing(.8, 240, .6), .5); add(MUS, Y.W_COW, stab([43, 46, 50, 55], .9), .8)
L = Y.C_FORGOT - Y.W_COW - .22; add(SFX, Y.W_COW + .22, giggle(L, 210, 6.8), .85); add(SFX, Y.W_COW + .26, giggle(L - .05, 262, 7.4), .4)
for i in range(4): add(SFX, Y.W_COW + .42 + .30 * i, clap(.7), .45)
# 3 the kick, the boast, the beam
add(SFX, Y.W_FORGOT - .1, whoosh(.25), .6); add(SFX, Y.W_FORGOT + .02, thud(), .9); add(SFX, Y.W_FORGOT + .05, fall_whistle(.7), .6)
groove(Y.C_ROOF, Y.W_BUILT + .1, 48, .2, marimba, TUNE, .6); add(MUS, Y.C_ROOF + .6, brass(), 1.0); add(MUS, Y.C_LOOK, brass(), 1.0); add(SFX, Y.C_ROOF + .6, sparkle(1.4), .6)
add(SFX, Y.W_BEAM - .35, riser(.35), .7); add(SFX, Y.W_BEAM, dark_hit(), 1.3); add(SFX, Y.W_BEAM, sizzle(.8), .8); add(MUS, Y.W_BEAM, choir(1.2), 1.3)
# 4 nothing comes out... then something does, and somebody answers
add(SFX, Y.C_MOO, shimmer_down(.5), .5); add(SFX, Y.C_MOO + .15, cricket(max(.4, Y.W_MOO - Y.C_MOO - .2)), 1.0)
for i in range(4): add(MUS, Y.C_MOO + .35 + .35 * i, pizz((45, 40)[i % 2], .3), .55)
add(SFX, Y.W_MOO, moo(.80, 175, .05), 1.25); add(SFX, Y.W_MOO + .90, pop(1.0), .5); add(SFX, Y.W_MOO + .97, moo(.72, 118), 1.05); add(MUS, Y.W_MOO + .97, bass(33, .8), .8)
# 5 feathers, claws, seven years, the party
groove(Y.C_HAIR, Y.C_NAILS, 45, .2, pizz, TUNE, .5); add(SFX, Y.C_HAIR + .2, creak(max(.3, Y.W_FEATH - Y.C_HAIR - .25)), .6); add(SFX, Y.W_FEATH - .02, rip(.4), .5); add(SFX, Y.W_FEATH, boing(1.0, 260, .7), .5); add(SFX, Y.W_FEATH + .12, whoosh(.45), .6)
groove(Y.C_NAILS, Y.C_SEVEN, 45, .2, pizz, TUNE, .5); add(SFX, Y.W_CLAWS - .04, clang_armor(), .8); add(SFX, Y.W_CLAWS, slide(700, 2600, .16), .4)
L = (Y.C_PARTY - Y.C_SEVEN) / 6
for i in range(6): add(SFX, Y.C_SEVEN + L * i, pop(.8), .5); add(MUS, Y.C_SEVEN + L * i, marimba(60 + (0, 2, 4, 7, 9, 12)[i], .5), 1.0); add(MUS, Y.C_SEVEN + L * i, kick(.8), .6)
munching(Y.C_SEVEN, Y.C_PARTY, .5)
groove(Y.C_PARTY, Y.C_PARTY + 1.55, 55, .155, marimba, (0, 4, 7, 12, 7, 4, 9, 7), .65); add(SFX, Y.C_PARTY, clap(1.0), .5); add(SFX, Y.C_PARTY + .05, sparkle(1.2), .7)
bl = Y.W_COWS + .72; add(SFX, Y.W_COWS + .15, moo(.45, 200), .5); add(SFX, bl - .25, slurp(.7), .5); add(SFX, bl, whoosh(.45), .9); add(SFX, bl + .45, moo(.55, 130), .6); add(SFX, bl + .5, moo(.5, 165), .5); add(SFX, bl + .45, clap(1.0), .5); add(MUS, bl + .45, stab([55, 59, 62, 67], .9), .8)
# 6 mid-chew: everything stops. then the feathers go, and the crown comes home
munching(Y.C_SKY, Y.W_UP - .1, .6); add(SFX, Y.W_UP - .02, wind(max(.8, Y.C_MIND - Y.W_UP)), .5); add(MUS, Y.W_UP, choir(max(1.2, Y.W_BACK - Y.W_UP)), 1.0); add(MUS, Y.W_SKY, sparkle(1.2), .8)
add(SFX, Y.W_BACK - .5, riser(.48), .6); add(SFX, Y.W_BACK, pop(1.2), .8); add(SFX, Y.W_BACK + .02, whoosh(.6), .8); add(MUS, Y.W_BACK, stab([48, 52, 55, 60], 1.0), .9)
add(SFX, Y.W_CROWN - .55, slide(500, 1500, .5), .35); add(SFX, Y.W_CROWN, clang_armor(), .9); add(SFX, Y.W_CROWN + .03, bonk(500), .5); add(SFX, Y.W_CROWN + .1, ding(), .9); add(MUS, Y.W_CROWN, horn((67, 72, 76), .6), 1.5)
groove(Y.W_CROWN + .2, Y.C_NAME, 48, .2, marimba, TUNE, .5)
# 7 the name; an old habit
groove(Y.C_NAME, Y.W_KING - .4, 48, .24, pizz, (0, 7, 4, 7), .5); add(SFX, Y.W_KING - .35, tsk(), .5); add(SFX, Y.W_KING - .2, peek_blip(), .4)
add(MUS, Y.W_KING, stab([48, 52, 55, 60, 64], 1.0), 1.0); add(MUS, Y.W_KING, brass(), .9); add(SFX, Y.W_KING, dark_hit(), .5)
e = Y.W_KING + .42
while e < TOTAL - .2: add(SFX, e, crunch(), .8); e += 2 * math.pi / Y.CH
add(SFX, Y.W_KING + 1.25, moo(.55, 125), .45); add(MUS, TOTAL - .35, stab([48, 55, 60], .8), .6)

# ------------------------------------------------------------------ mix: duck the score under the voice
def rms(x): return np.sqrt(np.mean(x[np.abs(x) > 1e-5] ** 2) + 1e-12)
VO /= rms(VO); MUS /= rms(MUS); SFX /= np.max(np.abs(SFX)) + 1e-9
venv = np.convolve(np.abs(VO), np.ones(4800) / 4800, 'same')
duck = 1 - 0.5 * np.clip(venv / (np.percentile(venv, 90) + 1e-9), 0, 1)
mix = VO * 1.0 + MUS * 0.17 * duck + SFX * 0.45
mix /= np.max(np.abs(mix)) * 1.05
raw = os.path.join(PROJ, 'mix_raw.wav'); sf.write(raw, mix.astype(np.float32), SR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', raw, '-af', 'loudnorm=I=-14:TP=-1.2:LRA=7', '-ar', '48000', '-ac', '2',
                os.path.join(PROJ, 'mix.wav')], check=True)
# a music-and-effects-only stem too, for re-cuts
me = MUS * 0.17 + SFX * 0.45; me /= np.max(np.abs(me)) * 1.05
sf.write(os.path.join(PROJ, 'music_sfx_only.wav'), me.astype(np.float32), SR)
print('ok', round(TOTAL, 2), 's')
