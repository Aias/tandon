import os
BATCH=os.environ.get('BATCH','b3')
import json,numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as nd
from concurrent.futures import ProcessPoolExecutor
P=os.environ['NOAH']+'/.context/glyphs/pages/'
import register
O={}
for f,p in ((f'final-{BATCH}.json','crops/%s-clean.png'),):
    for o in json.load(open(f)):
        if not o.get('empty'): O[o['id']]=(o,p%o['id'].replace(':','-'))
def flat(f):
    im=Image.open(f).convert('RGBA');bg=Image.new('RGBA',im.size,'white');bg.alpha_composite(im);return bg.convert('L')
def find(i):
    o,f=O[i];im=flat(f);g=255-np.asarray(im).astype(float);lab,n=nd.label(g>10,np.ones((3,3)))
    if not n: return i,[]
    k=np.arange(1,n+1);a=nd.sum_labels(np.ones_like(g),lab,k);pk=nd.maximum(g,lab,k);sm=(a<80);c=np.array(nd.center_of_mass(g,lab,k)).astype(int).reshape(-1,2);d=nd.distance_transform_edt(~np.isin(lab,k[~sm]))
    # distance measured to larger pieces only
    out=[]
    pts=c[sm]
    for j in np.where(sm)[0]:
        y,x=c[j];near=(np.hypot(*(pts-c[j]).T)<22).sum()-1;q=d[y,x]
        if near<2 and ((pk[j]<130 and q>4) or (a[j]<16 and q>6)): out.append([int(x),int(y),int(a[j]),int(pk[j])])
    return i,out
def patch(im,x,y,r): 
    b=[int(x-r),int(y-r),int(x+r),int(y+r)];return im.crop(b).convert('L').resize((180,180),Image.LANCZOS)
def tiles(z):
    i,L=z;o,f=O[i];im=flat(f);T=[]
    if o.get('source') or not o.get('rect'): return T
    s98=register.load98(int(o['page98'][6:]));s=Image.open(P+o['page']+'.jpg');q=o.get('found98') or o['rect98'];p=o['rect'];k=(q[2]-q[0])/(p[2]-p[0]);r=o['rect98']
    for x,y,a,pk in L:
        t=Image.new('RGB',(544,180),(200,215,235));w=Image.new('L',(80,80),255);w.paste(im,(40-x,40-y));X,Y=r[0]+x,r[1]+y
        for n,g in enumerate((w.resize((180,180),Image.LANCZOS),patch(s98,X,Y,40),patch(s,p[0]+(X-q[0])/k,p[1]+(Y-q[1])/k,40/k))): t.paste(g,(n*182,0))
        d=ImageDraw.Draw(t)
        for n in (0,1): d.ellipse((n*182+72,72,n*182+108,108),outline=(255,0,0))
        d.text((3,3),f'{i} {x},{y} {pk}',fill=(0,0,220));T.append(t)
    return T
if __name__=='__main__':
    with ProcessPoolExecutor(6) as e:
        R=[z for z in e.map(find,O,chunksize=8) if z[1]];json.dump(R,open(f'{BATCH}/faint.json','w'));T=[t for q in e.map(tiles,R) for t in q]
    print(len(R),len(T))
    for k in range(0,len(T),30):
        S=Image.new('RGB',(3*550,10*184),'white')
        for n,t in enumerate(T[k:k+30]): S.paste(t,(n%3*550,n//3*184))
        S.save(f'{BATCH}/faint-{k//30+1:02d}.png')
