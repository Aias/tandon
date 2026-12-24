import json,sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image,ImageFilter
import find
from scipy import ndimage as nd
O=find.O;C=find.R+'.context/glyphs/copies/pages/'
def printed(page): return int(page[4:])+(-105 if page[1]=='1' else 953)
def load98(leaf):
    a=np.asarray(Image.open(f'{C}1898-n{leaf}.jpg').convert('L')).copy();dark=nd.uniform_filter1d((a<95).astype(float),201,axis=0)>.7
    lab,n=nd.label(dark);edge=np.unique(np.concatenate([lab[:,0],lab[:,-1],lab[0],lab[-1]]));a[nd.binary_dilation(np.isin(lab,edge[edge>0]),np.ones((9,9)))]=225
    return Image.fromarray(a)
def ncc(t,b):
    t=t-t.mean();H,W=b.shape;h,w=t.shape;S=(H+h,W+w)
    F=np.fft.rfft2(b,S);n=np.fft.irfft2(F*np.conj(np.fft.rfft2(t,S)),S)[:H-h+1,:W-w+1]
    c=np.pad(b,((1,0),(1,0))).cumsum(0).cumsum(1);q=np.pad(b*b,((1,0),(1,0))).cumsum(0).cumsum(1)
    box=lambda z:z[h:,w:]-z[:-h,w:]-z[h:,:-w]+z[:-h,:-w]
    v=box(q)-box(c)**2/(h*w);r=n/np.sqrt(np.maximum(v,1e-6)*(t*t).sum());i=np.unravel_index(r.argmax(),r.shape);return float(r[i]),i
def small(a,d,s=1): 
    im=Image.fromarray(a.astype('uint8')).filter(ImageFilter.GaussianBlur(d*.6));return np.asarray(im.resize((max(8,round(a.shape[1]*s/d)),max(8,round(a.shape[0]*s/d))),Image.BICUBIC),float)
def register(p):
    page,figs=p['page'],p['figures'];leaf=printed(page)+117
    a=find.flat(Image.open(f'{find.R}.context/glyphs/pages/{page}.jpg').convert('L'));g=load98(leaf);b=find.flat(g);B6=255-small(b,6)
    base=g.width/a.shape[1];out=[]
    for o,m in [(o,m) for o in figs for m in (70,8)]:
        if m==8 and out[-1]['match']>.85: continue
        if m==8: out.pop()
        x0,y0,x1,y1=o['rect'];t=a[max(0,y0-m):y1+m,max(0,x0-m):x1+m];best=(0,)
        for s in np.arange(.94,1.07,.01)*base:
            T=255-small(t,6,s)
            if T.shape[0]<B6.shape[0] and T.shape[1]<B6.shape[1]: r,i=ncc(T,B6);best=max(best,(r,s,i[0]*6,i[1]*6))
        _,s,py,px=best;fine=(0,)
        wy,wx=max(0,py-30),max(0,px-30);win=b[wy:wy+int(t.shape[0]*s)+75,wx:wx+int(t.shape[1]*s)+75];W2=255-small(win,2)
        for q in np.arange(-.008,.0081,.002)*s+s:
            T=255-small(t,2,q)
            if T.shape[0]<=W2.shape[0] and T.shape[1]<=W2.shape[1]: r,i=ncc(T,W2);fine=max(fine,(r,q,wy+i[0]*2,wx+i[1]*2))
        r,q,oy,ox=fine;f=lambda x,y:(round((x-max(0,x0-m))*q+ox),round((y-max(0,y0-m))*q+oy))
        e=lambda z:[*f(z[0],z[1]),*f(z[2],z[3])]
        n=dict(o,page98=f'1898-n{leaf}',scale=round(float(q),4),match=round(r,3),rect98=e(o['rect']));out.append(n)
    return dict(p,figures=out)
if __name__=='__main__':
    R=json.load(open(O+sys.argv[1]))
    with ProcessPoolExecutor(5) as ex: R=list(ex.map(register,[p for p in R if p['figures']]))
    json.dump(R,open(O+sys.argv[2],'w'),ensure_ascii=False)
    for p in R:
        for i,o in enumerate(p['figures']): print(p['page'],i,o['page98'],o['match'],o['scale'],o['rect98'],(o.get('caption') or '-')[:30])
