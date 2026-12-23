import numpy as np,cv2,subprocess
from PIL import Image,ImageDraw,ImageFont
import soundfile as sf; from scipy.signal import butter,sosfilt
z=np.load('fr8.npz'); F,D=z['f'],z['d']; N=len(F); W,H=720,1280; FPS=30; STOP=2.3; SLIP=3.55; rng=np.random.default_rng(2)
ft=ImageFont.truetype('/home/claude/mythshorts-render/engine/fonts/Montserrat[wght].ttf',58); ft.set_variation_by_axes([800])
caps=[(0,.9,'THIS KING IS'),(.9,1.5,'FALLING OUT'),(1.5,2.3,'OF HEAVEN'),(2.45,3.6,"HE'LL NEVER LAND")]
p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','30','-i','-','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','v8.mp4'],stdin=subprocess.PIPE)
for i in range(N):
    t=i/FPS; im=cv2.resize(F[i],(W,H),interpolation=cv2.INTER_CUBIC).astype(np.float32)/255
    im=im**1.5; g=im.mean(2,keepdims=True); im=np.clip(g+(im-g)*1.5,0,1)
    d=cv2.GaussianBlur(cv2.resize(D[i],(W,H),interpolation=cv2.INTER_LINEAR).astype(np.float32),(3,3),0); e=np.hypot(cv2.Sobel(d,cv2.CV_32F,1,0),cv2.Sobel(d,cv2.CV_32F,0,1))
    ed=(e>20).astype(np.uint8)
    near=cv2.dilate((ed&(d<105)).astype(np.uint8),np.ones((4,4),np.uint8)); far=ed&(d<160)      # heavy line on the actor, thin behind
    m=cv2.GaussianBlur(np.maximum(near*.95,far*.55).astype(np.float32),(3,3),0)[...,None]
    im=((im*(1-m)+m*np.array([.16,.05,.09],np.float32))*255).astype(np.uint8)
    if .1<t<STOP:
        ov=im.copy()
        for _ in range(14):
            x=int(rng.integers(0,W))
            if W*.25<x<W*.75: continue
            y=int(rng.integers(-250,H)); cv2.line(ov,(x,y),(x,y+int(rng.integers(200,550))),(255,255,255),int(rng.integers(1,5)),cv2.LINE_AA)
        im=cv2.addWeighted(ov,.55,im,.45,0)
    elif STOP<=t<STOP+.05: im=cv2.addWeighted(im,.5,np.full_like(im,255),.5,0)
    c=[c for a,b,c in caps if a<=t<b]
    if c:
        pi=Image.fromarray(im[:,:,::-1]); ImageDraw.Draw(pi).text((W/2,H*.86),c[0],font=ft,fill=(255,214,40) if 'NEVER' in c[0] else 'white',stroke_width=7,stroke_fill='black',anchor='mm'); im=np.asarray(pi)[:,:,::-1]
    p.stdin.write(np.ascontiguousarray(im).tobytes())
p.stdin.close();p.wait()
sr=48000;n=int(N/FPS*sr);t=np.arange(n)/sr;a=np.zeros(n)
def put(at,x,g=1):
    i=int(at*sr); x=x[:n-i]; a[i:i+len(x)]+=g*x
def U(d): return np.arange(int(d*sr))/sr
bp=lambda x,l,h:sosfilt(butter(2,[l,h],'band',fs=sr,output='sos'),x)
s=int(STOP*sr); a[:s]+=(bp(rng.standard_normal(n),300,1800)*(.2+.4*t/STOP))[:s]
u=U(STOP);put(0,np.sin(2*np.pi*np.cumsum(1500*np.exp(-u*.55))/sr),.13)
u=U(.5);put(STOP,np.sin(2*np.pi*(45*u+6*(1-np.exp(-u*30))))*np.exp(-u*9),.9)
u=U(1.0);put(STOP+.03,np.sin(2*np.pi*np.cumsum(190+120*np.sin(u*32)*np.exp(-u*3.5))/sr)*np.exp(-u*3.5),.4)
u=U(.12);put(SLIP,np.sin(2*np.pi*np.cumsum(500+3500*u)/sr)*np.sin(np.pi*u/.12),.35)
u=U(1.75);put(SLIP+.2,np.sin(2*np.pi*np.cumsum(1700*np.exp(-u*.9))/sr)*np.exp(-u*1.5),.22)
u=U(.4);put(SLIP+1.85,bp(rng.standard_normal(len(u)),200,900)*np.exp(-u*12),1.1)
for q in(.75,1.05): u=U(.08);put(STOP+q,np.sin(2*np.pi*900*u)*np.exp(-u*50),.25)
u=U(.5);put(5.72,np.sin(2*np.pi*np.cumsum(330-110*u/.5)/sr)*np.exp(-u*4)*.6+np.sin(2*np.pi*np.cumsum(220-70*u/.5)/sr)*np.exp(-u*4)*.4,.45)
sf.write('a8.wav',np.tanh(a*1.2)*.75,sr)
subprocess.run('ffmpeg -v error -y -i v8.mp4 -i a8.wav -c:v copy -c:a aac -b:a 160k -shortest "Falling King - calm arms.mp4"',shell=True,check=True)
idx=[int(x*FPS) for x in(.3,.7,1.0,1.9,2.36,2.6,3.2,3.5,4.2,4.8,5.5,6.6)]
cap=cv2.VideoCapture('v8.mp4'); fr=[]
while True:
    ok,f=cap.read()
    if not ok: break
    fr.append(cv2.resize(f,(230,409)))
cv2.imwrite('sheet8.jpg',np.vstack([np.hstack([fr[i] for i in idx[:6]]),np.hstack([fr[i] for i in idx[6:]])]))
g=[cv2.cvtColor(cv2.resize(f,(108,192)),cv2.COLOR_BGR2GRAY).astype(int) for f in F]
dd=[np.abs(g[i]-g[i-1]).mean() for i in range(1,N)]; print('mean change per second',[round(float(np.mean(dd[k*30:(k+1)*30])),1) for k in range(7)],'max',round(max(dd),1))
