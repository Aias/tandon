# zoom.py out.png id,l,t,r,b[,scale] ... : absolute 1898 px; shows 1898 | other | finished
import sys,importlib.util,json,os
from PIL import Image,ImageOps,ImageDraw
os.environ.setdefault('BATCH','b6')
src=open(os.environ['NOAH']+'/.context/dictionary-audit/pictures-pilot/three.py').read().split('rows=[]')[0]
exec(src)
out=[]
for a in sys.argv[2:]:
    p=a.split(',');i=p[0];box=[int(v) for v in p[1:5]];z=float(p[5]) if len(p)>5 else 4
    r=W[i];ims=[ImageOps.autocontrast(Image.open(G+'copies/pages/'+r['scan']+'.jpg').convert('L').crop(box),1)]
    o=other(r,box)
    if o: ims.append(ImageOps.autocontrast(Image.open(G+'pages/'+r['page']+'.jpg').convert('L').crop(o).resize(ims[0].size,Image.LANCZOS),1))
    c=Image.open(P+'crops/'+i.replace(':','-')+'-clean.png').convert('RGBA');bg=Image.new('RGBA',c.size,'white');bg.alpha_composite(c)
    K=Image.new('L',ims[0].size,200);K.paste(bg.convert('L'),(r['rect'][0]-box[0],r['rect'][1]-box[1]));ims.append(K)
    ims=[x.resize((int(x.width*z),int(x.height*z)),Image.LANCZOS) for x in ims]
    R=Image.new('RGB',(sum(x.width+8 for x in ims),ims[0].height+16),'lightblue');x=0
    for q in ims:R.paste(q.convert('RGB'),(x,16));x+=q.width+8
    ImageDraw.Draw(R).text((2,2),a,fill='blue');out.append(R)
X=1900;L=[[]];w=0
for R in out:
    if L[-1] and w+R.width>X:L.append([]);w=0
    L[-1].append(R);w+=R.width+12
S=Image.new('RGB',(max(sum(r.width+12 for r in l) for l in L),sum(max(r.height for r in l)+8 for l in L)),'white');y=0
for l in L:
    x=0
    for r in l:S.paste(r,(x,y));x+=r.width+12
    y+=max(r.height for r in l)+8
S.save(sys.argv[1]);print(S.size)
