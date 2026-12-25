"""Acting layer for our own cast: simulated once per shot at 60 steps a second, then looked up by time.
Cast = someone standing, floating or posed.   Fall = a loose body that tumbles, and can be stopped dead in the air."""
import math, numpy as np
from kit5 import Spring, Muscle, ease, eo, prop37, puff, clamp
from rig import Pose, Rig, actor
from tumble import Body, Hinges, nrm
DT = 1/60; PRE = 0.7
UP = np.array([0, 1., 0])
def key(t, pts):
    v = pts[0][1]
    for a, b in pts:
        if t >= a: v = b
    return v(t) if callable(v) else v
def mirror(a):
    b = dict(a)
    for x, y in (('armR', 'armL'), ('legR', 'legL')):
        if x in a or y in a: b.pop(x, 0); b.pop(y, 0)
        if y in a: b[x] = a[y]
        if x in a: b[y] = a[x]
    if 'chest' in a: b['chest'] = (-a['chest'][0], a['chest'][1])
    if 'twist' in a: b['twist'] = (-a['twist'][0],)
    return b
FACE = dict(eyes=(1, 6, .7), mouth=(0, 7, .75), brow=(0, 6, .7), gx=(0, 7, .85), gy=(0, 7, .85), turn=(0, 4, .6), tilt=(0, 4, .6), sq=(0, 5, .4), sx=(0, 2.2, .3), sy=(-1, 2.0, .32), hair=(0, 3.2, .45), nails=(0, 4, .45), graze=(0, 8, .9), hat=(0, 5, .45))
def rot(yaw=0, pitch=0, roll=0):
    cy, sy, cx, sx, cz, sz = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    return np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]) @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
def euler(R): return math.atan2(R[0, 2], R[2, 2]), math.asin(max(-1, min(1, -R[1, 2]))), math.atan2(R[1, 0], R[1, 1])

class _Face:
    def __init__(s, face, blinks):
        s.f = {k: (v if isinstance(v, (list, tuple)) else [(-9, v)]) for k, v in face.items()}; s.blinks = blinks
        s.sp = {k: Spring(key(-PRE, s.f[k]) if k in s.f else d[0], d[1], d[2]) for k, d in FACE.items()}
    def step(s, t, **over):
        out = {}
        for k, sp in s.sp.items(): out[k] = sp.step(over.get(k, key(t, s.f[k]) if k in s.f else FACE[k][0]), DT)
        if any(b < t < b+.13 for b in s.blinks): out['eyes'] = .05
        out['eyes'] = max(.05, out['eyes']); out['mouth'] = max(0, out['mouth']); return out

class Cast:
    """face: name -> [(time, value or function)], kicks: [(time, 3D shove)]"""
    def __init__(s, name, poses, seq, face={}, dur=6, blinks=(), kicks=(), spin=None):
        s.name = name; s.a = (Pose(poses, seq), dict(face), blinks, kicks, dur); s.fr = None
    def _sim(s):
        pose, face, blinks, kicks, dur = s.a; r = Rig(pose, -PRE); F = _Face(face, blinks); s.fr = []
        n0 = int(PRE/DT)
        for i in range(-n0, int(dur/DT)+3):
            t = i*DT
            for kt, kv in kicks:
                if kt <= t < kt+DT-1e-6: r.kick(kv); F.sp['sq'].v += 5
            q = r.step(t, DT); f = F.step(t)
            if i >= 0: s.fr.append((q, f))
    def at(s, t):
        if s.fr is None: s._sim()
        return s.fr[max(0, min(len(s.fr)-1, int(round(t/DT))))]
    def draw(s, t, pos, yaw=0, sc=1.0, pitch=0, roll=0, pivot=0.95, crown=True, breathe=True):
        """pos = point under the feet when upright; rotations turn him about his middle"""
        q, f = s.at(t); R = rot(yaw, pitch, roll); f = dict(f)
        c = np.array([0, pivot, 0]); p = np.array(pos, float)+np.array([0, .12, 0])*sc+(c-R@c)*sc
        s.R, s.p, s.sc, s.q = R, p, sc, q
        sq = clamp(f.pop('sq'), -.35, .5)+(.012*math.sin(t*2.6+len(s.name)) if breathe else 0)
        sway = R.T@np.array([f.pop('sx'), f.pop('sy'), 0])
        return actor(s.name, q, tuple(p), yaw, sc, pitch, roll3=roll, squash=sq, sx=sway[0], sy=sway[1], nocrown=0 if crown else 1, **f)
    def world(s, j): return s.p+s.R@np.array(s.q[j:j+3])*s.sc         # joint position of the last draw (35/41 hands, 47/53 feet)

class Fall:
    """stop: when he is halted (fall ends, spin does not); slip: crown leaves; grab: (from, to) reaching for it; down: when he settles head-down"""
    def __init__(s, name, poses, seq, face, dur, stop=99, brace=(99, 99), slip=99, grab=(99, 99), down=99, w0=(.4, .5, 3.4), a0=150, jolts=(), blinks=()):
        s.__dict__.update(name=name, args=(poses, seq, face, blinks), dur=dur, stop=stop, brace=brace, slip=slip, grab=grab, down=down, w0=w0, a0=a0, jolts=jolts, fr=None)
    def _sim(s):
        poses, seq, face, blinks = s.args; rig = Rig(Pose(poses, seq), -PRE); q = rig.step(-PRE, DT)
        body = Body(q, s.w0, rot(0, 0, math.radians(s.a0))); hg = Hinges(); ev = -PRE; F = _Face(face, blinks); sqm = Muscle(0, 7, .72, 3.2, .42, .5, .12)
        COM = np.zeros(3); crown = cv = None; s.fr = []; Z = np.array([0, 0, 1.])
        for i in range(-int(.27/DT), int(s.dur/DT)+3):
            t = i*DT; fall = t < s.stop; hit = s.stop <= t < s.stop+DT-1e-6; curled = s.brace[0] <= t < s.brace[1]; reach = s.grab[0] <= t < s.grab[1] and crown is not None
            W = body.R.T@UP; wb = body.R.T@body.w; aim = body.R.T@(crown-body.origin(COM)) if crown is not None else None
            def force(n, end):
                r = end-body.c; f = -np.cross(wb, np.cross(wb, r))*(.035 if n[1] == 'l' else .018)
                f = f+W*((.75 if n[1] == 'l' else .35) if fall else (-.6 if n[1] == 'l' else -.25)); f = f*(.25 if curled else 1)*(.2 if n[0] == 'l' else .4)
                return f+nrm(aim-end)*3.0 if reach and n[0] == 'a' else f
            if hit:
                rig.kick(body.R.T@np.array([0, -9., 0])); sqm.c.v = 8; F.sp['sy'].v = -9; F.sp['sx'].v = 4; [m.kick(2) for m in rig.tw.values()]; hg.kick(np.array([0, -6.5, 0])); ev = t
            q = rig.step(t, DT, force)
            def torque(b):
                face_on = np.cross(b.R@Z, Z); side = b.L*np.array([1, 1, 0])
                if fall: return np.array([3*math.sin(t*5.1), 7*math.sin(t*7.3), 12*math.sin(t*4.1+1)])+55*face_on-1.6*side
                if t > s.down: return ease((t-s.down)/.8)*(110*np.cross(b.R@UP, -UP)+170*face_on-b.L*3.6+np.array([0, 0, 4.0]))
                return face_on*(150 if t > s.stop+.3 else 60)-side*3.5
            body.step(q, DT, torque, damp=0 if fall else .16)
            sway = body.R.T@(UP if fall else -UP); f = F.step(t, sx=0, sy=1)
            sq = sqm.step(.17 if reach else (-.08 if fall and curled else .10 if fall else 0), DT)
            N = np.array(q[56:59]); u = nrm(N-np.array(q[59:62])); hw = body.origin(COM)+body.R@(N+u*.66)
            if t >= s.slip and crown is None:
                crown = hw.copy(); vv = np.cross(body.w, hw-COM); vv *= min(1, .9/max(np.linalg.norm(vv), 1e-6)); cv = vv+np.array([0, .2, .8])
            elif crown is not None:
                g = clamp((t-s.slip-.25)/.5); cv = (cv+np.array([0, -4.2*g, -1.6*g*(crown[2] > -.2)])*DT)*.985**.5; crown = crown+cv*DT
            for j in s.jolts:
                if j <= t < j+DT-1e-6: ev = t-.3
            tone = float(np.clip((t-ev-.12)/.9, 0, 1))**2
            q = list(q); hg.step(q, body.R, body.origin(COM), DT, tone, np.array([0, 9.0 if fall else -9.0, 0]), crown if reach else None)
            if i >= 0: s.fr.append(dict(q=q, R=body.R.copy(), c=body.c.copy(), f=f, sq=sq, sway=sway, crown=None if crown is None else crown.copy(), t=t))
    def at(s, t):
        if s.fr is None: s._sim()
        return s.fr[max(0, min(len(s.fr)-1, int(round(t/DT))))]
    def draw(s, t, com, G=np.eye(3), sc=1.0):
        d = s.at(t); f = dict(d['f']); R = G@d['R']; com = np.array(com, float); org = com-R@d['c']*sc; y, p, r = euler(R)
        for k in ('sq', 'sx', 'sy'): f.pop(k)
        s.R, s.p, s.sc, s.q = R, org, sc, d['q']
        o = [actor(s.name, d['q'], tuple(org), y, sc, p, roll3=r, squash=clamp(d['sq'], -.3, .4), sx=d['sway'][0]+.15*math.sin(t*9)*(t < s.stop), sy=d['sway'][1], nocrown=1 if d['crown'] is not None else 0, **f)]
        if d['crown'] is not None:
            a = t-s.slip; w = com+G@d['crown']*sc
            if d['crown'][1] > -4.2: o.append(prop37('crown', tuple(w), .4+4*a, sc, 2.2*a))
        return o
    world = Cast.world
