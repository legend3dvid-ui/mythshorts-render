# Hiding Gods - shot list. Timing follows voice/vo_timing.json and voice/vo_words.json (voice B).
import os, json, math
from kit5 import *

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO_NAME = 'Gods Who Ran Away and Hid'
THUMB = (('THE KING OF GODS', 'HID IN A LOTUS'), '#1 IS INDRA', 1.3)
CAPTIONS_ON_TOP = True
OUTLINES = True
FIX = {'amate': "Amaterasu's", "arasu's": '', 'balder': 'Baldr'}


class Shot:
    def __init__(s, t0, t1, fn, grade='pop'):
        s.t0, s.t1, s.fn, s.grade = t0, t1, fn, grade


_T = {d['id']: (d['start'], d['end']) for d in json.load(open(os.path.join(HERE, 'voice', 'vo_timing.json')))}
_W = []
for s in json.load(open(os.path.join(HERE, 'voice', 'vo_words.json'), encoding='utf-8')):
    for w in s['words']: _W.append((w['start'], w['end'], w['word'].strip().lower().strip(',.')))
TOTAL = round(_T['06_indra'][1] + 0.06, 2)


def wt(word, after=0.0, default=None):
    for a, b, w in _W:
        if a >= after - 0.05 and w.startswith(word): return a
    return default if default is not None else after


def seg(t, a, b): return clamp((t - a) / max(1e-3, b - a))


def st(sec): return _T[sec][0] - 0.12

# ------------------------------------------------------------------ cut points
C_ELI = st('02_elijah'); C_ELI2 = wt('then', C_ELI, C_ELI + 2.3) - 0.1
C_AMA = st('03_amaterasu'); C_AMA2 = wt('so', C_AMA, C_AMA + 2.3) - 0.1
C_LOKI = st('04_loki'); C_LOKI2 = wt('so', C_LOKI, C_LOKI + 1.8) - 0.1
C_AGNI = st('05_agni'); C_AGNI2 = wt('because', C_AGNI, C_AGNI + 3.0) - 0.1
C_IND = st('06_indra'); C_IND2 = wt('inside', C_IND, C_IND + 3.5) - 0.3; C_SEND = wt('send', C_IND2, C_IND2 + 2.0) - 0.1

RIVER = (-10.0, 3.0, -20.0)
POND_Z = -3.0          # river runs along x at z = -3 in scene 18, water at y = -0.25


def lotus_close(t, u, open_=0.85, peek=1.0, look=0.0):
    """Tiny Indra peeking out of a lotus in the river (the hook and the loop frame)."""
    bob = 0.03 * math.sin(t * 2.2)
    ip = (0.0, -0.25 + 0.6 + 0.1 * peek + bob, POND_Z)
    return [prop37('lotus', (0, -0.25, POND_Z), 0.3, 1.3, q=(open_,)),
            prop37('lotus', (-1.4, -0.25, POND_Z - 0.6), 1.0, 0.9, q=(0.3,)),
            prop37('lotus', (1.5, -0.25, POND_Z + 0.3), 2.0, 1.0, q=(0.6,)),
            human('indra', ip, 0.15 + look, 0.24, eyes=1.25, brow=1.0, mouth=0.35, rs=2.2 * peek, ls=2.2 * peek, re=1.3, le=1.3,
                  turn=0.35 * math.sin(t * 2.6))]


def S_hook(t, u):
    cam = V3((0.55, 0.55, POND_Z + 2.6), (0.35, 0.5, POND_Z + 1.8), eo(u))
    return dict(cam=cam, tgt=(0.0, 0.5, POND_Z), fov=40, scene=18, sp=[*RIVER, 0, 0, 0, 0, 1], objs=lotus_close(t, u))


# ------------------------------------------------------------------ #5 Elijah: desert (scene 17, no pyramids)
DES = (-8.0, 2.0, -20.0, 1.0)


def S_eli1(t, u):
    fi = wt('fire', C_ELI, C_ELI + 1.3); b = seg(t, fi - 0.1, fi + 0.2)
    up = seg(t, fi - 0.6, fi - 0.1)
    objs = [human('elijah', (-0.5, 0, 0.3), 0.5, 1.0, rs=lerp(0.5, 3.0, up), ls=lerp(0.5, 3.0, up), re=0.2, le=0.2,
                  mouth=0.3 + 0.5 * b, brow=0.8, eyes=1.0 + 0.2 * b, lean=-0.08 * up),
            prop37('firebeam', (1.0, 0, -0.6), 0, 1.0, q=(b * (1 - 0.3 * seg(t, fi + 0.8, C_ELI2)),)),
            prop37('bush', (-1.9, 0, -1.0))]
    if t > fi: objs.append(puff((1.0, 0.3, -0.6), 0.5 + 0.6 * eo(seg(t, fi, fi + 0.6)), seed=5))
    cam = V3((0.4, 1.5, 6.6), (0.3, 1.6, 6.0), ease(u))
    return dict(cam=cam, tgt=(0.2, 1.7, -0.4), fov=54, scene=17, sp=list(DES), objs=objs, flash=[(fi, 0.12)],
                title=('#5', 'ELIJAH', 'THE BIBLE'))


def S_eli2(t, u):
    q = wt('queen', C_ELI2, C_ELI2 + 1.2); bu = wt('bush', C_ELI2, C_ELI2 + 2.2)
    run = seg(t, C_ELI2, q + 0.4)
    ex = lerp(0.4, -1.25, ease(run))
    hid = seg(t, bu - 0.3, bu + 0.1)
    peek = seg(t, bu + 0.5, bu + 0.9)
    jx = lerp(2.8, 1.0, eo(seg(t, q - 0.3, q + 0.7)))
    objs = [prop37('bush', (-1.35, 0, 0.0), 0, 1.25, q=(1.0 - hid * 0.6,)),
            human('elijah', (ex, -0.9 * hid + 0.25 * peek, -0.25), -1.2 + 1.6 * hid, 1.0, rs=2.6 * (1 - hid), ls=2.6 * (1 - hid),
                  leg=0.6 * math.sin(t * 13) * (run < 1), eyes=1.2, brow=1.0, mouth=0.7, kneel=hid),
            human('jezebel', (jx, 0, 0.4), -1.3, 1.0, rs=1.9, re=1.2, ls=0.3, brow=-1.0, mouth=0.6, eyes=1.1,
                  leg=0.5 * math.sin(t * 9) * (jx > 1.05), lean=0.08)]
    cam = V3((0.5, 1.5, 6.6), (0.3, 1.45, 6.1), ease(u))
    return dict(cam=cam, tgt=(0.1, 1.0, 0.0), fov=58, scene=17, sp=list(DES), objs=objs)


# ------------------------------------------------------------------ #4 Amaterasu: cave mouth (scene 4)
def S_ama1(t, u):
    w = wt('wrecked', C_AMA, C_AMA + 1.4)
    sm = seg(t, w - 0.2, w + 0.2)
    flail = math.sin(t * 16) * (t > w - 0.2)
    objs = [human('amaterasu', (-0.6, 0, 1.1), 0.7, 1.0, eyes=1.25, brow=1.0 * sm, mouth=0.7 * sm, rs=0.6 + 1.2 * sm, ls=0.6 + 1.2 * sm,
                  re=1.6 * sm, le=1.6 * sm),
            human('susanoo', (0.9, 0, 1.3), -0.8 + 0.3 * flail, 1.0, rs=2.6 + 0.4 * flail, ls=2.6 - 0.4 * flail, re=0.3, le=0.3,
                  mouth=0.9, brow=-1.0, lean=0.1 * flail, leg=0.5 * flail)]
    if t > w: objs.append(puff((1.6, 0.3, 0.6), 0.4 + 0.4 * eo(seg(t, w, w + 0.5)), seed=9))
    cam = V3((0.2, 1.5, 5.2), (0.15, 1.5, 4.7), ease(u))
    return dict(cam=cam, tgt=(0.1, 1.3, 0.6), fov=48, scene=4, sp=[0.4], objs=objs, title=('#4', 'AMATERASU', 'JAPANESE MYTH'))


def S_ama2(t, u):
    ca = wt('cave', C_AMA2, C_AMA2 + 2.0)
    go = seg(t, C_AMA2, ca + 0.1)
    z = lerp(1.0, -1.6, ease(go))
    dark = seg(t, ca, ca + 0.6)
    objs = [human('amaterasu', (0.0, 0, z), math.pi, 1.0, eyes=0.7, brow=-0.6, mouth=0.1, leg=0.5 * math.sin(t * 10) * (go < 1),
                  rs=0.3, ls=0.3)]
    cam = V3((0.0, 1.4, 4.4), (0.0, 1.3, 3.8), ease(u))
    return dict(cam=cam, tgt=(0.0, 1.1, -0.6), fov=50, scene=4, sp=[lerp(0.4, 0.97, dark)], objs=objs, fade=0.7 * dark)


# ------------------------------------------------------------------ #3 Loki: riverbank + waterfall (scene 18)
WF = (0.0, 0.0, -4.2)


def S_loki1(t, u):
    k = wt('killed', C_LOKI, C_LOKI + 1.4); sneak = seg(t, k, C_LOKI2 + 0.2)
    objs = [human('baldr', (0.6, 0.12, 0.6), 1.57, 1.0, pitch=-1.45, eyes=0.06),
            human('loki', (lerp(-0.4, -1.4, ease(sneak)), 0, 0.3), lerp(0.6, -1.3, seg(t, k, k + 0.3)), 1.0,
                  rs=0.4, ls=0.4, re=1.8, le=1.8, mouth=0.25, brow=-0.6, eyes=0.7, leg=0.45 * math.sin(t * 11) * (sneak > 0) * (sneak < 1),
                  lean=0.08 * sneak)]
    cam = V3((0.0, 1.7, 7.0), (-0.2, 1.65, 6.6), ease(u))
    return dict(cam=cam, tgt=(-0.3, 1.0, 0.3), fov=50, scene=18, sp=[*RIVER], objs=objs, title=('#3', 'LOKI', 'NORSE MYTH'))


def S_loki2(t, u):
    sa = wt('salmon', C_LOKI2, C_LOKI2 + 3.0)
    j = seg(t, sa - 0.1, sa + 0.9)
    y = -0.2 + 2.3 * math.sin(math.pi * j) if 0 < j < 1 else -0.6
    objs = [prop37('waterfall', WF),
            human('loki', (0.9, 0, -2.4), math.pi + 0.3, 1.0, rs=0.4, ls=0.4, leg=0.5 * math.sin(t * 11)) if t < sa - 0.15 else
            prop37('salmon', (lerp(0.6, -0.3, j), y, -2.6), 0.0, 1.5, pitch=0.8 * math.cos(math.pi * j), q=(1.0,))]
    if sa - 0.2 < t < sa + 0.6: objs.append(puff((0.7, 0.8, -2.5), 0.3 + 0.25 * eo(seg(t, sa - 0.2, sa + 0.2)), seed=2))
    cam = V3((1.0, 1.8, 3.8), (0.8, 1.85, 3.2), ease(u))
    return dict(cam=cam, tgt=(0.1, 1.3, -3.0), fov=52, scene=18, sp=[*RIVER], objs=objs)


# ------------------------------------------------------------------ #2 Agni: night beach (scene 13), then the sage (scene 12)
def S_agni1(t, u):
    oc = wt('ocean', C_AGNI, C_AGNI + 2.6)
    run = seg(t, C_AGNI + 0.2, oc - 0.05)
    x = lerp(-6.2, -3.0, ease(run))
    gy = max(0.0, -0.3 + 0.3 * (-x - 3.0))
    dive = seg(t, oc - 0.05, oc + 0.5)
    y = gy - 1.9 * ei(dive)
    objs = [human('agni', (x + 0.8 * dive, y, 2.8), 1.5708 - 0.4 * dive, 1.0, glow=1.0, rs=2.8, ls=2.8, re=0.1, le=0.1,
                  pitch=0.9 * dive, mouth=0.7, brow=1.0, eyes=1.2, leg=0.6 * math.sin(t * 13) * (run < 1))]
    if t > oc: objs.append(puff((-2.1, 0.2, 2.8), 0.6 + 0.8 * eo(seg(t, oc, oc + 0.8)), seed=6))
    cam = V3((-3.6, 1.6, 8.4), (-3.4, 1.5, 7.9), ease(u))
    return dict(cam=cam, tgt=(-3.8, 1.0, 2.6), fov=50, scene=13, sp=[0.6, 0, 0], objs=objs, title=('#2', 'AGNI', 'HINDU MYTH'))


def S_agni2(t, u):
    cu = wt('curse', C_AGNI2, C_AGNI2 + 1.0); a = seg(t, cu - 0.2, cu + 0.2)
    objs = [human('sage', (-0.6, 0, 0), 0.5, 1.0, rs=lerp(1.3, 1.6, a), re=0.1, ls=1.0, le=0.9, kneel=1.0, mouth=0.7 * a,
                  brow=-1.0 * a, eyes=1.1),
            human('agni', (0.9, 0, 0.2), -0.7, 0.9, glow=0.6, eyes=1.25, brow=1.0, mouth=0.7, rs=1.6 * a, ls=1.6 * a, re=1.4, le=1.4)]
    if t >= cu - 0.1: objs.append(prop37('curse', (0.9, 0.9, 0.2), 0, 0.5 + 0.4 * eo(a)))
    cam = V3((0.2, 1.8, 4.4), (0.2, 1.8, 4.0), ease(u))
    return dict(cam=cam, tgt=(0.15, 1.0, 0.0), fov=46, scene=12, sp=[10.0, 3.0, -20.0, 0.05], objs=objs, flash=[(cu, 0.08)])


# ------------------------------------------------------------------ #1 Indra: the dark serpent he killed rises; he shrinks into a lotus
def S_ind1(t, u):
    k = wt('killed', C_IND, C_IND + 3.0); r = seg(t, C_IND + 0.4, C_IND + 1.3)
    run = seg(t, k - 0.1, C_IND2)
    objs = [bakunawa((0.9, 0, POND_Z + 0.8), -0.4, 0.9, rise=eo(r), jaw=0.5 + 0.3 * math.sin(t * 5), hy=0.2 * math.sin(t * 2)),
            human('indra', (lerp(0.2, -1.6, ease(run)), 0, 0.4), lerp(0.4, -1.4, seg(t, k - 0.1, k + 0.2)), 1.0,
                  rs=2.6 * r, ls=2.6 * r, re=0.3, le=0.3, mouth=0.4 + 0.5 * r, brow=1.0, eyes=1.0 + 0.25 * r,
                  leg=0.6 * math.sin(t * 13) * (run > 0) * (run < 1))]
    cam = V3((0.4, 1.8, 6.2), (0.3, 1.85, 5.7), ease(u))
    return dict(cam=cam, tgt=(0.2, 1.8, -0.8), fov=56, scene=18, sp=[*RIVER, 0, 0, 0, 0, 1], objs=objs, flash=[(k, 0.08)],
                title=('#1', 'INDRA', 'HINDU MYTH'))


def S_ind2(t, u):
    lo = wt('lotus', C_IND2, C_IND2 + 1.5); s = seg(t, C_IND2, lo + 0.1)
    sc = lerp(1.0, 0.24, ei(s))
    ix = lerp(-1.0, 0.0, ease(s)); iy = lerp(0.0, 0.45, ease(s)); iz = lerp(POND_Z + 1.6, POND_Z, ease(s))
    objs = [prop37('lotus', (0, -0.25, POND_Z), 0.3, 1.3, q=(0.85,)),
            prop37('lotus', (-1.4, -0.25, POND_Z - 0.6), 1.0, 0.9, q=(0.3,)),
            bakunawa((1.9, 0, POND_Z - 0.6), -0.8, 0.8, rise=1.0, jaw=0.4, hy=0.3 * math.sin(t * 1.5), hp=-0.2),
            human('indra', (ix, iy, iz), 0.2, sc, eyes=1.2, brow=1.0, mouth=0.4, rs=1.0, ls=1.0, kneel=ease(s))]
    if lo - 0.15 < t < lo + 0.5: objs.append(puff((0, 0.55, POND_Z), 0.12 + 0.15 * eo(seg(t, lo - 0.15, lo + 0.2)), seed=4))
    cam = V3((0.9, 1.2, POND_Z + 4.0), (0.6, 0.9, POND_Z + 3.0), ease(u))
    return dict(cam=cam, tgt=(0.2, 0.6, POND_Z), fov=46, scene=18, sp=[*RIVER, 0, 0, 0, 0, 1], objs=objs)


def S_ind3(t, u):
    # loop frame: the same close-up as the hook
    cam = V3((0.45, 0.55, POND_Z + 2.4), (0.55, 0.55, POND_Z + 2.6), ei(u))
    return dict(cam=cam, tgt=(0.0, 0.5, POND_Z), fov=40, scene=18, sp=[*RIVER, 0, 0, 0, 0, 1], objs=lotus_close(t, u, look=0.2))


SHOTS = [
    Shot(0.0, C_ELI, S_hook),
    Shot(C_ELI, C_ELI2, S_eli1), Shot(C_ELI2, C_AMA, S_eli2),
    Shot(C_AMA, C_AMA2, S_ama1), Shot(C_AMA2, C_LOKI, S_ama2),
    Shot(C_LOKI, C_LOKI2, S_loki1), Shot(C_LOKI2, C_AGNI, S_loki2),
    Shot(C_AGNI, C_AGNI2, S_agni1), Shot(C_AGNI2, C_IND, S_agni2),
    Shot(C_IND, C_IND2, S_ind1), Shot(C_IND2, C_SEND, S_ind2), Shot(C_SEND, TOTAL, S_ind3),
]

PAGES = [
    dict(theme='royal', shots=[0], start=0, chapter='Prologue', words=['shh...']),
    dict(theme='royal', shots=[1, 2], start=1, chapter='Chapter V', words=['FWOOSH!']),
    dict(theme='temple', shots=[3, 4], start=0, chapter='Chapter IV', words=['CRASH!']),
    dict(theme='ice', shots=[5, 6], start=1, chapter='Chapter III', words=['splash']),
    dict(theme='forest', shots=[7, 8], start=0, chapter='Chapter II', words=['tssss']),
    dict(theme='royal', shots=[9, 10, 11], start=1, chapter='Chapter I', words=['shh...']),
]
PAGE_SFX = False


def shot_at(T):
    for i, s in enumerate(SHOTS):
        if s.t0 <= T < s.t1: return i
    return len(SHOTS) - 1
