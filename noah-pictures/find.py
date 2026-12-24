import json,sys,re,os,difflib
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from scipy import ndimage as nd
from captions import captions
R=os.environ['NOAH']+'/';O=R+'.context/dictionary-audit/pictures-pilot/'
WORDS=R+'.context/dictionary-audit/exhaustive/sample-reading-%s/words/%s.json'
def load(page):
    p=WORDS%(page[:2],page)
    if os.path.exists(p): return json.load(open(p))
    h=open(f'{R}.context/glyphs/pages/{page[:2]}-leaf{page[4:]}.hocr',encoding='utf8').read()
    return [dict(zip(('x0','y0','x1','y1'),map(int,m[1].split())),token=re.sub('<[^>]+>','',m[2]).strip()) for m in re.finditer(r'ocrx_word"[^>]*bbox ([\d ]+);[^>]*>(.*?)</span>',h,re.S)]
def flat(g):
    small=g.resize((g.width//4,g.height//4),Image.BILINEAR)
    paper=small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(8)).resize(g.size,Image.BILINEAR)
    return np.clip(np.asarray(g,float)*255/np.maximum(np.asarray(paper,float),1),0,255)
def gap(a,b): return max(b[0]-a[2],a[0]-b[2],0),max(b[1]-a[3],a[1]-b[3],0)
def join(a,b): return [min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3])]
def inside(a,b):
    w=min(a[2],b[2])-max(a[0],b[0]);h=min(a[3],b[3])-max(a[1],b[1])
    return max(w,0)*max(h,0)/max(1,(a[2]-a[0])*(a[3]-a[1]))
def norm(s): return re.sub(r'[^a-z]','',s.lower())
def column_rules(ink,k):
    H,W=ink.shape;L=int(50*k)|1
    e=nd.binary_dilation(nd.binary_erosion(ink,np.ones((L,1))),np.ones((L,1)))
    p=nd.maximum_filter1d(nd.uniform_filter1d(e.sum(0).astype(float),9),5);best=max(((min(p[a],p[a+d])+.2*(p[a]+p[a+d]),a,a+d) for a in range(int(700*k),int(960*k)) for d in range(int(670*k),int(735*k))),default=None)
    lines=np.zeros((2,H),int);mask=np.zeros_like(ink);step=int(150*k)
    for n,x in enumerate(best[1:]):
        for y in range(0,H,step):
            y0,y1=max(0,y-step),min(H,y+2*step);b=nd.uniform_filter1d(e[y0:y1,max(0,x-26):x+27].sum(0).astype(float),5);c=int(b.argmax())+max(0,x-26) if b.max()>40*k else x
            lines[n,y:y+step]=c;h=slice(y,min(H,y+step));mask[h,max(0,c-7):c+8]=e[h,max(0,c-7):c+8]
    return lines,nd.binary_dilation(mask,np.ones((3,3)))
def find(page):
    g=Image.open(f'{R}.context/glyphs/pages/{page}.jpg').convert('L');k=g.width/2399
    f=flat(g);ink=f<165;lines,rule=column_rules(ink,k);ink&=~rule
    words=[w for w in load(page) if w['x1']>w['x0'] and w['y1']>w['y0']]
    lab,n=nd.label(ink,np.ones((3,3)));sl=nd.find_objects(lab);area=nd.sum_labels(ink,lab,range(1,n+1))
    comps=[[s[1].start,s[0].start,s[1].stop,s[0].stop,int(a),i+1] for i,(s,a) in enumerate(zip(sl,area)) if a>5]
    W,H=g.size;rules=[]
    big=[]
    for c in comps:
        w,h=c[2]-c[0],c[3]-c[1]
        if w<26*k and h>150*k and h/w>12 or h<14*k and w>250*k: rules.append(c);continue
        if c[0]<8 or c[2]>W-8 or c[1]<8 or c[3]>H-8: continue
        if h>58*k or (w>130*k and h>20*k): big.append(c)
    body_top=min((w['y0'] for w in words if len(w['token'])>2),default=0)+45*k
    big=[c for c in big if c[3]>body_top]
    bigink=np.isin(lab,[c[5] for c in big]);text=[]
    for w in words:
        b=[w['x0'],w['y0'],w['x1'],w['y1']]
        n=ink[b[1]:b[3],b[0]:b[2]].sum()
        if (b[3]-b[1])>60*k or bigink[b[1]:b[3],b[0]:b[2]].sum()>.25*n: continue
        near=[o for o in words if o is not w and min(o['y1'],b[3])-max(o['y0'],b[1])>.5*min(o['y1']-o['y0'],b[3]-b[1]) and -4<=max(o['x0']-b[2],b[0]-o['x1'])<42*k and len(re.sub(r'\W','',o['token']))>1]
        if near and len(re.sub(r'\W','',w['token']))>1 or len(norm(w['token']))>2: text.append(b+[w['token']])
    keep=ink.copy()
    for b in text: keep[max(0,b[1]-3):b[3]+3,max(0,b[0]-3):b[2]+3]=False
    for c in rules: keep[lab==c[5]]=False
    for c in big: keep[lab==c[5]]=True
    left=[c for c in comps if c not in rules and keep[c[1]:c[3],c[0]:c[2]].sum()>0 and (c in big or keep[c[1]:c[3],c[0]:c[2]].mean()>0 and (keep&(lab==c[5]))[c[1]:c[3],c[0]:c[2]].sum()>.6*c[4])]
    def col(r):
        x=lines[:,min(H-1,(r[1]+r[3])//2)];return int(((r[0]+r[2])/2>x).sum())
    def spans(r): return any(r[0]<x-20*k and r[2]>x+20*k for x in lines[:,min(H-1,(r[1]+r[3])//2)])
    def crosses(a,b): return col(a)!=col(b) and not spans(a) and not spans(b) and rule[max(a[1],b[1]):max(min(a[3],b[3]),max(a[1],b[1])+1)].any()
    comps_by={c[5]:c for c in comps};regs=[c[:4] for c in big];rest=[c for c in left if c not in big]
    letters=np.zeros_like(ink)
    for c in rest:
        if 9*k<c[3]-c[1]<48*k and c[2]-c[0]<70*k: letters[c[1]:c[3],c[0]:c[2]]=True
    row,_=nd.label(nd.binary_closing(np.pad(letters,((0,0),(20,20))),np.ones((1,int(17*k)|1)))[:,20:-20]);lines_=[]
    for s in nd.find_objects(row):
        b=[s[1].start,s[0].start,s[1].stop,s[0].stop]
        if b[2]-b[0]>75*k and b[3]-b[1]<60*k and sum(inside(c,b)>.8 for c in rest)>2: lines_.append(b)
    rest=[c for c in rest if not any(inside(c,b)>.8 for b in lines_)];text+=[b+['?'] for b in lines_]
    def merge(regs):
        changed=True
        while changed:
            changed=False
            for i in range(len(regs)):
                for j in range(i+1,len(regs)):
                    gx,gy=gap(regs[i],regs[j])
                    if (gx<22*k and gy<22*k or gx+gy<45*k and min(gx,gy)==0 or gx<75*k and gy==0 and min(regs[i][3],regs[j][3])-max(regs[i][1],regs[j][1])>.6*min(regs[i][3]-regs[i][1],regs[j][3]-regs[j][1])) and not crosses(regs[i],regs[j]):
                        m=join(regs[i],regs[j]);a,b=regs[i],regs[j]
                        strip=[max(a[0],b[0]),min(a[3],b[3]),min(a[2],b[2]),max(a[1],b[1])] if gy>=gx else [min(a[2],b[2]),max(a[1],b[1]),max(a[0],b[0]),min(a[3],b[3])]
                        if any(min(t[2],strip[2])-max(t[0],strip[0])>5 and min(t[3],strip[3])-max(t[1],strip[1])>5 for t in text): continue
                        regs[i]=m;del regs[j];changed=True;break
                if changed: break
        return regs
    regs=merge(regs);changed=True
    while changed:
        changed=False
        for c in rest[:]:
            for i,r in enumerate(regs):
                gx,gy=gap(r,c)
                if gx<16*k and gy<16*k and not crosses(r,c):
                    m=join(r,c)
                    if m!=r and any(inside(t,m)>.5 and inside(t,r)<.3 for t in text): continue
                    regs[i]=m;rest.remove(c);changed=True;break
        regs=merge(regs)
    regs=[r for r in regs if (r[2]-r[0])>45*k and (r[3]-r[1])>45*k and (r[2]-r[0])*(r[3]-r[1])>5500*k*k]
    out=[]
    for r in sorted(regs,key=lambda r:(r[0]//(700*k),r[1])):
        x0,y0,x1,y1=max(0,int(r[0])-7),max(0,int(r[1])-7),min(W,int(r[2])+7),min(H,int(r[3])+7);sub=lab[y0:y1,x0:x1];big_=bigink[y0:y1,x0:x1]
        local=[c for c in comps if c[0]<x1+60*k and c[2]>x0-60*k and c[1]<y1 and c[3]>y0]
        bars=[c for c in local if c[3]-c[1]<8*k and 14*k<c[2]-c[0]<60*k]
        def stacked(c): return any(b[0]-6<(c[0]+c[2])/2<b[2]+6 and (0<=b[1]-c[3]<14*k or 0<=c[1]-b[3]<14*k) for b in bars) or c in bars
        pool=[t for t in text if t[1]<y1 and t[3]>y0 and t[0]<x1+60*k and t[2]>x0-60*k]+[c[:4]+['.'] for c in local if 3*k<c[3]-c[1]<46*k and c[2]-c[0]<60*k and c not in big and not stacked(c)]
        true=[t for t in pool if t[4]!='.' and inside(t,r)<.5];reach=true[:];pool=[t for t in pool if t not in true]
        while reach:
            x=reach.pop();new=[t for t in pool if min(t[3],x[3]+4)-max(t[1],x[1]-4)>.7*(t[3]-t[1]) and max(t[0]-x[2],x[0]-t[2])<(26 if t[4]=='.' else 42)*k and t[3]-t[1]<1.7*max(x[3]-x[1],24*k)]
            new=[t for t in new if not big_[max(0,int(min(t[3],x[3]))-y0-8):max(0,int(min(t[3],x[3]))-y0),max(0,int(min(t[2],x[2]))-x0):max(0,int(max(t[0],x[0]))-x0)].any()]
            true+=new;reach+=new;pool=[t for t in pool if t not in new]
        tm=np.zeros(sub.shape,bool)
        for t in true: tm[max(0,int(t[1])-y0-3):max(0,int(t[3])-y0+3),max(0,int(t[0])-x0-3):max(0,int(t[2])-x0+3)]=True
        slim=np.zeros(sub.shape,bool)
        for y in range(y0,y1):
            for x in lines[:,y]: slim[y-y0,max(0,x-14-x0):max(0,x+15-x0)]=True
        kept=[]
        for i in np.unique(sub[sub>0]):
            m=sub==i;n=m.sum()
            if n<4 or (m&tm).sum()>.5*n and not (m&big_).any() or (m&slim).sum()>.6*n: continue
            kept.append(i)
        if not kept: continue
        km=np.isin(sub,kept);ys,xs=np.where(km);q=[int(max(0,xs.min()-6)),int(max(0,ys.min()-6)),int(min(x1-x0,xs.max()+7)),int(min(y1-y0,ys.max()+7))]
        matte=(~tm&~slim)|nd.binary_dilation(km,np.ones((5,5)));ww=np.s_[q[1]:q[3],q[0]:q[2]];q=[q[0]+x0,q[1]+y0,q[2]+x0,q[3]+y0]
        name=f'{page}-{q[0]}-{q[1]}.png';Image.fromarray(matte[ww]).save(O+'matte/'+name)
        out.append({'page':page,'rect':q,'matte':name,'coverage':round(float(tm.mean()),2)})
    both=captions(page,[col(o['rect'])+1 for o in out]);cap=[c for _,c in both]
    pairs=[]
    for o in out:
        x0,y0,x1,y1=o['rect']
        below=[b for b in text if y1-14*k<=b[1]<=y1+110*k and (b[0]+b[2])/2>x0-60*k and (b[0]+b[2])/2<x1+60*k]
        o['below']=' '.join(b[4] for b in sorted(below,key=lambda b:(round(b[1]/(20*k)),b[0])))
        o['column']=col(o['rect'])+1
        for i,c in enumerate(cap): pairs.append((sum(m.size for m in difflib.SequenceMatcher(None,norm(c)[:40],norm(o['below'])[:120]).get_matching_blocks() if m.size>2)/max(1,len(norm(c)[:40])),i,id(o)))
    used=set()
    for s,i,o in sorted(pairs,reverse=True):
        q=next(x for x in out if id(x)==o)
        if s>.5 and i not in used and 'caption' not in q: q['caption']=cap[i];q['score']=round(s,2);used.add(i)
    for c in (1,2,3):
        a=[o for o in out if o['column']==c and 'caption' not in o];b=[i for i,(n,_) in enumerate(both) if n==c and i not in used]
        if len(a)==len(b):
            for o,i in zip(sorted(a,key=lambda o:o['rect'][1]),b): o['caption']=cap[i];o['score']='order';used.add(i)
    for c in (1,2,3):
        a=sorted((o for o in out if o['column']==c and 'caption' in o),key=lambda o:o['rect'][1])
        for o,t in zip(a,sorted((o['caption'] for o in a),key=cap.index)): o['caption']=t
    out=[o for o in out if 'caption' in o or o['coverage']<.3]
    ov=g.convert('RGB').resize((W*2//5,H*2//5));d=ImageDraw.Draw(ov)
    for i,o in enumerate(out):
        b=[v*2/5 for v in o['rect']];d.rectangle(b,outline=(220,0,0) if 'caption' in o else (0,80,255),width=3);d.text((b[0]+4,b[1]+2),str(i),fill=(220,0,0))
    ov.save(f'{O}auto/{page}.png')
    tilt=[round(float(np.degrees(np.arctan(np.polyfit(np.arange(H//8,H*7//8),l[H//8:H*7//8],1)[0]))),2) for l in lines]
    return {'page':page,'tilt':tilt,'figures':out,'captionsWithoutRectangle':[c for i,c in enumerate(cap) if i not in used]}
if __name__=='__main__':
    out=sys.argv[1];pages=sys.argv[2:]
    with ProcessPoolExecutor(4) as ex: res=list(ex.map(find,pages))
    json.dump(res,open(O+out,'w'),ensure_ascii=False,indent=1)
    for r in res:
        print(r['page'],r['tilt'],'missing:',r['captionsWithoutRectangle'])
        for i,o in enumerate(r['figures']): print('  ',i,o['rect'],o.get('score'),o.get('caption','-- below: '+o['below'][:60]),o['coverage'])
