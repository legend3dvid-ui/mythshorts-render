import math, numpy as np
PI = math.pi
def rotX(p,a):
    c,s=math.cos(a),math.sin(a); return np.array([p[0], c*p[1]-s*p[2], s*p[1]+c*p[2]])
def rotY(p,a):
    c,s=math.cos(a),math.sin(a); return np.array([c*p[0]+s*p[2], p[1], -s*p[0]+c*p[2]])
def nrm(v): v=np.array(v,float); return v/np.linalg.norm(v)
def lerp(a,b,t): return a+(b-a)*t
def clamp(x,a=0.0,b=1.0): return max(a,min(b,x))
def ease(x): x=clamp(x); return x*x*(3-2*x)
def eo(x): x=clamp(x); return 1-(1-x)**3
def ei(x): x=clamp(x); return x**3
def back(x, s=1.7): x=clamp(x); x-=1; return x*x*((s+1)*x+s)+1     # overshoot
def V3(a,b,t): return tuple(np.array(a,float)+(np.array(b,float)-np.array(a,float))*t)
DOGQ=dict(phase=0,gait=1,lie=2,hp=3,hy=4,jaw=5,tongue=6,wag=7,tailup=8,earflat=9,eyes=10,wings=11,bpitch=12,lift=13,glow=14,roll=15,blood=16,age=17,swim=18,thin=19)
HUMQ=dict(rs=0,re=1,ls=2,le=3,leg=4,eyes=5,mouth=6,lean=7,held=8,hang=9,turn=10,brow=11,rab=12,lab=13,kneel=14,tilt=15,belly=16,glow=18)
CHAR={'kronos':10,'rhea':11,'indra':12,'vishnu':13,'villager':14,'villager2':15,'baldr':16,'narasimha':17,'namuchi':18,'loki':19,'ra':20,'isis':21,'lleu':22,'blodeuwedd':23,'gronw':24,'hiranya':25,'zeus':26,'hephaestus':27,'athena':28,'odin':29,'paul':30,'eutychus':31,'sage':32,'yuvanashva':33,'ashtavakra':34,'listener':35,'elijah':1,'jezebel':36,'amaterasu':37,'susanoo':38,'agni':39,'trishanku':40,'vishva':41,'guru':42,'indra2':43,'agni2':44,'varuna2':45,'kakudmi':46,'revati':47,'brahma2':48,'balarama':49,'villager':50,'elder':51,'nebu':52,'daniel':53,'servant':54}
DOG={'skoll':8,'hati':9}
HANQ=dict(reach=0,tuck=1,mouth=2,tail=3,eyes=4,turn=5,pat=6,tilt=7,reach2=8,look=9)
def _o(t,pos,yaw,pitch,s,prm,q):
    q=list(q)
    return f"{t} {pos[0]:.4f} {pos[1]:.4f} {pos[2]:.4f} {yaw:.4f} {pitch:.4f} {s:.4f} {prm:.4f} {len(q)} "+" ".join(f"{v:.4f}" for v in q)
def dog(name,pos,yaw=0,s=1,pitch=0,**kw):
    q=[0]*20; q[10]=1
    for k,v in kw.items(): q[DOGQ[k]]=v
    return _o(20,pos,yaw,pitch,s,DOG[name],q)
def human(name,pos,yaw=0,s=1,pitch=0,**kw):
    q=[0]*20; q[5]=1
    for k,v in kw.items(): q[HUMQ[k]]=v
    return _o(21,pos,yaw,pitch,s,CHAR[name],q)
def hanuman(pos,yaw=0,s=1,pitch=0,**kw):
    q=[0]*10; q[4]=1
    for k,v in kw.items(): q[HANQ[k]]=v
    return _o(30,pos,yaw,pitch,s,0,q)
def hand_world(name,pos,yaw,s,side,**kw):
    q=[0]*20; q[5]=1
    for k,v in kw.items(): q[HUMQ[k]]=v
    bk={10:1.3,11:0.95,12:1.1,13:1.05,16:1.05,17:1.25,18:1.3,20:1.1,21:0.95,23:0.92,24:1.1,25:1.25}.get(CHAR[name],1.0)
    kneel=q[14]; hipY=0.75*(1-0.45*kneel); tY=hipY
    sg=-1 if side=='R' else 1
    a=q[0] if sg<0 else q[2]; bnd=q[1] if sg<0 else q[3]; ab=q[12] if sg<0 else q[13]
    S=np.array([0.38*sg*bk,tY+0.5,0]); d1=nrm([(0.15+ab)*sg,-math.cos(a),math.sin(a)]); E=S+0.33*d1
    b=a+bnd; d2=nrm([(0.08+ab*0.6)*sg,-math.cos(b),math.sin(b)]); Hd=E+0.3*d2
    hip=np.array([0,hipY,0]); p=rotX(Hd-hip,q[7])+hip
    return np.array(pos)+rotY(p*s,yaw)
def head_world(name,pos,yaw,s,**kw):
    q=[0]*20
    for k,v in kw.items(): q[HUMQ[k]]=v
    hipY=0.75*(1-0.45*q[14]); hc=np.array([0,hipY+0.92,0]); hip=np.array([0,hipY,0])
    p=rotX(hc-hip,q[7])+hip
    return np.array(pos)+rotY(p*s,yaw)
def mouth_world(name,pos,yaw,s,**kw):
    q=[0]*20
    for k,v in kw.items(): q[HUMQ[k]]=v
    hipY=0.75*(1-0.45*q[14]); mc=np.array([0,hipY+0.92-0.17,0.33]); hip=np.array([0,hipY,0])
    p=rotX(mc-hip,q[7])+hip
    return np.array(pos)+rotY(p*s,yaw)
def prop(t,pos,yaw=0,s=1,prm=0,q=(),pitch=0): return _o(t,pos,yaw,pitch,s,prm,q)
def puff(pos,s=1,seed=1,yaw=0): return _o(32,pos,yaw,0,s,seed,[])
def moon(pos,s=1): return _o(34,pos,0,0,s,0,[])
def bundle(pos,kind=0,s=1,yaw=0,pitch=0): return _o(36,pos,yaw,pitch,s,kind,[])
def bakunawa(pos,yaw=0,s=1,rise=1,hy=0,hp=0,jaw=0,wig=0,coil=1): return _o(33,pos,yaw,0,s,0,[rise,hy,hp,jaw,wig,coil])
def shesha(pos,yaw=0,s=1,spread=0.5): return _o(35,pos,yaw,0,s,0,[spread])
def frame(W,H,cam,tgt,fov,scene,time,sp,objs):
    return f"{W} {H} {cam[0]:.4f} {cam[1]:.4f} {cam[2]:.4f} {tgt[0]:.4f} {tgt[1]:.4f} {tgt[2]:.4f} {fov:.3f} {scene} {time:.4f} " + " ".join(f"{v:.4f}" for v in (list(sp)+[0]*8)[:8]) + f" {len(objs)} " + " ".join(objs)
def project(pt, cam, tgt, fov, W, H):
    cam=np.array(cam,float); fw=nrm(np.array(tgt,float)-cam); rt=nrm(np.cross(fw,[0,1,0])); up=np.cross(rt,fw)
    d=np.array(pt,float)-cam; z=d@fw
    if z<=1e-3: return None
    th=math.tan(math.radians(fov)/2)
    x=(d@rt)/z/(th*W/H); y=(d@up)/z/th
    return ((x*0.5+0.5)*W, (0.5-y*0.5)*H)
def place(cam, tgt, fov, W, H, nx, ny, dist):
    cam=np.array(cam,float); fw=nrm(np.array(tgt,float)-cam); rt=nrm(np.cross(fw,[0,1,0])); up=np.cross(rt,fw)
    th=math.tan(math.radians(fov)/2); a=W/H
    d=nrm(fw+rt*nx*th*a+up*ny*th)
    return tuple(cam+d*dist)
def face_yaw(frm, to): return math.atan2(to[0]-frm[0], to[2]-frm[2])

PROP={'tub':0,'shelter':1,'dart':2,'spear':3,'foam':4,'pillar':5,'tree':6,'runes':7,'lamp':8,'house':9,'glowpot':10,'halo':11,'curse':12,'bush':13,'firebeam':14,'waterfall':15,'salmon':16,'lotus':17,'crown':18,'nest':19,'flame':20,'gate':21,'peak':22,'monkey':23,'ruin':24,'skeleton':25,'skull':26,'note':27,'list':28,'plough':29,'cow':30,'city':31,'roof':32,'throne':33,'cake':34,'beam':35,'sign':36,'feast':37,'tuft':38,'feather':39}
def prop37(kind,pos,yaw=0,s=1,pitch=0,q=(0,)): return _o(37,pos,yaw,pitch,s,PROP[kind],list(q))
def snake(pos,yaw=0,s=1,rise=0,strike=0,phase=0,mouth=0): return _o(38,pos,yaw,0,s,0,[rise,strike,phase,mouth])
def goat(pos,yaw=0,s=1,bob=0): return _o(39,pos,yaw,0,s,0,[bob])

# fluid characters (ids >= 40): angles are absolute, 0 = hanging down, pi = straight up
FLQ=dict(ar=0,ar2=1,al=2,al2=3,eyes=5,mouth=6,turn=10,brow=11,arf=12,alf=13,kneel=14,tilt=15,nocrown=19,bend=20,lean=21,squash=22,lr=23,ll=24,lr2=25,ll2=26,splay=27,sx=28,sy=29,gx=30,gy=31)
def fluid(name,pos,yaw=0,s=1,pitch=0,**kw):
    q=[0]*32; q[5]=1; q[29]=-1
    for k,v in kw.items(): q[FLQ[k]]=v
    return _o(21,pos,yaw,pitch,s,CHAR[name],q)
class Spring:
    """damped spring for follow-through: call step(target, dt) every frame"""
    def __init__(s,x=0,freq=3.0,damp=0.25): s.x=x; s.v=0; s.w=2*math.pi*freq; s.z=damp
    def step(s,tgt,dt,n=8):
        h=dt/n
        for _ in range(n): s.v+=h*(s.w*s.w*(tgt-s.x)-2*s.z*s.w*s.v); s.x+=h*s.v
        return s.x

class Muscle:
    """Spring in a spring: a stiff, well-damped core drives the pose; a soft shell rides on it and only adds a capped wobble.
    loose = how much of the shell shows (0 rigid .. 1 ragdoll), cap = largest wobble allowed"""
    def __init__(s,x=0,core=6.5,damp=0.72,shell=3.2,sdamp=0.3,loose=0.3,cap=0.35):
        s.c=Spring(x,core,damp); s.o=Spring(x,shell,sdamp); s.l=loose; s.cap=cap; s.x=x
    def kick(s,v): s.o.v+=v
    def step(s,tgt,dt):
        c=s.c.step(tgt,dt); o=s.o.step(c,dt); w=s.l*(o-c); s.x=c+s.cap*math.tanh(w/s.cap); return s.x
