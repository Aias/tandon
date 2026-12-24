import json,sys,os,numpy as np
import lonescan as L
from lonescan import BATCH
import register
from PIL import Image,ImageDraw
KEEP=os.path.exists(f'{BATCH}/keep/final-{BATCH}.json');A={o['id']:o for o in json.load(open(f'{BATCH}/keep/final-{BATCH}.json'))} if KEEP else {};R=json.load(open(f'{BATCH}/redo.json'));T=[];odd=[]
for i,(o,f) in L.O.items():
    old=f'{BATCH}/keep/{f}'
    if not KEEP and i not in R: continue
    if not os.path.exists(old): T.append((i,None,L.flat(f),None));continue
    a,b=L.flat(old),L.flat(f);q,r=A[i]['rect98'],o['rect98']
    if o.get('source'): T.append((i,a,b,None));continue
    W=[min(q[0],r[0]),min(q[1],r[1]),max(q[2],r[2]),max(q[3],r[3])];z=[]
    for im,t in ((a,q),(b,r)): c=Image.new('L',(W[2]-W[0],W[3]-W[1]),255);c.paste(im,(t[0]-W[0],t[1]-W[1]));z.append(c)
    d=np.asarray(z[0]).astype(int)-np.asarray(z[1])
    if (abs(d)>10).any(): T.append((i,z[0],z[1],d))
    elif i in R: odd.append(i)
    if (abs(d)>10).any() and i not in R: odd.append(i)
print(len(T),'changed; unexpected or unchanged:',odd,'gone:',[i for i in A if i not in L.O and not A[i].get('empty')])
ONLY=[a for a in sys.argv[1:]]
if ONLY: T=[t for t in T if t[0] in ONLY]
pages=[];C=[]
for i,a,b,d in T:
    o=L.O[i][0]
    if d is not None:
        g=np.stack([np.asarray(b)]*3,-1).copy();g[d<-10]=(255,0,0);g[d>10]=(0,90,255);im=Image.fromarray(g);D=ImageDraw.Draw(im);ys,xs=np.where(abs(d)>10)
        for y,x in list(zip(ys,xs))[::25]: D.ellipse([x-13,y-13,x+13,y+13],outline=(255,160,0),width=2)
    else: im=b
    s=register.load98(int(o['page98'][6:]));r=o['rect98'];s=s.crop((r[0]-25,r[1]-25,r[2]+25,r[3]+25))
    P=[s.convert('RGB'),im.convert('RGB')]+([b.convert('RGB')] if d is not None else [])
    z=min(1,900/sum(p.width for p in P),420/max(p.height for p in P));P=[p.resize((max(1,int(p.width*z)),max(1,int(p.height*z))),Image.LANCZOS) for p in P]
    c=Image.new('RGB',(sum(p.width+6 for p in P),max(p.height for p in P)+18),(200,215,235));x=0
    for p in P: c.paste(p,(x,18));x+=p.width+6
    ImageDraw.Draw(c).text((2,3),i,fill=(0,0,200));C.append(c)
x=y=h=0;S=Image.new('RGB',(1880,2000),'white');k=0
def out():
    global k,S
    k+=1;S.save(f"{BATCH}/{'last' if ONLY else 'fixed'}-{k:02d}.png");S=Image.new('RGB',(1880,2000),'white')
for c in C:
    if x+c.width>1880: x=0;y+=h+8;h=0
    if y+c.height>2000: out();x=y=h=0
    S.paste(c,(x,y));x+=c.width+10;h=max(h,c.height)
out();print(k,'sheets')
