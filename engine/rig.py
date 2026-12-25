"""Rubber-hose rig for the channel's own cast (CS ids >= 40). See STYLE.md.
Every bone is a 3D vector driven by a spring in a spring on x, y and z; wrists, feet and chest have twist springs.
Poses: armR/armL = (side, forward, lower side, lower forward, wrist twist)   angles: 0 = hanging, pi = straight up
       legR/legL = (swing, spread, lower swing, lower spread, foot twist)
       chest = (side bend, forward bend)   twist = chest turn"""
import math, numpy as np
from kit5 import _o, CHAR, Muscle, Spring
BK = 1.15; HY = 0.75; UA, LA, TH, SH = 0.40, 0.34, 0.36, 0.32
REST = dict(armR=(.25,.1,.3,.25,0), armL=(.25,.1,.3,.25,0), legR=(0,.1,0,.05,.15), legL=(0,.1,0,.05,.15), chest=(0,0), twist=(0,))
UP = dict(loose=.20, cap=.10); LOW = dict(loose=.40, cap=.18)
ANTIC, ANTIC_AMT = 0.12, 0.22          # every move winds up the opposite way first
def nrm(v): return v/max(np.linalg.norm(v), 1e-6)

class Pose:
    """timeline of (start time, pose dict); adds the wind-up before each change"""
    def __init__(s, poses, seq): s.p = {n: {**REST, **v} for n, v in poses.items()}; s.seq = seq
    def at(s, t):
        i = max(k for k, (a, _) in enumerate(s.seq) if a <= t or k == 0)
        cur = s.p[s.seq[i][1]]; out = {k: np.array(v, float) for k, v in cur.items()}
        if i+1 < len(s.seq) and s.seq[i+1][0]-t < ANTIC:
            nx = s.p[s.seq[i+1][1]]
            for k in out: out[k] = out[k] + (out[k]-np.array(nx[k], float))*ANTIC_AMT
        return out

def arm_dirs(s, q):
    a, f, b, g, _ = q
    d = lambda a, f: np.array([s*math.sin(a)*math.cos(f), -math.cos(a)*math.cos(f), math.sin(f)])
    return d(a, f)*UA, d(b, g)*LA
def leg_dirs(s, q):
    a, sp, b, sp2, _ = q
    d = lambda a, sp: np.array([s*math.sin(sp), -math.cos(a)*math.cos(sp), math.sin(a)*math.cos(sp)])
    return d(a, sp)*TH, d(b, sp2)*SH

class Vec:
    def __init__(s, x, core, shell, loose, cap): s.m = [Muscle(x[i], core, .68, shell, .28, loose, cap) for i in range(3)]; s.rest = np.linalg.norm(x)
    def step(s, tgt, dt):
        v = np.array([m.step(tgt[i], dt) for i, m in enumerate(s.m)]); L = np.linalg.norm(v)
        return v*(np.clip(L, .82*s.rest, 1.32*s.rest)/max(L, 1e-6))           # rubber: may stretch, never collapse
    def kick(s, v):
        for i, m in enumerate(s.m): m.kick(v[i])

class Solid:
    def __init__(s, x, freq): s.m = [Spring(x[i], freq, .8) for i in range(3)]; s.rest = np.linalg.norm(x)
    def step(s, tgt, dt): v = np.array([m.step(tgt[i], dt) for i, m in enumerate(s.m)]); return nrm(v)*s.rest
    def kick(s, v):
        for i, m in enumerate(s.m): m.v += v[i]*.12

class Rig:
    def __init__(s, pose, t0=0.0):
        T = pose.at(t0); s.pose = pose; s.b = {}
        for side, n in ((-1, 'R'), (1, 'L')):
            u, l = arm_dirs(side, T['arm'+n]); s.b['au'+n] = Solid(u, 3.6); s.b['al'+n] = Vec(l, 4.4, 2.7, loose=.14, cap=.07)
            u, l = leg_dirs(side, T['leg'+n]); s.b['lu'+n] = Solid(u, 3.4); s.b['ll'+n] = Vec(l, 4.0, 2.5, loose=.08, cap=.04)
        s.chest = [Muscle(T['chest'][i], 4.8, .62, 2.6, .3, .35, .2) for i in range(2)]
        s.tw = {k: Muscle(v, f, .6, f*.5, .25, .4, .5) for k, v, f in
                (('w0', T['armR'][4], 5), ('w1', T['armL'][4], 5), ('f2', T['legR'][4], 5), ('f3', T['legL'][4], 5), ('c4', T['twist'][0], 3.6))}
    def kick(s, v, amt=1.0):
        for n, b in s.b.items(): b.kick(np.array(v, float)*amt*(1.0 if n[1] == 'l' else .35))
    def step(s, t, dt, force=None):
        """force(name, end_point) -> 3D pull on that bone, in body space (wind, spin, gravity, reaching)"""
        T = s.pose.at(t); q = [0.0]*65
        def pull(n, u, start):
            if force is None: return u
            v = u/np.linalg.norm(u) + force(n, start+u); return nrm(v)*np.linalg.norm(u)
        bx, bz = (m.step(T['chest'][i], dt) for i, m in enumerate(s.chest))
        for j, (k, src) in enumerate((('w0', T['armR'][4]), ('w1', T['armL'][4]), ('f2', -T['legR'][4]), ('f3', T['legL'][4]), ('c4', T['twist'][0]))):
            q[j] = s.tw[k].step(src, dt)
        N = np.array([.34*bx, HY+.62, .34*bz]); B = np.array([-.10*bx, HY+.34, .05-.10*bz])
        q[56:59] = N; q[59:62] = B
        up = nrm(N-B); sd0 = nrm(np.array([up[1], -up[0], 0])); side = sd0*math.cos(q[4]) + np.cross(up, sd0)*math.sin(q[4])
        for sg, n, ia, il in ((-1, 'R', 32, 44), (1, 'L', 38, 50)):
            S = N + side*.20*sg*BK - up*.05
            u, l = arm_dirs(sg, T['arm'+n]); E = S + s.b['au'+n].step(pull('au'+n, u, S), dt); D = E + s.b['al'+n].step(pull('al'+n, l, E), dt); q[ia:ia+3] = E; q[ia+3:ia+6] = D
            hw = -.5*q[4]; H = np.array([.115*sg*BK*math.cos(hw), HY-.03, -.115*sg*BK*math.sin(hw)])
            u, l = leg_dirs(sg, T['leg'+n]); K = H + s.b['lu'+n].step(pull('lu'+n, u, H), dt); F = K + s.b['ll'+n].step(pull('ll'+n, l, K), dt); q[il:il+3] = K; q[il+3:il+6] = F
        return q

def actor(name, q, pos, yaw=0, s=1, pitch=0, **face):
    """face: eyes mouth turn brow tilt nocrown squash sash(x,y) gaze(x,y)"""
    q = list(q); q[5] = 1; q[29] = -1; q[64] = face.pop('roll3', 0.0)
    idx = dict(eyes=5, mouth=6, turn=10, brow=11, tilt=15, nocrown=19, squash=22, sx=28, sy=29, gx=30, gy=31, hair=12, nails=13, graze=17, hat=18)
    for k, v in face.items(): q[idx[k]] = v
    return _o(21, pos, yaw, pitch, s, CHAR[name], q)
