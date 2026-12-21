# Wrong Water - shot list. Timing follows voice/vo_timing.json and voice/vo_words.json (voice B).
import os, json, math
from kit5 import *

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO_NAME = 'He Drank the Wrong Water'
THUMB = (('HE DRANK THE', 'WRONG WATER'), '#1 GOT PREGNANT', 1.6)
CAPTIONS_ON_TOP = True      # the page compositor draws the captions, so they stay still while pages move
OUTLINES = True             # cartoon ink outlines from depth
FIX = {'yuva': 'Yuvanashva', 'naashva': '', "queen's": "queens'", 'because.': 'because...'}


class Shot:
    def __init__(s, t0, t1, fn, grade='pop'):
        s.t0, s.t1, s.fn, s.grade = t0, t1, fn, grade


_T = {d['id']: (d['start'], d['end']) for d in json.load(open(os.path.join(HERE, 'voice', 'vo_timing.json')))}
_W = []
for s in json.load(open(os.path.join(HERE, 'voice', 'vo_words.json'), encoding='utf-8')):
    for w in s['words']: _W.append((w['start'], w['end'], w['word'].strip().lower().strip(',.')))
TOTAL = round(_T['06_king'][1] + 0.06, 2)


def wt(word, after=0.0, default=None):
    for a, b, w in _W:
        if a >= after - 0.05 and w.startswith(word): return a
    return default if default is not None else after


def seg(t, a, b): return clamp((t - a) / max(1e-3, b - a))

# ------------------------------------------------------------------ cut points (on the words)
C_HOOK = 0.0
C_ZEUS = _T['02_zeus'][0] - 0.12
C_SPLIT = wt('split', C_ZEUS) - 0.35
C_ODIN = _T['03_odin'][0] - 0.12
C_ALPHA = wt('alphabet', C_ODIN) - 0.6
C_EUT = _T['04_eutychus'][0] - 0.12
C_FALL = wt('he', wt('window', C_EUT)) - 0.1
C_PAUL = wt('paul', C_FALL) - 0.15
C_ASH = _T['05_ashtavakra'][0] - 0.12
C_CURSE = wt('so', wt('womb', C_ASH)) - 0.1
C_WALK = _T['06_king'][0] - 1.25
C_KING = _T['06_king'][0] - 0.12
C_GAVE = wt('and', wt('water', C_KING)) - 0.1
C_NEVER = wt('never', C_GAVE) - 0.15

# ------------------------------------------------------------------ hook + #1: the palace at dusk (scene 19)
SUN19 = (-14.0, 1.6, -30.0)


def king(pos, yaw, belly, t, **kw):
    base = dict(held=11, rs=1.9, re=0.9, ls=0.35, le=0.4, eyes=1.0, mouth=0.0, brow=0.0, belly=belly)
    base.update(kw)
    return human('yuvanashva', pos, yaw, 1.0, **base)


def S_hook(t, u):
    # frame 1 is already the joke: crowned king, glowing cup, round belly, shocked face. Slow push-in.
    cam = V3((0.0, 1.85, 3.4), (0.0, 1.78, 2.75), eo(u))
    shock = 0.6 + 0.4 * math.sin(t * 7.0) * (t < 1.4)
    objs = [king((0, 0, 0), 0.0, 1.0, t, mouth=0.75 * shock, brow=1.0, eyes=1.15, lean=-0.06 + 0.03 * math.sin(t * 2.0),
                 tilt=-0.08, turn=0.12 * math.sin(t * 1.3)),
            moon((5.0, 7.0, -14.0), 1.3)]
    return dict(cam=cam, tgt=(0.0, 1.45, 0.0), fov=40, scene=19, sp=[*SUN19, 0.0, 0.6], objs=objs)


def S_king1(t, u):
    # night: sleeping sages, the king tiptoes to the glowing pot and drinks (three gulps on "drank")
    d0 = wt('drank', C_KING); k = seg(t, C_KING, d0 - 0.1)
    kx = lerp(-1.6, -0.15, ease(k)); bob = 0.05 * abs(math.sin(t * 7.0)) * (k < 1)
    drink = seg(t, d0 - 0.15, d0 + 0.25)
    gulps = 0.12 * math.sin(max(0, t - d0) * 14.0) * (d0 <= t < d0 + 0.8)
    objs = [prop37('glowpot', (0.45, 0, -0.2)),
            human('listener', (1.5, 0, -0.9), -0.6, 1.0, kneel=1.0, eyes=0.06, tilt=0.35, rs=0.4, ls=0.4),
            human('listener', (-1.9, 0, -1.1), 0.7, 1.0, kneel=1.0, eyes=0.06, tilt=0.4, rs=0.3, ls=0.3),
            king((kx, bob, 0.0), 1.2 - 0.9 * drink, 0.0, t, held=11 if drink > 0.2 else 0,
                 rs=lerp(0.6, 2.75, drink), re=lerp(0.3, 1.9, drink), ls=0.5 + 0.4 * (k < 1), le=0.9,
                 leg=0.35 * math.sin(t * 7.0) * (k < 1), tilt=-0.35 * drink + gulps, eyes=0.7, mouth=0.25 * drink),
            moon((5.0, 7.0, -14.0), 1.3)]
    cam = V3((1.4, 1.6, 4.4), (0.9, 1.55, 3.7), ease(u))
    return dict(cam=cam, tgt=(0.0, 1.15, 0.0), fov=44, scene=19, sp=[*SUN19, 0.0, 0.2], objs=objs, title=('#1', 'YUVANASHVA', 'MAHABHARATA'))


def S_king2(t, u):
    # belly balloons (boing), sages wake and gasp, a puff of smoke and a baby floats out at his side
    g = seg(t, C_GAVE, C_GAVE + 0.55); bl = back(g) * (1 - seg(t, wt('side', C_GAVE) - 0.05, wt('side', C_GAVE) + 0.1))
    side = wt('side', C_GAVE); pop = seg(t, side, side + 0.5)
    woke = seg(t, C_GAVE + 0.3, C_GAVE + 0.6)
    objs = [prop37('glowpot', (0.6, 0, -0.4)),
            king((0, 0, 0), 0.25, bl * 1.2, t, rs=0.7, re=0.4, ls=0.7, le=0.4, rab=0.5 * g, lab=0.5 * g, held=0,
                 mouth=0.8 * g, brow=1.0 * g, eyes=1.0 + 0.2 * g, lean=-0.1 * g),
            human('listener', (1.7, 0, -0.7), -0.7, 1.0, kneel=1.0 - 0.0 * woke, eyes=lerp(0.06, 1.2, woke), mouth=0.8 * woke,
                  brow=woke, rs=2.4 * woke, ls=2.4 * woke, re=1.2 * woke, le=1.2 * woke, tilt=0.35 * (1 - woke)),
            human('listener', (-1.7, 0, -0.9), 0.7, 1.0, kneel=1.0, eyes=lerp(0.06, 1.2, woke), mouth=0.8 * woke, brow=woke,
                  rs=2.2 * woke, ls=2.2 * woke, re=1.3 * woke, le=1.3 * woke, tilt=0.4 * (1 - woke)),
            moon((5.0, 7.0, -14.0), 1.3)]
    if t >= side - 0.05:
        objs.append(puff((0.55, 1.05, 0.25), 0.35 + 0.5 * eo(pop) * (1 - 0.6 * pop), seed=3))
        objs.append(bundle((0.75 + 0.4 * eo(pop), 1.0 + 0.35 * eo(pop) + 0.05 * math.sin(t * 4), 0.35), 0, 1.3, yaw=-0.5))
        objs.append(prop37('halo', (0.75 + 0.4 * eo(pop), 1.05 + 0.35 * eo(pop), 0.35), 0, 0.6, q=(0.4 * eo(pop),)))
    cam = V3((0.4, 1.7, 3.9), (0.3, 1.6, 3.5), ease(u))
    return dict(cam=cam, tgt=(0.2, 1.2, 0.0), fov=46, scene=19, sp=[*SUN19, 0.0, 0.5], objs=objs,
                flash=[(side, 0.12)])


def S_king3(t, u):
    # "never drink the wrong water, because..." - the king stares into his cup; framing rhymes with frame 1 so the loop lands
    cam = V3((0.25, 1.9, 3.2), (0.05, 1.85, 2.8), ei(u))
    objs = [king((0, 0, 0), 0.0, 0.0, t, rs=1.9, re=0.9, eyes=1.15, brow=0.8, mouth=0.3, tilt=0.15 + 0.05 * math.sin(t * 3)),
            bundle((0.9, 1.15 + 0.04 * math.sin(t * 4), 0.3), 0, 1.3, yaw=-0.4),
            moon((5.0, 7.0, -14.0), 1.3)]
    return dict(cam=cam, tgt=(0.0, 1.5, 0.0), fov=40, scene=19, sp=[*SUN19, 0.0, 0.6], objs=objs)


# ------------------------------------------------------------------ #5 Zeus: Greek peak with marble columns (scene 11)
SUN11 = (-12.0, 2.5, -25.0)


def S_zeus1(t, u):
    hd = wt('headache', C_ZEUS)
    throb = max(0.0, math.sin((t - hd) * 18.0)) * (t >= hd)
    walk = seg(t, wt('bad', C_ZEUS) - 0.4, C_SPLIT)
    objs = [human('zeus', (0, 0, 0), 0.25, 1.0, rs=2.9, re=1.7, ls=2.9, le=1.7, rab=0.35, lab=0.35, eyes=0.25 + 0.2 * throb,
                  brow=-0.8, mouth=0.5 + 0.3 * throb, lean=0.05 * math.sin(t * 6), tilt=0.12 * math.sin(t * 5)),
            human('hephaestus', (lerp(2.6, 1.15, ease(walk)), 0, 0.2), -1.4, 1.0, held=10, hang=0.0, rs=lerp(0.4, 2.9, walk),
                  re=0.4, leg=0.4 * math.sin(t * 8) * (walk < 1), brow=0.6, mouth=0.2)]
    cam = V3((0.3, 1.9, 4.6), (0.45, 1.85, 4.1), ease(u))
    return dict(cam=cam, tgt=(0.35, 1.5, 0.0), fov=44, scene=11, sp=[*SUN11, 0.06], objs=objs, title=('#5', 'ZEUS', 'GREEK MYTH'))


def S_zeus2(t, u):
    sp = wt('split', C_SPLIT); jump = wt('jumped', sp)
    swing = seg(t, sp - 0.08, sp + 0.07)
    rise = seg(t, sp + 0.05, jump + 0.35)
    ax = lerp(2.9, 0.6, swing)
    ath_y = 1.9 + 1.0 * math.sin(math.pi * clamp(rise)) ; ath_x = lerp(0.05, -1.0, eo(rise))
    land = clamp(rise)
    objs = [human('zeus', (0, 0, 0), 0.25, 1.0, rs=2.9 - 2.0 * land, re=1.7 - 1.2 * land, ls=2.9 - 2.0 * land, le=1.7 - 1.2 * land,
                  rab=0.35 + 0.3 * land, lab=0.35 + 0.3 * land, eyes=0.3 + 0.9 * land, brow=-0.8 + 1.8 * land, mouth=0.4 + 0.4 * land),
            human('hephaestus', (1.15, 0, 0.2), -1.4, 1.0, held=10, rs=ax, re=0.3, brow=0.6, mouth=0.4 * swing)]
    if t >= sp:
        objs.append(puff((0.0, 2.35, 0.1), 0.2 + 0.45 * eo(seg(t, sp, sp + 0.3)) * (1 - 0.7 * seg(t, sp + 0.4, sp + 1.2)), seed=7))
        s = 0.35 + 0.65 * eo(rise)
        objs.append(human('athena', (ath_x, max(0.0, ath_y - 1.9 * land) if land >= 1 else ath_y - 1.9 * eo(rise), 0.15), 0.5, s,
                          held=7, rs=2.6, re=0.3, ls=1.2, le=0.8, leg=0.5 * (1 - land), brow=0.8, mouth=0.6, eyes=1.1))
    cam = V3((0.0, 2.0, 5.2), (-0.2, 1.95, 4.9), ease(u))
    return dict(cam=cam, tgt=(0.0, 1.7, 0.0), fov=48, scene=11, sp=[*SUN11, 0.06], objs=objs, flash=[(sp + 0.04, 0.1)])


# ------------------------------------------------------------------ #4 Odin: snowy night, the world tree (scene 20)
def odin_hang(t, glow=0.0):
    sway = 0.05 * math.sin(t * 1.6)
    return human('odin', (2.2 + 0.25 * sway, 1.62, 0.05), 0.0, 1.0, pitch=sway, rs=3.05, ls=3.05, re=0.05, le=0.05, rab=-0.1, lab=-0.1,
                 leg=0.12 * math.sin(t * 1.3), eyes=0.35 + 0.75 * glow, brow=-0.3 + 0.8 * glow, mouth=0.2, glow=glow, tilt=0.15)


def S_odin1(t, u):
    cam = V3((3.6, 1.6, 7.0), (3.2, 1.7, 6.2), ease(u))
    objs = [prop37('tree', (0, 0, 0)), odin_hang(t), moon((-4.0, 6.5, -12.0), 1.4)]
    nn = wt('nine', C_ODIN); k = int(clamp((t - nn) / 1.0) * 9)
    txt = [] if t < nn else [("NIGHT %d" % max(1, k), 0.14, 0.0, 99)]
    return dict(cam=cam, tgt=(1.7, 2.3, 0.0), fov=48, scene=20, sp=[0.0], objs=objs, text=txt, title=('#4', 'ODIN', 'NORSE MYTH'))


def S_odin2(t, u):
    al = wt('alphabet', C_ALPHA); r = seg(t, al - 0.1, al + 0.6)
    cam = V3((2.9, 2.5, 5.4), (2.7, 2.55, 4.7), eo(u))
    objs = [prop37('tree', (0, 0, 0)), odin_hang(t, glow=r), moon((-4.0, 6.5, -12.0), 1.4),
            prop37('runes', (2.2, 1.65, 0.05), 0.0, 1.0, q=(r,))]
    return dict(cam=cam, tgt=(2.2, 2.2, 0.05), fov=46, scene=20, sp=[r], objs=objs, flash=[(al, 0.1)])


# ------------------------------------------------------------------ #3 Eutychus: the lamp-lit upper room (scene 1) then the street (scene 13)
def S_eut1(t, u):
    asleep = seg(t, wt('asleep', C_EUT) - 0.2, wt('asleep', C_EUT) + 0.9)
    nod = 0.25 * asleep + 0.12 * asleep * max(0, math.sin(t * 2.2))
    tip = seg(t, C_FALL - 0.45, C_FALL)
    gest = math.sin(t * 3.1)
    objs = [human('paul', (0.6, 0, -0.9), -1.1, 1.0, rs=1.6 + 0.6 * gest, re=0.8, ls=1.2 - 0.4 * gest, le=0.6, mouth=0.4 + 0.3 * abs(math.sin(t * 9)),
                  brow=0.4, lean=0.05 * gest),
            human('eutychus', (-2.78, 0.94 - 0.2 * tip, -0.6), 1.5708 - 0.2 * tip, 1.0, kneel=1.0, eyes=lerp(1.0, 0.06, asleep), tilt=nod,
                  lean=-0.5 * tip, rs=0.4, ls=0.4),
            human('listener', (1.6, 0, 0.6), -2.4, 1.0, kneel=1.0, eyes=0.9, tilt=0.1),
            prop37('lamp', (2.4, 0.49, -2.0)), prop37('lamp', (2.8, 0.49, -1.9), 1.0), prop37('lamp', (-2.5, 1.36, -0.15), 0.6)]
    cam = V3((0.9, 1.9, 2.6), (0.6, 1.9, 2.2), ease(u))
    zz = [("Z z z", 0.36, 0.0, 99)] if asleep > 0.6 else []
    return dict(cam=cam, tgt=(-1.7, 1.25, -0.6), fov=60, scene=1, sp=[0.0], objs=objs, text=zz, title=('#3', 'EUTYCHUS', 'THE BIBLE, ACTS 20'))


HOUSE = (0.0, 0.0, -1.0)


def S_eut2(t, u):
    # out of the window, still asleep, down three floors; the scene dims on "died"
    f0 = wt('fell', C_FALL); died = wt('died', C_FALL)
    fall = seg(t, f0 - 0.1, died)
    y = lerp(2.3, 0.0, fall ** 2)
    objs = [prop37('house', HOUSE), moon((3.5, 6.0, -10.0), 1.2),
            human('eutychus', (0.9 + 0.35 * fall, y + 0.05, 0.1 + 0.5 * fall), 0.0, 1.0, pitch=-1.3 * fall, kneel=1.0 - fall, eyes=0.06,
                  rs=2.6 * fall, ls=2.6 * fall, re=0.4, le=0.4)]
    cam = V3((1.8, 1.4, 6.0), (1.7, 1.1, 5.6), ease(u))
    return dict(cam=cam, tgt=(0.9, 1.5 - 0.6 * fall, 0.0), fov=50, scene=13, sp=[0.4, 0, 1.0], objs=objs,
                text=[("Z z z", 0.3, 0.0, 99)] if fall < 0.9 else [], fade=0.55 * seg(t, died, died + 0.6))


def S_eut3(t, u):
    # Paul runs down, kneels, holds him... and on "alive" the boy's eyes open in warm light
    al = wt('alive', C_PAUL); r = seg(t, C_PAUL, C_PAUL + 0.7); wake = seg(t, al - 0.05, al + 0.35)
    px = lerp(-1.8, 0.55, ease(r))
    objs = [prop37('house', HOUSE), moon((3.5, 6.0, -10.0), 1.2),
            human('eutychus', (1.25, 0.05, 0.6), -1.5708, 1.0, pitch=-1.45 + 0.9 * wake, eyes=lerp(0.06, 1.2, wake), mouth=0.5 * wake, brow=wake),
            human('paul', (px, 0, 0.6), 1.5708, 1.0, kneel=ease(seg(t, C_PAUL + 0.6, C_PAUL + 0.9)), rs=1.2, ls=1.2, re=1.0, le=1.0,
                  leg=0.5 * math.sin(t * 9) * (r < 1), mouth=0.3 + 0.5 * wake, brow=0.6 * wake),
            prop37('halo', (1.25, 0.4, 0.6), 0, 1.0, q=(0.8 * wake,))]
    cam = V3((3.6, 2.6, 4.6), (3.3, 2.4, 4.2), ease(u))
    return dict(cam=cam, tgt=(1.25, 0.45, 0.7), fov=46, scene=13, sp=[1.0 + 0.8 * wake, 0, 1.0], objs=objs, flash=[(al, 0.15)],
                fade=0.55 * (1 - seg(t, C_PAUL - 0.05, C_PAUL + 0.5)))


# ------------------------------------------------------------------ #2 Ashtavakra: the forest ashram at dawn (scene 12)
SUN12 = (10.0, 3.0, -20.0)


def S_ash1(t, u):
    # the father recites from a scroll; a tiny glowing baby in a golden halo wags a finger at every mistake
    c0 = wt('corrected', C_ASH)
    k = int(clamp((t - c0) / 2.0) * 8)
    objs = [human('sage', (-0.6, 0, 0), 0.5, 1.0, held=12, rs=1.3, re=0.9, ls=1.2, le=1.0, kneel=1.0, mouth=0.35 + 0.3 * abs(math.sin(t * 8)),
                  eyes=0.8, brow=0.2 - 0.6 * (t > c0)),
            bundle((0.75, 1.2 + 0.06 * math.sin(t * 3), 0.25), 0, 1.4, yaw=-1.2 + 0.25 * math.sin(t * 9) * (t > c0)),
            prop37('halo', (0.75, 1.2 + 0.06 * math.sin(t * 3), 0.25), 0, 1.0, q=(0.35,))]
    txt = [("%d/8 CORRECTIONS" % max(1, k), 0.31, 0.0, 99)] if t >= c0 else []
    cam = V3((0.1, 1.9, 4.6), (0.1, 1.85, 4.1), ease(u))
    return dict(cam=cam, tgt=(0.1, 0.95, 0.0), fov=46, scene=12, sp=[*SUN12, 0.05], objs=objs, text=txt, title=('#2', 'ASHTAVAKRA', 'MAHABHARATA'))


def S_ash2(t, u):
    cu = wt('cursed', C_CURSE); a = seg(t, cu - 0.2, cu + 0.2)
    objs = [human('sage', (-0.6, 0, 0), 0.5, 1.0, held=0, rs=lerp(1.3, 1.6, a), re=0.1, ls=1.0, le=0.9, kneel=1.0, mouth=0.7 * a,
                  brow=-1.0 * a, eyes=1.1),
            bundle((0.75, 1.2 + 0.06 * math.sin(t * 3), 0.25), 0, 1.4, yaw=-1.2),
            prop37('halo', (0.75, 1.2 + 0.06 * math.sin(t * 3), 0.25), 0, 1.0, q=(0.35,))]
    if t >= cu - 0.1: objs.append(prop37('curse', (0.75, 0.85, 0.25), 0, 0.5 + 0.5 * eo(a)))
    cam = V3((0.3, 1.85, 4.2), (0.2, 1.85, 3.8), ease(u))
    return dict(cam=cam, tgt=(0.2, 1.0, 0.0), fov=46, scene=12, sp=[*SUN12, 0.05], objs=objs, flash=[(cu, 0.08)])


def S_ash3(t, u):
    # a silent beat: the boy he became, walking tall with his staff
    w = u
    objs = [human('ashtavakra', (lerp(-0.8, 0.4, w), 0, 0), 1.3, 0.9, held=2, rs=0.9, re=0.2, leg=0.45 * math.sin(t * 7), eyes=1.0, brow=0.3,
                  lean=0.05)]
    cam = V3((0.4, 1.7, 4.3), (0.5, 1.7, 4.0), ease(u))
    return dict(cam=cam, tgt=(0.0, 0.85, 0.0), fov=46, scene=12, sp=[*SUN12, 0.05], objs=objs)


SHOTS = [
    Shot(C_HOOK, C_ZEUS, S_hook),
    Shot(C_ZEUS, C_SPLIT, S_zeus1), Shot(C_SPLIT, C_ODIN, S_zeus2),
    Shot(C_ODIN, C_ALPHA, S_odin1), Shot(C_ALPHA, C_EUT, S_odin2),
    Shot(C_EUT, C_FALL, S_eut1), Shot(C_FALL, C_PAUL, S_eut2), Shot(C_PAUL, C_ASH, S_eut3),
    Shot(C_ASH, C_CURSE, S_ash1), Shot(C_CURSE, C_WALK, S_ash2), Shot(C_WALK, C_KING, S_ash3),
    Shot(C_KING, C_GAVE, S_king1), Shot(C_GAVE, C_NEVER, S_king2), Shot(C_NEVER, TOTAL, S_king3),
]

# page layout for the comic compositor: section -> theme and which shots sit on that page
PAGES = [
    dict(theme='royal', shots=[0], start=0, chapter='Prologue', words=['gulp!']),
    dict(theme='greek', shots=[1, 2], start=1, chapter='Chapter V', words=['THWACK!']),
    dict(theme='ice', shots=[3, 4], start=0, chapter='Chapter IV', words=['creak']),
    dict(theme='temple', shots=[5, 6, 7], start=1, chapter='Chapter III', words=['zzz...', 'thud']),
    dict(theme='forest', shots=[8, 9, 10], start=0, chapter='Chapter II', words=['tsk tsk', 'hmph!']),
    dict(theme='royal', shots=[11, 12, 13], start=1, chapter='Chapter I', words=['gulp!', 'POP!']),
]
PAGE_SFX = False   # the soundtrack already has the rips


def shot_at(T):
    for i, s in enumerate(SHOTS):
        if s.t0 <= T < s.t1: return i
    return len(SHOTS) - 1
