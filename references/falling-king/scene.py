import sys,subprocess,numpy as np,cv2,math
E='/home/claude/mythshorts-render/engine';sys.path.insert(0,E)
from kit5 import *
from rig import Pose,Rig,actor
from tumble import Body,inertia,nrm,Hinges
pi=math.pi; W,H=int(sys.argv[2]),int(sys.argv[3]); FPS=30; DUR=7.2; STOP=2.3; SLIP=3.55; LOOK=4.05; N=int(DUR*FPS)
rng=np.random.default_rng(4)
CL=[(rng.uniform(-2.6,2.6),rng.uniform(0,14),rng.uniform(-6,-2),rng.uniform(.5,1.1)) for _ in range(8)]
trav=lambda t:9*t+1.4*t*t
def M(a):   # mirror a pose
    b=dict(a); b['armR'],b['armL']=a['armL'],a['armR']; b['legR'],b['legL']=a['legL'],a['legR']
    for k in('chest',): b[k]=(-a[k][0],a[k][1])
    b['twist']=(-a['twist'][0],); return b
swim=dict(armR=(1.9,1.25,2.2,1.35,1.4),armL=(1.5,-.95,1.0,-1.2,-.9),legR=(-.9,.25,-1.7,.2,.4),legL=(1.2,.2,.2,.15,-.2),chest=(-.3,.25),twist=(.6,))
P=dict(
 star =dict(armR=(2.05,.55,2.4,.35,1.2),armL=(2.05,-.45,2.4,-.2,-1.2),legR=(.8,.6,.3,.7,.5),legL=(-.7,.5,-1.3,.6,.2),chest=(0,-.3),twist=(.25,)),
 swimR=swim, swimL=M(swim),
 brace=dict(armR=(1.7,.95,3.9,.85,1.5),armL=(1.7,.95,3.9,.85,1.5),legR=(1.55,.12,-.5,.1,0),legL=(1.3,.12,-.7,.1,0),chest=(0,.8),twist=(0,)),
 peek =dict(armR=(1.3,.7,3.3,.6,.4),armL=(1.7,.95,3.9,.85,1.5),legR=(1.25,.15,-.6,.12,0),legL=(1.05,.12,-.8,.1,0),chest=(.2,.45),twist=(.25,)),
 hover=dict(armR=(1.3,.6,1.7,1.0,2.6),armL=(1.3,.6,1.7,1.0,2.6),legR=(.7,.35,-.5,.35,.5),legL=(.3,.3,-.8,.3,.5),chest=(0,0)),
 grab =dict(armR=(2.3,.7,2.75,.75,1.57),armL=(2.75,.35,3.0,.45,1.57),legR=(-.8,.2,-1.3,.2,.2),legL=(-.2,.15,-.9,.15,.2),chest=(-.1,.3),twist=(.4,)),
 slump=dict(armR=(2.6,.2,2.9,.1,0),armL=(2.6,.2,2.9,.1,0),legR=(.35,.2,-.6,.15,.4),legL=(.25,.2,-.7,.15,.4),chest=(.15,.3)),
 shrug=dict(armR=(.9,.6,2.3,.9,3.1),armL=(.9,.6,2.3,.9,3.1),legR=(.9,.4,-1.0,.3,.7),legL=(.5,.35,-1.2,.3,.7),chest=(.25,-.15),twist=(-.3,)))
SEQ=[(-9,'star'),(.42,'swimR'),(.76,'swimL'),(1.08,'swimR'),(1.38,'swimL'),(1.72,'brace'),(3.0,'peek'),(3.42,'hover'),(4.02,'grab'),(4.95,'slump'),(5.72,'shrug')]
def k(t,*pts):
    v=pts[0][1]
    for a,b in pts:
        if t>=a: v=b
    return v
bendlog=[]
_base=dict(legR=(.35,.25,-.35,.2,.3),legL=(.15,.25,-.55,.2,.3))
for _n,_p in P.items():
    keep=.75 if _n=='brace' else .4
    for _k,_b in _base.items():
        if _k in _p: _p[_k]=tuple(b+(x-b)*keep for x,b in zip(_p[_k],_b))
_arm=(1.7,.45,2.3,.6,0)
for _n,_p in P.items():
    keep={'brace':.9,'peek':.85,'grab':1.0,'shrug':.85,'slump':.7}.get(_n,.45)
    for _k in ('armR','armL'): _p[_k]=tuple(b+(x-b)*keep for x,b in zip(_p[_k][:4],_arm[:4]))+(_p[_k][4]*.4,)
rig=Rig(Pose(P,SEQ),-.7)
q=rig.step(-.7,1/FPS)
a0=math.radians(150); R0=np.array([[math.cos(a0),-math.sin(a0),0],[math.sin(a0),math.cos(a0),0],[0,0,1]])   # already mid-tumble on frame one
body=Body(q,(.4,.5,3.4),R0)
hg=Hinges(); ev=-.7       # ev: last shock, muscle tone returns after it
sq_=Muscle(0,7,.72,3.2,.42,.5,.12)
S=dict(sx=Spring(0,2.2,.3),sy=Spring(1,2.0,.32),eyes=Spring(1.2,6,.7),mouth=Spring(.8,6,.7),brow=Spring(1,6,.7),gx=Spring(0,7,.85),gy=Spring(0,7,.85),turn=Spring(0,4,.6),tilt=Spring(0,4,.6))
UPW=np.array([0,1.,0]); COM=np.array([0,31.0,0]); crown=None; cv=None; specs=[]; log=[]
for i in range(-8,N):
    t=i/FPS; fall=t<STOP; hit=STOP<=t<STOP+1/FPS-1e-6
    if fall:
        T=dict(eyes=1.3 if t<1.5 else .05,mouth=1.0 if t<1.5 else .5,brow=1 if t<1.5 else -1,gx=0,gy=-1,turn=0,tilt=0)
    else:
        dizzy=3.0<=t<3.45
        T=dict(eyes=k(t,(0,.05),(3.0,1.0),(4.0,1.4),(5.0,.6),(5.72,1.05)),mouth=k(t,(0,.3),(3.42,0),(4.0,.8),(4.95,.1),(5.9,.3)),
          brow=k(t,(0,-1),(3.0,.8),(4.0,1),(5.0,.1),(5.72,.8)),gx=math.cos(t*16) if dizzy else 0,gy=math.sin(t*16) if dizzy else k(t,(0,0),(3.95,1.0),(5.45,0)),turn=0,tilt=k(t,(0,0),(3.95,-.3),(5.45,0)))
    W_=body.R.T@UPW; w_b=body.R.T@body.w
    if crown is not None: aim=body.R.T@(crown-body.origin(COM))
    loose=.25 if 1.5<=t<3.0 else 1.0            # curled up, the muscles fight the forces
    def force(n,end):
        r=end-body.c; cen=-np.cross(w_b,np.cross(w_b,r)); f=cen*(.035 if n[1]=='l' else .018)    # flung outward by the spin
        f=f+W_*((.75 if n[1]=='l' else .35) if fall else (-.6 if n[1]=='l' else -.25))           # air streams them up; once stopped they dangle
        f=f*loose*(.2 if n[0]=='l' else .4)
        if 4.02<=t<4.6 and n[0]=='a' and crown is not None: f=f+nrm(aim-end)*3.0                  # really reaches for it
        return f
    if hit:
        rig.kick(body.R.T@np.array([0,-9.,0])); sq_.c.v=8; S['sy'].v=-9; S['sx'].v=4; [m.kick(2) for m in rig.tw.values()]; hg.kick(np.array([0,-6.5,0])); ev=t
    q=rig.step(t,1/FPS,force)
    def torque(b):
        Z=np.array([0,0,1.]); face_on=np.cross(b.R@Z,Z); side=b.L*np.array([1,1,0])     # mostly a cartwheel, so the face keeps coming round
        if t<STOP: return np.array([3.0*math.sin(t*5.1),7.0*math.sin(t*7.3),12.0*math.sin(t*4.1+1)])+55*face_on-1.6*side        # uneven air on a loose body
        if t>4.55:                                                                        # settles the way the story ends: head down
            a=ease((t-4.55)/.8)
            return a*(110*np.cross(b.R@UPW,-UPW)+170*np.cross(b.R@np.array([0,0,1.]),np.array([0,0,1.]))-b.L*3.6+np.array([0,0,4.0]))
        return face_on*(150 if t>2.6 else 60)-side*3.5
    body.step(q,1/FPS,torque,damp=0 if fall else .16)
    for _n,_s in S.items():
        if _n in T: _s.step(T[_n],1/FPS)
    sq=sq_.step(.10 if t<1.5 else (.17 if 4.02<=t<4.5 else -.08 if fall else 0),1/FPS)
    v={n:s.x for n,s in S.items()}
    sway=body.R.T@(UPW if fall else -UPW)
    org=body.origin(COM); Ry_=body.R
    N_=np.array(q[56:59]); up_=nrm(N_-np.array(q[59:62])); hw=org+Ry_@(N_+up_*.66)             # crown seat in the world
    if t>=SLIP and crown is None:
        crown=hw.copy(); vv=np.cross(body.w,hw-COM); vv*=min(1,.9/max(np.linalg.norm(vv),1e-6)); cv=vv+np.array([0,.2,.8])   # flung off on a tangent
    elif crown is not None:
        g=min(1,max(0,(t-SLIP-.25)/.5)); cv=cv+np.array([0,-4.2*g,-1.6*g*(crown[2]>-.2)])/FPS; cv*=.985; crown=crown+cv/FPS
    if 1.5<=t<1.5+1/FPS: ev=t-.45
    for _t in (.42,.76,1.08,1.38,4.55):
        if _t<=t<_t+1/FPS: ev=t-.3
    tone=float(np.clip((t-ev-.12)/.9,0,1))**2
    air=np.array([0,(9.0 if t<STOP else -9.0),0])
    q=list(q); hg.step(q,body.R,org,1/FPS,tone,air,crown if (crown is not None and 4.02<=t<4.55) else None)
    v3_=lambda j:np.array(q[j:j+3]); bendlog.append((t,[math.degrees(math.acos(max(-1,min(1,nrm(v3_(e_)-v3_(56))@nrm(v3_(e_+3)-v3_(e_)))))) for e_ in (32,38)]))
    if i<0: continue
    e=max(0,t-STOP); blink=any(b<t<b+.13 for b in (3.72,5.6,6.6))
    yaw_,pit_,rol_=body.euler()
    o=[actor('trishanku',q,tuple(org),yaw_,1,pit_,roll3=rol_,eyes=.05 if blink else max(.05,v['eyes']),mouth=max(0,v['mouth']),brow=v['brow'],
        gx=v['gx'],gy=v['gy'],turn=v['turn'],tilt=v['tilt'],sx=sway[0]+.15*math.sin(t*9)*fall,sy=sway[1],squash=max(-.3,min(.4,sq)),nocrown=1 if t>=SLIP else 0)]
    if crown is not None:
        c=t-SLIP
        if crown[1]>28.4: o.append(prop37('crown',tuple(crown),.4+4*c,1,2.2*c))
        elif crown[1]>27.0: o.append(puff((crown[0],28.6,crown[2]),.2+.8*eo((28.4-crown[1])/.9),seed=5))
    d=trav(min(t,STOP))
    for j,(x,y0,zc,sc) in enumerate(CL):
        if j==1: continue
        o.append(puff((x*1.3,(y0+d)%14+23.5,zc-1.2),sc,seed=j+1))
    sh=.10*math.exp(-9*e)*math.sin(75*e) if not fall else .012*math.sin(t*47)
    p=ease((t-4.0)/.5)-ease((t-5.35)/.35)
    z=lerp(5.9,5.5,ease(t/STOP)) - .9*ease((t-5.6)/.45)
    az=lerp(.22,.08,ease(t/STOP)) if fall else lerp(.08,.2,ease((t-STOP)/1.2))*(1-.6*ease((t-5.6)/.45))
    cam=(z*math.sin(az)+sh,lerp(30.7,32.0,p),z*math.cos(az)); tgt=(0,31.0-.75*p+sh+.12*ease((t-5.6)/.45),0)
    specs.append((t,frame(W,H,cam,tgt,48,10,t,[-6,5,8],o))); log.append((t,np.linalg.norm(body.w)))
print('bend', [(round(a,2),round(b[0])) for a,b in bendlog if 2.2<a<3.4 and int(round(a*30))%3==0],file=sys.stderr)
if len(sys.argv)>4: ts=[float(x) for x in sys.argv[4].split(',')]; specs=[specs[int(round(a*FPS))] for a in ts]
fs=W*H*7
from concurrent.futures import ThreadPoolExecutor
def run(part): return subprocess.run([E+'/render5_local'],input=('\n'.join(x for _,x in part)+'\n').encode(),stdout=subprocess.PIPE,check=True).stdout
with ThreadPoolExecutor(2) as ex: res=list(ex.map(run,[specs[0::2],specs[1::2]]))
out=b''.join(res[i%2][(i//2)*fs:(i//2+1)*fs] for i in range(len(specs)))
F=[np.frombuffer(out[i*fs:i*fs+W*H*3],np.uint8).reshape(H,W,3)[:,:,::-1] for i in range(len(specs))]; D=[np.frombuffer(out[i*fs+W*H*6:(i+1)*fs],np.uint8).reshape(H,W) for i in range(len(specs))]
if len(sys.argv)>4: n=len(F)//2; cv2.imwrite(sys.argv[1],np.vstack([np.hstack(F[:n]),np.hstack(F[n:2*n])]))
else: np.savez(sys.argv[1],f=np.array(F),d=np.array(D))
