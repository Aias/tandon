import numpy as np
from PIL import Image,ImageFilter
from register import ncc
from scipy import ndimage as nd
def ink(a): return 255-np.clip(a*255/np.percentile(a,85),0,255)
def shrink(a,d,s=1.,sharp=.5):
    sx,sy=s if isinstance(s,tuple) else (s,s)
    im=Image.fromarray(np.clip(a,0,255).astype('uint8'));z=(max(6,round(a.shape[1]*sx/d)),max(6,round(a.shape[0]*sy/d)));im=im.filter(ImageFilter.GaussianBlur(d*sharp)) if d>1 else im;return np.asarray(im.resize(z,Image.BICUBIC),float)
def align(crop,box,out,zoom=1):
    x0,y0,x1,y1=box;t=ink(crop)[y0:y1,x0:x1];H,W=out.shape;best=(-1,)
    B=shrink(out,8)
    for s in zoom*np.arange(.7,1.8,.02):
        T=shrink(t,8,s)
        if T.shape[0]<B.shape[0] and T.shape[1]<B.shape[1]: r,i=ncc(T,B);best=max(best,(r,s,i[1]*8,i[0]*8))
    if best[0]<0: return 0,1,1,0,0
    for d,ds,n,m in ((3,.004,6,24),(1,.0008,6,6)):
        _,s,px,py=best;best=(-1,);wx,wy=int(max(0,px-m)),int(max(0,py-m));w=out[wy:wy+int(t.shape[0]*s*1.03)+2*m,wx:wx+int(t.shape[1]*s*1.03)+2*m];B=shrink(w,d)
        for q in s+ds*np.arange(-n,n+1):
            T=shrink(t,d,q)
            if T.shape[0]<=B.shape[0] and T.shape[1]<=B.shape[1]:
                r,i=ncc(T,B);best=max(best,(r,q,wx+i[1]*d,wy+i[0]*d))
        if best[0]<0: return 0,1,1,0,0
    r,s,px,py=best;return round(float(r),3),float(s),float(s),float(px-x0*s),float(py-y0*s)
def refine(crop,out,a):
    r,sx,sy,px,py=a;t0=ink(crop);H,W=t0.shape
    for d,ds,n,m,pad in ((3,.006,8,30,30),(2,.002,5,10,14),(1,.0008,4,6,8)):
        near=warp(out,(r,sx,sy,px,py),(W,H))>65
        if not near.any(): return a
        ys,xs=np.where(near);x0,y0,x1,y1=max(0,xs.min()-pad),max(0,ys.min()-pad),min(W,xs.max()+pad),min(H,ys.max()+pad)
        t=np.where(nd.uniform_filter(near.astype(float),2*pad+1)>1e-6,t0,0)[y0:y1,x0:x1];ox,oy=px+x0*sx,py+y0*sy
        for axis in (0,1,0,1):
            wx,wy=int(max(0,ox-m)),int(max(0,oy-m));w=out[wy:wy+int(t.shape[0]*sy*1.06)+2*m,wx:wx+int(t.shape[1]*sx*1.06)+2*m];B=shrink(w,d);best=(-1,)
            for q in ds*np.arange(-n,n+1):
                s=(sx+q,sy) if axis==0 else (sx,sy+q);T=shrink(t,d,s)
                if T.shape[0]<=B.shape[0] and T.shape[1]<=B.shape[1]:
                    v,k=ncc(T,B);best=max(best,(v,*s,wx+k[1]*d,wy+k[0]*d))
            if best[0]<0: return a
            r,sx,sy,ox,oy=best
        px,py=ox-x0*sx,oy-y0*sy
    return round(float(r),3),float(sx),float(sy),float(px),float(py)
def warp(out,a,size): r,sx,sy,px,py=a;return np.asarray(Image.fromarray(out.astype('float32')).transform(size,Image.AFFINE,(sx,0,px+(sx-1)/2,0,sy,py+(sy-1)/2),Image.BICUBIC,fillcolor=0.))
def flatten(im): a=np.asarray(im.convert('RGBA'),float);return (255-a[...,:3].mean(-1))*a[...,3]/255
