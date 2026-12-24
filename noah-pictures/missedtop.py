import sys,json,glob
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as nd
import find
P=find.R+'.context/glyphs/pages/'
def one(job):
    page,known=job;g=Image.open(P+page+'.jpg').convert('L');k=g.width/2399;ink=find.flat(g)<165;H,W=ink.shape
    _,rule=find.column_rules(ink,k);ink&=~rule
    T=np.zeros((H,W),bool)
    for w in find.load(page):
        if w['y1']-w['y0']<62*k and len(find.norm(w['token']))>1: T[max(0,w['y0']-4):w['y1']+4,max(0,w['x0']-4):w['x1']+4]=True
    lab,n=nd.label(nd.binary_closing(ink,np.ones((3,3))),np.ones((3,3)));out=[]
    for s in nd.find_objects(lab):
        b=[s[1].start,s[0].start,s[1].stop,s[0].stop];w,h=b[2]-b[0],b[3]-b[1]
        if b[0]<30*k or b[2]>W-30*k or b[1]<95*k or b[3]>H-40*k: continue
        if h>150*k and w<26*k or h<9*k: continue
        if not(h>52*k and w>12*k or w>90*k and h>9*k): continue
        c=ink[s]
        if (c&T[s]).sum()>.45*max(1,c.sum()): continue
        if any(find.inside(b,r)>.5 for r in known): continue
        out.append(b)
    m=True
    while m:
        m=False
        for i in range(len(out)):
            for j in range(i+1,len(out)):
                a=find.gap(out[i],out[j])
                if max(a)<30*k: out[i]=find.join(out[i],out[j]);del out[j];m=True;break
            if m: break
    return page,[b for b in out if b[3]-b[1]>60*k and b[2]-b[0]>24*k and b[3]-b[1]<2000 or b[2]-b[0]>110*k and b[3]-b[1]>14*k and b[2]-b[0]<1500]
if __name__=='__main__':
    known={}
    for f in sys.argv[2:]:
        for r in json.load(open(f)):
            if 'figures' in r:
                known.setdefault(r['page'],[]);known[r['page']]+=[o['rect'] for o in r['figures'] if o['rect'][2]-o['rect'][0]<1500]
            elif r.get('rect') and r.get('page'): known.setdefault(r['page'],[]).append(r['rect'])
    with ProcessPoolExecutor(8) as e: R=[(p,b) for p,b in e.map(one,known.items(),chunksize=4) if b]
    json.dump(R,open(sys.argv[1]+'.json','w'));T=[]
    for p,B in R:
        g=Image.open(P+p+'.jpg').convert('RGB')
        for b in B:
            c=g.crop((b[0]-60,b[1]-60,b[2]+60,b[3]+90));z=min(1,300/c.width,230/c.height);c=c.resize((int(c.width*z),int(c.height*z)));t=Image.new('RGB',(310,256),'white');t.paste(c,(2,20));ImageDraw.Draw(t).text((3,3),f'{p} {b}',fill=(0,0,200));T.append(t)
    for k in range(0,len(T),42):
        S=Image.new('RGB',(6*310,7*256),'white')
        for i,t in enumerate(T[k:k+42]): S.paste(t,(i%6*310,i//6*256))
        S.save(f'{sys.argv[1]}-{k//42+1:02d}.png')
    print(len(known),'pages',len(T),'places')
