import numpy as np, subprocess, wave, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W,H,FPS,T = 720,1280,24,27.5
rng = np.random.default_rng(7); random.seed(7)
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
OUT = "/home/user/test/kimodameshi/kimodameshi.mp4"

# ---------------- base scene ----------------
BW,BH = int(W*1.5), int(H*1.5)
VPX,VPY = BW/2, BH*0.46
K, CAM = 600*1.5/1.4, 1.6
def mix(a,b,t): return tuple(int(a[i]*(1-t)+b[i]*t) for i in range(3))
base = Image.new("RGB",(BW,BH))
d = ImageDraw.Draw(base)
FOG=(46,56,68)
for y in range(BH):
    if y<VPY: c=mix((4,6,12),FOG,(y/VPY)**2.2)
    else: c=mix(FOG,(8,10,9),min(1,(y-VPY)/(BH*0.2)))
    d.line([(0,y),(BW,y)],fill=c)
# path
ph=1.3
def sx(x,z): return VPX+K*x/z
def gy(z): return VPY+K*CAM/z
d.polygon([(sx(-ph,60),gy(60)),(sx(ph,60),gy(60)),(sx(ph,1.0),gy(1.0)),(sx(-ph,1.0),gy(1.0))],fill=(52,50,46))
for z in np.arange(1.2,60,0.9):   # stones
    w=K*0.3/z
    for _ in range(2):
        x=random.uniform(-ph,ph); d.ellipse([sx(x,z)-w,gy(z)-w*0.3,sx(x,z)+w,gy(z)+w*0.3],fill=mix((30,29,27),(70,68,64),random.random()))
# objects far -> near
objs=[]
for i in range(260):
    z=random.uniform(1.8,55); side=random.choice([-1,1]); L=random.uniform(2.0,9)
    objs.append((z,'tree',side*L))
for z in (7,13,21,31,44): objs.append((z,'torii',0))
for z in (5,10,17,26): 
    for s in (-1,1): objs.append((z,'lantern',s*2.1))
objs.sort(key=lambda o:-o[0])
for z,kind,x in objs:
    f=min(1,z/45)**0.8; 
    if kind=='tree':
        w=K*random.uniform(0.18,0.45)/z; px=sx(x,z)
        c=mix((14,14,16),FOG,f*0.85)
        d.rectangle([px-w/2,0,px+w/2,gy(z)],fill=c)
        for _ in range(3):
            by=random.uniform(0,gy(z)*0.8); bl=w*random.uniform(2,5)*random.choice([-1,1])
            d.line([(px,by),(px+bl,by-w*2)],fill=c,width=max(1,int(w*0.25)))
    elif kind=='torii':
        pc=mix((130,18,14),FOG,f*0.85); h=3.4; wd=1.8
        for s in (-1,1):
            d.rectangle([sx(s*wd,z)-K*0.14/z,gy(z)-K*h/z,sx(s*wd,z)+K*0.14/z,gy(z)],fill=pc)
        ty=gy(z)-K*h/z
        d.rectangle([sx(-wd-0.6,z),ty-K*0.1/z,sx(wd+0.6,z),ty+K*0.12/z],fill=pc)
        d.rectangle([sx(-wd,z),ty+K*0.5/z,sx(wd,z),ty+K*0.65/z],fill=pc)
    else:
        lc=mix((50,50,52),FOG,f*0.8); px=sx(x,z)
        d.rectangle([px-K*0.12/z,gy(z)-K*1.3/z,px+K*0.12/z,gy(z)],fill=lc)
        d.rectangle([px-K*0.28/z,gy(z)-K*1.7/z,px+K*0.28/z,gy(z)-K*1.3/z],fill=lc)
        d.polygon([(px-K*0.4/z,gy(z)-K*1.7/z),(px+K*0.4/z,gy(z)-K*1.7/z),(px,gy(z)-K*2.0/z)],fill=lc)
# horizon fog band
fog=Image.new("L",(BW,BH),0); fd=ImageDraw.Draw(fog)
for y in range(BH):
    a=math.exp(-((y-VPY*1.02)/(BH*0.09))**2)*120; fd.line([(0,y),(BW,y)],fill=int(a))
base=Image.composite(Image.new("RGB",(BW,BH),FOG),base,fog.filter(ImageFilter.GaussianBlur(8)))
base=base.filter(ImageFilter.GaussianBlur(1.2))

# ---------------- ghost ----------------
def ghost(h, tilt=10):
    w=int(h*0.7); im=Image.new("RGBA",(w,h),(0,0,0,0)); g=ImageDraw.Draw(im)
    cx=w//2; hr=h*0.09; hy=h*0.14
    g.polygon([(cx-hr*1.1,hy+hr),(cx+hr*1.1,hy+hr),(cx+hr*2.3,h),(cx-hr*2.3,h)],fill=(215,215,222,255))   # dress
    g.ellipse([cx-hr*1.7,hy-hr*1.3,cx+hr*1.7,hy+hr*1.6],fill=(5,5,6,255))                                  # hair back
    g.polygon([(cx-hr*1.7,hy),(cx+hr*1.7,hy),(cx+hr*2.2,h*0.78),(cx+hr*0.9,h*0.6),(cx-hr*0.9,h*0.6),(cx-hr*2.2,h*0.78)],fill=(5,5,6,255))
    g.ellipse([cx-hr*0.8,hy-hr*0.9,cx+hr*0.8,hy+hr*1.1],fill=(225,225,225,255))                              # face
    g.polygon([(cx,hy-hr),(cx-hr*0.9,hy-hr*0.5),(cx-hr*0.2,hy+hr*0.3)],fill=(5,5,6,255))
    g.polygon([(cx,hy-hr),(cx+hr*0.9,hy-hr*0.5),(cx+hr*0.25,hy+hr*0.35)],fill=(5,5,6,255))
    for s in (-1,1): g.ellipse([cx+s*hr*0.38-hr*0.17,hy-hr*0.05,cx+s*hr*0.38+hr*0.17,hy+hr*0.45],fill=(0,0,0,255))
    for s in (-1,1): g.line([(cx+s*hr*0.75,h*0.5),(cx+s*hr*1.2,h*0.78)],fill=(200,200,205,255),width=max(1,int(h*0.02)))  # arms
    return im.rotate(tilt,expand=True,resample=Image.BICUBIC)

def scare_face():
    im=Image.new("RGB",(W,H),(0,0,0)); g=ImageDraw.Draw(im)
    for i in range(160):   # hair strands
        x=random.uniform(-100,W+100); g.line([(x,-20),(x+random.uniform(-90,90),H+20)],fill=(random.randint(0,18),)*3,width=random.randint(6,26))
    cx,cy=W*0.5,H*0.47
    g.ellipse([cx-185,cy-330,cx+185,cy+360],fill=(176,182,176))
    # heavy hair curtains covering most of both sides
    g.polygon([(cx-60,cy-345),(cx-300,cy-300),(cx-330,H),(cx-120,H),(cx-120,cy+150),(cx-70,cy-60),(cx-30,cy-200)],fill=(3,3,3))
    g.polygon([(cx+60,cy-345),(cx+300,cy-300),(cx+330,H),(cx+120,H),(cx+135,cy+60),(cx+60,cy-80),(cx+20,cy-210)],fill=(3,3,3))
    for s_ in (-1,1):   # sunken eyes: tall dark smudges
        ex=cx+s_*78
        for r,c in ((78,(40,42,40)),(62,(12,12,12)),(46,(0,0,0))):
            g.ellipse([ex-r*0.62,cy-60-r*0.9,ex+r*0.62,cy-60+r*1.6],fill=c)
        g.ellipse([ex-4,cy-18,ex+4,cy-10],fill=(215,215,215))
    g.polygon([(cx-6,cy+10),(cx+8,cy+10),(cx+14,cy+90),(cx-14,cy+92)],fill=(120,125,120))  # nose shadow
    # long stretched mouth
    g.polygon([(cx-105,cy+205),(cx-40,cy+190),(cx,cy+200),(cx+45,cy+188),(cx+110,cy+206),(cx+70,cy+330),(cx,cy+372),(cx-60,cy+335)],fill=(0,0,0))
    for i in range(-5,6): g.polygon([(cx+i*17-6,cy+200),(cx+i*17+6,cy+200),(cx+i*17,cy+225+random.randint(0,18))],fill=(190,185,165))
    for k in range(30):
        x=random.uniform(cx-150,cx+150); y=random.uniform(cy-250,cy+150); g.line([(x,y),(x+random.uniform(-20,20),y+random.uniform(30,90))],fill=(70,80,70),width=2)
    return im.filter(ImageFilter.GaussianBlur(1.5))
SCARE=np.asarray(scare_face(),dtype=np.float32)

# ---------------- timeline ----------------
BLACK=[(9.9,10.1),(12.2,12.3),(13.4,13.65),(14.9,15.05),(15.9,16.0),(17.6,17.8),(19.3,19.55),(20.6,21.0)]
GHOST=[(13.0,13.4,28),(14.5,14.9,22),(16.0,16.5,14),(17.4,17.6,10),(18.9,19.3,6),(20.0,20.6,3.2)]
SCARE_T=(21.0,22.15)
SUBS=[(0.6,3.6,"深夜2時。\n廃墟の神社で、肝試し。",(235,235,235)),
      (4.2,7.4,"ルールは簡単。\n奥のお札を取って帰るだけ。",(235,235,235)),
      (8.0,11.0,"友達は、先に行った。\n…はずだった。",(235,235,235)),
      (11.6,14.2,"足音が、\nひとつ多い。",(235,235,235)),
      (15.0,17.3,"前を歩いているのは、\n…誰？",(255,90,90)),
      (24.2,T,"行ったのは、3人。\n戻ってきたのは——4人。",(230,30,30))]
fnt=ImageFont.truetype(FONT,54)
def subtitle(t):
    for a,b,txt,col in SUBS:
        if a<=t<=b:
            al=min(1,(t-a)/0.5,(b-t)/0.5 if b<T else 1)
            layer=Image.new("RGBA",(W,H),(0,0,0,0)); g=ImageDraw.Draw(layer)
            bb=g.multiline_textbbox((0,0),txt,font=fnt,align="center",spacing=14)
            x=(W-(bb[2]-bb[0]))/2; y=H*0.76
            jit=(random.randint(-3,3),random.randint(-2,2)) if (col[0]>=230 and col[1]<100 and random.random()<0.15) else (0,0)
            g.multiline_text((x+4,y+4),txt,font=fnt,fill=(0,0,0,int(255*al)),align="center",spacing=14)
            g.multiline_text((x+jit[0],y+jit[1]),txt,font=fnt,fill=col+(int(255*al),),align="center",spacing=14)
            return layer
    return None

xs=np.arange(W,dtype=np.float32); ys=np.arange(H,dtype=np.float32)
vig=np.exp(-(((xs[None,:]-W/2)/(W*0.75))**2+((ys[:,None]-H/2)/(H*0.7))**2)).astype(np.float32)

def in_rng(t,lst): 
    return any(a<=t<b for a,b,*_ in lst)

def frame(t):
    if t>=SCARE_T[0] and t<SCARE_T[1]:
        f=SCARE.copy(); k=(t-SCARE_T[0])
        sh=int(14*(1-k/1.15)); dx=random.randint(-sh,sh); dy=random.randint(-sh,sh)
        f=np.roll(f,(dy,dx),(0,1))
        z=1+0.35*min(1,k/0.25)   # lunge
        im=Image.fromarray(f.astype(np.uint8)).resize((int(W*z),int(H*z)))
        l=(im.width-W)//2; tp=(im.height-H)//2; f=np.asarray(im.crop((l,tp,l+W,tp+H)),dtype=np.float32)
        f=np.roll(f,6,1)*np.array([1,0.7,0.7],np.float32)*0.35+f*0.65
        if random.random()<0.12: f=255-f
        f+=rng.normal(0,18,f.shape).astype(np.float32)
        return np.clip(f,0,255).astype(np.uint8)
    if t>=SCARE_T[1] and t<24.0:
        f=rng.normal(8,6,(H,W,3)).astype(np.float32) * (1 if t<SCARE_T[1]+0.05 else 0.3)
        return np.clip(f,0,255).astype(np.uint8)
    # camera
    zoom=1+0.018*t if t<21 else 1.38
    cw=W*1.15/zoom; ch=H*1.15/zoom
    bobx=math.sin(t*0.9)*18+ (math.sin(t*37)*2 if t>13 else 0)
    boby=math.sin(t*2*math.pi*1.8)*10*(1 if t<12 else 0.6)
    cx=VPX+bobx; top=VPY-0.46*ch+boby
    crop=base.copy()
    # ghost
    for a,b,z in GHOST:
        if a<=t<b and not in_rng(t,BLACK):
            zz=z*(1-0.03*(t-a)/(b-a))
            gh=ghost(int(K*1.75/zz), tilt=8+random.randint(-3,3))
            gx=VPX+K*(0.0+random.uniform(-0.02,0.02))/zz; gyy=VPY+K*CAM/zz
            crop.paste(gh,(int(gx-gh.width/2),int(gyy-gh.height)),gh)
    crop=crop.crop((int(cx-cw/2),int(top),int(cx+cw/2),int(top+ch))).resize((W,H),Image.BILINEAR)
    f=np.asarray(crop,dtype=np.float32)/255
    # flashlight
    lcx=W/2+bobx*1.6+math.sin(t*1.3)*14; lcy=H*0.55+boby*2
    gx=np.exp(-((xs-lcx)/(W*0.36))**2); gyv=np.exp(-((ys-lcy)/(H*0.30))**2)
    mask=(gx[None,:]*gyv[:,None]).astype(np.float32)
    flick=1.0
    if t>8: flick*=0.75+0.25*(math.sin(t*23)*math.sin(t*7.3)>-0.5)
    if t>14: flick*=0.55+0.45*random.random()**0.5
    if in_rng(t,BLACK): flick=0.0
    amb=0.16 if flick>0 else 0.0
    light=(amb+(1-amb)*mask*flick)[...,None]*np.array([1.0,0.93,0.78],np.float32)
    f=f*light*(1+0.4*mask[...,None]*flick)
    f*=vig[...,None]
    if t>8:   # cold bluish ambient
        f*=np.array([0.9,1.0,1.1],np.float32)
    f=f*255
    sub=subtitle(t)
    img=Image.fromarray(np.clip(f,0,255).astype(np.uint8))
    if sub is not None: img=Image.alpha_composite(img.convert("RGBA"),sub).convert("RGB")
    f=np.asarray(img,dtype=np.float32)
    g=rng.normal(0,9+ (18 if t>19 else 0),(H,W,1)).astype(np.float32); f+=g
    if t>13 and random.random()<0.07:   # glitch
        y0=random.randint(0,H-80); hh=random.randint(10,60); f[y0:y0+hh]=np.roll(f[y0:y0+hh],random.randint(-40,40),1)
    if t>=24.0: f*=np.array([1.15,0.85,0.85],np.float32)
    return np.clip(f,0,255).astype(np.uint8)

# ---------------- audio ----------------
SR=44100; N=int(T*SR); ta=np.arange(N)/SR
def lp(x,a): 
    y=np.zeros_like(x); s=0
    # fast one-pole via scipy-free cumulative trick
    import scipy.signal as ss
    return ss.lfilter([a],[1,-(1-a)],x)
aud=np.zeros((2,N),np.float32)
noise=rng.normal(0,1,N)
wind=lp(noise,0.004)*28*(0.5+0.5*np.sin(ta*0.7)**2)
drone=0.5*np.sin(2*np.pi*55*ta)+0.4*np.sin(2*np.pi*58.3*ta)+0.25*np.sin(2*np.pi*110.7*ta+np.sin(ta*0.5)*3)
amb=(drone*0.10+wind*0.18)*(1+0.5*np.clip((ta-12)/10,0,1))
aud+=amb[None,:]
def add(sig,t0,pan=0.0,gain=1.0):
    i=int(t0*SR); n=min(len(sig),N-i)
    if n<=0: return
    aud[0,i:i+n]+=sig[:n]*gain*(1-pan if pan>0 else 1); aud[1,i:i+n]+=sig[:n]*gain*(1+pan if pan<0 else 1)
def step(g=1.0):
    n=int(0.16*SR); tt=np.arange(n)/SR; e=np.exp(-tt*38)
    return (lp(rng.normal(0,1,n),0.12)*3*e+np.sin(2*np.pi*70*tt)*e*0.9)*0.55*g
t0=2.0
while t0<10.2: add(step(),t0,0.0,0.9); t0+=0.56
t0=8.3   # second set of footsteps, slightly off-beat, from behind/right
while t0<20.4: add(step(0.8),t0+0.27,0.5,0.8); t0+=0.56
def beat(t0,g):
    n=int(0.25*SR); tt=np.arange(n)/SR
    return np.sin(2*np.pi*48*tt)*np.exp(-tt*22)*g
t0=13.0; per=1.0
while t0<21.0:
    add(beat(t0,1),t0,0,0.9); add(beat(t0,0.7),t0+0.2,0,0.9); t0+=per; per=max(0.35,per*0.93)
# whisper swell "ねぇ"
for tw in (15.2,18.0):
    n=int(1.6*SR); tt=np.arange(n)/SR
    w=lp(rng.normal(0,1,n),0.25)-lp(rng.normal(0,1,n),0.03); w*=np.sin(np.pi*tt/1.6)**2*np.sin(2*np.pi*5*tt)**2*2
    add(w*0.5,tw,-0.7,0.9)
# lights-out clicks
for a,b in BLACK: 
    n=int(0.03*SR); add(rng.normal(0,1,n)*np.exp(-np.arange(n)/SR*200)*0.6,a,0,1)
# scare
i0=int(SCARE_T[0]*SR); n=int(1.4*SR); tt=np.arange(n)/SR
screech=np.sin(2*np.pi*(900*tt+1400*tt**2*0.5+ 220*np.sin(2*np.pi*31*tt)/31))*0.5
screech+=np.sin(2*np.pi*(1330*tt+2100*tt**2*0.5+300*np.sin(2*np.pi*47*tt)/47))*0.35
screech+=np.clip(rng.normal(0,1,n),-2,2)*0.45+np.sign(np.sin(2*np.pi*70*tt))*0.35
screech*=np.exp(-np.maximum(tt-0.9,0)*10)*np.minimum(1,tt*200)
add(screech*0.85,SCARE_T[0],0,1.0)
sub=np.sin(2*np.pi*40*tt)*np.exp(-tt*3)*1.2; add(sub,SCARE_T[0],0,1.0)
# silence-ish hum + ringing after
mask_after=((ta>=21.0)&(ta<24.2)).astype(np.float32)
aud*= (1-0.8*((ta>=22.15)&(ta<24.2)))[None,:]
ring=np.sin(2*np.pi*4200*ta)*0.03*np.clip((ta-22.15)/0.1,0,1)*np.exp(-np.maximum(ta-22.15,0)*0.8)*(ta>22.15)
aud+=ring[None,:]
# ending: low swell + whisper
fin=(ta>=24.0)
add(np.sin(2*np.pi*37*ta[:int(3.5*SR)])*0.5*np.linspace(0,1,int(3.5*SR)),24.0,0,0.9)
aud=np.tanh(aud*0.9)*0.92
fade=np.clip((T-ta)/0.6,0,1)[None,:]; aud*=fade
pcm=(aud.T*32767).astype(np.int16)
wav="/tmp/claude-0/s/467148100615/scratchpad/a.wav"
with wave.open(wav,"wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())

# ---------------- encode ----------------
p=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-i",wav,
    "-c:v","libx264","-pix_fmt","yuv420p","-crf","27","-preset","medium","-maxrate","3M","-bufsize","6M","-c:a","aac","-b:a","160k","-shortest",OUT],stdin=subprocess.PIPE)
for i in range(int(T*FPS)):
    p.stdin.write(frame(i/FPS).tobytes())
    if i%100==0: print(i,flush=True)
p.stdin.close(); p.wait(); print("done")
