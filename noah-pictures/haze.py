import sys,json,numpy as np
from PIL import Image
from scipy import ndimage as nd
def clear(a,t=170):
    dark=a<t;pale=~dark;lab,n=nd.label(pale,np.ones((3,3)));open_=np.unique(lab[a>=250]);far=nd.distance_transform_edt(pale)>1.5;h=np.isin(lab,open_[open_>0])&far&(a<250)
    return h
if __name__=='__main__':
    for b in sys.argv[1:]:
        for o in json.load(open(f'final-{b}.json')):
            if o.get('source'):
                a=np.asarray(Image.open(f"crops/{o['id'].replace(':','-')}-clean.png").convert('L'));h=clear(a);L,n=nd.label(h);s=nd.sum_labels(h,L,range(1,n+1)) if n else [0];print(b,o['id'],o['caption'][:25] if o['caption'] else '',int(h.sum()),int(max(s)))
