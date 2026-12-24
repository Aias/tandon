import json,sys,copy,numpy as np
from PIL import Image
B=sys.argv[1];S=json.load(open(f'{B}/split.json'));F=json.load(open(f'final-{B}.json'));W=[json.loads(l) for l in open(f'{B}/work.jsonl')]
def cut(rect,x0,y0,x1,y1): return [rect[0]+x0,rect[1]+y0,rect[0]+x1,rect[1]+y1]
for i,halves in S.items():
    im=Image.open(f"crops/{i.replace(':','-')}-clean.png");e=(np.asarray(im.convert('L'))<245).any(0);w=im.width;g=[];s=None
    for x in range(w+1):
        if x<w and not e[x]: s=x if s is None else s
        elif s is not None: g.append((x-s,s,x));s=None
    _,a,b=max(z for z in g if w*.3<(z[1]+z[2])/2<w*.7);P=[(0,min(w,a+6)),(max(0,b-6),w)];o=next(o for o in F if o['id']==i);r=next(r for r in W if r['id']==i);print(i,w,(a,b));F.remove(o);W.remove(r)
    for (x0,x1),h,c in zip(P,halves,'ab'):
        n=i+c;z=np.where((np.asarray(im.convert('L'))[:,x0:x1]<245).any(1))[0];y0,y1=max(0,int(z[0])-6),min(im.height,int(z[-1])+7);im.crop((x0,y0,x1,y1)).save(f"crops/{n.replace(':','-')}-clean.png");q=copy.deepcopy(o);q.update(id=n,rect98=cut(o['rect98'],x0,y0,x1,y1),caption=h['caption']);t=copy.deepcopy(r);t.update(id=n,rect=cut(r['rect'],x0,y0,x1,y1),caption=h['caption'],owner=h['owner'],name=h['name'])
        for z in (q,t):
            if z.get('source'): z['source']['rect']=cut(z['source']['rect'],x0,y0,x1,y1)
        F.append(q);W.append(t)
json.dump(F,open(f'final-{B}.json','w'),ensure_ascii=False);open(f'{B}/work.jsonl','w').writelines(json.dumps(r,ensure_ascii=False)+'\n' for r in W)
