"""Soundtrack for Hiding Gods: voice B + a hide-and-seek score that changes key per entry + word-synced SFX.
python3 mix_hiding.py <project dir>  ->  mix.wav, music_sfx_only.wav, mix_raw.wav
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
TOTAL = lines[-1]['end'] + 0.06           # the video ends right on "because" so it loops into the hook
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
        add(x, k, bp(noise(0.03), 1500, 6000) * env(int(0.03 * SR), 0.0005, 0.006) * 0.9); k += 1 / rate; rate *= 1.07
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

# ------------------------------------------------------------------ the score: a hide-and-seek tiptoe that moves key every entry
MUS = np.zeros(N)
BEAT = 0.5
order = ['01_hook', '02_elijah', '03_amaterasu', '04_loki', '05_agni', '06_indra']
but_first = wt('first', S['01_hook'][0], S['02_elijah'][0] - 0.2, end=True)
add(MUS, 0.0, stab([50, 53, 57], 1.0), 0.9)                      # frame-1 hit
t = 0.25; k = 0
while t < but_first - 0.1:                                       # sneaky tiptoe in D minor
    add(MUS, t, pizz([62, 65, 69, 65][k % 4] - 12), 0.55); t += BEAT / 2; k += 1
for b in np.arange(0.0, but_first - 0.1, 1.0): add(MUS, b, bass(38, 0.45), 0.7)
roots = {'02_elijah': 45, '03_amaterasu': 47, '04_loki': 48, '05_agni': 50}
for sec, r in roots.items():                                     # each entry: marimba tiptoe + bass, one step higher
    t0, t1 = S[sec][0] - 0.05, (S[order[order.index(sec) + 1]][0] - 0.1)
    add(MUS, t0, stab([r + 12, r + 15, r + 19], 0.7), 0.6)
    t = t0 + 0.25; k = 0
    while t < t1:
        add(MUS, t, marimba([r + 24, r + 27, r + 31, r + 27, r + 26, r + 27, r + 31, r + 34][k % 8], 0.4), 0.5)
        if k % 2 == 0: add(MUS, t, bass(r, 0.4), 0.6)
        if k % 4 == 2: add(MUS, t, hat(0.6), 0.5)
        t += BEAT / 2; k += 1
i0 = S['06_indra'][0] - 0.05
add(MUS, i0, stab([50, 53, 57, 62], 0.9), 0.8)
t = i0 + 0.25; k = 0
while t < TOTAL - 0.3:                                            # #1: tiptoe speeds up and climbs
    add(MUS, t, pizz(62 + (k // 4) % 6), 0.55); add(MUS, t, bass(38, 0.3), 0.5) if k % 2 == 0 else None
    t += max(0.14, BEAT / 2 - k * 0.004); k += 1
add(MUS, max(i0, TOTAL - 2.2), riser(2.2), 0.8)

# ------------------------------------------------------------------ SFX on the words
SFX = np.zeros(N)
h0 = S['01_hook'][0]
add(SFX, wt('hid', h0, 1.0), peek_blip(), 0.8)
add(SFX, wt('lotus', h0, 2.0), sparkle(0.9), 0.7)
add(SFX, but_first - 0.05, scratch(1.0), 0.9)
for sec in order[1:]: add(SFX, S[sec][0] - 0.15, rip(0.55) if sec != '06_indra' else rip(0.8), 0.6 if sec != '06_indra' else 0.9)
e0 = S['02_elijah'][0]
fi = wt('fire', e0, e0 + 1.4); add(SFX, fi - 0.1, whoosh(0.7), 1.0); add(SFX, fi + 0.2, sizzle(1.0), 0.8)
q = wt('queen', e0, e0 + 3.0); add(SFX, q, stomp(), 0.8); add(SFX, q + 0.35, stomp(), 0.7)
b = wt('bush', e0, e0 + 4.0); add(SFX, b, creak(0.4), 0.5); add(SFX, b + 0.1, peek_blip(), 0.8)
a0 = S['03_amaterasu'][0]
w = wt('wrecked', a0, a0 + 1.5)
for k in range(3): add(SFX, w + k * 0.18, stomp(), 0.8)
add(SFX, w + 0.1, dark_hit(), 0.6)
c = wt('cave', a0, a0 + 4.0); add(SFX, c, shimmer_down(1.0), 1.0); add(SFX, c + 0.05, dark_hit(), 0.8)
l0 = S['04_loki'][0]
k_ = wt('killed', l0, l0 + 1.5); add(SFX, k_, thud(), 0.8)
add(SFX, wt('waterfall', l0, l0 + 3.0) - 0.1, splash(1.2), 0.8)
sa = wt('salmon', l0, l0 + 4.0); add(SFX, sa - 0.05, pop(1.0), 0.9); add(SFX, sa + 0.05, boing(1.0, 260, 0.5), 0.7)
g0 = S['05_agni'][0]
fg = wt('fire', g0, g0 + 1.6); add(SFX, fg, whoosh(0.5), 0.8)
oc = wt('ocean', g0, g0 + 2.6); add(SFX, oc - 0.1, splash(1.0), 1.0); add(SFX, oc + 0.1, sizzle(1.2), 1.0)
cu = wt('curse', g0, g0 + 3.6); add(SFX, cu, dark_hit(), 0.9)
i_ = S['06_indra'][0]
kd = wt('killed', i_, i_ + 2.5); add(SFX, kd - 0.1, dark_hit(), 0.9)
lo = wt('lotus', i_, i_ + 4.0); add(SFX, lo - 0.2, shimmer_down(0.6), 0.6); add(SFX, lo, peek_blip(), 0.9)
add(SFX, wt('because', i_, TOTAL - 0.4) - 0.3, whoosh(0.5), 0.8)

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
