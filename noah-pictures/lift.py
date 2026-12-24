# lift.py batch id l,t,r,b [window] : cuts the rect from the 1898 page with paper and ink levels measured around each point, for faded areas
import sys,os,json,numpy as np
from PIL import Image
from scipy import ndimage as nd
b,i,box=sys.argv[1:4];l,t,r,d=map(int,box.split(','));R=int(sys.argv[4]) if len(sys.argv)>4 else 40
F=json.load(open(f'final-{b}.json'));o=next(o for o in F if o['id']==i);w=[json.loads(x) for x in open(f'{b}/work.jsonl')];q=next(x for x in w if x['id']==i)
g=np.asarray(Image.open(f"{os.environ['NOAH']}/.context/glyphs/copies/pages/{q['scan']}.jpg").convert('L')).astype(float);P=2*R;a=g[max(0,t-P):d+P,max(0,l-P):r+P];y0,x0=t-max(0,t-P),l-max(0,l-P)
s=a[::2,::2];paper=nd.gaussian_filter(nd.percentile_filter(s,85,size=R//2),R/4);ink=nd.gaussian_filter(nd.percentile_filter(s,3,size=R),R/3)
up=lambda m:np.asarray(Image.fromarray(m.astype(np.float32)).resize((a.shape[1],a.shape[0]),Image.BILINEAR))
paper,ink=up(paper),up(ink);span=np.maximum(paper-ink,45);v=np.clip((a-ink-.12*span)/(.68*span),0,1)
im=Image.fromarray((v*255).astype(np.uint8)[y0:y0+d-t,x0:x0+r-l]);
if os.environ.get('TRIAL'): im.save(f"trial/{i.replace(':','-')}.png");sys.exit()
im.save(f"crops/{i.replace(':','-')}-clean.png");o['rect98']=[l,t,r,d];o.pop('source',None);q.pop('source',None);q['rect']=[l,t,r,d]
json.dump(F,open(f'final-{b}.json','w'),ensure_ascii=False);open(f'{b}/work.jsonl','w').writelines(json.dumps(x,ensure_ascii=False)+'\n' for x in w)
