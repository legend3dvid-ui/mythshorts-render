import os
"""Build mix.wav: voice B (cut before the CTA) + synthesized mythic bed + SFX."""
import numpy as np, soundfile as sf, subprocess
from scipy.signal import butter, sosfilt

SR = 48000
import sys, json
PROJ = sys.argv[1]
sys.path.insert(0, PROJ); sys.path.insert(1, sys.argv[2] if len(sys.argv) > 2 else '.')
import story_eat as story
TOTAL = story.TOTAL
CUT = TOTAL
N = int(TOTAL * SR)
rng = np.random.default_rng(7)

vo, sr = sf.read(os.path.join(PROJ, 'voice', 'vo.wav'), always_2d=True)
vo = vo.mean(1)
if sr != SR:
    import scipy.signal as ss
    vo = ss.resample_poly(vo, SR, sr)
vo = vo[:int(CUT * SR)]
fade = int(0.04 * SR); vo[-fade:] *= np.linspace(1, 0, fade)
VO = np.zeros(N); VO[:len(vo)] = vo

def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)
def env(n, a, d): t = np.arange(n) / SR; return (1 - np.exp(-t / max(a, 1e-4))) * np.exp(-t / d)
def T(s): return np.arange(int(s * SR)) / SR
def add(buf, t0, x, g=1.0):
    i = int(t0 * SR); j = min(N, i + len(x))
    if i < N: buf[i:j] += g * x[:j - i]
def noise(s): return rng.standard_normal(int(s * SR))


# ---------------- music bed: bright, playful-epic ----------------
MUS = np.zeros(N)
def note(f): return 110 * 2 ** (f / 12)
chords = [[0, 4, 7], [-3, 0, 4], [-7, -3, 0], [-5, -1, 2]]   # A major-ish, uplifting
def pad(freqs, dur):
    t = T(dur); x = np.zeros_like(t)
    for f in freqs:
        for det in (-0.1, 0.0, 0.11):
            ff = f * 2 ** (det / 12)
            x += np.sin(2 * np.pi * ff * t + rng.random() * 6) + 0.25 * np.sin(4 * np.pi * ff * t)
    a = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.8)
    return lp(x * a, 2200) / (len(freqs) * 3)
def pluck(f, dur=0.35):
    t = T(dur); return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 9)
t = 0.0; k = 0
while t < TOTAL:
    ch = chords[k % 4]
    add(MUS, t, pad([note(c) for c in ch] + [note(ch[0] - 12)], 2.6), 0.5)
    for j in range(8):  # arpeggio
        add(MUS, t + j * 0.3, pluck(note(ch[j % 3] + 12 * (j // 3 % 2))), 0.18)
    t += 2.4; k += 1
def drum(g=1.0):
    n = int(0.5 * SR); tt = np.arange(n) / SR
    f = 60 * np.exp(-tt * 7) + 42
    return g * (np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.18) + 0.25 * lp(noise(0.5), 500) * env(n, 0.001, 0.04))
beat = 0.0
while beat < TOTAL - 0.3:
    climax = story.SHOTS[-1].t0 <= beat
    g = 0.85 if climax else 0.55
    add(MUS, beat, drum(g))
    beat += 0.3 if climax else 0.6
for a, b in [(story.SHOTS[-2].t0, story.SHOTS[-1].t0), (story.SHOTS[-1].t0 + 1.0, TOTAL - 0.3)]:
    tt = T(b - a); f = np.linspace(220, 660, len(tt))
    sx = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR)
    add(MUS, a, lp(sx * (tt / tt[-1]) ** 2, 3000) * 0.3)

# ---------------- SFX ----------------
SFX = np.zeros(N)
def whoosh(d=0.5):
    n = int(d * SR); tt = np.arange(n) / SR
    x = noise(d); fc = np.linspace(300, 3000, n); y = np.zeros(n)
    for i in range(0, n, 2400): y[i:i + 2400] = bp(x[i:i + 2400], fc[i] * 0.6, min(fc[i] * 1.6, 20000))
    return y * np.sin(np.pi * tt / d) ** 2 * 0.6
def hit(g=1.0):
    n = int(1.4 * SR); tt = np.arange(n) / SR
    s_ = np.sin(2 * np.pi * (45 * tt + 30 * (1 - np.exp(-tt * 20)) / 20)) * env(n, 0.002, 0.45)
    return g * (s_ + 0.4 * lp(noise(1.4), 900) * env(n, 0.001, 0.12))
def clang(g=1.0, f0=620):
    n = int(0.9 * SR); tt = np.arange(n) / SR; x = np.zeros(n)
    for m, a in [(1, 1), (2.3, 0.6), (4.1, 0.4)]: x += a * np.sin(2 * np.pi * f0 * m * tt) * np.exp(-tt * (5 + m))
    return g * 0.35 * (x + 0.5 * hp(noise(0.9), 2000) * env(n, 0.0005, 0.02))
def gulp(g=1.0):
    n = int(0.35 * SR); tt = np.arange(n) / SR
    f = 320 * np.exp(-tt * 9) + 70
    return g * (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / 0.35) + 0.2 * lp(noise(0.35), 400) * env(n, 0.01, 0.1)) * 0.9
def thunder():
    d = 2.5; n = int(d * SR)
    return (lp(noise(d), 300) * env(n, 0.01, 0.9) + 0.8 * hp(noise(d), 1500) * env(n, 0.0005, 0.05)) * 2.2
def howl(d=1.4, f0=420):
    tt = T(d); f = f0 * (1 + 0.5 * np.sin(np.pi * tt / d) ** 0.7) * (1 + 0.01 * np.sin(2 * np.pi * 6 * tt))
    return lp(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d) ** 0.5, 2500) * 0.35
def rumble(d):
    tt = T(d); return lp(noise(d), 120) * np.minimum(1, tt / 0.5) * np.minimum(1, (d - tt) / 0.4) * 2.0
def chomp():
    a = clang(0.6, 180); b = gulp(0.8); a[:len(b)] += b; return a
def shimmer(d):
    tt = T(d); x = np.zeros_like(tt)
    for f in [1320, 1760, 2093, 2637, 3136]: x += np.sin(2 * np.pi * f * tt + rng.random() * 6) * (0.5 + 0.5 * np.sin(2 * np.pi * (3 + rng.random() * 4) * tt))
    return x * (tt / d) ** 2 * 0.06
def chime():
    n = int(2.0 * SR); tt = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * 1.8) for f in [1046.5, 1318.5, 1568, 2093]) * 0.12
def pop():
    n = int(0.12 * SR); tt = np.arange(n) / SR
    return np.sin(2 * np.pi * (900 - 3000 * tt) * tt) * np.exp(-tt * 40) * 0.6


def hiss(d=0.8):
    n = int(d * SR); return hp(noise(d), 3500) * env(n, 0.05, 0.35) * 0.5
def bleat():
    tt = T(0.7); f = 330 * (1 + 0.03 * np.sin(2 * np.pi * 28 * tt))
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.3 + np.sin(2 * np.pi * np.cumsum(f * 2) / SR) * 0.2
    return bp(x, 300, 2500) * np.sin(np.pi * tt / 0.7) * 0.8
def growl(d=1.2):
    tt = T(d); x = lp(noise(d), 180) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * tt)) + 0.4 * np.sin(2 * np.pi * 70 * tt) * lp(noise(d), 400)
    return x * np.minimum(1, tt / 0.15) * np.minimum(1, (d - tt) / 0.3) * 2.5
def splash():
    n = int(0.6 * SR); return bp(noise(0.6), 400, 4000) * env(n, 0.005, 0.15) * 1.2
def crash():
    n = int(1.4 * SR); return (lp(noise(1.4), 700) * env(n, 0.002, 0.35) + 0.5 * hp(noise(1.4), 2500) * env(n, 0.001, 0.08)) * 1.6
def clinkv(g=1.0):
    return clang(g * 0.4, 1600)[:int(0.35 * SR)]

# cuts: whoosh into every shot, hit on every rank title
for i, sh in enumerate(story.SHOTS):
    if i: add(SFX, sh.t0 - 0.25, whoosh(0.35), 0.7)
for i in range(1, 6):
    a, b = story.span(i); add(SFX, a + 0.1, hit(0.75))
FL = []
for sh in story.SHOTS:
    for tq in (sh.t0 + 0.02, (sh.t0 + sh.t1) / 2, sh.t1 - 0.05):
        d = sh.fn(tq, (tq - sh.t0) / (sh.t1 - sh.t0))
        for (tf, dur) in d.get('flash', []): FL.append(round(tf, 2))
        for (txt, t0, ok) in d.get('checklist', []): FL.append(('tick', round(t0, 2), ok))
done = set()
for f in FL:
    if f in done: continue
    done.add(f)
    if isinstance(f, tuple): add(SFX, f[1], pop() if f[2] else clang(0.35, 220)[:int(0.25 * SR)], 0.8)
    else: add(SFX, f, hit(0.9))
add(SFX, 0.3, bleat(), 0.9)
add(SFX, story.SHOTS[1].t0, crash()); add(SFX, story.SHOTS[1].t0 + 0.4, growl(1.3))
a, b = story.span(1)
for k in range(5): add(SFX, a + 0.5 + k * 0.6, clinkv(0.8))
a, b = story.span(2); add(SFX, story.SHOTS[5].t0 + 0.1, hiss(1.2))
a, b = story.span(3); add(SFX, story.wt('goat', a, a + 4) + 0.2, bleat(), 0.9); add(SFX, b - 0.6, whoosh(0.5), 1.2)
a, b = story.span(4)
for k in range(4): add(SFX, a + 0.3 + k * 1.2, splash(), 0.35)
add(SFX, story.SHOTS[-3].t0 + 0.5, splash())
add(SFX, story.SHOTS[-1].t0, crash()); add(SFX, story.SHOTS[-1].t0 + 0.3, growl(1.6))
def rms(x): return np.sqrt(np.mean(x[np.abs(x) > 1e-5] ** 2) + 1e-12)
VO /= rms(VO); MUS /= rms(MUS); SFX /= np.max(np.abs(SFX)) + 1e-9
venv = np.convolve(np.abs(VO), np.ones(4800) / 4800, 'same')
duck = 1 - 0.45 * np.clip(venv / (np.percentile(venv, 90) + 1e-9), 0, 1)
mix = VO * 1.0 + MUS * 0.15 * duck + SFX * 0.5
fo = int(0.05 * SR); mix[-fo:] *= np.linspace(1, 0, fo)
mix /= np.max(np.abs(mix)) * 1.05
sf.write(os.path.join(PROJ, 'mix_raw.wav'), mix.astype(np.float32), SR)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.join(PROJ, 'mix_raw.wav'), '-af', 'loudnorm=I=-14:TP=-1.2:LRA=7', '-ar', '48000', '-ac', '2', os.path.join(PROJ, 'mix.wav')], check=True)
print('ok', len(mix) / SR)
