# The King Who Came Home Too Late (Kakudmi). Format: "YOU are..." -> something already wrong -> how -> worse -> the name last.
import os, json, math
import numpy as np
from kit5 import *
from act import Cast, Fall, key, mirror, rot
from stage import *
MEADOW = [-7, 6.2, 2.2, 0, 0, 0, 0, 1]; DAY = [-7, 6, 2.5]
HQ = True

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO_NAME = 'You Came Home Too Late'
THUMB = (('EVERYONE YOU KNOW', 'IS DEAD'), '', .66)
CAST_LOOK = True
FIX = {'one': 'one'}
CAPTION_Y = .80
YELLOW = ('you', 'dead', 'laughing', 'shrunk', 'giant', 'kakudmi')

P['carry2'] = dict(armR=(.75, .75, 1.3, 1.1, 0), armL=(.6, .3, -.9, .8, 0), chest=(0, -.2), **LEGS)
class Shot:
    def __init__(s, t0, t1, fn, grade='pop'): s.t0, s.t1, s.fn, s.grade = t0, t1, fn, grade
_T = {d['id']: (d['start'], d['end']) for d in json.load(open(os.path.join(HERE, 'voice', 'vo_timing.json')))}
_W = [(w['start'], w['end'], w['word'].strip().lower().strip(',.!?')) for s in json.load(open(os.path.join(HERE, 'voice', 'vo_words.json'), encoding='utf-8')) for w in s['words']]
TOTAL = round(_T['07_name'][1]+.75, 2)
def wt(word, after=0.0, dflt=None):
    for a, b, w in _W:
        if a >= after-.05 and w.startswith(word): return a
    raise KeyError(word) if dflt is None else dflt
def st(sec): return _T[sec][0]-.08

C_EVERY = wt('everyone', 0)-.12; W_DEAD = wt('dead', C_EVERY)
C_ASK = st('02_wait'); W_ASK = wt('ask', C_ASK); W_DAU = wt('daughter', W_ASK); C_SONG = wt('but', W_DAU)-.08; W_SO = wt('so', C_SONG); W_WAIT = wt('waited', W_SO)
C_END = st('03_laugh'); W_ENDS = wt('ends', C_END); C_READ = wt('you', W_ENDS)-.08; W_LIST = wt('list', C_READ); C_LAUGH = wt('and', W_LIST)-.08; W_LAUGH = wt('laughing', C_LAUGH)
C_ALL = st('04_dead'); W_ALL = wt('dead', C_ALL); C_YEARS = wt('that', W_ALL)-.08; W_HUND = wt('a', C_YEARS+.5)
C_GO = st('05_shrunk'); W_HOME = wt('home', C_GO); W_PEOPLE = wt('people', W_HOME)
C_GIANT = st('06_giant'); W_GIANT = wt('giant', C_GIANT); C_HUS = wt('so', W_GIANT)-.08; W_PLOUGH = wt('pl', C_HUS); C_PULL = wt('and', W_PLOUGH)-.08; W_PULL = wt('pulls', C_PULL)
C_NAME = st('07_name'); W_KING = wt('king', C_NAME)

# ---------------------------------------------------------------- 1. home, and wrong already
E1 = C_EVERY
KA = Cast('kakudmi', P, [(-9, 'walkA'), (.16, 'walkB'), (.34, 'walkA'), (.52, 'welcome')], dict(eyes=[(-9, 1.0), (1.05, 1.2)], mouth=[(-9, .8), (1.1, .2)], brow=[(-9, .4), (1.1, .9)], gx=[(-9, 0), (1.05, -1), (1.35, 1)], turn=[(-9, 0), (1.05, -.25), (1.35, .3)]), dur=5, blinks=(.9,))
def monkey(x, z, t, yaw=.3, s=.95, crown=1, up=0, ch=0): return prop37('monkey', (x, .02+.03*abs(math.sin(t*5)), z), yaw, s, q=(crown, .35*math.sin(t*2.3), up, ch, up))
def S_home(T, u):
    t = T; z = lerp(-1.5, .25, eo(t/.6)); op = back(clamp(.35+t/.3))
    o = [KA.draw(t, (.05, .07*abs(math.sin(t*19))*(t < .52), z), .0), prop37('ruin', (.05, 0, -1.7), 0, 1.0, q=(op,)), monkey(-.88, .85, t, .35, .95),
         prop37('skeleton', (.92, 0, .62), -.3, 1.0, q=(1,))]
    if t < .5:
        for i in range(4): o.append(puff((-.9+.6*i, .12, -1.1), .1+.3*eo(t/.4)*(1-ease((t-.2)/.3)), 11+i))
    return dict(cam=V3((-.62, .50, 5.6), (-.42, .62, 5.1), ease(u)), tgt=V3((.10, 1.42, 0), (.10, 1.36, 0), ease(u)), fov=50, scene=18, sp=MEADOW, objs=o, near=7.2)
_d = W_DEAD-C_EVERY
KB = Cast('kakudmi', P, [(-9, 'welcome'), (.1, 'nudge'), (.45, 'stand'), (.62, 'nudge'), (_d+.05, 'recoil'), (_d+.75, 'droop')],
          dict(eyes=[(-9, 1.0), (_d, 1.4), (_d+1.15, .9)], mouth=[(-9, .5), (_d+.02, 1), (_d+.6, .1)], brow=[(-9, .3), (_d, 1)], turn=[(-9, .5), (_d+.85, 0)], gx=[(-9, .8), (_d+.15, .6), (_d+.85, 0)], gy=[(-9, .1), (_d+.15, -1), (_d+.85, 0)]), dur=6, blinks=(_d+1.0,))
def S_dead(T, u):
    t = T-C_EVERY; e = t-_d+.04; off = e > 0
    wob = .05*math.sin(t*26)*math.exp(-6*max(0, t-.66))*(t > .66) if not off else 0
    o = [KB.draw(t, (-.5, 0, 0), .25), prop37('skeleton', (.62, 0, -.05), -.25+wob, 1.05, q=(0 if off else 1,)), prop37('ruin', (.05, 0, -2.6), 0, 1.0, q=(1,)), monkey(-1.28, -1.1, t, .5, .95, up=ease((e-.1)/.2)*(e < 1.2), ch=1 if e > 0 else 0)]
    if off:                                                            # the head drops, bounces twice and rolls to our feet
        x, y, z, ph = .62, 1.78, -.02, 0
        g = 9.0; t1 = math.sqrt(2*(1.78-.26)/g); t2 = .42; t3 = .26
        if e < t1: y = 1.78-.5*g*e*e
        elif e < t1+t2: a = (e-t1)/t2; y = .26+.42*4*a*(1-a)
        elif e < t1+t2+t3: a = (e-t1-t2)/t3; y = .26+.13*4*a*(1-a)
        else: y = .26
        r = eo(e/1.5); x = .62-.50*r; z = -.02+1.15*r; o.append(prop37('skull', (x, y, z), -.3*r, 1.05, 2*math.pi*r))
        for i in range(3):
            a = e-t1
            if 0 < a < .3: o.append(puff((x-.25+.25*i, .1, z), .16*(1-a/.3)+.02, 5+i))
    if e > .60:                                                        # cut to the ground: the skull fills the front, he stares down at it
        v = ease((e-.6)/1.0)
        return dict(cam=(.62-.05*v, .36, 4.35-.18*v), tgt=(.02, 1.16, 0), fov=50, scene=18, sp=MEADOW, objs=o, near=6.2)
    return dict(cam=(.75+shk(e, math.sqrt(2*1.52/9.0), .06), 1.25, 3.75), tgt=(.06, 1.30, 0), fov=48, scene=18, sp=MEADOW, objs=o, near=6.0)

# ---------------------------------------------------------------- 2. the question, the song, the wait
_a, _dd = W_ASK-C_ASK, W_DAU-C_ASK
KC = Cast('kakudmi', P, [(-9, 'walkA'), (.18, 'walkB'), (.36, 'stand'), (_a-.1, 'point'), (_dd-.15, 'present')], dict(eyes=.95, mouth=[(-9, .4), (_dd+.3, .6)], brow=.2, gx=[(-9, 0), (_dd-.1, .8)], gy=[(-9, 0), (_a-.1, .8), (_dd-.1, 0)], turn=[(-9, 0), (_dd-.1, .4)]), dur=6, blinks=(_a+.3,))
RC = Cast('revati', P, [(-9, 'walkB'), (.18, 'walkA'), (.36, 'stand'), (_dd, 'shy'), (_dd+.45, 'waveA'), (_dd+.65, 'waveB'), (_dd+.85, 'waveA'), (_dd+1.05, 'waveB'), (_dd+1.25, 'shy')], dict(eyes=1.0, mouth=[(-9, .1), (_dd, .35)], brow=.35, turn=[(-9, 0), (_dd, -.15)], tilt=[(-9, 0), (_dd, .1)]), dur=6, blinks=(_dd-.2,))
def S_ask(T, u):
    t = T-C_ASK; z = lerp(-1.4, .15, eo(t/.55)); hop = .1*abs(math.sin(t*17))*(t < .5)
    o = [KC.draw(t, (-.55, HY+hop, z), .1), RC.draw(t, (.62, HY+hop*.8, z-.05), -.1)]+heaven()
    return dict(cam=V3((.25, HY+1.2, 5.6), (.05, HY+1.3, 4.9), ease(u)), tgt=(.03, HY+1.12, 0), fov=48, scene=10, sp=DAY, objs=o, near=6.8)

def notes(t, x0, y0, z0, n=5, sp=.55, pop_at=None):
    o = []
    for i in range(n):
        a = (t*sp+i/n) % 1; s = min(1, a*6)*min(1, (1-a)*6)
        if pop_at is not None and t > pop_at: s *= max(0, 1-(t-pop_at)/.12)
        if s > .05: o.append(prop37('note', (x0+(-1.35 if i % 2 else 1.25)+.22*math.sin(a*9+i), y0+1.5*a, z0+.3), .3*math.sin(t*3+i), .95*s, q=(i,)))
    return o
def throne(x=0, z=-2.4, y=0.0): return [prop37('lotus', (x, HY-.75+y, z), .2, 2.7, q=(.95,)), puff((x-1.2, HY-.4, z+.3), 1.0, 3), puff((x+1.2, HY-.4, z+.3), 1.0, 5)]
_w, _so = W_WAIT-C_SONG, W_SO-C_SONG
BS = Cast('brahma2', P, [(-9, 'pray')], dict(eyes=.05, mouth=lambda t: .12+.1*math.sin(t*6), brow=.4, tilt=lambda t: .1*math.sin(t*3.1), turn=lambda t: .18*math.sin(t*3.1)), dur=6)
KD = Cast('kakudmi', P, [(-9, 'crossed')]+[(.3+.32*i, 'tap' if i % 2 == 0 else 'crossed') for i in range(16)], dict(eyes=[(-9, .9), (_so, .5)], mouth=0, brow=[(-9, 0), (_so, -.2)], gx=[(-9, .7), (.7, -.7), (1.4, .7), (_so+.2, 0)], gy=[(-9, .4), (_so+.2, 0)]), dur=6, blinks=(.6, _so+.7))
RD = Cast('revati', P, [(-9, 'stand'), (_so-.1, 'yawn'), (_so+.9, 'droop')], dict(eyes=[(-9, .8), (_so-.1, .05), (_so+.9, .4)], mouth=[(-9, 0), (_so, 1.1), (_so+.85, 0)], brow=.5, tilt=[(-9, 0), (_so, -.3), (_so+.9, .25)]), dur=6)
def S_song(T, u):
    t = T-C_SONG; L = C_END-C_SONG; k = 0
    if t > _so: k = .5-.5*math.cos(2*math.pi*2.3*(t-_so))*min(1, (L-t)/.2+.0) if t < L-.2 else 0    # days race past below while they wait
    o = [BS.draw(t, (0, HY+.42+.05*math.sin(t*3.1), -2.4), 0, 1.3, roll=.07*math.sin(t*3.1))]+throne()+notes(t, 0, HY+1.2, -1.9)
    o += [KD.draw(t, (-.72, HY-.42, 1.1), .25, .82), RD.draw(t, (.78, HY-.42, 1.05), -.25, .8), puff((-.75, HY-.95, 1.0), .75, 7), puff((.75, HY-.95, 1.0), .75, 8), puff((0, HY-1.05, .4), .9, 9)]
    return dict(cam=V3((.2, HY+1.35, 5.9), (0, HY+1.4, 5.4), ease(u)), tgt=(0, HY+1.05, 0), fov=50, scene=10, sp=sky(k), objs=o, near=9.6)

# ---------------------------------------------------------------- 3. the list, the laugh
_en = W_ENDS-C_END
BE = Cast('brahma2', P, [(-9, 'pray'), (_en+.25, 'present')], dict(eyes=[(-9, .05), (_en+.05, 1.15)], mouth=[(-9, .2), (_en, 0)], brow=[(-9, .4)], turn=[(-9, lambda t: .15*math.sin(t*3.1)), (_en, 0)]), dur=4)
def S_end(T, u):
    t = T-C_END
    o = [BE.draw(t, (0, HY+.42, -2.4), 0, 1.3)]+throne()+notes(t, 0, HY+1.2, -1.9, pop_at=_en)
    return dict(cam=V3((.15, HY+1.6, 3.0), (.05, HY+1.8, 2.3), ease(u)), tgt=(0, HY+1.8, -2.4), fov=46, scene=10, sp=DAY, objs=o, near=6.2)
_li = W_LIST-C_READ
KR = Cast('kakudmi', P, [(-9, 'holdup'), (_li+.35, 'present'), (_li+.6, 'holdup')], dict(eyes=.85, mouth=[(-9, lambda t: .15+.45*abs(math.sin(t*9)))], brow=.2, turn=.45, gx=.9, gy=[(-9, .7), (_li, -.3)]), dur=5, blinks=(.4,))
def S_read(T, u):
    t = T-C_READ; a = max(0, t-.18); L = .12+2.12*(1-math.exp(-7*a)*math.cos(11*a))
    o = [KR.draw(t, (-.62, HY, 0), .35), prop37('list', (.42, HY+2.22, .28), -.12+.05*math.sin(t*5)*math.exp(-t), 1.0, q=(min(2.35, L), 0))]+heaven()
    return dict(cam=V3((.1, HY+1.25, 5.1), (.05, HY+1.35, 4.6), ease(u)), tgt=(.02, HY+1.12, 0), fov=48, scene=10, sp=DAY, objs=o, near=6.4)
_g = W_LAUGH-C_LAUGH
BL = Cast('brahma2', P, [(-9, 'sit')]+[(.12+.13*i, 'laughA' if i % 2 else 'laughB') for i in range(int((_g+.45)/.13))]+[(_g+.5, 'star')], dict(eyes=[(-9, .9), (.12, .05), (_g+.5, 1.3), (_g+.8, .05)], mouth=[(-9, .2), (.1, lambda t: 1.0+.3*math.sin(t*30))], brow=[(-9, .8)], tilt=[(-9, 0), (.12, lambda t: -.22+.18*math.sin(t*24))]), dur=5)
def S_laugh(T, u):
    t = T-C_LAUGH; e = max(0, t-_g-.45); b = .06*abs(math.sin(t*24))*(t > .12)*(e == 0)
    pit = -1.9*ease(e/.4); y = HY+.45+b-1.0*max(0, e-.08)**1.5*2.2; z = -2.3-.9*ease(e/.4)
    o = [BL.draw(t, (0, max(HY-.35, y), z), 0, 1.3, pitch=pit)]+throne()
    if e > .42:                                                       # only his slippers are left showing
        a = e-.42
        for i in range(5): o.append(puff((-.9+.45*i, HY+.75+.5*eo(a/.4), -2.6), .32*(1-ease(a/.5))+.02, 21+i))
    return dict(cam=(.25+shk(e, .42, .1), HY+1.7, 3.4), tgt=(0, HY+1.5-.2*ease(e/.4), -2.4), fov=48, scene=10, sp=DAY, objs=o, near=7.4)

# ---------------------------------------------------------------- 4. dead, all of them; a hundred million years
_al = W_ALL-C_ALL
KP = Cast('kakudmi', P, [(-9, 'holdup'), (_al, 'recoil')], dict(eyes=[(-9, .9), (_al, 1.4)], mouth=[(-9, .2), (_al+.1, .9)], brow=1, turn=.35, gx=.8, gy=[(-9, .5), (_al+.5, -.6)]), dur=5)
def S_all(T, u):
    t = T-C_ALL; n = clamp((t-_al+.12)/.72)*4
    o = [KP.draw(t, (-.72, HY, -.15), .4), prop37('list', (.30, HY+2.22, .35), -.05, 1.0, q=(2.35, n))]+heaven()
    return dict(cam=V3((.1, HY+1.4, 4.3), (.15, HY+1.35, 3.7), ease(u)), tgt=(.08, HY+1.2, .2), fov=48, scene=10, sp=DAY, objs=o, near=5.8)
_hu = W_HUND-C_YEARS
KY = Cast('kakudmi', P, [(-9, 'droop'), (_hu, 'recoil')], dict(eyes=[(-9, 1.1), (_hu, 1.4)], mouth=[(-9, .1), (_hu, .6), (_hu+.35, 1.3)], brow=1), dur=5, blinks=(_hu-.15,))
RY = Cast('revati', P, [(-9, 'stand'), (_hu+.1, 'recoil')], dict(eyes=[(-9, 1.0), (_hu+.1, 1.4)], mouth=[(-9, 0), (_hu+.1, .8)], brow=1, turn=[(-9, -.4), (_hu+.1, 0)]), dur=5)
def S_years(T, u):
    t = T-C_YEARS; k = .5-.5*math.cos(2*math.pi*2.4*max(0, t-_hu)) if t < C_GO-C_YEARS-.15 else 0
    o = [KY.draw(t, (-.55, HY, 0), .12), RY.draw(t, (.62, HY, -.15), -.12)]+clouds(3)
    return dict(cam=V3((.1, HY+1.35, 4.2), (0, HY+1.45, 3.9), ease(t/(_hu+.8))), tgt=(0, HY+1.62, 0), fov=48, scene=10, sp=sky(k), objs=o, near=5.6, big=[('100,000,000', W_HUND, 99, .09, .165), ('YEARS', W_HUND+.25, 99, .20, .17)])

# ---------------------------------------------------------------- 5. home again, and everybody is small
_ho, _pe = W_HOME-C_GO, W_PEOPLE-C_GO
KS = Cast('kakudmi', P, [(-9, 'star'), (.2, 'stand'), (_pe-.1, 'droop'), (_pe+.75, 'tiptoe')], dict(eyes=[(-9, 1.1), (_ho, .9), (_pe+.2, 1.4)], mouth=[(-9, .4), (_ho, 0), (_pe+.3, .5)], brow=[(-9, .6)], turn=[(-9, 0), (_ho, -.4), (_ho+.45, .4), (_pe-.05, 0)], gx=[(-9, 0), (_ho, -1), (_ho+.45, 1), (_pe-.05, 0)], gy=[(-9, 0), (_pe-.05, -1)], tilt=[(-9, 0), (_pe-.05, .5)], sq=[(-9, 0), (.2, -.25), (.32, 0)]), dur=6, kicks=[(.2, (0, -6, 0))])
V1 = Cast('villager', P, [(-9, 'fold'), (_pe+.2, 'waveA'), (_pe+.4, 'waveB'), (_pe+.6, 'waveA'), (_pe+.8, 'waveB'), (_pe+1, 'waveA'), (_pe+1.2, 'waveB')], dict(eyes=1.0, mouth=.4, brow=.4, gy=.9, tilt=-.45), dur=6)
V2 = Cast('elder', P, [(-9, 'calm'), (_pe+.5, 'reachup')], dict(eyes=1.2, mouth=.2, brow=.7, gy=1, tilt=-.45), dur=6)
def S_tiny(T, u):
    t = T-C_GO; y = 2.4*(max(0, .2-t)/.2)**1.2; p = ease((t-_pe+.12)/.45)
    o = [KS.draw(t, (0, y, -.2), 0), V1.draw(t, (-.62-1.2*(1-p), .10*abs(math.sin(t*9))*(t > _pe+.2), .95), 2.5, .42), V2.draw(t, (.66+1.2*(1-p), 0, .9), -2.5, .42), prop37('house', (-1.9, 0, -3.2), .5, .42), prop37('house', (1.8, 0, -3.8), -.5, .42)]
    if .2 < t < .7:
        for i in range(5): a = i*1.26; r = .4+.7*eo((t-.2)/.4); o.append(puff((r*math.cos(a), .1, -.2+r*math.sin(a)*.8), .24*(1-ease((t-.2)/.5))+.02, 31+i))
    return dict(cam=V3((.2+shk(t, .2, .08), 1.55, 3.6), (.25, 1.15, 5.3), p), tgt=V3((0, 1.55, 0), (0, 1.0, 0), p), fov=48, scene=18, sp=MEADOW, objs=o, near=7.0)

# ---------------------------------------------------------------- 6. the giant bride and the plough
GS, BSZ = 1.42, .72
_gi = W_GIANT-C_GIANT
RG = Cast('revati', P, [(-9, 'shy'), (_gi+.1, 'waveA'), (_gi+.3, 'waveB'), (_gi+.5, 'waveA')], dict(eyes=1.0, mouth=.4, brow=.4, gy=-1, gx=-.5, tilt=.35, turn=-.25), dur=5, blinks=(.5,))
BG = Cast('balarama', P, [(-9, 'stand'), (_gi-.35, 'recoil')], dict(eyes=[(-9, .8), (_gi-.35, 1.4)], mouth=[(-9, 0), (_gi-.2, .9)], brow=.9, gy=[(-9, 0), (.35, 1)], tilt=[(-9, 0), (.35, -.5)], turn=[(-9, 0), (.35, .4)]), dur=5)
def S_giant(T, u):
    t = T-C_GIANT; p = ease((t-.35)/max(.4, _gi-.2))
    o = [RG.draw(t, (.38, 0, -.35), -.2, GS), BG.draw(t, (-.62, 0, .75), .45, BSZ)]
    return dict(cam=V3((-.35, .75, 3.9), (.1, .6, 5.3), p), tgt=V3((-.45, .85, .5), (.0, 1.72, 0), p), fov=lerp(44, 52, p), scene=18, sp=MEADOW, objs=o, near=7.0)
_pl = W_PLOUGH-C_HUS
BP = Cast('balarama', P, [(-9, 'stand'), (_pl-.35, 'carry2')], dict(eyes=[(-9, .9), (_pl+.15, .6)], mouth=[(-9, .1), (_pl, .35)], brow=[(-9, 0), (_pl, -.5)], turn=[(-9, .3), (_pl, 0)], tilt=[(-9, -.2), (_pl, 0)]), dur=5, blinks=(_pl+.35,))
RP = Cast('revati', P, [(-9, 'shy')], dict(eyes=1, mouth=.1, brow=.5, gy=-1), dur=5)
def S_plough(T, u):
    t = T-C_HUS; a = back(clamp((t-_pl+.35)/.28)); o = [BP.draw(t, (.22, 0, .6), .1, BSZ), RP.draw(t, (1.0, 0, -1.2), -.3, GS)]
    if a > .02:
        h = BP.world(35); L = .9*a; o.append(prop37('plough', tuple(h), 0, 1, q=(.10*L, 1.0*L, -.05*L, 1)))
        if .85 < a and t-_pl < .55: o.append(prop37('note', (h[0]-.42, h[1]+1.2, h[2]), 0, .01, q=(1,)))
    return dict(cam=V3((.1, .85, 3.9), (.0, .95, 3.3), ease(u)), tgt=(0, 1.08, .4), fov=46, scene=18, sp=MEADOW, objs=o, near=4.9)
_pu = W_PULL-C_PULL
RU = Cast('revati', P, [(-9, 'shy'), (_pu, 'star'), (_pu+.55, 'shy'), (_pu+1.1, 'welcome')], dict(eyes=[(-9, 1), (_pu, 1.4), (_pu+.6, 1.0)], mouth=[(-9, .1), (_pu, 1), (_pu+.6, .5)], brow=.6, gy=[(-9, -1), (_pu+.2, 0)], turn=-.4, gx=-.6, sq=[(-9, 0), (_pu-.05, .22), (_pu+.08, -.35), (_pu+.2, .25), (_pu+.36, -.12), (_pu+.5, 0)]), dur=6)
BU = Cast('balarama', P, [(-9, 'reachup'), (_pu-.02, 'yank'), (_pu+.75, 'stand'), (_pu+1.15, 'welcome')], dict(eyes=[(-9, 1.0), (_pu-.05, .3), (_pu+.4, 1.1)], mouth=[(-9, .2), (_pu, .9), (_pu+.5, .4)], brow=[(-9, -.6), (_pu+.4, .5)], turn=.4, gx=.6, gy=[(-9, .8), (_pu, 0)], tilt=[(-9, -.3), (_pu, 0)]), dur=6)
def S_pull(T, u):
    t = T-C_PULL; e = max(0, t-_pu); s = GS if e == 0 else BSZ+(GS-BSZ)*math.exp(-9*e)*math.cos(20*e)     # down like a spring, past his height and back up to it
    s = max(.5, s); o = [RU.draw(t, (.52, 0, -.05), -.35, s), BU.draw(t, (-.62, 0, .1), .5, BSZ)]
    h = BU.world(41); sh = RU.p+RU.R@np.array([-.24, 1.32, .1])*s; v = sh-h+np.array([-.12, .16, .40*s]); L = np.linalg.norm(v)
    if e < .5: o.append(prop37('plough', tuple(h), 0, 1, q=(*v, 1)))
    if 0 < e < .5:
        for i in range(5): a = i*1.26; r = .3+.7*eo(e/.4); o.append(puff((.52+r*math.cos(a), .1, r*math.sin(a)*.8), .22*(1-ease(e/.5))+.02, 41+i))
    if e > .6: o += [prop37('note', (-.05+.3*math.sin(i*2+e*3), 1.6+.5*((e*.8+i/3) % 1), .1), 0, .7*min(1, (e-.6)*5)*(1-((e*.8+i/3) % 1)), q=(i,)) for i in range(3)]
    p = ease((e-.1)/.5)
    return dict(cam=V3((.1+shk(e, .001, .07), 1.0, 5.6), (.0, .95, 4.2), p), tgt=V3((-.02, 1.45, 0), (-.05, .85, 0), p), fov=48, scene=18, sp=MEADOW, objs=o, near=6.8)

# ---------------------------------------------------------------- 7. the name, always last
_k = W_KING-C_NAME
KN = Cast('kakudmi', P, [(-9, 'crossed'), (_k+.62, 'shrug')], dict(eyes=[(-9, .75), (_k+.1, 1.2), (_k+.7, .5)], mouth=[(-9, 0)], brow=[(-9, 0), (_k+.1, .8), (_k+.7, -.1)], turn=[(-9, -.4), (.45, 0)], gx=[(-9, -.6), (.45, 0)], gy=[(-9, 0), (_k-.05, 1), (_k+.6, 0)]), dur=6, blinks=(.6, _k+1.0))
BN = Cast('balarama', P, [(-9, 'hug')], dict(eyes=.05, mouth=.2, brow=.4), dur=6)
RN = Cast('revati', P, [(-9, 'hug')], dict(eyes=.05, mouth=.2, brow=.4), dur=6)
def S_name(T, u):
    t = T-C_NAME; up = back(clamp((t-_k+.55)/.3)); got = t > _k+.08; e = max(0, t-_k-.08)
    o = [KN.draw(t, (0, 0, 0), 0, 1.0, crown=not got), RN.draw(t, (.62, 0, .75), .9, .5), BN.draw(t, (.96, 0, .72), -.9, .5), prop37('ruin', (-.2, 0, -4.2), .1, 1.0, q=(1,))]
    if up > .02: o.append(prop37('monkey', (0, 1.0+.98*up+.06*abs(math.sin(e*9))*(e > 0), -.42), .0, .95, q=(1 if got else 0, .2*math.sin(t*4), 1.0 if e < .9 else .2, .8 if got else 0, 1.0 if e < .9 else .2)))
    return dict(cam=V3((.15, 1.35, 5.9), (.08, 1.55, 5.0), ease(u)), tgt=(.08, 1.42, 0), fov=50, scene=18, sp=MEADOW, objs=o, near=6.6, big=[('KING KAKUDMI', W_KING, 99, .09, .155)])
NO_CAPTION = [(W_HUND-.03, C_GO), (W_KING-.03, 99)]

CUTS = [(0, S_home), (C_EVERY, S_dead), (C_ASK, S_ask), (C_SONG, S_song), (C_END, S_end), (C_READ, S_read), (C_LAUGH, S_laugh), (C_ALL, S_all), (C_YEARS, S_years), (C_GO, S_tiny), (C_GIANT, S_giant), (C_HUS, S_plough), (C_PULL, S_pull), (C_NAME, S_name)]
SHOTS = [Shot(a, (CUTS[i+1][0] if i+1 < len(CUTS) else TOTAL), f) for i, (a, f) in enumerate(CUTS)]
def shot_at(T):
    for i, s in enumerate(SHOTS):
        if s.t0-1e-6 <= T < s.t1-1e-6: return i
    return len(SHOTS)-1
