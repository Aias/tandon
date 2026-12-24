import json,sys
from PIL import Image
b,i,n=sys.argv[1],sys.argv[2],int(sys.argv[3])
p=f"crops/{i.replace(':','-')}-clean.png";im=Image.open(p);im.crop((0,n,im.width,im.height)).save(p)
R=json.load(open(f'{b}/redo.json'));R[i]['rect'][1]+=n
for x in R[i]['boxes']: x[1]=max(x[1],R[i]['rect'][1])
json.dump(R,open(f'{b}/redo.json','w'))
F=json.load(open(f'final-{b}.json'));W=[json.loads(l) for l in open(f'{b}/work.jsonl')]
for o in F:
    if o['id']==i: o['rect98'][1]+=n
for r in W:
    if r['id']==i: r['rect'][1]+=n;print(r['rect'],im.size)
json.dump(F,open(f'final-{b}.json','w'),ensure_ascii=False);open(f'{b}/work.jsonl','w').writelines(json.dumps(r,ensure_ascii=False)+'\n' for r in W)
