# BATCH=b6 three.py out.png id... : 1898 crop | other printing | finished check picture
import json,os,sys
from PIL import Image,ImageDraw,ImageOps
P=os.environ['NOAH']+'/.context/dictionary-audit/pictures-pilot/'
G=os.environ['NOAH']+'/.context/glyphs/'
B=os.environ['BATCH'];W={}
for l in open(P+B+'/work.jsonl'):
    r=json.loads(l);W[r['id']]=r
reg={}
for p in json.load(open(P+'reg-'+B+'.json')):
    reg[p['page']]=[f for f in p['figures'] if f.get('rect98')]
def other(r,box):
    fs=reg.get(r['page'],[])
    cx=(box[0]+box[2])/2;cy=(box[1]+box[3])/2
    if not fs:return None
    f=min(fs,key=lambda f:abs((f['rect98'][0]+f['rect98'][2])/2-cx)+abs((f['rect98'][1]+f['rect98'][3])/2-cy))
    a,b=f['rect'],f['rect98'];s=f['scale']
    ox=(a[0]+a[2])/2-(b[0]+b[2])/2/s;oy=(a[1]+a[3])/2-(b[1]+b[3])/2/s
    return [round(v) for v in(box[0]/s+ox,box[1]/s+oy,box[2]/s+ox,box[3]/s+oy)]
def fin(r,box,a98):
    import numpy as np
    from PIL import ImageFilter
    l,t,ri,b=r['rect'];c=Image.open(P+'crops/'+r['id'].replace(':','-')+'-clean.png').convert('RGBA');bg=Image.new('RGBA',c.size,'white');bg.alpha_composite(c);c=bg.convert('L')
    K=Image.new('L',a98.size,255);K.paste(c,(l-box[0],t-box[1]))
    A=np.asarray(a98).astype(int);B=np.asarray(a98.filter(ImageFilter.GaussianBlur(2)).filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(8))).astype(int)
    ink=(B-A)>38
    near=np.asarray(K.filter(ImageFilter.MinFilter(5)))<215
    miss=ink&~near
    o=np.stack([np.asarray(K)]*3,-1).copy();o[miss]=[255,0,0]
    k2=np.asarray(K)<150;far=~(np.asarray(a98.filter(ImageFilter.MinFilter(5)))<(B-30));o[k2&far]=[0,0,255]
    return Image.fromarray(o)
rows=[]
MT=float(os.environ.get('Z','1.0'))
ML=60
for i in sys.argv[2:]:
    r=W[i];l,t,ri,b=r['rect'];box=[l-ML,t-50,ri+ML,b+(170 if len(r['caption'])>50 else 90)]
    im=Image.open(G+'copies/pages/'+r['scan']+'.jpg').convert('L')
    a=im.crop(box);a=ImageOps.autocontrast(a,1)
    o=other(r,box)
    parts=[a]
    if o:
        c=Image.open(G+'pages/'+r['page']+'.jpg').convert('L').crop(o).resize(a.size,Image.LANCZOS);parts.append(ImageOps.autocontrast(c,1))
    k=fin(r,box,im.crop(box));parts.append(k)
    if os.environ.get('ONLY'):parts=[k]
    w=sum(p.width+8 for p in parts);h=max(p.height for p in parts)+18
    R=Image.new('RGB',(w,h),'lightblue');x=0
    for p in parts:R.paste(p.convert('RGB'),(x,18));x+=p.width+8
    ImageDraw.Draw(R).text((2,2),f"{i} {box}",fill='blue')
    R=R.resize((int(R.width*MT),int(R.height*MT)),Image.LANCZOS)
    rows.append(R)
# pack
X=int(os.environ.get('W','2700'));lines=[];cur=[];cw=0
for R in rows:
    if cur and cw+R.width>X:lines.append(cur);cur=[];cw=0
    cur.append(R);cw+=R.width+10
if cur:lines.append(cur)
H=sum(max(r.height for r in L)+8 for L in lines);WW=max(sum(r.width+10 for r in L) for L in lines)
S=Image.new('RGB',(WW,H),'white');y=0
for L in lines:
    x=0
    for r in L:S.paste(r,(x,y));x+=r.width+10
    y+=max(r.height for r in L)+8
S.save(sys.argv[1]);print(S.size)
