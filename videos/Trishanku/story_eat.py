# The King Who Never Landed (Trishanku) - one story, own cast, look and movement as in references/falling-king.
import os, json, math
import numpy as np
from kit5 import *
from act import Cast, Fall, key, mirror, rot

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO_NAME = 'The King Who Never Landed'
THUMB = (('HE FELL FROM HEAVEN', 'AND NEVER LANDED'), '', .72)
CAST_LOOK = True
FIX = {'one': 'one'}
CAPTION_Y = .80
YELLOW = ('never', 'land', 'stay', 'forever', 'stuck', 'middle')     # twist words

class Shot:
    def __init__(s, t0, t1, fn, grade='pop'): s.t0, s.t1, s.fn, s.grade = t0, t1, fn, grade

_T = {d['id']: (d['start'], d['end']) for d in json.load(open(os.path.join(HERE, 'voice', 'vo_timing.json')))}
_W = [(w['start'], w['end'], w['word'].strip().lower().strip(',.!?')) for s in json.load(open(os.path.join(HERE, 'voice', 'vo_words.json'), encoding='utf-8')) for w in s['words']]
TOTAL = round(_T['07_cta'][1]+.35, 2)
def wt(word, after=0.0, default=None):
    for a, b, w in _W:
        if a >= after-.05 and w.startswith(word): return a
    return default if default is not None else after
def st(sec): return _T[sec][0]-.08

# ---------------------------------------------------------------- word times and cuts
STOP = wt('never', 0, 2.6)-.05
C_WISH = st('02_wish'); W_ALIVE = wt('alive', C_WISH, C_WISH+2.0); C_GURU = wt('his', C_WISH, C_WISH+2.6)-.08; W_NO = wt('no', C_GURU, C_GURU+.9)
C_SAGE = wt('so', W_NO, W_NO+.6)-.08; W_LAUNCH = wt('launched', C_SAGE, C_SAGE+1.2); C_FLY = W_LAUNCH+.62
C_GODS = st('03_gods'); W_LOOK = wt('look', C_GODS, C_GODS+.9); C_KICK = wt('and', C_GODS, C_GODS+2)-.12; W_THREW = wt('threw', C_KICK, C_KICK+.3)
C_HELP = st('04_stay'); C_YELL = wt('the', C_HELP, C_HELP+1.5)-.08; W_STAY = wt('stay', C_YELL, C_YELL+1.6); C_HALT = W_STAY+.42
C_STUCK = st('05_stuck'); W_BACK = wt('back', C_STUCK, C_STUCK+1.6); C_S2 = wt('the', W_BACK, W_BACK+.5); W_FALL = wt('fall', C_S2, C_S2+1.4)
C_UP = st('06_forever'); C_UPSIDE = wt('upside', C_UP, C_UP+1.6)-.1; W_EVER = wt('forever', C_UPSIDE, C_UPSIDE+1.2)
C_SEND = st('07_cta'); W_STUCK = wt('stuck', C_SEND, C_SEND+1.8)

# ---------------------------------------------------------------- poses
LEGS = dict(legR=(.05, .16, 0, .1, .3), legL=(.05, .16, 0, .1, .3))
P = dict(
 stand=dict(armR=(.45, .1, .35, .3, 0), armL=(.45, .1, .35, .3, 0), **LEGS),
 point=dict(armR=(2.55, .25, 2.75, .25, 0), armL=(.7, .1, -.5, .4, 0), chest=(.12, -.2), twist=(-.2,), **LEGS),
 chest=dict(armR=(.75, .3, -1.9, .9, 0), armL=(.75, .3, -1.9, .9, 0), chest=(0, -.25), **LEGS),
 beg=dict(armR=(.5, .75, 1.2, 1.1, 0), armL=(.5, .75, 1.2, 1.1, 0), chest=(0, .2), **LEGS),
 droop=dict(armR=(.12, .1, .05, .25, 0), armL=(.12, .1, .05, .25, 0), chest=(0, .5), **LEGS),
 calm=dict(armR=(.45, .3, -.7, .9, 0), armL=(.45, .3, -.7, .9, 0), **LEGS),
 halt=dict(armR=(1.3, .9, 2.6, .9, 1.5), armL=(.45, .3, -.7, .9, 0), chest=(0, -.12), **LEGS),
 rage=dict(armR=(.95, -.1, 2.2, .5, 0), armL=(.95, -.1, 2.2, .5, 0), chest=(0, .3), legR=(.05, .35, 0, .2, .4), legL=(.05, .35, 0, .2, .4)),
 cast_=dict(armR=(2.5, .35, 2.8, .4, 1.5), armL=(2.5, .35, 2.8, .4, 1.5), chest=(0, -.35), legR=(.05, .4, 0, .3, .4), legL=(.05, .4, 0, .3, .4)),
 rocket=dict(armR=(2.95, .1, 3.05, .1, 0), armL=(.8, 0, -.7, .4, 0), chest=(0, -.1), legR=(0, .07, -.15, .05, .1), legL=(.3, .07, -.5, .05, .1)),
 waveA=dict(armR=(2.2, .3, 3.3, .3, 0), armL=(.8, 0, -.7, .4, 0), **LEGS), waveB=dict(armR=(2.2, .3, 2.3, .3, 0), armL=(.8, 0, -.7, .4, 0), **LEGS),
 fold=dict(armR=(.55, .45, -1.5, 1.0, 0), armL=(.55, .45, -1.5, 1.0, 0), chest=(0, -.1), **LEGS),
 windup=dict(armR=(1.3, -.4, 1.6, .2, 0), armL=(1.3, .5, 1.6, .7, 0), chest=(0, -.15), legR=(-1.0, .1, -1.8, .1, 0), legL=(.05, .16, 0, .1, .2)),
 kick=dict(armR=(1.5, .3, 1.7, .3, 0), armL=(1.4, -.5, 1.6, -.3, 0), chest=(0, -.45), legR=(1.75, .05, 1.6, .05, 0), legL=(-.1, .16, -.1, .1, .2)),
 dust=dict(armR=(.5, .8, -.6, 1.2, 0), armL=(.5, .8, .9, 1.2, 0), **LEGS), dust2=dict(armR=(.5, .8, .9, 1.2, 0), armL=(.5, .8, -.6, 1.2, 0), **LEGS),
 inhale=dict(armR=(.9, -.4, .7, -.2, 0), armL=(.9, -.4, .7, -.2, 0), chest=(0, -.22), **LEGS),
 shout=dict(armR=(1.6, 1.0, 1.9, 1.2, 1.5), armL=(1.2, -.3, 1.0, -.2, 0), chest=(0, .5), legR=(.3, .3, 0, .2, .3), legL=(-.3, .3, -.3, .2, .3)),
 push=dict(armR=(1.8, .6, 2.6, .7, 1.5), armL=(1.8, .6, 2.6, .7, 1.5), chest=(0, -.3), **LEGS),
 stompup=dict(armR=(1.5, 0, 1.8, .3, 0), armL=(1.5, 0, 1.8, .3, 0), legR=(1.3, .1, .1, .1, 0), legL=(0, .15, 0, .1, .2)),
 star=dict(armR=(1.9, .5, 2.4, .5, .3), armL=(1.9, .1, 2.4, .3, -.3), legR=(.55, .35, 0, .35, .4), legL=(-.2, .35, -.75, .35, .3), chest=(0, -.3), twist=(.2,)),
 swim=dict(armR=(1.8, .8, 2.3, .95, .5), armL=(1.6, -.2, 1.7, -.2, -.3), legR=(-.15, .25, -.9, .2, .3), legL=(.55, .22, -.25, .18, .1), chest=(-.3, .25), twist=(.5,)),
 brace=dict(armR=(1.7, .9, 3.75, .83, .6), armL=(1.7, .9, 3.75, .83, .6), legR=(1.25, .15, -.46, .12, .1), legL=(1.0, .15, -.66, .12, .1), chest=(0, .8)),
 peek=dict(armR=(1.35, .66, 3.15, .6, .2), armL=(1.7, .87, 3.65, .81, .6), legR=(.7, .2, -.45, .17, .2), legL=(.5, .2, -.65, .16, .2), chest=(.2, .45), twist=(.25,)),
 hover=dict(armR=(1.5, .5, 2.0, .8, 1), armL=(1.5, .5, 2.0, .8, 1), legR=(.5, .3, -.4, .26, .4), legL=(.2, .27, -.65, .24, .4)),
 grab=dict(armR=(2.3, .7, 2.75, .75, .6), armL=(2.75, .35, 3.0, .45, .6), legR=(-.1, .23, -.73, .2, .26), legL=(0, .2, -.7, .18, .26), chest=(-.1, .3), twist=(.4,)),
 slump=dict(armR=(2.33, .27, 2.72, .25, 0), armL=(2.33, .27, 2.72, .25, 0), legR=(.35, .23, -.45, .18, .34), legL=(.19, .23, -.6, .18, .34), chest=(.1, .2)),
 shrug=dict(armR=(1.0, .58, 2.3, .85, 1.2), armL=(1.0, .58, 2.3, .85, 1.2), legR=(.55, .3, -.6, .24, .46), legL=(.3, .29, -.8, .24, .46), chest=(.2, -.15), twist=(-.2,)))
P['swimL'] = mirror(P['swim'])

RIVER = (-10.0, 3.0, -20.0); MEADOW = [-6, 6, 9, 0, 0, 0, 0, 1]; DAY = [-6, 5, 8]
def sky(k): return [-6, 5, 8, 0, 0, k]
rng = np.random.default_rng(4)
CL = [(rng.uniform(-2.6, 2.6), rng.uniform(0, 14), rng.uniform(-6, -2), rng.uniform(.5, 1.1)) for _ in range(8)]
def clouds(d, y=31.0, far=0.0, skip=(1,)):
    """clouds streaming past; d = distance travelled (+ falling, - rising)"""
    return [puff((x*1.3, (y0+d) % 14+y-7.5, zc-1.2-far), sc, seed=j+1) for j, (x, y0, zc, sc) in enumerate(CL) if j not in skip]
NO_CAPTION = [(W_STAY-.03, C_HALT)]
def shk(t, t0, a=.10): e = t-t0; return a*math.exp(-9*e)*math.sin(75*e) if e > 0 else 0

# ---------------------------------------------------------------- 1. hook: falling, then not
_s = STOP
H = Fall('trishanku', P, [(-9, 'star'), (_s*.18, 'swim'), (_s*.38, 'swimL'), (_s*.58, 'swim'), (_s-.6, 'brace'), (_s+.62, 'peek'), (_s+1.0, 'hover')],
         dict(eyes=[(-9, 1.3), (_s-.75, .05), (_s+.62, 1.0), (_s+1.25, 1.35)], mouth=[(-9, 1.0), (_s-.75, .5), (_s, .3), (_s+1.0, .05), (_s+1.35, .5)], brow=[(-9, 1), (_s-.75, -1), (_s+.62, .8)],
              gx=[(-9, 0), (_s+.65, lambda t: math.cos(t*13)), (_s+1.2, 0)], gy=[(-9, -1), (_s, 0), (_s+.65, lambda t: math.sin(t*13)), (_s+1.2, 0)]),
         dur=C_WISH+.1, stop=_s, brace=(_s-.75, _s+.62), jolts=(_s*.18, _s*.38, _s*.58), blinks=(_s+1.55,))
def S_hook(T, u):
    t = T; d = 9*min(t, _s)+1.4*min(t, _s)**2; sh = shk(t, _s)+(.012*math.sin(t*47) if t < _s else 0)
    z = lerp(5.9, 5.5, ease(t/_s))-.7*ease((t-_s-1.0)/.5); az = lerp(.22, .08, ease(t/_s))
    o = H.draw(t, (0, 31, 0))+clouds(d)
    return dict(cam=(z*math.sin(az)+sh, 30.7, z*math.cos(az)), tgt=(0, 31+sh, 0), fov=48, scene=10, sp=DAY, objs=o, near=7.2, lines=.1 < t < _s, flash=[(_s, .06)])

# ---------------------------------------------------------------- 2. the wish, the no, the launch
_a = W_ALIVE-C_WISH
K1 = Cast('trishanku', P, [(-9, 'stand'), (.12, 'point'), (_a-.25, 'chest')], dict(eyes=[(-9, 1.1), (_a, .9)], mouth=[(-9, .35), (_a-.1, .15)], brow=[(-9, .5), (_a, -.3)], gx=[(-9, .4), (_a-.3, 0)], gy=[(-9, 1), (_a-.3, 0)], tilt=[(-9, -.35), (_a-.3, 0)]), dur=4, blinks=(_a-.2,))
def S_wish(T, u):
    t = T-C_WISH; hop = abs(math.sin(clamp(t/1.2)*math.pi*2))*.28*(t < 1.2)
    o = [K1.draw(t, (-.35, hop, 0), .2), prop37('gate', (.75, 4.05+.05*math.sin(t*2), -3.2), -.15, .95), puff((-1.9, 4.8, -6), .9, 3)]
    if t > _a-.1: o += []
    return dict(cam=V3((.25, .8, 5.6), (.1, .95, 5.1), ease(u)), tgt=(.05, 2.0, 0), fov=50, scene=18, sp=MEADOW, objs=o, near=7.0)

_n = W_NO-C_GURU
K2 = Cast('trishanku', P, [(-9, 'beg'), (_n+.18, 'droop')], dict(eyes=[(-9, 1.25), (_n+.2, .6)], mouth=[(-9, .15), (_n+.2, .05)], brow=[(-9, 1), (_n+.2, .9)], turn=.25, gx=[(-9, .8), (_n+.25, 0)], gy=[(-9, .1), (_n+.25, -.8)], tilt=[(-9, 0), (_n+.2, .3)]), dur=4)
G2 = Cast('guru', P, [(-9, 'calm'), (_n-.12, 'halt')], dict(eyes=[(-9, .6), (_n-.05, .45)], mouth=[(-9, 0), (_n, .4), (_n+.25, 0)], brow=[(-9, 0), (_n-.1, -.6)], turn=[(-9, -.1), (_n-.35, lambda t: -.1+.42*math.sin((t-_n)*15)), (_n+.75, -.1)], gx=-.6), dur=4)
def S_guru(T, u):
    t = T-C_GURU
    return dict(cam=V3((.1, 1.25, 5.0), (.15, 1.35, 4.5), ease(u)), tgt=(.02, 1.2, 0), fov=46, scene=18, sp=MEADOW, near=6.2, objs=[K2.draw(t, (-.66, 0, .1), .55), G2.draw(t, (.68, 0, 0), -.4)])

_l = W_LAUNCH-C_SAGE
A3 = Cast('vishva', P, [(-9, 'calm'), (.1, 'rage'), (_l-.1, 'cast_')], dict(eyes=[(-9, .9), (.1, 1.2)], mouth=[(-9, .1), (.15, .5), (_l-.05, 1)], brow=-1.1, gx=-.5, gy=[(-9, 0), (_l+.1, 1)], tilt=[(-9, .1), (_l, -.3)], turn=[(-9, 0), (.15, lambda t: .06*math.sin(t*50)), (_l, 0)]), dur=4, kicks=[(_l, (0, 4, 0))])
K3 = Cast('trishanku', P, [(-9, 'droop'), (.25, 'stand'), (_l, 'rocket')], dict(eyes=[(-9, .6), (.25, 1.35)], mouth=[(-9, 0), (.35, .3), (_l, 1)], brow=[(-9, .8)], gx=.7, turn=.2), dur=4, kicks=[(_l, (0, -8, 0))])
def S_sage(T, u):
    t = T-C_SAGE; e = max(0, t-_l); y = 14*e*e+2.5*e; sq = 0
    o = [A3.draw(t, (.72, 0, 0), -.35), K3.draw(t, (-.68, y-.10*ease((t-_l+.25)/.2)*(e == 0), .05), .35*(e == 0), 1)]
    if .15 < t < _l+.3:                                                   # steam from his ears
        for i in range(3):
            a = ((t*1.7+i/3) % 1); s_ = -1 if i % 2 else 1
            o.append(puff((.72+s_*(.42+.5*a), 1.75+.5*a, 0), .05+.13*math.sin(math.pi*a), 4+i))
    if e > 0:
        o.append(prop37('flame', (-.68, y+.05, .05), 0, 1.2, q=(1.0+1.2*ease(e/.2),)))
        for i in range(5): a = i*1.26; r = .35+1.0*eo(e/.45); o.append(puff((-.68+r*math.cos(a), .12, .05+r*math.sin(a)*.8), .16+.3*eo(e/.3), 11+i))
    ty = 1.25+1.5*ease((e-.05)/.4)
    return dict(cam=(.05+shk(t, _l, .08), lerp(1.2, .9, ease(e/.3)), 5.0), tgt=(.02, ty, 0), fov=lerp(46, 56, ease(e/.4)), scene=18, sp=MEADOW, near=6.4, objs=o)

K4 = Cast('trishanku', P, [(-9, 'rocket'), (.35, 'waveA'), (.62, 'waveB'), (.89, 'waveA'), (1.16, 'waveB'), (1.45, 'rocket')], dict(eyes=[(-9, 1.2), (.3, .65)], mouth=[(-9, .8), (.3, .3)], brow=[(-9, .8), (.3, -.35)], gx=[(-9, 0)], sy=-1.4, turn=[(-9, 0), (.3, -.15)]), dur=4)
def S_fly(T, u):
    t = T-C_FLY; bob = .1*math.sin(t*5)-1.6*(1-eo(t/.35))
    o = [K4.draw(t, (0, 30.0+bob, 0), .12*math.sin(t*3), 1, 0, -.08+.06*math.sin(t*4)), prop37('flame', (0, 30.05+bob, 0), 0, 1.2, q=(1.7,))]+clouds(-(3+13*t))
    for i in range(4): a = (t*2.2+i/4) % 1; o.append(puff((.18*math.sin(i*2.4), 28.6+bob-2.2*a, -.2), .14+.32*a, 21+i))
    return dict(cam=(.9, 29.6, 5.5), tgt=(0, 30.75, 0), fov=50, scene=10, sp=DAY, objs=o, near=6.8, lines=True)

# ---------------------------------------------------------------- 3. the gods
_k = W_LOOK-C_GODS
HY = 31.0
def heaven(gx=0.0):
    return [prop37('gate', (gx, HY-.1, -4.2), 0, 2.3)]+[puff((x, HY-.42*k_, z), k_, seed=i+3) for i, (x, z, k_) in enumerate([(-1.7, -.9, 1.35), (0, -.8, 1.55), (1.7, -.9, 1.35), (-.9, .5, 1.1), (.9, .5, 1.1), (-2.9, -2.6, 1.5), (2.9, -2.6, 1.5), (0, -2.8, 1.6)])]
def god(name, tn, bl): return Cast(name, P, [(-9, 'fold')], dict(eyes=[(-9, .9), (_k-.1, 1.35)], mouth=0, brow=[(-9, 0), (_k-.1, .7)], turn=tn, gy=-.3), dur=6, blinks=bl)
GI, GA, GV = god('indra2', 0, (_k+.55,)), god('agni2', .15, (_k+.55,)), god('varuna2', -.15, (_k+.55, _k+.8))
K5 = Cast('trishanku', P, [(-9, 'waveA'), (.3, 'waveB'), (.6, 'waveA'), (.9, 'waveB'), (1.2, 'waveA'), (1.5, 'waveB'), (1.8, 'waveA')], dict(eyes=.8, mouth=.6, brow=.4, turn=.2), dur=6)
def S_gods(T, u):
    t = T-C_GODS
    o = [GI.draw(t, (0, HY, -1.0), 0, 1.12), GA.draw(t, (-1.12, HY, -1.6), .1), GV.draw(t, (1.12, HY, -1.6), -.1)]+heaven()
    o.append(K5.draw(t, (-.75, HY-.75+.55*eo(t/.3), 1.5), 2.7, .72))              # he pops up in front, waving at them
    return dict(cam=V3((.45, HY+1.35, 5.0), (.3, HY+1.5, 4.2), ease(u)), tgt=(.0, HY+1.2, -1.0), fov=48, scene=10, sp=DAY, near=8.0, objs=o)

_h = W_THREW-C_KICK
GK = Cast('indra2', P, [(-9, 'fold'), (.02, 'windup'), (_h-.03, 'kick'), (_h+.45, 'dust'), (_h+.65, 'dust2'), (_h+.85, 'dust'), (_h+1.05, 'dust2'), (_h+1.25, 'fold')], dict(eyes=[(-9, .8), (_h+.4, .5)], mouth=[(-9, 0), (_h, .5), (_h+.3, .1)], brow=[(-9, -.9), (_h+.4, -.2)], turn=.35), dur=5, blinks=(_h+.7,))
KK = Cast('trishanku', P, [(-9, 'waveA'), (_h, 'star')], dict(eyes=[(-9, .7), (_h, 1.4)], mouth=[(-9, .4), (_h, 1)], brow=[(-9, .2), (_h, 1)], turn=.3, sq=[(-9, 0), (_h, -.3), (_h+.08, .25), (_h+.3, 0)]), dur=5, kicks=[(_h, (-8, 3, 4))])
def S_kick(T, u):
    t = T-C_KICK; e = max(0, t-_h)
    x = -.42-2.5*e; y = HY+4.2*e-2.6*e*e; z = -.2-10*e                        # tumbles off into the distance, smaller and smaller
    o = [GK.draw(t, (.68, HY, -.4), -1.0, 1.12)]+heaven(.5)
    if e < 1.5: o.append(KK.draw(t, (x, y, z), .55, 1, 0, 9*e))
    if 0 < e < .5:
        for i in range(4): a = i*1.57+.4; r = .15+.8*eo(e/.4); o.append(puff((-.1+r*math.cos(a), HY+.95+r*math.sin(a), -.1), .2*(1-ease(e/.5))+.02, 31+i))
    return dict(cam=(-.1+shk(t, _h, .12), HY+1.25, 5.4-.5*ease((e-1.0)/.4)), tgt=(.05-.3*ease(e/.3)+.55*ease((e-1.0)/.4), HY+1.2, -.2), fov=48, scene=10, sp=DAY, near=6.8, objs=o, flash=[(C_KICK+_h, .05)])

# ---------------------------------------------------------------- 4. the scream, the word, the halt
F4 = Fall('trishanku', P, [(-9, 'star'), (.45, 'swim'), (.85, 'swimL'), (1.25, 'star')], dict(eyes=1.35, mouth=[(-9, 1), (.6, lambda t: .75+.25*math.sin(t*22))], brow=1, gy=-.6), dur=4, jolts=(.45, .85, 1.25), a0=20, w0=(.3, .4, -2.6))
def S_help(T, u):
    t = T-C_HELP; el = .62; G = rot(0, -el, 0); y = 31-1.1*t                 # seen from above: he drops away from us toward the clouds below
    c = np.array([0, math.sin(el), math.cos(el)])*5.6
    o = F4.draw(t, (.1, y+.6, 0), G)
    for j, (x, y0, zc, sc) in enumerate(CL): o.append(puff((x*1.6, (y0*.8+7*t) % 9+22.6, zc*.9+1.2), sc*.8, seed=j+1))
    return dict(cam=(c[0]+.4, 31+c[1], c[2]), tgt=(0, 30.6, 0), fov=50, scene=10, sp=DAY, objs=o, near=8.0, lines=True)

_y = W_STAY-C_YELL
A4 = Cast('vishva', P, [(-9, 'calm'), (.08, 'inhale'), (_y-.04, 'shout')], dict(eyes=[(-9, .8), (_y-.05, 1.35)], mouth=[(-9, .05), (_y-.03, 1.6)], brow=-1.1, gy=[(-9, .8)], tilt=[(-9, 0), (.1, -.05), (_y, -.05)], sq=[(-9, 0), (.1, .14), (_y-.03, -.12), (_y+.15, 0)]), dur=4, kicks=[(_y, (0, 2, 7))])
def S_yell(T, u):
    t = T-C_YELL; e = max(0, t-_y); z = lerp(3.5, 3.0, ease(t/max(.1, _y)))-.75*eo(e/.12)
    return dict(cam=(.12+shk(t, _y, .10), 1.35, z), tgt=(0, 1.55+shk(t, _y, .06), 0), fov=48, scene=18, sp=MEADOW, near=5.0, objs=[A4.draw(t, (0, 0, 0), .08)], big=[('STAY!', W_STAY-.02, C_HALT, .13)])

HA = .10                                                                     # he is still falling for a blink, then stops dead
D4 = C_UP-C_HALT
K6 = Fall('trishanku', P, [(-9, 'star'), (HA+.55, 'hover'), (HA+.75, 'grab'), (HA+1.35, 'slump')],
          dict(eyes=[(-9, 1.3), (HA, .05), (HA+.28, 1.3), (HA+1.3, .7)], mouth=[(-9, 1), (HA, .3), (HA+.6, .8), (HA+1.35, .1)], brow=[(-9, 1), (HA+1.3, .3)], gy=[(-9, 0), (HA+.6, 1), (HA+1.5, 0)]),
          dur=6, stop=HA, slip=HA+.3, grab=(HA+.75, HA+1.25), down=HA+1.25, a0=60, w0=(.3, .4, 5.0), blinks=(HA+1.7,))
def S_halt(T, u):
    t = T-C_HALT; e = max(0, t-HA); p = ease((e-.55)/.4)*(1-ease((e-1.5)/.3)); sh = shk(t, HA)
    o = K6.draw(t, (0, 31, 0))+clouds(5+14*min(t, HA))
    return dict(cam=(.5+sh, 30.7+1.1*p, 6.4), tgt=(0, 31-.7*p+sh, 0), fov=48, scene=10, sp=DAY, objs=o, near=7.2, flash=[(C_HALT+HA, .06)], lines=t < HA)

# ---------------------------------------------------------------- 5. stuck between them
_b = W_BACK-C_STUCK; _f = W_FALL-C_STUCK; _c2 = C_S2-C_STUCK
G5 = Cast('indra2', P, [(-9, 'fold'), (_b-.35, 'stompup'), (_b, 'stand'), (_b+.5, 'fold')], dict(eyes=[(-9, .8), (_b-.3, 1.1)], brow=-.9, gy=-1, tilt=.45, mouth=[(-9, 0), (_b-.05, .7), (_b+.3, 0)]), dur=6)
A5 = Cast('vishva', P, [(-9, 'fold'), (_f-.35, 'rage'), (_f-.05, 'push')], dict(eyes=1.0, brow=-1, gy=1, tilt=-.35, mouth=[(-9, 0), (_f-.05, .9), (_f+.4, .1)]), dur=6)
K7 = Cast('trishanku', P, [(-9, 'slump'), (_b-.5, 'push'), (_b, 'star'), (_c2+.25, 'hover'), (_f, 'star'), (_f+.7, 'slump')],
          dict(eyes=[(-9, 1.0), (_b, 1.4), (_c2+.3, 1.1), (_f, 1.4), (_f+.7, .6)], mouth=[(-9, .1), (_b, 1), (_b+.4, .2), (_f, 1), (_f+.6, .1)], brow=1, sq=[(-9, 0), (_b, -.32), (_b+.1, .2), (_b+.4, 0), (_f, -.32), (_f+.1, .22), (_f+.45, 0)], sy=lambda t: -1), dur=6, kicks=[(_b, (0, -7, 0)), (_f, (0, 7, 0))])
def S_stuck(T, u):
    t = T-C_STUCK
    up = ease((t-.1)/max(.2, _b-.1)); y = lerp(30.45, 31.45, up); roll = math.pi*(1-up)
    if t > _b:                                                                # stamped down, sinks toward the sage
        a = t-_b; y = lerp(31.45, 29.75, eo(a/max(.25, (_f-_b)*.75))); roll = -2*math.pi*eo(a/max(.3, (_f-_b)*.9))
    if t > _f:                                                                # shoved up, bounces, ends where he will stay: head down, half way
        a = t-_f; y = 30.45+.75*math.exp(-3.2*a)*math.sin(9*a)-.7*math.exp(-16*a); roll = -math.pi*3*eo(a/.7)
    o = [G5.draw(t, (.12, 32.75, -.35), -.1, .95), puff((-.75, 32.35, -.3), .95, 3), puff((.35, 32.3, .1), 1.1, 5), puff((1.4, 32.4, -.4), .9, 7),
         K7.draw(t, (0, y-.95+.15, 0), .05, .88, 0, roll, crown=False),
         prop37('peak', (0, 27.35, -.1), .4, 1.0), A5.draw(t, (0, 27.3, 0), .05, .95)]
    if 0 < t-_b < .35 or 0 < t-_f < .35:
        a = (t-_b) if t < _f else (t-_f); yy = 32.25 if t < _f else 29.6
        for i in range(4): s_ = i-1.5; o.append(puff((s_*(.3+1.2*eo(a/.3)), yy, .1), .17*(1-ease(a/.35))+.02, 41+i))
    sh = shk(t, _b, .07)+shk(t, _f, .07)
    return dict(cam=(.5, 30.6+sh, 8.6), tgt=(.03, 30.85+sh, 0), fov=50, scene=10, sp=DAY, objs=o, near=10.0)

# ---------------------------------------------------------------- 6. forever   7. the ask
def hang(face, seq, dur, blinks=()): return Cast('trishanku', P, seq, dict(dict(sy=lambda t: -1), **face), dur=dur, blinks=blinks)
K8 = hang(dict(eyes=[(-9, .8), (.9, .5)], brow=.3, mouth=.05, gy=[(-9, 0), (1.0, -1)]), [(-9, 'slump')], 5, (.55, 1.2))
def upside(k, t, y=31.0, grow=1.0, bird=1.0, look=0.0, flap=0.0, sway=.05):
    o = [k.draw(t, (0, y-.95, 0), .06*math.sin(t*1.3), 1, 0, math.pi+sway*math.sin(t*1.9), crown=False)]
    f = k.world(53)
    if grow > .02: o.append(prop37('nest', (f[0], f[1]+.12, f[2]), .3, 1.15, q=(grow, bird, look, flap)))
    return o
def S_up(T, u):
    t = T-C_UP; L = C_UPSIDE-C_UP; k = .5-.5*math.cos(2*math.pi*2.5*ease(t/L))          # two and a half days flash past
    o = upside(K8, t, grow=back(clamp((t-L*.25)/.25)), bird=back(clamp((t-L*.62)/.2)) if t > L*.62 else 0)+clouds(3, far=.4)
    return dict(cam=(.35, 31.0, 5.9), tgt=(0, 30.95, 0), fov=48, scene=10, sp=sky(k), objs=o, near=7.4)
_e = W_EVER-C_UPSIDE
K9 = hang(dict(eyes=[(-9, .9), (_e, 1.1), (_e+.5, .5)], brow=[(-9, .3), (_e, .9), (_e+.5, .1)], mouth=[(-9, .05), (_e+.5, .2), (_e+.9, .02)], gx=[(-9, 0), (.15, .4), (_e, 0)], gy=[(-9, 0), (.15, -1), (_e, 0)], sq=[(-9, 0), (_e+.45, -.05), (_e+.9, 0)]), [(-9, 'slump')], 5, (_e+.2, _e+.9))
def S_down(T, u):
    t = T-C_UPSIDE
    o = upside(K9, t, look=.7*math.sin(t*2.2), flap=max(0, math.sin((t-_e)*22))*(_e < t < _e+.5))+clouds(3, far=.4)
    return dict(cam=V3((.3, 30.8, 5.4), (.15, 30.75, 4.7), ease(u)), tgt=V3((0, 30.92, 0), (0, 30.92, 0), ease(u)), fov=48, scene=10, sp=sky(1), objs=o, near=6.4)
_q = W_STUCK-C_SEND
K10 = hang(dict(eyes=[(-9, .9), (_q, 1.15)], brow=[(-9, .2), (_q, .9)], mouth=[(-9, .1), (_q+.1, .3)], tilt=[(-9, 0), (_q, .12)]), [(-9, 'slump'), (_q-.1, 'shrug')], 6, (.7, _q+.75))
def S_send(T, u):
    t = T-C_SEND
    o = upside(K10, t, look=[-.5, .6][t > _q-.4]*1.0, flap=max(0, math.sin((t-_q)*20))*(_q < t < _q+.45))+clouds(6, far=.4)
    return dict(cam=V3((-.35, 31.0, 5.7), (-.2, 30.9, 5.1), ease(u)), tgt=(0, 30.88, 0), fov=48, scene=10, sp=DAY, objs=o, near=7.2)

CUTS = [(0, S_hook), (C_WISH, S_wish), (C_GURU, S_guru), (C_SAGE, S_sage), (C_FLY, S_fly), (C_GODS, S_gods), (C_KICK, S_kick), (C_HELP, S_help), (C_YELL, S_yell), (C_HALT, S_halt), (C_STUCK, S_stuck), (C_UP, S_up), (C_UPSIDE, S_down), (C_SEND, S_send)]
SHOTS = [Shot(a, (CUTS[i+1][0] if i+1 < len(CUTS) else TOTAL), f) for i, (a, f) in enumerate(CUTS)]
def shot_at(T):
    for i, s in enumerate(SHOTS):
        if s.t0-1e-6 <= T < s.t1-1e-6: return i
    return len(SHOTS)-1
