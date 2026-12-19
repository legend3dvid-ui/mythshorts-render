# Loopholes in mythology - shot list. Timing follows voice/vo_timing.json (voice B).
import os, json
from kit5 import *

HERE = os.path.dirname(os.path.abspath(__file__))


class Shot:
    def __init__(s, t0, t1, fn, grade='pop'):
        s.t0, s.t1, s.fn, s.grade = t0, t1, fn, grade


def P(cam, tgt, fov, nx, ny, dist):
    return place(cam, tgt, fov, 9, 16, nx, ny, dist)


# ------------------------------------------------------------------ timing from the voice
_tp = os.path.join(HERE, 'voice', 'vo_timing.json')
if os.path.exists(_tp):
    _T = {d['id']: (d['start'], d['end']) for d in json.load(open(_tp))}
else:
    _T = {'01_hook': (0, 5.2), '02_baldr': (5.4, 11.4), '03_ra': (11.55, 17.0), '04_lleu': (17.2, 27.6), '05_namuchi': (27.8, 35.6), '06_hiranya': (35.8, 47.0)}
IDS = ['01_hook', '02_baldr', '03_ra', '04_lleu', '05_namuchi', '06_hiranya']
TOTAL = round(_T['06_hiranya'][1] + 0.35, 2)


def span(i):
    a = 0.0 if i == 0 else _T[IDS[i]][0] - 0.12
    b = TOTAL if i == len(IDS) - 1 else _T[IDS[i + 1]][0] - 0.12
    return a, b


def cut(i, f):  # time at fraction f of line i's span
    a, b = span(i); return a + (b - a) * f


def word_t(word, after=0.0):
    """start time of the first spoken word matching `word` after time `after`"""
    p = os.path.join(HERE, 'voice', 'vo_words.json')
    if not os.path.exists(p): return None
    for s in json.load(open(p, encoding='utf-8')):
        for w in s['words']:
            if w['start'] >= after and word.lower() in w['word'].lower(): return w['start']
    return None


def wt(word, after, default):
    v = word_t(word, after); return v if v is not None else default


# ------------------------------------------------------------------ #3 Lleu: riverbank (scene 18)
SUN18 = (6.0, 8.0, -12.0)
LLEU_Y = 0.62


def lleu_pose(t, bal=1.0):
    wob = 0.06 * math.sin(t * 5.0) * bal
    return human('lleu', (0.0, LLEU_Y, 0.0), math.pi / 2, 1.0, leg=0.7 * bal, rs=1.5 * bal, ls=1.5 * bal, rab=1.3 * bal, lab=1.3 * bal,
                 lean=wob, tilt=-wob, mouth=0.25, brow=0.4)


def wales_set(t):
    return [prop37('shelter', (0, 0, 0)), prop37('tub', (-0.55, 0, 0), math.pi / 2), goat((0.55, 0, 0), 0.0, 1.0, bob=math.sin(t * 3))]


def S_hook1(t, u):
    cam = V3((1.0, 1.7, 5.4), (0.8, 1.75, 4.8), ease(u))
    objs = wales_set(t) + [lleu_pose(t)]
    return dict(cam=cam, tgt=(0.0, 1.85, 0.0), fov=48, scene=18, sp=[*SUN18, 0.0], objs=objs,
                text=[("HE COULD ONLY DIE", 0.12, 0.0, 99), ("ON A GOAT", 0.19, 0.0, 99)])


# ------------------------------------------------------------------ #1 palace (scene 19)
SUN19 = (-14.0, 1.6, -30.0)
PILLAR = (-1.9, 0.0, -1.2)


def S_hook2(t, u):
    burst = eo(u / 0.4)
    nar_s = 1.15 * eo((u - 0.15) / 0.4)
    objs = [prop37('pillar', PILLAR, 0, 1.0, q=(burst,))]
    if nar_s > 0.02:
        objs.append(human('narasimha', (PILLAR[0] + 0.2, 0.0, PILLAR[2] + 0.9 * eo((u - 0.15) / 0.4)), 0.25, nar_s, rs=2.6, ls=2.6, re=0.5, le=0.5, brow=-0.8, mouth=0.8))
    cam = V3((0.6, 1.6, 4.4), (0.4, 1.7, 3.8), ease(u))
    return dict(cam=cam, tgt=(-1.4, 1.5, -1.2), fov=50, scene=19, sp=[*SUN19, 0.11, 0, 0.0], objs=objs, shake=0.5 if u < 0.25 else 0)


def S_hiranya1(t, u):
    a0, b0 = span(5)
    king = human('hiranya', (0.6, 0.0, 0.9), -0.15, 1.05, rs=1.6, ls=1.6, rab=0.9, lab=0.9, re=0.3, le=0.3, mouth=0.6 + 0.3 * math.sin(t * 9), brow=-0.5, tilt=-0.15)
    objs = [prop37('pillar', PILLAR, 0, 1.0, q=(0.0,)), king]
    cam = V3((1.6, 1.4, 5.0), (1.3, 1.5, 4.3), ease(u))
    items = ["NOT MAN", "NOT BEAST", "NOT DAY", "NOT NIGHT", "NOT INSIDE", "NOT OUTSIDE", "NO WEAPON"]
    keys = ["man", "beast", "day", "night", "inside", "outside", "weapon"]
    tt = a0; ck = []
    for it, k in zip(items, keys):
        tt = wt(k, tt, tt + 0.5); ck.append((it, tt, False))
    return dict(cam=cam, tgt=(0.4, 1.4, -0.6), fov=50, scene=19, sp=[*SUN19, 0.11, 0, 0.0], objs=objs,
                title=("#1", "HIRANYAKASHIPU", "INDIA"), checklist=ck)


def S_hiranya2(t, u):
    a0, b0 = span(5)
    burst = eo(u / 0.2)
    move = ease((u - 0.15) / 0.35)
    door = (0.0, 0.28, -2.15)
    npos = V3((PILLAR[0] + 0.2, 0.0, PILLAR[2] + 0.4), door, move)
    objs = [prop37('pillar', PILLAR, 0, 1.0, q=(burst,))]
    seated = move > 0.95
    objs.append(human('narasimha', npos, 0.0 if seated else 0.6, 1.15, kneel=1.0 if seated else 0.0, leg=0 if seated else 0.6 * math.sin(t * 10),
                      rs=lerp(1.2, 2.7, ease((u - 0.75) / 0.15)), ls=lerp(1.2, 2.7, ease((u - 0.75) / 0.15)), re=0.4, le=0.4, brow=-0.8, mouth=0.7))
    if seated:
        objs.append(human('hiranya', (-0.85, 0.95, -1.75), math.pi / 2, 1.0, -math.pi / 2, mouth=0.8, brow=0.8, rs=2.5, ls=0.3))
    else:
        objs.append(human('hiranya', (0.6, 0.0, 0.9), -0.15 + 2.5 * move, 1.05, mouth=0.9, brow=0.8, rs=2.6, ls=2.6))
    cam = V3((1.2, 1.5, 4.4), (0.5, 1.3, 2.4), ease(u))
    t_dusk = wt("dusk", a0, cut(5, 0.65)); t_door = wt("doorstep", a0, cut(5, 0.75)); t_claw = wt("claws", a0, cut(5, 0.85))
    t_lion = wt("lion", a0, cut(5, 0.55))
    ck = [("HALF LION", t_lion, True), ("AT DUSK", t_dusk, True), ("ON A DOORSTEP", t_door, True), ("ONLY CLAWS", t_claw, True)]
    end = b0
    return dict(cam=cam, tgt=(-0.2, 1.2, -1.8), fov=50, scene=19, sp=[*SUN19, 0.11, 0, 1.0], objs=objs, checklist=ck,
                flash=[(end - 0.28, 0.28)], shake=0.4 if u < 0.2 else 0)


# ------------------------------------------------------------------ #5 Baldr (scene 12)
SUN12 = (-14.0, 6.0, -25.0)
BALDR = (0.0, 0.6, 0.0)


def S_baldr1(t, u):
    objs = [human('baldr', BALDR, 0.3, 1.0, rs=0.5, ls=0.5, rab=0.6, lab=0.6, brow=0.4, mouth=0.35)]
    # spears and rocks fly in and bounce off
    for k in range(3):
        ph = (u * 2.2 + k / 3.0) % 1.0
        start = np.array([3.0 - 6.0 * (k % 2), 1.6 + 0.3 * k, 2.5]); hitp = np.array([0.0, 1.8, 0.25])
        if ph < 0.55:
            p = start + (hitp - start) * (ph / 0.55)
        else:
            b = (ph - 0.55) / 0.45; p = hitp + np.array([(1 - 2 * (k % 2)) * 1.5 * b, 1.0 * b - 2.5 * b * b, 1.0 * b])
        d = hitp - start
        if k == 1: objs.append(bundle(tuple(p), 1, 1.2, spin := ph * 9))
        else: objs.append(prop37('spear', tuple(p), math.atan2(d[0], d[2]) + (ph > 0.55) * ph * 8, 0.7, -0.2))
    cam = V3((0.6, 1.5, 5.0), (0.4, 1.55, 4.4), ease(u))
    return dict(cam=cam, tgt=(0.0, 1.4, 0.0), fov=46, scene=12, sp=[*SUN12, 0.09], objs=objs, title=("#5", "BALDUR", "NORSE MYTH"),
                text=[("NOTHING CAN HURT HIM", 0.27, cut(1, 0.05), cut(1, 0.5))])


LOKI = (1.6, 0.0, 1.9)


def S_baldr2(t, u):
    a0, b0 = span(1)
    t_throw = wt("dart", a0, cut(1, 0.85)) - 0.35
    k = clamp((t - t_throw) / 0.45)
    ly = face_yaw(LOKI, BALDR)
    objs = [human('baldr', BALDR, 0.3, 1.0, rs=0.5, ls=0.5, rab=0.6, lab=0.6, brow=0.4 if k < 1 else 0.9, mouth=0.35 if k < 1 else 0.9)]
    loki_kw = dict(rs=lerp(2.4, 1.2, k), re=0.4, brow=-0.8, mouth=0.4, held=8 if k <= 0 else 0)
    objs.append(human('loki', LOKI, ly, 1.0, **loki_kw))
    if 0 < k < 1:
        hand = hand_world('loki', LOKI, ly, 1.0, 'R', rs=2.4, re=0.4)
        tgt = np.array([BALDR[0], BALDR[1] + 1.25, BALDR[2] + 0.2])
        p = hand + (tgt - hand) * k
        dv = tgt - hand
        objs.append(prop37('dart', tuple(p), math.atan2(dv[0], dv[2]), 1.0, -math.atan2(dv[1], math.hypot(dv[0], dv[2]))))
    cam = V3((0.6, 1.7, 5.6), (0.6, 1.7, 5.0), ease(u))
    return dict(cam=cam, tgt=(0.7, 1.4, 0.8), fov=50, scene=12, sp=[*SUN12, 0.09], objs=objs,
                labels=[("LOKI", (LOKI[0], LOKI[1] + 2.4, LOKI[2]), a0 + (b0 - a0) * 0.55, b0)],
                flash=[(t_throw + 0.45, 0.2)], shake=0.4 if t_throw + 0.45 < t < t_throw + 0.75 else 0,
                text=[("MISTLETOE", 0.2, t_throw - 0.3, b0)])


# ------------------------------------------------------------------ #4 Ra (scene 17)
SUN17 = (-7.0, 1.4, -30.0)
RA = (-0.4, 0.0, 0.0); ISIS = (1.0, 0.0, -0.4)


def S_ra1(t, u):
    a0, b0 = span(2)
    objs = [human('ra', RA, 0.3, 1.1, rs=0.3, ls=0.3, brow=-0.2, mouth=0.1),
            human('isis', ISIS, -0.6, 0.95, rs=lerp(0.3, 1.6, ease(u / 0.5)), re=lerp(0.2, 1.4, ease(u / 0.5)), brow=-0.4, mouth=0.2)]
    form = ease((u - 0.45) / 0.5)
    if form > 0.01:
        objs.append(snake((0.4, 0.0, 0.8), -1.2, 0.9 * form, rise=form, phase=t * 3))
    cam = V3((0.6, 1.3, 5.0), (0.5, 1.3, 4.4), ease(u))
    return dict(cam=cam, tgt=(0.2, 1.2, 0.0), fov=46, scene=17, sp=[*SUN17, 0.12], objs=objs, title=("#4", "RA", "EGYPTIAN MYTH"),
                labels=[("ISIS", (ISIS[0], ISIS[1] + 2.25, ISIS[2]), a0 + (b0 - a0) * 0.3, b0)])


def S_ra2(t, u):
    a0, b0 = span(2)
    strike = eo((u - 0.35) / 0.15)
    bit = u > 0.5
    objs = [human('ra', RA, 0.3, 1.1, rs=2.2 if bit else 0.3, ls=2.2 if bit else 0.3, re=0.8 if bit else 0, le=0.8 if bit else 0, brow=0.9 if bit else -0.2, mouth=0.9 if bit else 0.1),
            human('isis', ISIS, -0.6, 0.95, rs=0.4, brow=-0.6, mouth=0.4),
            snake((0.15, 0.0, 0.55), -1.9, 0.9, rise=1.0, strike=strike, phase=t * 3, mouth=1.0 if strike > 0.5 else 0.0)]
    cam = V3((2.7, 1.3, 5.3), (2.4, 1.3, 4.8), ease(u))
    return dict(cam=cam, tgt=(0.0, 1.2, 0.1), fov=50, scene=17, sp=[*SUN17, 0.12], objs=objs,
                text=[("MADE FROM HIS SPIT", 0.2, a0 + (b0 - a0) * 0.3, b0)], shake=0.4 if 0.48 < u < 0.6 else 0, flash=[(a0 + (b0 - a0) * 0.5, 0.12)])


# ------------------------------------------------------------------ #3 Lleu shots
WIFE = (2.3, 0.0, 1.9); GRONW = (-2.8, 0.0, -1.4)


def S_lleu1(t, u):
    cam = V3((5.2, 2.4, 7.2), (4.4, 2.0, 6.2), ease(u))
    objs = wales_set(t) + [human('lleu', (1.0, 0.0, 1.4), face_yaw((1.0, 0, 1.4), WIFE), 1.0, rs=0.3, ls=0.3, brow=0.3), human('blodeuwedd', WIFE, -2.4, 1.0, rs=0.6, re=1.2, mouth=0.3)]
    return dict(cam=cam, tgt=(0.0, 0.8, -0.8), fov=50, scene=18, sp=[*SUN18, 0.0], objs=objs, title=("#3", "LLEU", "WELSH MYTH"),
                text=[("BESIDE A RIVER", 0.27, cut(3, 0.12), cut(3, 0.4))])


def S_lleu2(t, u):
    bal = ease(u / 0.3)
    objs = wales_set(t) + [lleu_pose(t, bal) if bal > 0.05 else human('lleu', (0.0, LLEU_Y, 0.0), math.pi / 2, 1.0)]
    ang = lerp(0.3, 1.2, ease(u))
    cam = (math.sin(ang) * 5.2, 1.8, math.cos(ang) * 5.2)
    return dict(cam=cam, tgt=(0.0, 1.75, 0.0), fov=50, scene=18, sp=[*SUN18, 0.0], objs=objs,
                text=[("1 FOOT ON A BATHTUB", 0.17, cut(3, 0.42), cut(3, 0.72)), ("1 FOOT ON A GOAT", 0.23, wt("goat", cut(3, 0.4), cut(3, 0.55)), cut(3, 0.72))])


def S_lleu3(t, u):
    a0, b0 = span(3)
    raise_ = ease((u - 0.55) / 0.25)
    objs = wales_set(t) + [lleu_pose(t), human('blodeuwedd', WIFE, face_yaw(WIFE, (0, 0, 0)), 1.0, rs=1.2, re=1.0, mouth=0.5, brow=0.5)]
    objs.append(human('gronw', GRONW, face_yaw(GRONW, (0, 1, 0)), 1.05, held=7, rs=lerp(0.6, 2.8, raise_), re=lerp(0.6, 0.1, raise_), brow=-0.8, mouth=0.2))
    cam = V3((1.2, 2.0, 7.2), (1.0, 2.0, 6.5), ease(u))
    return dict(cam=cam, tgt=(-0.4, 1.7, 0.0), fov=52, scene=18, sp=[*SUN18, 0.0], objs=objs,
                labels=[("HIS WIFE", (WIFE[0], WIFE[1] + 2.2, WIFE[2]), a0 + (b0 - a0) * 0.72, b0)], flash=[(b0 - 0.2, 0.2)])


# ------------------------------------------------------------------ #2 Namuchi (scene 13 twilight)
INDRA = (-1.5, 0.0, 1.2); NAM = (1.5, 0.0, -0.6)


def S_nam1(t, u):
    objs = [human('indra', INDRA, face_yaw(INDRA, NAM), 1.0, held=4, rs=0.6, re=0.6, brow=-0.5),
            human('namuchi', NAM, face_yaw(NAM, INDRA), 1.35, rs=1.8, ls=1.8, rab=0.8, lab=0.8, brow=-0.7, mouth=0.7 + 0.2 * math.sin(t * 8))]
    for i in range(5): objs.append(prop37('foam', (-0.8 + 0.6 * i, 0.04, 2.2 - 0.3 * (i % 2)), i, 0.35))
    cam = V3((0.0, 1.6, 8.6), (0.0, 1.6, 7.8), ease(u))
    return dict(cam=cam, tgt=(0.0, 1.6, 0.0), fov=52, scene=13, sp=[1, 1, 0, 0], objs=objs, title=("#2", "NAMUCHI", "INDIA"),
                text=[("NOT DAY OR NIGHT", 0.27, cut(4, 0.1), cut(4, 0.55)), ("NOT WET OR DRY", 0.33, wt("wet", cut(4, 0.2), cut(4, 0.4)), cut(4, 0.55))])


def S_nam1b(t, u):
    d = S_nam1(t, u); d.pop('title', None)
    d['cam'] = V3((-3.6, 2.5, 3.9), (-3.3, 2.4, 3.5), ease(u)); d['tgt'] = (1.4, 1.9, -0.6)
    return d


def S_nam2(t, u):
    a0, b0 = span(4)
    t_throw = wt("foam", a0, cut(4, 0.9)) - 0.3
    k = clamp((t - t_throw) / 0.4)
    iy = face_yaw(INDRA, NAM)
    nam_s = 1.35 * (1 - ease((t - t_throw - 0.4) / 0.25))
    objs = [human('indra', INDRA, iy, 1.0, held=9 if k <= 0 else 0, rs=lerp(1.0, 2.4, ease(u / 0.5)) if k <= 0 else 1.4, re=0.3, brow=-0.6, mouth=0.3)]
    if nam_s > 0.03: objs.append(human('namuchi', NAM, face_yaw(NAM, INDRA), nam_s, rs=1.8, ls=1.8, brow=0.6, mouth=0.9))
    if 0 < k < 1:
        hand = hand_world('indra', INDRA, iy, 1.0, 'R', rs=2.4, re=0.3)
        tgt = np.array([NAM[0], 1.9, NAM[2]])
        objs.append(prop37('foam', tuple(hand + (tgt - hand) * k), 0, 0.6))
    for i in range(5): objs.append(prop37('foam', (-0.8 + 0.6 * i, 0.04, 2.2 - 0.3 * (i % 2)), i, 0.35))
    cam = V3((-0.6, 1.6, 6.3), (-0.6, 1.6, 5.7), ease(u))
    return dict(cam=cam, tgt=(-0.1, 1.7, 0.3), fov=52, scene=13, sp=[1, 1, 0, 0], objs=objs, flash=[(t_throw + 0.4, 0.2)],
                shake=0.4 if t_throw + 0.4 < t < t_throw + 0.7 else 0, text=[("TWILIGHT + SEA FOAM", 0.2, t_throw - 0.2, b0)])


# ------------------------------------------------------------------ timeline
def build():
    h0, h1 = span(0)
    hs = wt("craziest", 0.3, cut(0, 0.5)) - 0.35
    S = [Shot(h0, hs, S_hook1), Shot(hs, h1, S_hook2)]
    a, b = span(1); S += [Shot(a, cut(1, 0.5), S_baldr1), Shot(cut(1, 0.5), b, S_baldr2)]
    a, b = span(2); S += [Shot(a, cut(2, 0.45), S_ra1), Shot(cut(2, 0.45), b, S_ra2)]
    a, b = span(3)
    m1 = wt("bathtub", a, cut(3, 0.45)) - 0.5; m2 = wt("wife", a, cut(3, 0.68)) - 0.2
    S += [Shot(a, m1, S_lleu1), Shot(m1, m2, S_lleu2), Shot(m2, b, S_lleu3)]
    a, b = span(4); m = wt("twilight", a, cut(4, 0.7)) - 0.3; m0 = wt("day", a, cut(4, 0.35)) - 0.25
    S += [Shot(a, m0, S_nam1), Shot(m0, m, S_nam1b), Shot(m, b, S_nam2)]
    a, b = span(5); m = wt("vishnu", a, cut(5, 0.5)) - 0.2
    S += [Shot(a, m, S_hiranya1), Shot(m, b, S_hiranya2)]
    return S


SHOTS = build()


def shot_at(T):
    for i, s in enumerate(SHOTS):
        if s.t0 <= T < s.t1: return i
    return len(SHOTS) - 1

VIDEO_NAME = 'Craziest Loopholes in Mythology'
THUMB = (('CRAZIEST LOOPHOLES', 'IN MYTHOLOGY'), '#1 BEAT EVERY RULE', 1.2)
FIX = {'baldur': 'Baldur', 'lay': 'Lleu', 'le': 'Lleu', 'nemuchi': 'Namuchi', 'namoochee': 'Namuchi'}
