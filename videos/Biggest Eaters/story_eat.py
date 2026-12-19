# Biggest Eaters in Mythology - shot list, timed to voice B (vo.wav, 54.43 s)
from kit5 import *

ASPECT = 9 / 16
TOTAL = 54.43


class Shot:
    def __init__(s, t0, t1, fn, grade='pop'):
        s.t0, s.t1, s.fn, s.grade = t0, t1, fn, grade


def P(cam, tgt, fov, nx, ny, dist):  # place a point in screen space (aspect-correct)
    return place(cam, tgt, fov, 9, 16, nx, ny, dist)


# ------------------------------------------------------------------ lineup (scene 15)
LINE = dict(
    han=((-3.0, 0, 0.0), 1.0),
    kronos=((-1.5, 0, 0.0), 1.55),
    bak=((1.5, 2.2, -1.6), 0.72),
    skoll=((3.9, 0, 0.2), 2.3),
    hati=((5.3, 0, -0.6), 2.1),
    shesha=((9.2, 0, -2.6), 2.3),
)


def lineup_objs(fill):
    o = []
    p, s = LINE['han']; o.append(hanuman(p, 0, s, reach=0.9, eyes=1, look=1, mouth=0.4))
    p, s = LINE['kronos']; o.append(human('kronos', p, 0.0, s, held=5, rs=0.3, re=0.3, brow=-0.3))
    p, s = LINE['bak']; o.append(bakunawa(p, 0.3, s, rise=1.0, hy=0.6, jaw=0.4, coil=0.8))
    p, s = LINE['skoll']; o.append(dog('skoll', p, 0.5, s, jaw=0.4, hp=0.2))
    p, s = LINE['hati']; o.append(dog('hati', p, 0.3, s, jaw=0.3, hp=0.25))
    p, s = LINE['shesha']; o.append(shesha(p, 0, s, 0.6))
    vp = np.array(p) + np.array([1.0, 0.72, 0.3]) * s
    o.append(human('vishnu', tuple(vp), 0, 0.95 * s, rs=0.4, re=1.2, ls=0.4, le=1.2, kneel=1.0, brow=-0.3))
    sp = [fill.get(k, 0) for k in ['han', 'kronos', 'bak', 'skoll', 'skoll', 'vishnu', 'vishnu', 'x']]
    return o, sp


def S_lineup(t, u):
    k = ease(u)
    cam = V3((-3.0, 0.75, 3.0), (6.0, 5.0, 14.5), k)
    tgt = V3((-3.0, 0.65, 0), (5.5, 4.2, 0), k)
    objs, sp = lineup_objs({'han': 1.0})
    return dict(cam=cam, tgt=tgt, fov=50, scene=15, sp=sp, objs=objs, ruler=k)


def snap(key, pt, dist, up=0.0):
    def fn(t, u):
        objs, sp = lineup_objs({'han': 1.0, key: eo(u * 1.6)})
        c = np.array(pt, float)
        cam = tuple(c + np.array([0.3, 0.2 + up, dist * (1.0 - 0.06 * u)]))
        return dict(cam=cam, tgt=tuple(c + np.array([0, up * 0.3, 0])), fov=50, scene=15, sp=sp, objs=objs, whoosh=True)
    return fn


# ------------------------------------------------------------------ hook (scene 10)
def S_hook(t, u):
    cam = V3((0.0, 2.6, 3.4), (0.0, 2.75, 2.8), ease(u))
    tgt = (0.0, 5.2, -6.0)
    sunp = P((0.0, 2.6, 3.2), tgt, 50, 0.1, 0.55, 40.0)
    hp = P((0.0, 2.6, 3.2), tgt, 50, 0.0, -0.22, 2.6)
    hp = (hp[0], hp[1] - 0.45 + 0.25 * u, hp[2])
    yaw = face_yaw(hp, (0.0, 2.6, 3.2))
    objs = [hanuman(hp, yaw, 1.0, -0.12, reach=0.92 + 0.04 * math.sin(t * 9), tuck=0.8, mouth=0.75, tail=t * 3, tilt=-0.15, look=1.0),
            puff((-4, 1.0, -6), 1.8, 1, 0.3), puff((5, 1.8, -12), 2.6, 2, -0.2), puff((-8, 5.5, -22), 3.5, 3, 0.1), puff((3.2, 0.6, -2 + u * 0.6), 1.0, 4, 0.5)]
    return dict(cam=cam, tgt=tgt, fov=50, scene=10, sp=[*sunp, 0.15 + 0.02 * u], objs=objs,
                text=[("HE TRIED TO", 0.12, 0.0, 9), ("EAT THE SUN", 0.19, 0.0, 9)])


# ------------------------------------------------------------------ #5 Kronos (scene 11)
KP = (0.0, 0.0, -1.2); KS = 3.2; KYAW = 0.15
SUN11 = (9.0, 3.2, -30.0)


def S_kronos1(t, u):
    # raises a baby-god bundle to his mouth and gulps it
    lift = ease(u / 0.6)
    gulp = ease((u - 0.68) / 0.12)
    kw = dict(rs=lerp(0.3, 2.25, lift), re=lerp(0.2, 1.35, lift), ls=0.25, le=0.3, held=5, hang=1.2, mouth=0.95 if 0.35 < u < 0.74 else 0.05,
              brow=-0.5 if u < 0.74 else 0.5, lean=0.05)
    kw2 = dict(kw); kw2['held'] = 0
    # sickle in LEFT hand instead: put held on right -> keep sickle as identity, babies come from left hand
    kwL = dict(rs=0.25, re=0.3, ls=lerp(0.3, 2.25, lift), le=lerp(0.2, 1.35, lift), held=5, hang=1.2, mouth=kw['mouth'], brow=kw['brow'], lean=0.05)
    hand = hand_world('kronos', KP, KYAW, KS, 'L', **kwL)
    mouth = mouth_world('kronos', KP, KYAW, KS, **kwL)
    bp = V3(tuple(hand + np.array([0, 0.25, 0.1])), tuple(mouth), ease((u - 0.55) / 0.15))
    bs = 1.6 * (1.0 - gulp)
    objs = [human('kronos', KP, KYAW, KS, **kwL)]
    if bs > 0.02: objs.append(bundle(bp, 0, bs * 1.5))
    cam = V3((4.6, 1.8, 11.5), (3.8, 2.2, 10.2), ease(u))
    return dict(cam=cam, tgt=(0.0, 5.0, -1.0), fov=50, scene=11, sp=[*SUN11, 0.12], objs=objs,
                title=("#5", "KRONOS", "GREEK MYTH"), shake=0.25 if 0.7 < u < 0.78 else 0)


RHEA = (2.4, 0.0, 2.2)


def S_kronos2(t, u):
    # Rhea hands up the rock in a blanket; he swallows that too
    ry = face_yaw(RHEA, KP)
    grab = ease((u - 0.2) / 0.35)
    gulp = ease((u - 0.62) / 0.1)
    reach = ease((u - 0.08) / 0.2) * (1 - ease((u - 0.6) / 0.2))
    kyaw = KYAW + 0.35
    kw = dict(ls=0.25, le=0.3, rs=lerp(0.3, 2.0, reach + grab * 0.5), re=lerp(0.2, 1.2, grab), held=0, lean=0.22 * reach,
              mouth=0.95 if 0.45 < u < 0.66 else (0.25 if u > 0.75 else 0.05), brow=0.6 if u > 0.72 else -0.2, tilt=-0.15 * reach)
    kw['held'] = 0
    kronos = human('kronos', KP, kyaw, KS, **kw)
    mouth = mouth_world('kronos', KP, kyaw, KS, **kw)
    rhw = dict(rs=2.7, re=0.2, ls=2.7, le=0.2) if u < 0.35 else dict(rs=lerp(2.7, 0.4, ease((u - 0.35) / 0.2)), ls=lerp(2.7, 0.4, ease((u - 0.35) / 0.2)))
    rhea = human('rhea', RHEA, ry, 1.0, **rhw, brow=0.3, mouth=0.2)
    hands = (hand_world('rhea', RHEA, ry, 1.0, 'R', rs=2.7, re=0.2) + hand_world('rhea', RHEA, ry, 1.0, 'L', ls=2.7, le=0.2)) / 2
    bp = V3(tuple(hands + np.array([0, 0.25, 0])), tuple(mouth), grab)
    bs = lerp(1.0, 1.7, grab) * (1 - gulp)
    objs = [kronos, rhea]
    if bs > 0.02: objs.append(bundle(bp, 1, bs, ry))
    cam = V3((6.6, 1.5, 6.6), (6.0, 1.8, 5.8), ease(u))
    return dict(cam=cam, tgt=(0.6, 4.3, -0.4), fov=56, scene=11, sp=[*SUN11, 0.12], objs=objs,
                text=[("IT WAS A ROCK", 0.16, 12.55, 13.8)], shake=0.2 if 0.62 < u < 0.7 else 0,
                labels=[("RHEA", RHEA, 10.0, 11.6)])


# ------------------------------------------------------------------ #4 Bakunawa (scene 13)
BKP = (1.2, 0.0, -9.0); BKS = 2.0
MOONS = [(-7.0 + 2.3 * i, 7.2 + 1.3 * math.sin(i * 0.9 + 0.4), -17.0) for i in range(7)]
MOON_S = 0.6


def bak_head(rise, wig, coil=1.0):
    s = 1.0
    R = 1.4 * coil * (1 - 0.55 * s); a = s * 5 + wig * 0.6
    loc = np.array([R * math.sin(a), -3 + 7.5 * s * rise, R * math.cos(a) - 0.6 * s])
    return np.array(BKP) + loc * BKS


def moons_state(T):
    # moon i eaten at time EAT[i]; returns list of (pos, scale)
    EAT = [16.9, 17.35, 17.8, 18.25, 18.7, 19.15]
    out = []
    for i, m in enumerate(MOONS):
        if i < 6:
            e = clamp((T - (EAT[i] - 0.3)) / 0.3)
            out.append((m, MOON_S * (1 - e), e, EAT[i]))
        else:
            out.append((m, MOON_S, 0, 99))
    return out


def S_bak1(t, u):
    rise = lerp(0.25, 1.0, eo(u / 0.4))
    wig = t * 1.2
    hd = bak_head(rise, wig)
    objs = [bakunawa(BKP, 0.0, BKS, rise, 0, 0, 0.3 + 0.6 * abs(math.sin(t * 6.5)) * (t > 16.4), wig)]
    target = None
    for (m, sc, e, te) in moons_state(t):
        if sc > 0.01:
            pos = V3(m, tuple(hd + np.array([0, 0.3, 0.8])), ease(e))
            objs.append(moon(pos, sc))
    cam = V3((0.6, 1.0, 9.5), (0.3, 1.4, 8.3), ease(u))
    return dict(cam=cam, tgt=(-0.8, 5.6, -8.0), fov=58, scene=13, sp=[1, 0, 0, 0], objs=objs,
                title=("#4", "BAKUNAWA", "PHILIPPINES"), gulps=[16.9, 17.35, 17.8, 18.25, 18.7, 19.15])


VILL = [(-4.6, 0.0, 7.0), (-5.4, 0.0, 7.6), (-4.3, 0.0, 8.2), (-6.0, 0.0, 6.6)]


def vg(x, z):  # beach height under villagers
    k1 = max(0.0, min(1.0, (z - 3.0) / 3.0)); k1 = k1 * k1 * (3 - 2 * k1)
    k2 = max(0.0, min(1.0, (1.0 - x) / 3.0)); k2 = k2 * k2 * (3 - 2 * k2)
    return min(-0.3 + 0.3 * (-x - 3.0) + 0.35 * k1 * k2, 0.5)


def S_bak2(t, u):
    rec = ease((u - 0.45) / 0.35)
    rise = lerp(1.0, 0.75, rec)
    wig = t * 1.2
    objs = [bakunawa(BKP, 0.0, BKS, rise, 0.0, lerp(0, 0.5, rec), lerp(0.4, 0.05, rec), wig)]
    objs.append(moon(MOONS[6], MOON_S * (1 + 0.15 * rec)))
    rings = []
    c0 = (-3.4, 1.5, 12.2); tg = (0.2, 4.0, -6.0)
    spots = [(-0.62, -0.5, 4.2), (-0.3, -0.55, 4.6), (-0.82, -0.42, 5.6), (-0.05, -0.48, 5.8)]
    for i, (nx, ny, dd) in enumerate(spots):
        x, _, z = P(c0, tg, 58, nx, ny, dd)
        y = max(vg(x, z), 0.02)
        bang = math.sin(t * 14 + i * 1.7)
        objs.append(human('villager' if i % 2 == 0 else 'villager2', (x, y, z), face_yaw((x, 0, z), BKP), 0.75,
                          rs=2.4 + 0.35 * bang, re=0.3, ls=1.6 - 0.4 * bang, le=0.8, held=6, mouth=0.6, brow=-0.3))
        rings.append(((x, y + 1.9 * 0.75, z), i * 0.13))
    cam = V3((-3.4, 1.5, 12.2), (-3.1, 1.5, 11.5), ease(u))
    return dict(cam=cam, tgt=(0.2, 4.0, -6.0), fov=58, scene=13, sp=[1, 0, 0, 0], objs=objs, rings=rings)


# ------------------------------------------------------------------ #3 Hanuman (scenes 12, 10)
SUN12 = (-22.0, 5.0, -25.0)
HP12 = (0.0, 0.6, 0.0)


def S_han1(t, u):
    yawn = clamp((t - 23.4) / 1.4)
    yw = math.sin(yawn * math.pi)
    eyes = 0.1 if t < 24.6 else 1.0
    pat = clamp((t - 25.3) / 1.0)
    kw = dict(reach=lerp(0.15, 0.95, yw) if pat <= 0 else 0.28 + 0.05 * math.sin(t * 16), tuck=0, mouth=0.9 * yw if pat <= 0 else 0.25,
              eyes=eyes, tail=t * 2, look=0, tilt=-0.2 * yw)
    objs = [hanuman(HP12, 0.35, 1.0, 0, **kw)]
    cam0 = (2.4, 1.15, 2.4); tgt0 = (-1.2, 1.5, -2.2)
    sunp = P(cam0, tgt0, 48, -0.42, 0.55, 40.0)
    cam = V3((1.5, 1.15, 3.1), (1.2, 1.05, 2.5), ease(u))
    return dict(cam=cam, tgt=(0.0, 1.0, 0.0), fov=42, scene=12, sp=[*sunp, 0.09], objs=objs,
                title=("#3", "HANUMAN", "INDIA"))


def S_han2(t, u):
    cam0 = (2.4, 1.15, 2.4); tgt0 = (-1.2, 1.5, -2.2)
    sunp = P(cam0, tgt0, 48, -0.42, 0.55, 40.0)
    look = ease(u / 0.15)
    crouch = ease((u - 0.55) / 0.12) * (1 - ease((u - 0.7) / 0.05))
    leap = ei((u - 0.7) / 0.3)
    yaw = face_yaw(HP12, sunp)
    dirv = nrm(np.array(sunp) - np.array(HP12))
    pos = tuple(np.array(HP12) + np.array([0, -0.12 * crouch, 0]) + dirv * 9.0 * leap)
    kw = dict(reach=lerp(0.1, 0.95, leap) if leap > 0 else 0.1 + 0.2 * crouch, tuck=1.0 * crouch + 0.8 * leap, mouth=0.35 + 0.5 * leap, eyes=1, look=1,
              tail=t * 3, tilt=-0.3 * look, turn=0.0)
    objs = [hanuman(pos, yaw + 0.5 * (1 - leap), 1.0, 0.35 * leap, **kw)]
    tgt = tuple(np.array(tgt0) + np.array([0, 3.5 * leap, 0]))
    return dict(cam=cam0, tgt=tgt, fov=48, scene=12, sp=[*sunp, 0.09], objs=objs,
                bubble=(pos, 26.55, 28.25))


def S_han3(t, u):
    cam = V3((0.0, 3.3, 4.6), (0.15, 3.45, 4.1), ease(u))
    tgt = (0.6, 4.6, -5.0)
    c0 = (0.0, 3.3, 4.6)
    sunp = P(c0, tgt, 50, 0.05, 0.62, 40.0)
    hp = P(c0, tgt, 50, lerp(-0.5, -0.25, u), lerp(-0.2, -0.05, u), 4.2)
    hy = face_yaw(hp, (hp[0] + 1, hp[1], hp[2] - 0.6))
    appear = eo((u - 0.15) / 0.3)
    raise_ = ease((u - 0.45) / 0.35)
    ip0 = P(c0, tgt, 50, 0.62, 0.34, 7.2)
    ip = (ip0[0] + 2.5 * (1 - appear), ip0[1] - 1.0, ip0[2])
    iy = face_yaw(ip, hp)
    objs = [hanuman(hp, hy, 1.0, 0.45, reach=0.2, reach2=0.85, tuck=0.9, mouth=0.75, tail=t * 3, look=1),
            puff((ip[0], ip[1] - 0.15, ip[2]), 1.0, 5),
            human('indra', (ip[0], ip[1] + 0.05, ip[2]), iy, 0.85, held=4, rs=lerp(0.4, 2.9, raise_), re=lerp(0.5, 0.1, raise_), brow=-0.6, ls=0.5, le=0.6),
            puff((-4, 1.0, -7), 2.0, 1, 0.3), puff((5, 1.6, -13), 2.6, 2, -0.2)]
    return dict(cam=cam, tgt=tgt, fov=50, scene=10, sp=[*sunp, 0.11], objs=objs,
                labels=[("INDRA", (ip[0], ip[1] + 2.1, ip[2]), 30.6, 32.3)])


def S_han4(t, u):
    c0 = (0.0, 3.3, 4.6); cam0 = (0.15, 3.45, 4.1)
    cam = V3(cam0, (0.2, 3.3, 4.8), ease(u))
    tgt = (0.6, 4.6, -5.0)
    sunp = P(c0, tgt, 50, 0.05, 0.62, 40.0)
    hit = 32.55
    fall = clamp((t - hit) / 2.2)
    hp0 = P(c0, tgt, 50, -0.25, -0.05, 4.2)
    hp = (hp0[0] - 0.4 * fall, hp0[1] - 2.8 * fall * fall, hp0[2])
    spin = 9.0 * fall
    ip0 = P(c0, tgt, 50, 0.62, 0.34, 7.2); ip = (ip0[0], ip0[1] - 1.0, ip0[2])
    iy = face_yaw(ip, hp0)
    objs = [hanuman(hp, face_yaw(hp0, (hp0[0] + 1, hp0[1], hp0[2] - 0.6)) + spin * 0.3, 1.0, 0.45 + spin, reach=0.7, tuck=0.5, mouth=0.4, eyes=0.1 if t > hit else 1, tail=t * 5),
            puff((ip[0], ip[1] - 0.15, ip[2]), 1.0, 5),
            human('indra', (ip[0], ip[1] + 0.05, ip[2]), iy, 0.85, held=4, rs=2.9 if t < hit else 2.2, re=0.1, brow=-0.6, ls=0.5, le=0.6),
            puff((-4, 1.0, -7), 2.0, 1, 0.3), puff((5, 1.6, -13), 2.6, 2, -0.2)]
    ih = hand_world('indra', (ip[0], ip[1] + 0.05, ip[2]), iy, 0.85, 'R', rs=2.9, re=0.1)
    return dict(cam=cam, tgt=tgt, fov=50, scene=10, sp=[*sunp, 0.11], objs=objs,
                bolt=(tuple(ih + np.array([0, 0.3, 0])), (hp0[0], hp0[1] + 0.75, hp0[2]), hit - 0.12, hit + 0.25),
                flash=[(hit, 0.18)], shake=0.6 if hit < t < hit + 0.35 else 0,
                text=[("HANU = JAW", 0.2, 33.5, 35.6)])


def S_wolf1(t, u):
    x = 4.0 * u
    cam = (x + 0.3, 3.0, 6.0)
    tgt = (x + 2.5, 3.6, -2.0)
    sunp = P(cam, tgt, 52, 0.42, 0.55, 40.0)
    mp = P(cam, tgt, 52, 0.0, 0.62, 22.0)
    ph = t * 2.4
    sk = P(cam, tgt, 52, -0.1, -0.12, 6.2); ha = P(cam, tgt, 52, -0.45, 0.14, 8.5)
    sk = (sk[0], sk[1] - 0.9 + 0.08 * math.sin(ph * 6.28), sk[2]); ha = (ha[0], ha[1] - 0.9 + 0.08 * math.sin(ph * 6.28 + 2), ha[2])
    objs = [dog('skoll', sk, math.pi / 2 - 0.25, 1.5, phase=ph, gait=1.0, jaw=0.45, hp=0.15, earflat=0.5, tailup=0.3),
            dog('hati', ha, math.pi / 2 - 0.15, 1.45, phase=ph + 0.4, gait=1.0, jaw=0.4, hp=0.2, earflat=0.5, tailup=0.3),
            moon(mp, 1.5), puff((x + 6, 1.3, -6), 2.2, 6), puff((x + 12, 2.0, -11), 3.0, 7), puff((x - 3, 1.0, -4), 1.6, 8)]
    return dict(cam=cam, tgt=tgt, fov=52, scene=10, sp=[*sunp, 0.11, 0.0], objs=objs, title=("#2", "SKÖLL & HATI", "NORSE MYTH"),
                labels=[("SKÖLL", (sk[0], sk[1] + 1.6, sk[2]), 37.0, 38.6), ("HATI", (ha[0], ha[1] + 1.6, ha[2]), 37.3, 38.9)])


def S_wolf2(t, u):
    doom = ease((t - 41.3) / 1.2)
    cam = (0.0, 1.6, 7.5)
    tgt = (0.0, 4.6, -6.0)
    sunp = P(cam, tgt, 54, -0.38, 0.55, 40.0)
    mp0 = P(cam, tgt, 54, 0.38, 0.5, 18.0)
    leap = ease((t - 42.9) / 1.4)
    chomp = 44.35
    # wolf heads travel to the sun/moon screen positions at distance ~8
    sk_t = np.array(P(cam, tgt, 54, -0.44, 0.74, 8.5)); ha_t = np.array(P(cam, tgt, 54, 0.38, 0.5, 8.5))
    sk_0 = np.array([-2.2, 0.6, 0.5]); ha_0 = np.array([2.2, 0.8, 0.0])
    sk = sk_0 + (sk_t - sk_0) * leap; ha = ha_0 + (ha_t - ha_0) * leap
    jaw = 0.9 if t < chomp else 0.05
    sun_r = 0.11 if t < chomp else 0.0
    ms = 1.4 if t < chomp + 0.15 else 0.0
    yk = face_yaw(sk_0, sk_t); yh = face_yaw(ha_0, ha_t)
    pk = -0.55 * leap; ph = -0.55 * leap
    objs = [dog('skoll', tuple(sk - np.array([0, 1.1, 0]) * 1.3), yk, 1.3, pk, phase=t * 2.5, gait=1.0 - leap, jaw=jaw, hp=0.3, earflat=0.7),
            dog('hati', tuple(ha - np.array([0, 1.1, 0]) * 1.25), yh, 1.25, ph, phase=t * 2.5 + 0.4, gait=1.0 - leap, jaw=jaw, hp=0.3, earflat=0.7)]
    if ms > 0: objs.append(moon(mp0, ms))
    dark = ease((t - 44.7) / 0.9)
    return dict(cam=cam, tgt=tgt, fov=54, scene=10, sp=[*sunp, sun_r, doom], objs=objs, fade=dark * 0.9,
                shake=0.5 if chomp < t < chomp + 0.3 else 0, flash=[(chomp, 0.1)])


# ------------------------------------------------------------------ #1 Vishnu (scene 14)
SH = (0.0, 0.0, 0.0)
VP = (1.0, 0.72, 0.3)


def vishnu_objs(t, glow=0.0):
    return [shesha(SH, 0, 1.0, 0.55 + 0.05 * math.sin(t * 1.5)),
            human('vishnu', VP, 0.0, 0.95, rs=0.4, re=1.2, ls=0.4, le=1.2, kneel=1.0, brow=0.35, mouth=0.15, glow=glow)]


def S_vis1(t, u):
    cam = V3((1.4, 2.3, 8.2), (1.15, 2.05, 5.4), ease(u))
    return dict(cam=cam, tgt=(1.0, 2.0, 0.0), fov=50, scene=14, sp=[0, 0, 0, 0], objs=vishnu_objs(t),
                title=("#1", "VISHNU", "INDIA"))


def S_vis2(t, u):
    k = ease(u)
    cam = V3((1.15, 2.05, 5.4), (1.4, 3.2, 10.5), k)
    tgt = V3((1.0, 2.0, 0.0), (1.0, 2.4, 0.0), k)
    return dict(cam=cam, tgt=tgt, fov=50, scene=14, sp=[0, k, 0, 0], objs=vishnu_objs(t, k),
                spiral=((1.0, 2.0, 0.3), ease(u / 0.5) * (1 - ease((u - 0.85) / 0.15))), flash=[(TOTAL - 0.22, 0.22)])


# ------------------------------------------------------------------ timeline
SHOTS = [
    Shot(0.00, 2.55, S_hook),
    Shot(2.55, 5.80, S_lineup),
    Shot(5.80, 6.30, snap('kronos', (-1.5, 1.6, 0.0), 4.0)),
    Shot(6.30, 9.85, S_kronos1),
    Shot(9.85, 13.80, S_kronos2),
    Shot(13.80, 14.25, snap('bak', (1.6, 3.0, -1.6), 6.5)),
    Shot(14.25, 19.45, S_bak1),
    Shot(19.45, 22.85, S_bak2),
    Shot(22.85, 23.25, snap('han', (-3.0, 0.6, 0.0), 2.4)),
    Shot(23.25, 26.35, S_han1),
    Shot(26.35, 29.55, S_han2),
    Shot(29.55, 32.40, S_han3),
    Shot(32.40, 35.60, S_han4),
    Shot(35.60, 36.00, snap('skoll', (4.6, 1.4, -0.2), 6.0)),
    Shot(36.00, 41.30, S_wolf1),
    Shot(41.30, 45.75, S_wolf2),
    Shot(45.75, 46.20, snap('vishnu', (10.5, 4.0, -2.6), 10.5, 1.0)),
    Shot(46.20, 50.70, S_vis1),
    Shot(50.70, TOTAL, S_vis2),
]


def shot_at(T):
    for i, s in enumerate(SHOTS):
        if s.t0 <= T < s.t1: return i
    return len(SHOTS) - 1
