import numpy as np
from PIL import Image,ImageFilter
def binary_dilation(a,iterations=1):
    m=Image.fromarray((a*255).astype('uint8'))
    return np.asarray(m.filter(ImageFilter.MaxFilter(2*iterations+1)))>0
def label(a,s=None):
    L=np.zeros(a.shape,int);pts=set(map(tuple,np.argwhere(a)));n=0
    while pts:
        p=pts.pop();n+=1;st=[p];L[p]=n
        while st:
            y,x=st.pop()
            for dy in(-1,0,1):
                for dx in(-1,0,1):
                    q=(y+dy,x+dx)
                    if q in pts:pts.discard(q);L[q]=n;st.append(q)
    return L,n
def find_objects(L):
    ys,xs=np.nonzero(L);v=L[ys,xs];n=L.max();a=[np.full(n+1,10**9),np.zeros(n+1,int),np.full(n+1,10**9),np.zeros(n+1,int)]
    np.minimum.at(a[0],v,ys);np.maximum.at(a[1],v,ys);np.minimum.at(a[2],v,xs);np.maximum.at(a[3],v,xs)
    return [(slice(a[0][i],a[1][i]+1),slice(a[2][i],a[3][i]+1)) for i in range(1,n+1)]
def sum(a,L,r):
    c=np.bincount(L.ravel(),minlength=len(r)+1);return [int(c[i]) for i in r]
