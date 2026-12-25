"""Adds breathing room after the big moments, so payoffs land before the next line. Run once after the voice job."""
import json, os, shutil, numpy as np, soundfile as sf
V = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voice')
PAUSE = {'01_hook': .75, '02_dream': .8, '03_roof': .55, '04_moo': 1.55, '05_seven': 1.0, '06_back': .8}
for f in ('vo.wav', 'vo_timing.json', 'vo_words.json'):
    if not os.path.exists(os.path.join(V, 'orig_'+f)): shutil.copy(os.path.join(V, f), os.path.join(V, 'orig_'+f))
x, sr = sf.read(os.path.join(V, 'orig_vo.wav')); T = json.load(open(os.path.join(V, 'orig_vo_timing.json'))); W = json.load(open(os.path.join(V, 'orig_vo_words.json'), encoding='utf-8'))
sky = next(w['end'] for q in W for w in q['words'] if w['word'].strip().lower().startswith('sky'))
years = next(w['end'] for q in W for w in q['words'] if w['word'].strip().lower().startswith('years'))
cuts = sorted([(L['end'], PAUSE[L['id']]) for L in T if L['id'] in PAUSE]+[(sky+.06, .55), (years+.04, .6)])          # he freezes mid-chew
def sh(t): return round(t+sum(p for c, p in cuts if t >= c-.05), 3)
for s in W:
    for w in s['words']:
        if w['word'].strip() == 'This': w['start'] = T[6]['start']; w['end'] = w['start']+.2
        if w['word'].strip().lower().startswith('neb'): w['word'] = ' Nebuchadnezzar.'
out, last = [], 0
for c, p in cuts: i = int((c+.02)*sr); out += [x[last:i], np.zeros(int(p*sr))]; last = i
sf.write(os.path.join(V, 'vo.wav'), np.concatenate(out+[x[last:]]), sr)
for L in T: s = L['start']; d = L['end']-s; L['start'] = sh(s); L['end'] = round(L['start']+d, 3)
for s in W:
    for w in s['words']: d = w['end']-w['start']; w['start'] = sh(w['start']); w['end'] = round(w['start']+d, 3)
json.dump(T, open(os.path.join(V, 'vo_timing.json'), 'w'), indent=1); json.dump(W, open(os.path.join(V, 'vo_words.json'), 'w'), indent=1)
print(T[-1]['end'])
