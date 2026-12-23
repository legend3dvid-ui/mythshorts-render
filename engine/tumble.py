"""A loose body in the air. Angular momentum is kept; the pose changes the inertia, so curling up
speeds the spin and spreading out slows it. Pose points come from rig.py (body space)."""
import math, numpy as np
def nrm(v): return v/max(np.linalg.norm(v), 1e-9)

def masses(q):
    q = np.array(q); N = q[56:59]; B = q[59:62]; up = nrm(N-B)
    pts = [(N+up*.36, 5.0), (N, 8), (B, 10), (np.array([0, .75, 0]), 10)]
    for i in (32, 38): pts += [(q[i:i+3], 2.2), (q[i+3:i+6], 1.2)]
    for i in (44, 50): pts += [(q[i:i+3], 5), (q[i+3:i+6], 3.5)]
    return pts

def inertia(q):
    pts = masses(q); M = sum(m for _, m in pts); c = sum(p*m for p, m in pts)/M
    I = np.eye(3)*M*0.035                       # the thickness of the body itself
    for p, m in pts: r = p-c; I += m*((r@r)*np.eye(3)-np.outer(r, r))
    return c, I

def expm(w):
    a = np.linalg.norm(w)
    if a < 1e-9: return np.eye(3)
    k = w/a; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3)+math.sin(a)*K+(1-math.cos(a))*K@K

class Body:
    def __init__(s, q, w0, R0=None):
        s.R = np.eye(3) if R0 is None else R0; c, I = inertia(q); s.c = c; s.L = s.R@I@s.R.T@np.array(w0, float); s.w = np.array(w0, float)
    def step(s, q, dt, torque=None, damp=0.0, n=6):
        s.c, I = inertia(q); h = dt/n
        for _ in range(n):
            s.w = np.linalg.solve(s.R@I@s.R.T, s.L)
            if torque is not None: s.L = s.L + torque(s)*h
            s.L = s.L*math.exp(-damp*h); s.R = expm(s.w*h)@s.R
        U, _, Vt = np.linalg.svd(s.R); s.R = U@Vt
    def euler(s):
        """yaw, pitch, roll for the renderer (R = Ry Rx Rz)"""
        x = math.asin(max(-1, min(1, -s.R[1, 2]))); return math.atan2(s.R[0, 2], s.R[2, 2]), x, math.atan2(s.R[1, 0], s.R[1, 1])
    def origin(s, com): return com - s.R@s.c

class Hinges:
    """Forearms and shins as real pendulums in the air: they trail the elbow or knee, flail when
    muscle tone drops, and settle as it returns. They cannot bend the wrong way."""
    BONES = ((32, 35, 'au', .34), (38, 41, 'au', .34), (44, 47, 'lu', .32), (50, 53, 'lu', .32))
    def __init__(s): s.p = [None]*4; s.v = [None]*4; s.e = [None]*4
    def kick(s, v):
        for i in range(4):
            if s.v[i] is not None: s.v[i] = s.v[i]+v*(.35 if i < 2 else .2)
    def step(s, q, R, org, dt, tone, air, reach=None, n=12):
        N = np.array(q[56:59]); up = nrm(N-np.array(q[59:62]))
        for i, (ie, ih, kind, L) in enumerate(s.BONES):
            E = np.array(q[ie:ie+3]); want = nrm(np.array(q[ih:ih+3])-E)            # body space
            if kind == 'au':
                S = N+np.array([(-.23 if i == 0 else .23), 0, 0])-up*.05; u = nrm(E-S); bend = want-u*(want@u)
                if np.linalg.norm(bend) < .2: bend = np.array([0, 0, 1.])-u*u[2]
            else:
                u = nrm(E-np.array([(-.13 if i == 2 else .13), .72, 0])); bend = np.array([0, 0, -1.])-u*(-u[2])
            bend = nrm(bend); side = np.cross(u, bend)
            Ew = org+R@E
            if reach is not None and i < 2: want = nrm(R.T@(reach-Ew))
            tw = Ew+R@want*L
            if s.p[i] is None: s.p[i] = tw.copy(); s.v[i] = np.zeros(3); s.e[i] = Ew.copy()
            h = dt/n; e0 = s.e[i]; ve = (Ew-e0)/dt; leg = kind == 'lu'
            # legs are heavy: they keep most of their tone, damp fast and barely feel the air
            k = 260+260*tone if leg else 170+280*tone; c = 2*(.65 if leg else .55)*math.sqrt(k)+.6
            push = air*.15 if leg else air*.35; wide = .12 if leg else .2
            for j in range(n):
                Ej = e0+(Ew-e0)*(j+1)/n; p = s.p[i]
                a = k*(Ej+R@want*L-p) - c*(s.v[i]-ve) + push
                s.v[i] = s.v[i]+a*h; new = p+s.v[i]*h
                d = R.T@nrm(new-Ej)
                along, flex, out = d@u, max(d@bend, -.08), float(np.clip(d@side, -wide, wide))   # hinge limits
                along = max(along, -.75)
                new2 = Ej+R@nrm(u*along+bend*flex+side*out)*L
                s.v[i] = s.v[i]+(new2-new)/h*.6; rel = s.v[i]-ve; sp = np.linalg.norm(rel)
                top = 3.0 if leg else 3.8
                if sp > top: s.v[i] = ve+rel*top/sp
                s.p[i] = new2
            s.e[i] = Ew
            q[ih:ih+3] = R.T@(s.p[i]-org)
        return q
