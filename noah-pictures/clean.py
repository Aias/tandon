import json,sys,os
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from scipy import ndimage as nd
import find
O=find.O
def levels(f,ink,soft): return float(np.percentile(f[ink],8 if soft else 4)),(232. if soft else 222.)
def clean(f,k,rect,soft,matte=None,erase=()):
    full=f<165;_,rule=find.column_rules(full,k);lo,hi=levels(f,full&~rule,soft)
    x0,y0,x1,y1=rect;v=f[y0:y1,x0:x1].copy()
    if matte:
        m=np.asarray(Image.open(O+'matte/'+matte).convert('L').resize((x1-x0,y1-y0),Image.BILINEAR))>90
        v[~(m if soft else nd.binary_erosion(m,np.ones((3,3)),border_value=1))]=255
    for b in erase: v[max(0,b[1]-y0):max(0,b[3]-y0),max(0,b[0]-x0):max(0,b[2]-x0)]=255
    c=np.clip((v-lo)/(hi-lo),0,1);dark,n=nd.label(c<.97,np.ones((3,3)))
    if n:
        a=nd.sum_labels(1-c,dark,range(1,n+1));c[np.concatenate([[False],a<3*k*k])[dark]]=1
        r=int(12*k);near,n=nd.label(nd.uniform_filter((c<.97).astype(float),2*r+1)>1e-6);a=nd.sum_labels(1-c,near,range(1,n+1));c[np.concatenate([[False],a<30*k*k])[near]]=1
    return Image.fromarray((np.round(c*15)*17).astype('uint8'))
def even(g,f,rect):
    x0,y0,x1,y1=rect;a=np.asarray(g.resize((g.width//4,g.height//4),Image.BILINEAR).filter(ImageFilter.MaxFilter(9)),float)
    X0,Y0,X1,Y1=max(0,x0//4-15),max(0,y0//4-15),min(a.shape[1],x1//4+15),min(a.shape[0],y1//4+15);w=a[Y0:Y1,X0:X1]
    yy,xx=np.mgrid[-1:1:w.shape[0]*1j,-1:1:w.shape[1]*1j];M=np.stack([np.ones(w.size),xx.ravel(),yy.ravel()],1);z=w.ravel();keep=z>np.percentile(z,40)
    for _ in range(12):
        q=np.linalg.lstsq(M[keep],z[keep],rcond=None)[0];keep=z>M@q-5
    s=np.asarray(Image.fromarray((M@q).reshape(w.shape).astype('float32')).resize(((X1-X0)*4,(Y1-Y0)*4),Image.BILINEAR));f=f.copy()
    f[y0:y1,x0:x1]=np.clip(np.asarray(g,float)[y0:y1,x0:x1]*255/s[y0-Y0*4:y1-Y0*4,x0-X0*4:x1-X0*4],0,255);return f
def cut(job):
    import register
    page,figs=job;b=register.load98(register.printed(page)+117);fb=find.flat(b);k=b.width/2399
    return [(o,b.crop(o['rect98']),clean(even(b,fb,o['rect98']),k,o['rect98'],False,None if o.get('fixed') else o['matte'],o.get('erase98',()))) for o in figs]
def save(im,path):
    p=im.point([15-round(v/17) for v in range(256)]).convert('P');p.putpalette([0]*48);p.save(path,bits=4,optimize=True,transparency=bytes(a*17 for a in range(16)))
def sheet(cells,path,width=1900):
    d=[];x=y=h=0
    for name,a,b in cells:
        w=a.width+b.width+24;t=max(a.height,b.height)+20
        if x and x+w>width: x=0;y+=h;h=0
        d.append((x,y,name,a,b));x+=w;h=max(h,t)
    S=Image.new('RGB',(width,y+h),(200,215,235));q=ImageDraw.Draw(S)
    for x,y,name,a,b in d: q.text((x+2,y+2),name,fill=(180,0,0));S.paste(a.convert('RGB'),(x,y+16));S.paste(b.convert('RGB'),(x+a.width+6,y+16))
    S.save(path);print(path,S.size)
if __name__=='__main__':
    R=json.load(open(O+'reg.json'));F=json.load(open(O+'fixes.json'));jobs=[]
    for p in R:
        figs=[dict(o,id=f"{p['page']}:{i}",**({'fixed':True} if f"{p['page']}:{i}" in F else {}),) | F.get(f"{p['page']}:{i}",{}) for i,o in enumerate(p['figures']) if p['page'] not in ('v2-n69','v1-n861')]
        if figs: jobs.append((p['page'],figs))
    with ProcessPoolExecutor(4) as ex: res=[x for r in ex.map(cut,jobs) for x in r]
    os.makedirs(O+'crops',exist_ok=True)
    for o,a,b in res: a.save(O+'crops/'+o['id'].replace(':','-')+'-scan.png');b.save(O+'crops/'+o['id'].replace(':','-')+'-clean.png')
    json.dump([o for o,_,_ in res],open(O+'final.json','w'),ensure_ascii=False,indent=1)
    if len(sys.argv)>1: sheet([(o['id'],a,b) for o,a,b in res if sys.argv[1]=='all' or o.get('fixed')],O+'auto/f0.png')
