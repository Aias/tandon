import json,os,numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as nd
from concurrent.futures import ProcessPoolExecutor
from lonescan import BATCH
import lonescan as L,register,find
def one(i):
    o,f=L.O[i];im=L.flat(f);r=o['rect98'];X0,Y0,X1,Y1=r;s98=register.load98(int(o['page98'][6:]));fb=find.flat(s98);k=s98.width/2399
    if o.get('source') or not o.get('rect'): return i,[]
    H=min(im.height,Y1-Y0);W=min(im.width,X1-X0);ours=255-np.asarray(im)[:H,:W].astype(float);n=i.replace(':','-');m=np.ones((H,W),bool)
    p=f'{BATCH}/mask/{n}.npz'
    if os.path.exists(p): d=np.load(p);ax,ay=d['at'];m=nd.binary_fill_holes(d['m'][Y0-ay:Y0-ay+H,X0-ax:X0-ax+W])
    for q in o.get('erase98') or o.get('erase') or []: m[max(0,q[1]-Y0):max(0,q[3]-Y0),max(0,q[0]-X0):max(0,q[2]-X0)]=False
    for q in o.get('at') or []: m[max(0,q[1]-Y0-4):max(0,q[3]-Y0+4),max(0,q[0]-X0-8):max(0,q[2]-X0+8)]=False
    v=fb[Y0:Y0+H,X0:X0+W];lab,c=nd.label(v<175,np.ones((3,3)))
    if not c: return i,[]
    ix=np.arange(1,c+1);a=nd.sum_labels(np.ones_like(ours),lab,ix);pk=nd.minimum(v,lab,ix);got=nd.maximum(ours,lab,ix);inn=nd.minimum(m,lab,ix);at=np.array(nd.center_of_mass(np.ones_like(ours),lab,ix)).astype(int).reshape(-1,2)
    drop=(v<175)&(ours<30)
    C=[j for j in np.where((a>=9)&(a<150)&(pk<150)&(got<30))[0]]
    if not C: return i,[]
    s=Image.open(L.P+o['page']+'.jpg').convert('L');g=find.flat(s).astype(float);q=o.get('found98') or r;p=o['rect'];z=(q[2]-q[0])/(p[2]-p[0]);out=[];T=[w for w in find.load(o['page']) if w['x1']>p[0] and w['x0']<p[2] and w['y1']>p[1]-8 and w['y0']<p[3]+8]
    for j in C:
        y,x=at[j];
        if drop[max(0,y-34):y+35,max(0,x-48):x+49].sum()>a[j]+45: continue
        u,w=int(p[0]+(X0+x-q[0])/z),int(p[1]+(Y0+y-q[1])/z);
        if any(t['x0']-5<=u<=t['x1']+5 and t['y0']-5<=w<=t['y1']+5 for t in T): continue
        b=g[max(0,w-6):w+7,max(0,u-6):u+7];ring=g[max(0,w-22):w+23,max(0,u-22):u+23]
        if b.size and np.percentile(ring,75)-b.min()>45: out.append([int(x),int(y),int(a[j]),int(pk[j]),int(np.percentile(ring,75)-b.min())])
    return i,out
if __name__=='__main__':
    with ProcessPoolExecutor(7) as e:
        R=[z for z in e.map(one,L.O,chunksize=6) if z[1]];json.dump(R,open(f'{BATCH}/loose.json','w'));T=[t for q in e.map(L.tiles,[(i,[v[:4] for v in m]) for i,m in R]) for t in q]
    print(len(R),len(T),sorted(((len(m),i) for i,m in R),reverse=True)[:25])
    for k in range(0,min(len(T),240),30):
        S=Image.new('RGB',(3*550,10*184),'white')
        for n,t in enumerate(T[k:k+30]): S.paste(t,(n%3*550,n//3*184))
        S.save(f'{BATCH}/loose-{k//30+1:02d}.png')
