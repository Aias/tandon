import numpy as np
from PIL import Image
from scipy import ndimage as nd
import find
from clean import even,levels
K=np.ones((3,3))
def twin(o,rect,view):
    q=o.get('found98') or o['rect98'];p=o['rect'];s=(q[2]-q[0])/(p[2]-p[0]);X0,Y0,X1,Y1=rect;P=24;H,W=Y1-Y0,X1-X0
    f=Image.fromarray(find.flat(Image.open(f"{find.R}.context/glyphs/pages/{o['page']}.jpg").convert('L')).astype('float32'))
    A=255-np.clip(np.asarray(f.transform((W+2*P,H+2*P),Image.AFFINE,(1/s,0,p[0]+(X0-P-q[0])/s,0,1/s,p[1]+(Y0-P-q[1])/s),Image.BICUBIC,fillcolor=255.)),0,255)
    G=nd.gaussian_filter(A,1.2);T=nd.gaussian_filter(255-np.clip(view,0,255),1.2);best={};S=48
    for y in range(0,H,S):
        for x in range(0,W,S):
            a,b,c,d=max(0,y-30),min(H,y+S+30),max(0,x-30),min(W,x+S+30);t=T[a:b,c:d]
            if t.std()<8: continue
            fit=lambda ys,xs:max((np.corrcoef(t.ravel(),G[a+P+v:b+P+v,c+P+u:d+P+u].ravel())[0,1],v,u) for v in ys for u in xs)
            r=fit(range(-12,13,2),range(-12,13,2));best[y,x]=fit(range(r[1]-1,r[1]+2),range(r[2]-1,r[2]+2))
    out=np.zeros((H,W));ok=np.zeros((H,W),bool)
    for (y,x),(r,v,u) in best.items():
        if r>.6: h,w=out[y:y+S,x:x+S].shape;out[y:y+S,x:x+S]=A[P+y+v:P+y+v+h,P+x+u:P+x+u+w];ok[y:y+S,x:x+S]=True
    out=nd.gaussian_filter(out,.8)
    def seen(y,x,own):
        if not ok[y,x]: return None
        w=out[max(0,y-3):y+4,max(0,x-3):x+4];v=float(w.max()-np.percentile(out[max(0,y-9):y+10,max(0,x-9):x+10],25))
        if not own: return v
        a,b=np.unravel_index(w.argmax(),w.shape);a,b=a+max(0,y-3),b+max(0,x-3);ring=sorted(out[min(H-1,max(0,a+p)),min(W-1,max(0,b+q))] for p,q in ((-5,0),(5,0),(0,-5),(0,5),(-4,-4),(4,4),(-4,4),(4,-4)));return v if out[a,b]-ring[-2]>12 else 0.
    return seen
def beside(rule,y0,y1):
    lab,_=nd.label(rule,K);return np.isin(lab,[i+1 for i,s in enumerate(nd.find_objects(lab)) if s[0].start<y0-40 or s[0].stop>y1+40])
def parts(D):
    lab,n=nd.label(D>.03,K);i=np.arange(1,n+1)
    if not n: return lab,i,*[np.zeros(0)]*2,np.zeros((0,2),int),np.zeros(0)
    s=nd.find_objects(lab);return lab,i,nd.sum_labels(D,lab,i),nd.maximum(D,lab,i),np.array(nd.center_of_mass(D,lab,i)).astype(int).reshape(-1,2),np.array([max(q[0].stop-q[0].start,q[1].stop-q[1].start) for q in s])
def crowd(shape,at,k):
    d=np.zeros(shape)
    for y,x in at: d[y,x]+=1
    w=int(31*k)|1;return nd.uniform_filter(d,w)*w*w
def render(b,fb,k,rule,rect,cut,m,o,spare=()):
    X0,Y0,X1,Y1=rect;e=even(b,fb,rect);lo,hi=levels(e,(e<165)&~rule,False);raw=1-np.clip((e[Y0:Y1,X0:X1]-lo)/(hi-lo),0,1);m=m.copy();rule=beside(rule,Y0,Y1);free=np.zeros_like(m)
    for a in spare: free[max(0,a[1]-Y0-1):max(0,a[3]-Y0+1),max(0,a[0]-X0-1):max(0,a[2]-X0+1)]=True
    free&=m;look=[None]
    def seen(y,x,own=False):
        if not o.get('rect') or o.get('recovered'): return None
        look[0]=look[0] or twin(o,rect,e[Y0:Y1,X0:X1]);return look[0](y,x,own)
    m&=~rule[Y0:Y1,X0:X1]|free;close=nd.distance_transform_edt(~(raw*(cut&m)>.3))<8*k if (raw*(cut&m)>.3).any() else np.ones_like(m);away=raw*~m;lab,i,a,pk,at,size=parts(away);body=nd.binary_dilation(raw*m>.3,K);added=np.zeros_like(m)
    big=np.isin(lab,i[(a>15*k*k)|(size>12*k)]);clear=nd.distance_transform_edt(~big)>8*k if big.any() else np.ones_like(m);R=int(22*k)
    for j in np.where((a>=.8*k*k)&(a<=15*k*k)&(size<=12*k)&(pk>=.3))[0]:
        y,x=at[j]
        if not clear[y,x] or rule[Y0+y,X0+x]: continue
        q=[body[max(0,y-R):y,max(0,x-R):x],body[max(0,y-R):y,x:x+R],body[y:y+R,max(0,x-R):x],body[y:y+R,x:x+R]]
        if close[y,x] and sum(z.any() for z in q)>=4 and (seen(y,x) or 0)>30: added|=lab==i[j]
    m|=added;D=raw*m;lab,i,a,pk,at,size=parts(D);small=a<3*k*k;held=np.array([free[y,x] for y,x in at],bool) if len(at) else small;dots=(a<15*k*k)&(pk>=.15);near=crowd(D.shape,at[dots],k) if len(at) else D;firm=nd.distance_transform_edt(~np.isin(lab,i[~small])) if len(at) else D;gap=lambda y,x:firm[y,x];drop=[];lone=0;own=nd.maximum(cut&(D>.03),lab,i) if len(at) else []
    for j in np.where(~small&~held)[0]:
        if not own[j] and a[j]<60*k*k and near[at[j][0],at[j][1]]-(a[j]<15*k*k)<2 and not (close[at[j][0],at[j][1]] and (seen(*at[j]) or 0)>30): drop.append(i[j])
    for j in np.where(small&~held)[0]:
        y,x=at[j]
        if pk[j]<.15: drop.append(i[j]);continue
        if near[y,x]-1>=1.5: continue
        far=gap(y,x);v=seen(y,x,far>4*k)
        if far>8*k or (pk[j]<(.5 if far>4*k else .3) if v is None else v<(30 if far>4*k else 15)): drop.append(i[j]);lone+=int(pk[j]>.3)
    D[np.isin(lab,drop)]=0;R=int(12*k);g,n=nd.label(nd.uniform_filter((D>.03).astype(float),2*R+1)>1e-6)
    if n: s=nd.sum_labels(D,g,range(1,n+1));D[np.concatenate([[False],s<30*k*k])[g]&~free]=0
    lab,n=nd.label(D>.3,K);at=nd.find_objects(lab)
    for q in o.get('specks') or ():
        u,v,w,h=max(0,q[0]-X0),max(0,q[1]-Y0),q[2]-X0,q[3]-Y0;keep=np.isin(lab,[i+1 for i,s in enumerate(at) if s[0].start<v or s[1].start<u or s[0].stop>h or s[1].stop>w]);z=np.zeros_like(keep);z[v:h,u:w]=True;D[z&~nd.binary_dilation(keep,K)]=0
    im=Image.fromarray((np.round((1-D)*15)*17).astype('uint8'));return im,m,raw,int(added.sum()),lone
def fine_loss(im,raw,m):
    q=(raw>.15)&~nd.binary_dilation(np.asarray(im)<250,K)&m;return int(q.sum())
