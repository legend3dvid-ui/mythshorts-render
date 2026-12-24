import math
"""Soundtrack for You Came Home Too Late (Kakudmi).
python3 mix_kakudmi.py <project dir>  ->  mix.wav, music_sfx_only.wav, mix_raw.wav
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
TOTAL = round(lines[-1]['end'] + 0.75, 2)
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
# 1 home: a triumphant arrival that dies with everybody else
add(SFX, 0, creak(.45), .7); add(SFX, .05, thud(), .8); add(MUS, 0, brass(), 1.1); add(MUS, 0, stab([48, 52, 55, 60], 1.0), .8)
groove(.0, Y.W_DEAD - .08, 48, .2, pizz, TUNE, .5)
add(SFX, Y.C_EVERY + .62, rattle(), .6)
d = Y.W_DEAD - .04; f1 = math.sqrt(2 * 1.52 / 9.0)
add(SFX, Y.W_DEAD - .06, scratch(1.0), .5); add(SFX, d, pop(1.0), .6); add(SFX, d + f1, bonk(420), .9); add(SFX, d + f1 + .42, bonk(520), .7); add(SFX, d + f1 + .68, bonk(600), .5); add(SFX, d + f1 + .7, rattle(5), .35)
add(SFX, d + .25, chirp_monkey(4), .5); add(MUS, d + .1, bass(33, 1.0), .9); add(SFX, d + .9, cricket(max(.3, Y.C_ASK - d - 1.0)), .9)
# 2 the question: light steps;  the song: a slow music box, clock on top
groove(Y.C_ASK, Y.C_SONG - .05, 43, .22); add(SFX, Y.C_ASK + .1, sparkle(1.2), .7); add(SFX, Y.W_DAU, pop(.7), .4)
add(MUS, Y.C_SONG, choir(max(1, Y.W_ENDS - Y.C_SONG)), .9)
t = Y.C_SONG; k = 0
while t < Y.W_ENDS - .1: add(MUS, t, marimba(72 + (0, 4, 7, 11, 9, 7, 4, 2)[k % 8], .8), .75); k % 4 == 0 and add(MUS, t, bass(36 + (0, 5)[k // 4 % 2], .9), .6); t += .27; k += 1
t = Y.C_SONG + .3
while t < Y.C_END: add(SFX, t, tsk(), .35); t += .32
add(SFX, Y.W_SO, ticks(max(.4, Y.C_END - Y.W_SO), 9), .6); add(SFX, Y.W_SO, slide(420, 240, .8), .22)
# 3 it ends; the list; the laugh; the fall off the lotus
for k in range(4): add(SFX, Y.W_ENDS + .04 * k, pop(.7), .4)
groove(Y.C_READ, Y.C_LAUGH - .05, 45, .2, marimba, TUNE, .55); add(SFX, Y.C_READ + .18, slide(900, 300, .28), .4); add(SFX, Y.C_READ + .4, boing(.7, 260, .5), .4)
fall = Y.W_LAUGH + .45
add(SFX, Y.C_LAUGH + .12, giggle(fall - Y.C_LAUGH - .1), .75); add(SFX, Y.C_LAUGH + .16, giggle(fall - Y.C_LAUGH - .14, 380, 8.3), .4)
t = Y.C_LAUGH
while t < fall - .1: add(MUS, t, pizz(50 + int((t - Y.C_LAUGH) * 8) % 8, .2), .4); t += .125
add(SFX, fall, slide(900, 180, .42), .6); add(SFX, fall + .42, thud(), 1.0); add(SFX, fall + .44, boing(.9, 170, .8), .5)
# 4 the faces go one by one, then the number
for k in range(4): x0 = Y.W_ALL - .12 + .72 * (k + .5) / 4; add(SFX, x0, bonk(620 - 70 * k), .7); add(MUS, x0, pizz(57 - 2 * k, .4), .7)
add(MUS, Y.C_ALL, bass(33, .8), .8); add(SFX, max(0, Y.W_HUND - .6), riser(.6), .6); add(SFX, Y.W_HUND, dark_hit(), 1.1); add(MUS, Y.W_HUND, choir(max(1, Y.C_GO - Y.W_HUND)), 1.1); add(SFX, Y.W_HUND, ticks(max(.5, Y.C_GO - Y.W_HUND - .1), 11), .55)
# 5 landing, looking, looking down
add(SFX, Y.C_GO, fall_whistle(.22), .5); add(SFX, Y.C_GO + .2, stomp(), 1.0); add(SFX, Y.C_GO + .22, boing(.8, 200, .6), .4)
t = Y.C_GO + .45
while t < Y.W_PEOPLE - .1: add(MUS, t, pizz(50, .25), .5); t += .25
add(SFX, Y.W_PEOPLE - .1, slide(700, 260, .45), .45); add(SFX, Y.W_PEOPLE + .35, tweet(3), .4); add(SFX, Y.W_PEOPLE + .75, peek_blip(), .4)
groove(Y.W_PEOPLE + .4, Y.C_GIANT - .1, 55, .2, marimba, TUNE, .4, drums=False)
# 6 heavy steps for a giant bride, a proud little husband, the tug
t = Y.C_GIANT; k = 0
while t < Y.C_HUS - .05: add(MUS, t, tom(34 + (k % 2) * 3, .9), .9); t += .24; k += 1
add(MUS, Y.W_GIANT, brass(), 1.0); add(SFX, Y.C_GIANT + .35, slide(260, 900, max(.4, Y.W_GIANT - Y.C_GIANT - .3)), .35)
groove(Y.C_HUS, Y.C_PULL, 43, .2, pizz, TUNE, .55); add(SFX, Y.W_PLOUGH - .3, whoosh(.3), .6); add(SFX, Y.W_PLOUGH - .02, clap(.8), .5); add(SFX, Y.W_PLOUGH + .1, sparkle(.8), .6)
add(SFX, Y.C_PULL + .05, creak(max(.25, Y.W_PULL - Y.C_PULL - .05)), .6); add(SFX, Y.W_PULL, whoosh(.25), .8); add(SFX, Y.W_PULL + .03, thud(), .9); add(SFX, Y.W_PULL + .06, boing(1.3, 230, 1.2), 1.0); add(SFX, Y.W_PULL + .55, pop(.9), .5)
add(SFX, Y.W_PULL + .7, sparkle(1.2), .7); groove(Y.W_PULL + .7, Y.C_NAME - .1, 48, .2, marimba, TUNE, .5, drums=False)
# 7 the name lands; so does the monkey
groove(Y.C_NAME, Y.W_KING - .1, 48, .24, pizz, (0, 7, 4, 7), .5); add(SFX, Y.W_KING - .5, slide(300, 700, .25), .3)
add(MUS, Y.W_KING, stab([48, 52, 55, 60, 64], 1.0), 1.0); add(MUS, Y.W_KING, brass(), .8); add(SFX, Y.W_KING, dark_hit(), .5); add(SFX, Y.W_KING + .08, pop(1.0), .6); add(SFX, Y.W_KING + .2, chirp_monkey(6), .6); add(SFX, Y.W_KING + .85, tsk(), .4)
add(MUS, TOTAL - .35, stab([48, 55, 60], .8), .6)

# a little air under the silent beats, so they feel held and not broken
for a_, b_ in ((d + .5, Y.C_ASK), (fall + .4, Y.C_ALL), (Y.W_ALL + .3, Y.C_YEARS), (Y.W_HUND + 1.2, Y.C_GO), (Y.W_PEOPLE + .8, Y.C_GIANT), (Y.W_PULL + 1.7, Y.C_NAME)):
    if b_ - a_ > .2: add(SFX, a_, wind(b_ - a_ + .25), .45); add(SFX, a_ + .05, cricket(b_ - a_), 5.0)
    t = a_ + .1; k = 0
    while t < b_ - .08: add(MUS, t, pizz((45, 40)[k % 2], .3), .55); add(SFX, t, tsk(), .4); t += .3; k += 1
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
