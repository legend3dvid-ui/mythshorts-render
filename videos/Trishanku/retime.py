"""Adds breathing room after the big moments, so payoffs land before the next line. Run once after the voice job."""
import json, os, shutil, numpy as np, soundfile as sf
V = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voice')
STAY = 17.55
PAUSE = {'01_hook': .45, '03_gods': .65, '04_stay': 1.45, '05_stuck': .35, '06_forever': .45}
for f in ('vo.wav', 'vo_timing.json', 'vo_words.json'):
    if not os.path.exists(os.path.join(V, 'orig_'+f)): shutil.copy(os.path.join(V, f), os.path.join(V, 'orig_'+f))
x, sr = sf.read(os.path.join(V, 'orig_vo.wav')); T = json.load(open(os.path.join(V, 'orig_vo_timing.json'))); W = json.load(open(os.path.join(V, 'orig_vo_words.json'), encoding='utf-8'))
cuts = [(L['end'], PAUSE[L['id']]) for L in T if L['id'] in PAUSE]
def sh(t): return round(t+sum(p for c, p in cuts if t >= c-.05), 3)
out, last = [], 0
for c, p in cuts: i = int((c+.02)*sr); out += [x[last:i], np.zeros(int(p*sr))]; last = i
sf.write(os.path.join(V, 'vo.wav'), np.concatenate(out+[x[last:]]), sr)
for L in T: s = L['start']; d = L['end']-s; L['start'] = sh(s); L['end'] = round(L['start']+d, 3)
for s in W:
    for w in s['words']: d = w['end']-w['start']; w['start'] = sh(w['start']); w['end'] = round(w['start']+d, 3)
for w in [w for s in W for w in s['words']]:                       # two words the recogniser placed badly
    k = w['word'].strip().lower().strip('.,!')
    if k == 'stay': w['start'], w['end'] = STAY, T[3]['end']
    if k == 'send': w['start'] = T[6]['start']; w['end'] = w['start']+.22
    if k == 'fall': w['word'] = ' fall.'
json.dump(T, open(os.path.join(V, 'vo_timing.json'), 'w'), indent=1); json.dump(W, open(os.path.join(V, 'vo_words.json'), 'w'), indent=1)
print(T[-1]['end'])
