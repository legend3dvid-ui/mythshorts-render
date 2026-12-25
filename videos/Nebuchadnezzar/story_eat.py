# The King Who Ate Grass (Nebuchadnezzar, Daniel 4). Format: "YOU are..." -> something already wrong -> how -> worse -> the name last.
import os, json, math
import numpy as np
from kit5 import *
from act import Cast, Fall, key, mirror, rot
from stage import *

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO_NAME = 'The Richest King Eats Grass'
THUMB = (('RICHEST KING', 'EATS GRASS'), '', .42)
CAST_LOOK = True; HQ = True
CAPTION_Y = .80
YELLOW = ('you', 'grass', 'cow', 'forgot', 'feathers', 'claws', 'cows', 'crown', 'nebuchadnezzar')
class Shot:
    def __init__(s, t0, t1, fn, grade='pop'): s.t0, s.t1, s.fn, s.grade = t0, t1, fn, grade
_T = {d['id']: (d['start'], d['end']) for d in json.load(open(os.path.join(HERE, 'voice', 'vo_timing.json')))}
_W = [(w['start'], w['end'], w['word'].strip().lower().strip(',.!?')) for s in json.load(open(os.path.join(HERE, 'voice', 'vo_words.json'), encoding='utf-8')) for w in s['words']]
TOTAL = round(_T['07_name'][1]+1.0, 2)
def wt(word, after=0.0):
    for a, b, w in _W:
        if a >= after-.05 and w.startswith(word): return a
    raise KeyError(word)
def st(sec): return _T[sec][0]-.08

C_EAT = wt('and', 0)-.05; W_GRASS = wt('grass', C_EAT)
C_DREAM = st('02_dream'); W_DREAM = wt('dream', C_DREAM); C_WISE = wt('a', W_DREAM+.1)-.08; W_WARN = wt('warned', C_WISE); C_COW = wt('or', W_WARN)-.08; W_COW = wt('cow', C_COW)
C_FORGOT = st('03_roof'); W_FORGOT = wt('forgot', C_FORGOT); C_ROOF = wt('you', W_FORGOT)-.10; C_LOOK = wt('look', C_ROOF)-.08; W_BUILT = wt('built', C_LOOK); W_BEAM = W_BUILT+.42
C_MOO = st('04_moo'); W_SENT = wt('sentence', C_MOO); W_MOO = _T['04_moo'][1]+.22
C_HAIR = st('05_seven'); W_FEATH = wt('feathers', C_HAIR); C_NAILS = wt('your', W_FEATH)-.10; W_CLAWS = wt('claws', C_NAILS); C_SEVEN = wt('for', W_CLAWS)-.10; C_PARTY = wt('your', C_SEVEN)-.08; W_COWS = wt('cows', C_PARTY)
C_SKY = st('06_back'); W_UP = wt('up', C_SKY); W_SKY = wt('sky', C_SKY); C_MIND = wt('and', W_SKY)-.10; W_BACK = wt('back', C_MIND); W_SO = wt('so', W_BACK); W_CROWN = wt('crown', W_SO)
C_NAME = st('07_name'); W_KING = wt('king', C_NAME)

SUN = [-7, 6.2, 2.2, 0, 0, 0, 0, 1]
def season(k): return [-7, 6.2, 2.2, 0, 0, 0, k, 1]            # 0 summer 1 autumn 2 winter 3 spring
R = 6.0                                                          # height of the palace roof
P.update(
 four=dict(armR=(.12, 1.42, .05, 1.5, 0), armL=(.12, 1.42, .05, 1.5, 0), legR=(1.5, .15, .05, .1, .1), legL=(1.5, .15, .05, .1, .1), chest=(0, -.15)),
 fourA=dict(armR=(.12, 1.42, .05, 1.5, 0), armL=(.10, 1.05, .0, 1.25, 0), legR=(1.25, .15, -.2, .1, .1), legL=(1.6, .15, .15, .1, .1), chest=(.10, -.15)),
 lie=dict(armR=(.6, .1, .5, .2, 0), armL=(.6, .1, .5, .2, 0), legR=(.12, .16, .02, .12, .5), legL=(.02, .2, .0, .14, .5)),
 wag=dict(armR=(1.3, .7, 2.9, .5, 0), armL=(.7, .1, -.6, .5, 0), chest=(0, .15), **LEGS), wag2=dict(armR=(1.3, .7, 2.3, .6, 0), armL=(.7, .1, -.6, .5, 0), chest=(0, .22), **LEGS),
 hold=dict(armR=(.5, .55, 1.6, 1.0, 0), armL=(.45, .4, 1.2, 1.0, 0), chest=(0, -.1), **LEGS),
 slapA=dict(armR=(1.5, .5, 2.7, .4, 0), armL=(.6, .5, -1.3, .9, 0), chest=(0, -.35), legR=(1.35, .3, -.1, .1, .2), legL=(1.3, .3, -.1, .1, .2)),
 slapB=dict(armR=(.25, .95, .0, 1.2, 0), armL=(.6, .5, -1.3, .9, 0), chest=(0, .45), legR=(1.45, .3, .0, .1, .2), legL=(1.3, .3, -.1, .1, .2)),
 claws=dict(armR=(.55, .75, 3.0, .55, 1.4), armL=(.55, .75, 3.0, .55, 1.4), chest=(0, -.1), **LEGS),
 tray=dict(armR=(.5, .9, .9, 1.35, 0), armL=(.5, .9, .9, 1.35, 0), chest=(0, -.12), **LEGS),
 seat=dict(armR=(.45, .5, .25, 1.15, 0), armL=(.45, .5, .25, 1.15, 0), legR=(1.35, .28, .0, .1, .2), legL=(1.35, .28, .0, .1, .2)),
 sneak=dict(armR=(.45, .5, .25, 1.15, 0), armL=(.35, .7, -.9, 1.0, 0), chest=(-.06, .1), legR=(1.35, .28, .0, .1, .2), legL=(1.35, .28, .0, .1, .2)),
 feed=dict(armR=(.45, .5, .25, 1.15, 0), armL=(.75, .75, 3.95, .75, 0), chest=(0, .08), legR=(1.35, .28, .0, .1, .2), legL=(1.35, .28, .0, .1, .2)))
def cow(x, y, z, yaw, s=1.0, down=0, turn=0, chew=0, crown=0, hat=0, sit=0, gx=0, gy=0, eyes=1.05, tilt=0, grass=0, leg=0, pitch=0):
    return prop37('cow', (x, y, z), yaw, s, pitch, q=(down, turn, chew, crown, hat, sit, gx, gy, eyes, tilt, grass, leg))
def blink(t, *at): return any(b < t < b+.13 for b in at)
CH = 13.0                                                        # chewing speed, king and cow in time with each other
def munch(t): return .16+.30*(.5+.5*math.sin(t*CH))
def fours(c, t, x, y, z, yaw, crown=True, sc=1.0, **k): return c.draw(t, (x, y-.35*sc, z), yaw, sc, pitch=k.pop('pitch', 1.45), crown=crown, **k)
def dust(t, x, y, z, n=5, r=.8, size=.24, seed=31):
    if not 0 < t < .5: return []
    return [puff((x+(.3+r*eo(t/.4))*math.cos(i*6.283/n), y+.1, z+(.3+r*eo(t/.4))*math.sin(i*6.283/n)*.8), size*(1-ease(t/.5))+.02, seed+i) for i in range(n)]

# ---------------------------------------------------------------- 1. the richest king on earth, on all fours
K1 = Cast('nebu', P, [(-9, 'four'), (.05, 'fourA'), (.35, 'four'), (.75, 'fourA'), (1.1, 'four')], dict(eyes=[(-9, 1.0), (.9, .8)], mouth=[(-9, munch)], brow=.3, tilt=-1.12, graze=1, gy=.25, gx=[(-9, 0), (.8, .5)], turn=[(-9, .05), (.9, .25)]), dur=4, blinks=(.62,))
def S_hook(T, u):
    t = T; o = [fours(K1, t, lerp(-.35, -.12, ease(t/1.2)), 0, lerp(-.25, .1, ease(t/1.2)), .32), cow(1.0, 0, -1.7, -.5, 1.0, turn=-.1, chew=t*CH, eyes=.05 if blink(t, 1.1) else 1.1, gx=-.6, gy=-.3, grass=1)]
    return dict(cam=V3((.58, .42, 3.75), (.45, .50, 3.35), ease(u)), tgt=V3((.14, .98, 0), (.14, 1.02, 0), u), fov=50, scene=18, sp=SUN, objs=o, near=5.6)
_g = W_GRASS-C_EAT
K2 = Cast('nebu', P, [(-9, 'four')], dict(eyes=[(-9, .85), (_g+.35, 1.25)], mouth=[(-9, munch), (_g+.42, .05), (_g+1.0, munch)], brow=[(-9, -.1), (_g+.35, .9)], tilt=[(-9, -.95), (_g+.4, -1.15)], graze=1, turn=[(-9, 0), (_g+.4, .5)], gx=[(-9, .2), (_g+.4, .3)]), dur=4)
def S_eat(T, u):
    t = T-C_EAT; stare = t > _g+.30
    o = [fours(K2, t, -.92, 0, -.10, .98), cow(1.18, 0, -.25, -.92, .98, down=.42-.16*ease((t-_g-.3)/.3), turn=-.10, chew=t*CH if not stare else 2.0, eyes=(.05 if blink(t, _g+.75) else 1.25) if stare else .7, gx=-.4, gy=-.1, grass=1, tilt=.22*ease((t-_g-.45)/.25))]
    return dict(cam=V3((.10, .62, 4.9), (.06, .74, 4.0), ease((t-.1)/(_g+.5))), tgt=V3((0, .92, 0), (.05, .90, 0), ease(t/_g)), fov=50, scene=18, sp=SUN, objs=o, near=6.0)

# ---------------------------------------------------------------- 2. the dream and the warning
_d = W_DREAM-C_DREAM
K3 = Cast('nebu', P, [(-9, 'lie'), (_d+.18, 'recoil')], dict(eyes=[(-9, .05), (_d+.15, 1.4)], mouth=[(-9, lambda t: .15+.25*abs(math.sin(t*2.6))), (_d+.18, 1.0)], brow=[(-9, .2), (_d+.15, 1)], gy=[(-9, .6)], turn=.95), dur=5)
def S_dream(T, u):
    t = T-C_DREAM; y = HY+.02*math.sin(t*2.6); e = ease((t-.35)/(_d-.15))
    o = [K3.draw(t, (-.50, y-.35, .1), -1.571, 1.0, pitch=-1.42), puff((-.75, HY-.38, .1), .95, 3), puff((.05, HY-.45, .1), 1.05, 4), puff((.85, HY-.38, .1), .95, 5)]
    o += [cow(lerp(2.3, .72, e), HY+1.28+.09*math.sin(t*3), -.35, -.80, .80, down=.62*e, turn=-.15, chew=t*CH, crown=1, eyes=1.1, gx=-.4, gy=-.8, grass=1, pitch=0)]
    o += [puff((-2.2, HY-1.2, -2.6), 1.7, 6), puff((2.3, HY-1.1, -2.9), 1.8, 7), puff((0, HY-1.7, -3.4), 2.0, 8)]
    return dict(cam=V3((.25, HY+1.15, 5.3), (.08, HY+1.1, 4.9), ease(u)), tgt=(.02, HY+.92, 0), fov=50, scene=10, sp=sky(1.0), objs=o, near=6.4)
def palace(cx=3.2, cz=-15.5, s=1.25, yaw=.0): return [prop37('roof', (0, R, 0), 0, 1), prop37('city', (cx, 0, cz), yaw, s)]
_wn = W_WARN-C_WISE
D4 = Cast('daniel', P, [(-9, 'walkA'), (.16, 'walkB'), (.34, 'stand'), (_wn-.1, 'wag')]+[(_wn+.14+.17*i, 'wag2' if i % 2 == 0 else 'wag') for i in range(9)], dict(eyes=1.0, mouth=[(-9, .1), (_wn, lambda t: .15+.4*abs(math.sin(t*9)))], brow=[(-9, .2), (_wn, -.6)], turn=-.35, gx=-.5), dur=5, blinks=(.5,))
K4 = Cast('nebu', P, [(-9, 'seat')], dict(eyes=[(-9, .6)], mouth=[(-9, 0), (_wn+.5, .5), (_wn+1.0, 0)], brow=[(-9, -.1), (_wn+.3, .5)], tilt=[(-9, -.05)], turn=.25, gx=.5), dur=5, blinks=(.9,))
def S_warn(T, u):
    t = T-C_WISE; z = lerp(2.0, 1.05, eo(t/.45))
    o = palace(-3.6)+[prop37('throne', (-.72, R, -.9), .22, 1.05), K4.draw(t, (-.70, R-.10, -.72), .25), D4.draw(t, (lerp(1.9, .86, eo(t/.45)), R+.08*abs(math.sin(t*18))*(t < .45), .25), -.30, 1.0)]
    return dict(cam=V3((.40, R+1.05, 5.0), (.28, R+1.15, 4.6), ease(u)), tgt=(.06, R+1.18, 0), fov=50, scene=18, sp=SUN, objs=o, near=6.6)
_c = W_COW-C_COW
_lg = [(_c+.22+.15*i, 'slapA' if i % 2 == 0 else 'slapB') for i in range(9)]
K5 = Cast('nebu', P, [(-9, 'seat')]+_lg, dict(eyes=[(-9, .9), (_c, 1.3), (_c+.25, .05)], mouth=[(-9, 0), (_c, .3), (_c+.22, lambda t: 1.0+.3*math.sin(t*28))], brow=[(-9, .2), (_c, .9)], gx=[(-9, .5)], tilt=[(-9, 0), (_c+.25, lambda t: -.22+.16*math.sin(t*21))]), dur=5)
D5 = Cast('daniel', P, [(-9, 'hold')], dict(eyes=[(-9, 1.0), (_c+.5, .55)], mouth=[(-9, .4), (_c+.3, 0)], brow=[(-9, .3), (_c+.4, -.7)], turn=[(-9, .3), (_c+.45, -.7)], gx=[(-9, 0), (_c+.45, -.8)]), dur=5, blinks=(_c+.8,))
def S_sign(T, u):
    t = T-C_COW; up = back(clamp((t-_c+.42)/.30))
    o = palace(-3.6)+[prop37('throne', (-.62, R, -1.25), .1, 1.05), K5.draw(t, (-.60, R-.10+.04*abs(math.sin(t*21))*(t > _c+.22), -1.07), .1), D5.draw(t, (1.12, R, .10), -.25, 1.0)]
    if up > .02: o.append(prop37('sign', (.36, R+lerp(-.9, 1.02, up), .98), -.10+.05*math.sin(t*6)*math.exp(-2*max(0, t-_c)), .82))
    return dict(cam=V3((.05, R+1.10, 5.0), (.12, R+1.15, 4.6), ease(u)), tgt=(.16, R+1.12, 0), fov=50, scene=18, sp=SUN, objs=o, near=6.4)

# ---------------------------------------------------------------- 3. he forgets, and boasts
_f = W_FORGOT-C_FORGOT
K6 = Cast('nebu', P, [(-9, 'windup'), (_f-.02, 'kick'), (_f+.42, 'dust'), (_f+.56, 'dust2')], dict(eyes=.9, mouth=[(-9, .1), (_f, .6)], brow=[(-9, -.6), (_f+.2, 0)], turn=.2), dur=3)
def S_forgot(T, u):
    t = T-C_FORGOT; e = max(0, t-_f-.03); o = palace(3.4)+[K6.draw(t, (-.42, R, -.1), .85)]
    o.append(prop37('sign', (.42+5.5*e, R+.98+4.6*e-4.5*e*e, .25-7.5*e), .1+5*e, .82, 9*e))
    if 0 < e < .3: o += [puff((.35, R+.5, .3), .22*(1-e/.3)+.02, 5)]
    return dict(cam=V3((-.2, R+.85, 4.4), (-.05, R+1.0, 4.2), ease(u)), tgt=V3((.05, R+1.05, 0), (.12, R+1.25, 0), ease(e/.4)), fov=50, scene=18, sp=SUN, objs=o, near=6.0)
_r = C_LOOK-C_ROOF
K7 = Cast('nebu', P, [(-9, 'walkA'), (.18, 'walkB'), (.36, 'stand'), (.62, 'welcome')], dict(eyes=1.0, brow=.2, tilt=[(-9, 0), (.6, -.15)]), dur=4)
def S_roof(T, u):
    t = T-C_ROOF; z = lerp(.4, -1.75, eo(t/.6)); o = palace(1.6, -17, 1.35)+[K7.draw(t, (-.55, R+.07*abs(math.sin(t*17))*(t < .55), z), 3.05)]
    return dict(cam=V3((.55, R+1.25, 1.9), (.35, R+2.0, 2.5), ease(u)), tgt=V3((-.1, R+1.3, -3), (.15, R+1.15, -4), ease(u)), fov=56, scene=18, sp=SUN, objs=o, near=4.9)
_b = W_BUILT-C_LOOK; _bm = W_BEAM-C_LOOK
K8 = Cast('nebu', P, [(-9, 'present'), (.45, 'welcome'), (_b-.45, 'crossed'), (_b+.05, 'chest'), (_bm, 'recoil')], dict(eyes=[(-9, .7), (.45, 1.0), (_b-.3, .5), (_bm-.12, 1.4)], mouth=[(-9, lambda t: .15+.5*abs(math.sin(t*8.5))), (_bm-.05, 1.0)], brow=[(-9, -.2), (_bm-.12, 1)], turn=[(-9, .35), (.45, -.2), (_b-.4, 0)], tilt=[(-9, -.08), (_b-.3, -.22)], gy=[(-9, 0), (_bm-.12, 1)]), dur=4, blinks=(.4,))
def S_look(T, u):
    t = T-C_LOOK; e = t-_bm; o = palace(2.3, -15, 1.25)+[K8.draw(t, (-.12, R, 0), .05)]
    if e > 0: o.append(prop37('beam', (-.12, R, 0), 0, 1, q=(.75*min(1, .12+e/.07),))); o += dust(e, -.12, R, .4, 7, 1.3, .3)
    return dict(cam=V3((.30, R+.42, 3.9), (.12, R+.48, 3.35), ease(t/_b)) if e < 0 else (.12+shk(e, 0, .12), R+.6, 4.2), tgt=(.03, R+1.42, 0), fov=52, scene=18, sp=SUN, objs=o, near=5.6, flash=[(W_BEAM-.03, .12)])

# ---------------------------------------------------------------- 4. moo
_s, _m = W_SENT-C_MOO, W_MOO-C_MOO
def moo_mouth(t): e = t-_m; return .1+1.15*ease(e/.12)*(1-ease((e-.75)/.15))
K9 = Cast('nebu', P, [(-9, 'four'), (_m-.2, 'fourA'), (_m, 'four')], dict(eyes=[(-9, 1.3), (.55, .9), (_m-.05, .5), (_m+.85, 1.45)], mouth=[(-9, 0), (.45, lambda t: .3*abs(math.sin(t*11))), (_s, 0), (_m, moo_mouth)], brow=[(-9, 1), (_m-.1, .3), (_m+.85, 1)], tilt=[(-9, -.9), (_m-.05, -1.45), (_m+.9, -1.0)], gx=[(-9, -.6), (.4, .6), (.8, 0), (_m+.95, .9)], turn=[(-9, -.3), (.4, .3), (.8, 0), (_m+1.1, .5)]), dur=5, blinks=(.3, _m+1.2))
def S_moo(T, u):
    t = T-C_MOO; e = t-_m; o = palace(2.3, -15, 1.25)+[fours(K9, t, -.12, R, .1, .35)]
    w = .75*(1-ease(t/.22)); c = back(clamp((e-.88)/.25))
    if w > .02: o.append(prop37('beam', (-.12, R, -1.5), 0, 1, q=(w,)))
    if c > .02: o.append(cow(1.05, R-1.05+1.02*c, -3.35, -.25, .92, chew=0, eyes=1.25 if not blink(t, _m+1.35) else .05, gx=-.5, gy=-.3, tilt=.12*math.sin(e*5)))       # and somebody answers
    return dict(cam=V3((.55, R+.62, 3.7), (.42, R+.72, 3.45), ease(t/(_m+.1))), tgt=V3((.05, R+1.0, 0), (.16, R+1.12, 0), ease(u)), fov=50, scene=18, sp=SUN, objs=o, near=5.2, big=[('MOO?', W_MOO, W_MOO+.85, .10, .22), ('MOO!', W_MOO+.95, W_MOO+1.75, .10, .22)])

# ---------------------------------------------------------------- 5. seven years
_h = W_FEATH-C_HAIR
KH = Cast('nebu', P, [(-9, 'stand'), (_h-.35, 'chest'), (_h, 'star'), (_h+.4, 'recoil')], dict(eyes=[(-9, .9), (_h-.3, .5), (_h, 1.4)], mouth=[(-9, .1), (_h, .9)], brow=[(-9, 0), (_h-.3, -.5), (_h, 1)], hair=[(-9, 0), (.25, .12), (_h-.35, .22), (_h-.02, 1.0)], sq=[(-9, 0), (_h-.25, -.22), (_h, .18), (_h+.14, 0)], gx=[(-9, 0), (_h+.2, 1)]), dur=4)
def S_hair(T, u):
    t = T-C_HAIR; e = max(0, t-_h); yaw = -.35+2.7*ease((e-.12)/.42)
    o = [KH.draw(t, (-.12, 0, .1), yaw, crown=False), cow(1.15, 0, -1.6, -.5, 1.0, turn=-.1, chew=t*CH if t < _h else 1, crown=1, eyes=1.2, gx=-.6, grass=1)]
    for i in range(7):
        a = i*.9+.3
        if 0 < e < .9: o.append(prop37('feather', (-.12+(.3+1.5*eo(e/.8))*math.cos(a), 1.7+.9*math.sin(a)*eo(e/.5)-.9*e*e, .3+.25*math.sin(a*3)), 2*e+i, 1.25*(1-ease((e-.6)/.3))+.02, 4*e+i))
    return dict(cam=V3((-.35, 1.0, 4.6), (-.15, 1.15, 4.3), ease(u)), tgt=(.10, 1.25, 0), fov=50, scene=18, sp=season(1), objs=o, near=5.4)
_n = W_CLAWS-C_NAILS
KNl = Cast('nebu', P, [(-9, 'claws')], dict(eyes=[(-9, .9), (_n-.05, 1.4)], mouth=[(-9, 0), (_n, .8)], brow=[(-9, .2), (_n, 1)], hair=1, nails=[(-9, .05), (.3, .2), (_n-.05, 1.25), (_n+.15, 1.05)], gx=[(-9, -1), (.5, 1), (_n, 0)], gy=.1, tilt=.05), dur=3)
def S_nails(T, u):
    t = T-C_NAILS; e = max(0, t-_n); o = [KNl.draw(t, (0, 0, 0), .0, crown=False), cow(1.35, 0, -2.0, -.55, 1.0, turn=0, crown=1, chew=t*CH, eyes=.7, gx=-.6, grass=1)]
    return dict(cam=V3((.10+shk(e, .001, .04), 1.35, 3.6), (.05, 1.4, 3.1), ease(t/_n)), tgt=(0, 1.42, 0), fov=52, scene=18, sp=season(1), objs=o, near=4.2)
KS7 = Cast('nebu', P, [(-9, 'four')], dict(eyes=.7, mouth=munch, brow=0, tilt=-1.1, graze=1, hair=1, nails=1, turn=.12), dur=3)
def S_seven(T, u):
    t = T-C_SEVEN; L = C_PARTY-C_SEVEN; k = int(t/(L/6)); s = (2, 3, 0, 1, 2, 3)[min(5, k)]; f = t-k*L/6
    o = [fours(KS7, t, -.62, .03*abs(math.sin(t*9)), .25, .45, crown=False), cow(.68, 0, -.25, -.35, 1.0, down=.12, turn=-.05, chew=t*CH, crown=1, eyes=.7, grass=1)]
    rr = np.random.default_rng(s*7+k)
    for i in range(14 if s in (1, 2, 3) else 0):
        x, y, z = rr.uniform(-1.6, 1.6), rr.uniform(0, 2.6), rr.uniform(-1.2, 1.6); y = (y-1.3*t) % 2.7
        o.append(puff((x, y, z), .045, i) if s == 2 else prop37('feather', (x+.1*math.sin(t*5+i), y, z), i+t*2, .55, i+t*3) if s == 1 else prop37('tuft', (x, y, z), i, .18))
    return dict(cam=(.12, .72, 3.95), tgt=(.03, .86, 0), fov=50, scene=18, sp=season(s), objs=o, near=5.4)
_co = W_COWS-C_PARTY; _bl = _co+.72
KP = Cast('nebu', P, [(-9, 'star'), (.25, 'welcome'), (.5, 'star'), (.75, 'welcome'), (_co+.1, 'stand'), (_bl-.05, 'shout'), (_bl+.45, 'star')], dict(eyes=[(-9, 1.0), (_bl-.05, .3), (_bl+.45, .05)], mouth=[(-9, .8), (_bl-.3, .1), (_bl, .55), (_bl+.45, 1.0)], brow=.4, hair=1, nails=1, hat=1, tilt=[(-9, 0), (_bl-.4, -.2), (_bl, .4), (_bl+.45, -.1)]), dur=4)
def S_party(T, u):
    t = T-C_PARTY; e = t-_bl; hop = lambda k: .09*abs(math.sin(t*10+k))*(t < _co+.1 or e > .45)
    o = [KP.draw(t, (0, hop(0), -.55), 0, 1.0, crown=False), prop37('cake', (0, 0, .75), .2, 1.12, q=(1 if e < .12 else 0,)),
         cow(-1.18, hop(1), -.35, .75, .95, down=.05, turn=.1, chew=t*CH, hat=1, eyes=1.1, gx=.5, tilt=.15*math.sin(t*10)), cow(1.18, hop(2), -.35, -.75, .95, down=.05, turn=-.1, chew=t*CH, crown=1, eyes=.05 if e > .5 else 1.0, gx=-.5, tilt=-.15*math.sin(t*10)), cow(.95, hop(3), -2.3, -.3, 1.0, chew=t*CH, hat=1, eyes=1.1, leg=.5+.5*math.sin(t*10))]
    if 0 < e < .5: o += [puff((.14*(i-1)+.05*math.sin(9*e+i), .86+.5*e, .80), .05*(1-e/.5)+.008, 60+i) for i in range(3)]
    for i in range(16):
        x = 1.5*math.sin(i*2.4); y = 2.7-((t*1.1+i*.37) % 2.6); o.append(prop37('note' if False else 'feather', (x+.1*math.sin(t*4+i), y, .2+.9*math.cos(i*1.7)), t*3+i, .42, t*4+i))
    return dict(cam=V3((.2, 1.0, 4.4), (.05, 1.05, 3.9), ease(u)), tgt=(0, 1.02, 0), fov=52, scene=18, sp=season(3), objs=o, near=6.4)

# ---------------------------------------------------------------- 6. he looks up
_up, _sk = W_UP-C_SKY, W_SKY-C_SKY
KU = Cast('nebu', P, [(-9, 'four')], dict(eyes=[(-9, .6), (_up-.1, 1.1), (_sk+.1, 1.35)], mouth=[(-9, munch), (_up-.05, .32)], brow=[(-9, -.1), (_up, .6), (_sk+.1, .9)], tilt=[(-9, -.95), (_up-.05, -1.55)], gy=[(-9, -.2), (_up-.1, 1)], graze=1, hair=1, nails=1), dur=4)
def S_sky(T, u):
    t = T-C_SKY; p = ease((t-_up+.15)/.7)
    o = [fours(KU, t, -.28, 0, .1, .55, crown=False, breathe=t < _up), cow(1.0, 0, -1.15, -.45, 1.0, down=.55*(1-ease((t-_sk)/.35)), turn=-.3*ease((t-_sk)/.35), chew=t*CH if t < _sk else 1, crown=1, eyes=1.0, gx=-.7*ease((t-_sk)/.3), gy=.2, grass=1)]
    return dict(cam=V3((.55, 1.15, 3.9), (.75, .32, 3.5), p), tgt=V3((.05, .72, 0), (.05, 1.28, 0), p), fov=52, scene=18, sp=season(0), objs=o, near=5.2)
_mb, _cr = W_BACK-C_MIND, W_CROWN-C_MIND
KM = Cast('nebu', P, [(-9, 'droop'), (_mb-.02, 'star'), (_mb+.5, 'claws'), (_cr-.55, 'stand'), (_cr+.12, 'chest')], dict(eyes=[(-9, .35), (_mb-.05, 1.35), (_mb+.55, 1.0), (_cr-.3, 1.2), (_cr+.15, .6)], mouth=[(-9, .2), (_mb, .8), (_mb+.6, .1), (_cr+.12, .6)], brow=[(-9, .2), (_mb, .9), (_cr+.15, 0)], hair=[(-9, 1), (_mb, 0)], nails=[(-9, 1), (_mb, 0)], graze=[(-9, 1), (_mb-.05, 0)], gx=[(-9, 0), (_mb+.55, -1), (_mb+.8, 1), (_cr-.4, .5)], gy=[(-9, 0), (_cr-.4, 1), (_cr+.1, 0)], sq=[(-9, 0), (_mb-.22, -.2), (_mb, .2), (_mb+.15, 0), (_cr, -.25), (_cr+.12, .08), (_cr+.25, 0)]), dur=5, blinks=(_mb+.7,))
def S_mind(T, u):
    t = T-C_MIND; e = max(0, t-_mb); on = t >= _cr; f = clamp((t-_cr+.55)/.55); has = f <= 0
    o = [KM.draw(t, (-.32, 0, .1), .12, crown=on), cow(1.02, 0, -.55, -.45, 1.0, turn=-.25, chew=1, crown=1 if has else 0, eyes=1.0 if has else 1.3, gx=-.4 if has else -.7, gy=0 if has else .9*(1-f), tilt=-.1)]
    if e > 0:
        for i in range(16):
            a = i*.785+.2; v = 1.0+.5*((i*7) % 5)/5; s = 1.5*(1-ease((e-.7)/.4))*ease(e/.14)
            if s > .02: o.append(prop37('feather', (-.32+v*1.5*(1-math.exp(-3*e))*math.cos(a), 1.75+v*1.2*(1-math.exp(-3*e))*math.sin(a)-.8*e*e, .1+.5*math.sin(i*2.1)), 3*e+i, s, 5*e+i))
    if 0 < f < 1: h = V3((.86, 1.62, -.3), (-.30, 2.02, .1), ease(f)); o.append(prop37('crown', (h[0], h[1]+1.0*4*f*(1-f)*.55, h[2]), 6*f, .66+.34*f, 6.283*f))
    q = ease((t-_mb+.1)/.4)
    return dict(cam=V3((-.05, 1.2, 3.0), (.22, 1.12, 4.1), q), tgt=V3((-.25, 1.45, 0), (.22, 1.32, 0), q), fov=50, scene=18, sp=season(0), objs=o, near=5.6)

# ---------------------------------------------------------------- 7. the name, always last
_k = W_KING-C_NAME
KN = Cast('nebu', P, [(-9, 'seat'), (_k-.35, 'sneak'), (_k+.25, 'feed'), (_k+1.0, 'seat')], dict(eyes=[(-9, .8), (_k-.4, .5), (_k+.3, .9), (_k+1.0, .55)], mouth=[(-9, .2), (_k-.3, 0), (_k+.2, .9), (_k+.45, munch)], brow=[(-9, 0), (_k-.4, .5), (_k+1.0, 0)], turn=[(-9, -.45), (_k-.5, .35), (_k+.2, 0)], gx=[(-9, -.8), (_k-.4, 1), (_k+.2, 0), (_k+1.0, .8)], graze=[(-9, 0), (_k+.42, 1)]), dur=6, blinks=(.6, _k+1.4))
SV = Cast('servant', P, [(-9, 'tray')], dict(eyes=[(-9, .9), (_k+.45, 1.4)], mouth=[(-9, .3), (_k+.5, .7)], brow=[(-9, .3), (_k+.45, 1)], turn=.25, gx=.5), dur=6, blinks=(.4,))
def S_name(T, u):
    t = T-C_NAME; x = lerp(-2.2, -1.12, eo(t/.5)); e = t-_k
    o = palace(.4, -15, 1.25)+[prop37('throne', (-.10, R, -.75), .06, 1.05), prop37('throne', (1.10, R, -.75), -.22, 1.05), KN.draw(t, (-.09, R-.10, -.57), .06),
        cow(1.08, R+.53, -.62, -.22, 1.02, turn=-.55*ease((e+.3)/.3)*(1-ease((e-.75)/.3)), chew=t*CH if e > .9 else 1.2, sit=1, eyes=.05 if blink(t, .7, _k+.6) else 1.0, gx=-.8*ease((e+.3)/.3)*(1-ease((e-.75)/.3)), grass=1 if e > .9 else 0),
        SV.draw(t, (x, R+.05*abs(math.sin(t*18))*(t < .5), .15), .75, .92)]
    a = SV.world(35); b = SV.world(41); o.append(prop37('feast', tuple((a+b)/2+np.array([.05, .10, .05])), .7, .86))
    if -.2 < e < .5: h = KN.world(41); o.append(prop37('tuft', (h[0], h[1]+.05, h[2]+.08), 0, .9*back(clamp((e+.2)/.2))*(1-ease((e-.38)/.1))+.02))
    return dict(cam=V3((.10, R+1.05, 5.9), (.16, R+1.12, 5.4), ease(u)), tgt=(.12, R+1.22, 0), fov=52, scene=18, sp=SUN, objs=o, near=6.0, big=[('KING', W_KING, 99, .07, .17), ('NEBUCHADNEZZAR', W_KING+.25, 99, .165, .108)])
NO_CAPTION = [(W_KING-.03, 99)]

CUTS = [(0, S_hook), (C_EAT, S_eat), (C_DREAM, S_dream), (C_WISE, S_warn), (C_COW, S_sign), (C_FORGOT, S_forgot), (C_ROOF, S_roof), (C_LOOK, S_look), (C_MOO, S_moo), (C_HAIR, S_hair), (C_NAILS, S_nails), (C_SEVEN, S_seven), (C_PARTY, S_party), (C_SKY, S_sky), (C_MIND, S_mind), (C_NAME, S_name)]
SHOTS = [Shot(a, (CUTS[i+1][0] if i+1 < len(CUTS) else TOTAL), f) for i, (a, f) in enumerate(CUTS)]
def shot_at(T):
    for i, s in enumerate(SHOTS):
        if s.t0-1e-6 <= T < s.t1-1e-6: return i
    return len(SHOTS)-1
