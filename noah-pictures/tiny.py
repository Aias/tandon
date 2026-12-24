# tiny.py batch sheet : lone marks missing in the finished picture but on both pages; prints and draws them
import sys,os,json
import numpy as np
BB=sys.argv[1];os.environ['BATCH']=BB;D=os.environ['NOAH']+'/.context/dictionary-audit/pictures-pilot/'
sys.path.insert(0,D);import ndi as N
src=open(D+'three.py').read().split('rows=[]')[0]
exec(src)
from PIL import ImageFilter
def flat(im,k=25):
    a=np.asarray(im).astype(float);b=np.asarray(im.filter(ImageFilter.GaussianBlur(2)).filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(8))).astype(float);return b-a
S=json.load(open(P+BB+'/sheets.json'))
args=[]
for i in S['sheet-%s.png'%sys.argv[2]]:
    r=W[i];l,t,ri,b=r['rect'];m=50;box=[l-m,t-m,ri+m,b+m]
    A=flat(Image.open(G+'copies/pages/'+r['scan']+'.jpg').convert('L').crop(box))
    o=other(r,box)
    if not o:print(i,'no other');continue
    im=Image.open(G+'pages/'+r['page']+'.jpg').convert('L').crop(o).resize((A.shape[1],A.shape[0]),Image.LANCZOS)
    B=flat(im)
    c=Image.open(P+'crops/'+i.replace(':','-')+'-clean.png').convert('RGBA');bg=Image.new('RGBA',c.size,'white');bg.alpha_composite(c)
    K=np.full(A.shape,255,np.uint8);k=np.asarray(bg.convert('L'));hh=min(k.shape[0],A.shape[0]-m);ww=min(k.shape[1],A.shape[1]-m);K[m:m+hh,m:m+ww]=k[:hh,:ww]
    kept=N.binary_dilation(K<215,iterations=2)
    L,n=N.label(A>35,np.ones((3,3)))
    big=N.sum(A>35,L,range(1,n+1))
    ob=N.find_objects(L);res=[]
    # text = missing comps of area>150
    miss=[]
    for q in range(n):
        if (kept&(L==q+1))[ob[q]].any():continue
        miss.append(q)
    txt=np.zeros(A.shape,bool)
    for q in miss:
        if big[q]>=60:txt[ob[q]]=True
    txt=N.binary_dilation(txt,iterations=14)
    for q in miss:
        y,x=ob[q];
        if big[q]<4 or big[q]>=200 or txt[y,x].any():continue
        if x.start<36 or y.start<36 or x.stop>A.shape[1]-36 or y.stop>A.shape[0]-36:continue
        yy=slice(max(0,y.start-4),y.stop+4);xx=slice(max(0,x.start-4),x.stop+4)
        bm=B[yy,xx].max();am=A[y,x].max()
        if bm>40 and am>50:res.append(tuple(int(v) for v in (x.start+box[0],y.start+box[1],x.stop+box[0],y.stop+box[1],big[q],am,bm)))
    res.sort(key=lambda z:-z[4]);print(i,res[:12])
    for z in res[:8]:
        cx,cy=(z[0]+z[2])//2,(z[1]+z[3])//2;args.append(f'{i},{cx-40},{cy-30},{cx+40},{cy+30},2.4')
if args:
    import subprocess;subprocess.run(['/usr/bin/python3',P+'zoom.py',P+f'{BB}/tiny-{sys.argv[2]}.png']+args)
