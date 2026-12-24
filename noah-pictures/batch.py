import base64,difflib,hashlib,io,json,os,re,subprocess,sys,time,urllib.request,urllib.error
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as nd
import haze
import find,register
from captions import captions,norm
from clean import even,levels
from align import align,refine,warp,flatten
from ink import beside,render,fine_loss
O=find.O;K=np.ones((3,3));T=O+os.environ.get('BATCH','b2')+'/'
CUT="Segment and extract only the engraved drawings, each with all of its drawn ground, shading, distant birds, small size fraction and key letters, onto a transparent background. Leave out all printed page text, captions, column rules and paper. Keep every drawing at its original canvas position, scale and edge detail, with every engraved line exactly as it is."
M=60;WIDER=120;SIDE=2048;CAP=12;CORES=8;BUDGET=float(os.environ.get('BUDGET','4.8'))
def spent(): return sum(r['dollars'] for r in map(json.loads,open(O+'cost.jsonl')) if r.get('batch')==os.path.basename(T[:-1])) if os.path.exists(O+'cost.jsonl') else 0
def scan(leaf): return register.load98(leaf)
def region(o,size,m): x0,y0,x1,y1=o['rect98'];l,t,r,b=m;return [max(0,x0-l),max(0,y0-t),min(size[0],x1+r),min(size[1],y1+b)]
def ocr(jobs):
    open(T+'ocr.txt','w').write('\n'.join(f'{p}\t0\t99999' for p in jobs));out=subprocess.run([O+'vision',T+'ocr.txt'],capture_output=True,text=True).stdout
    return {r['path']:r['words'] for r in map(json.loads,out.splitlines())}
def rows(words):
    L=[]
    for w in sorted(words,key=lambda w:w['y0']+w['y1']):
        for l in L:
            if abs((w['y0']+w['y1'])/2-(l[1]+l[3])/2)<.45*(l[3]-l[1]) : l[4].append(w);l[0]=min(l[0],w['x0']);l[2]=max(l[2],w['x1']);break
        else: L.append([w['x0'],w['y0'],w['x1'],w['y1'],[w]])
    return [l[:4]+[sorted(l[4],key=lambda w:w['x0'])] for l in L]
def runs(line,cap):
    best=(0,None,0,0);W=line[4]
    for i in range(len(W)):
        for j in range(i+1,min(len(W),i+14)+1):
            t=norm(' '.join(w['text'] for w in W[i:j]))
            if len(t)<3: continue
            s=sum(b.size for b in difflib.SequenceMatcher(None,t,cap,False).get_matching_blocks() if b.size>1);q=s*s/len(t)
            if q>best[0]: best=(q,W[i:j],s/len(t),s)
    return best
def box(ws): return [min(w['x0'] for w in ws),min(w['y0'] for w in ws),max(w['x1'] for w in ws),max(w['y1'] for w in ws)]
def locate(cap,lines):
    n=norm(cap);out=[]
    for i,l in enumerate(lines):
        r=runs(l,n[:max(8,min(26,len(n)))]);h=min(26,len(n))
        if not r[1] or r[3]/h<.45 or r[2]<.7: continue
        got=[box(r[1])];text=[' '.join(w['text'] for w in r[1])]
        for m in lines[i+1:]:
            if len(norm(''.join(text)))>=len(n)-2 or m[1]>got[-1][3]+30: break
            q=runs(m,n)
            if not q[1] or q[2]<.6 or box(q[1])[0]>got[0][2]+80 or box(q[1])[2]<got[0][0]-80: continue
            got.append(box(q[1]));text.append(' '.join(w['text'] for w in q[1]))
        read=' '.join(text);out.append({'lines':got,'read':read,'score':difflib.SequenceMatcher(None,n,norm(read),False).ratio()})
    return out
def recover(job):
    page,caps=job;leaf=register.printed(page)+117;b=scan(leaf);k=b.width/2399;full=find.flat(b)<165;lines,_=find.column_rules(full,k);x=[0,*[int(np.median(l)) for l in lines],b.width];out=[]
    for c in (1,2,3):
        want=[t for n,t in caps if n==c]
        if not want: continue
        f=f'{T}region/{page}-column{c}.png';b.crop((x[c-1],0,x[c],b.height)).save(f);out.append((page,leaf,c,want,x[c-1],x[c],f))
    return out
def prepare(p):
    im=scan(int(p['figures'][0]['page98'][6:]));out=[]
    for o in p['figures']:
        i=o['n'];b=region(o,im.size,(90,60,90,330));f=f"{T}region/{p['page']}-{i}.png";im.crop(b).save(f);out.append((p['page'],i,b,f))
    return out
def pair(p,seen):
    figs=[dict(o,id=f"{p['page']}:{o['n']}") for o in p['figures']];caps=[{'column':c,'caption':t} for c,t in captions(p['page'],[o['column'] for o in p['figures']])];H=[]
    for ci,c in enumerate(caps):
        for o in figs:
            b,L=seen[p['page'],o['n']];q=o['rect98']
            for r in locate(c['caption'],L):
                r['lines']=[[x0+b[0],y0+b[1],x1+b[0],y1+b[1]] for x0,y0,x1,y1 in r['lines']];x0,y,x1,_=r['lines'][0]
                if y>q[1]+40 and x0<q[2]+60 and x1>q[0]-60: H.append((round(r['score'],2),-abs(y-q[3]),ci,o['n'],r))
    for sc,_,ci,n,r in sorted(H,key=lambda h:h[:4],reverse=True):
        y=r['lines'][0][1]
        if 'fig' in caps[ci] or sc<.6 or any('fig' in c and abs(c['lines'][0][1]-y)<12 and abs(c['lines'][0][0]-r['lines'][0][0])<60 for c in caps): continue
        caps[ci].update(r,fig=n)
    out=[]
    for o in figs:
        mine=sorted((c for c in caps if c.get('fig')==o['n']),key=lambda c:c['lines'][0][1]);top,q=o['rect98'][1],o['rect98']
        part=[]
        for c in mine:
            low=min(q[3],c['lines'][0][1]-2)
            if len(mine)>1 and low-top<40: c.pop('fig');continue
            part.append((c,[q[0],top,q[2],low]));top=max(top,c['lines'][-1][3]+2)
        if redo().get(o['id'],{}).get('rect'): part=[({},q)]
        if len(part)<2: part=[(part[0][0] if part else {},q)]
        for k,(c,r) in enumerate(part): out.append(dict(o,id=o['id']+('abcd'[k] if len(part)>1 else ''),rect98=r,caption=c.get('caption'),at=c.get('lines',[]),read=c.get('read',''),agree=round(c.get('score',0),2),split=len(part)>1,column=c.get('column',o['column'])))
    for o in out:
        b,L=seen[p['page'],o['n']];up=[l for l in L if l[3]+b[1]<=o['rect98'][1]+12]
        if up: o['above']=' '.join(w['text'] for w in max(up,key=lambda l:l[3])[4])
    return out,[c for c in caps if 'fig' not in c]
def by_order(final,lost):
    for p,L in lost.items():
        for c in (1,2,3):
            a=[o for o in final if o['page']==p and not o.get('empty') and not o['caption'] and o['column']==c];b=[x for x in L if x['column']==c]
            if a and len(a)==len(b):
                for o,x in zip(sorted(a,key=lambda o:o['rect98'][1]),b): o['caption']=x['caption'];o['byOrder']=True
                lost[p]=[x for x in lost[p] if x not in b]
def pack(items):
    n=len(shelves(items,1));return next(S for S in (shelves(items,z) for z in (2,1.75,1.5,1.35,1.2,1.1,1)) if len(S)==n)
def shelves(items,grow):
    S=[]
    for o in sorted(items,key=lambda o:o['crop'][1]-o['crop'][3]):
        w,h=o['crop'][2]-o['crop'][0],o['crop'][3]-o['crop'][1];z=min(grow,(SIDE-44)/w,(SIDE-44)/h);w,h=int(w*z),int(h*z);spot=None
        for s in S:
            if len(s['has'])>=CAP: continue
            for l in s['rows']:
                if h<=l[1] and l[2]+w+20<=SIDE and (spot is None or l[1]-h<spot[0]): spot=(l[1]-h,s,l)
        if not spot:
            s=next((s for s in S if len(s['has'])<CAP and s['y']+h+4<=SIDE),None)
            if not s: s={'has':[],'rows':[],'y':20};S.append(s)
            l=[s['y'],h,20];s['rows'].append(l);s['y']+=h+24;spot=(0,s,l)
        _,s,l=spot;s['has'].append((o,l[2],l[0],w,h));l[2]+=w+24
    return [s['has'] for s in S]
def ask(name,im):
    key=os.environ['GEMINI_API_KEY'];b=io.BytesIO();im.save(b,'PNG');t=time.time()
    body={'model':'gemini-nano-banana-3','input':[{'type':'image','mime_type':'image/png','data':base64.b64encode(b.getvalue()).decode()},{'type':'text','text':CUT}],'response_format':{'type':'image','mime_type':'image/png','aspect_ratio':'1:1','image_size':'2K','background':'transparent'}}
    for n in range(5):
        try: d=json.load(urllib.request.urlopen(urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/interactions',json.dumps(body).encode(),{'x-goog-api-key':key,'Content-Type':'application/json','Api-Revision':'2026-05-20'}),timeout=320))
        except urllib.error.HTTPError as e:
            t_=e.read().decode()[:300].replace(key,'...');print(name,e.code,t_)
            if 'image_safety' in t_: break
            time.sleep(8);continue
        except (urllib.error.URLError,TimeoutError) as e: print(name,'network');time.sleep(20);continue
        u=d['usage'];cost=(u['total_input_tokens']*1.5+u['total_thought_tokens']*7.5+sum(m['tokens'] for m in u['output_tokens_by_modality'] if m['modality']=='image')*30)/1e6
        open(O+'cost.jsonl','a').write(json.dumps({'batch':os.path.basename(T[:-1]),'sheet':name,'at':time.strftime('%FT%TZ',time.gmtime()),'seconds':round(time.time()-t),'usage':{k:v for k,v in u.items() if isinstance(v,int)},'dollars':round(cost,4)})+'\n')
        g=[c for s in d.get('steps',[]) if s.get('type')=='model_output' for c in s.get('content',[]) if c.get('type')=='image']
        if g: r=Image.open(io.BytesIO(base64.b64decode(g[0]['data'])));assert r.size==(SIDE,SIDE),r.size;r.save(f'{T}{name}-part.png');os.replace(f'{T}{name}-part.png',f'{T}{name}-out.png');return r
    raise SystemExit(name+' gave no picture')
def store(x,p): json.dump(x,open(p+'.part','w'),ensure_ascii=False);os.replace(p+'.part',p)
def asked(): return json.load(open(T+'asked.json')) if os.path.exists(T+'asked.json') else []
def answered(): return [e for e in asked() if os.path.exists(f"{T}{e['sheet']}-out.png")]
def collect():
    names=sorted({e['sheet'] for e in asked()}-{e['sheet'] for e in answered()})
    if not names: return
    print('asking for',len(names),'sheets',flush=True);assert spent()+.075*len(names)<BUDGET,f'budget: {spent():.2f} spent, {len(names)} sheets wanted'
    with ThreadPoolExecutor(6) as ex: list(ex.map(lambda n:ask(n,Image.open(f'{T}{n}.png')),names))
def cutouts(items,tag):
    S=pack(items);scans={l:scan(l) for l in {int(o['page98'][6:]) for o in items}};A=asked()
    for i,s in enumerate(S):
        im=Image.new('L',(SIDE,SIDE),255)
        for o,x,y,w,h in s: im.paste(scans[int(o['page98'][6:])].crop(o['crop']).resize((w,h),Image.LANCZOS),(x,y));A.append({'sheet':f'{tag}{i}','page':o['page'],'id':o['id'],'crop':o['crop'],'at':[x,y,w,h]})
        im.save(f'{T}{tag}{i}.png')
    store(A,T+'asked.json');print(tag,[len(s) for s in S],'pictures a sheet');collect()
def answer(o,A):
    q=o['rect98'];hit=[e for e in A if e['page']==o['page'] and e['crop'][0]<=max(0,q[0]-20) and e['crop'][1]<=max(0,q[1]-20) and e['crop'][2]>=q[2]+20 and e['crop'][3]>=q[3]-60]
    return hit
def keep(o,others,b,m):
    l,t,r,bt=o['crop'];g=np.asarray(b,float)[t:bt,l:r];ink=np.clip(g*255/np.percentile(g,85),0,255)<150
    for q in others: m[max(0,q[1]-t-8):max(0,q[3]-t+8),max(0,q[0]-l-8):max(0,q[2]-l+8)]=False
    lab,n=nd.label(ink&m,K)
    if n and o['at']:
        near,_=nd.label(nd.binary_dilation(ink&m,np.ones((17,9))),K);sl=nd.find_objects(near);H=np.median([q[3]-q[1] for q in o['at']]);drop=[]
        for i,s in enumerate(sl):
            ys=np.where(((near[s]==i+1)&ink[s]&m[s]).any(1))[0];y0,y1=s[0].start+ys.min(),s[0].start+ys.max()
            if y1-y0<1.8*H and any(q[1]-t-.35*H<y0 and y1<q[3]-t+.35*H for q in o['at']): drop.append(i+1)
        m&=~np.isin(near,drop)
        if o['split']: m[max(0,o['at'][0][1]-t):]=False
    return m,ink
def own(w0,g):
    ink=np.clip(g*255/np.percentile(g,85),0,255);a=nd.gaussian_filter(w0,1.5);b=nd.gaussian_filter(255-ink,1.5);lab,n=nd.label(nd.binary_dilation(w0>65,np.ones((19,19))),K);out=w0.copy()
    for i,s in enumerate(nd.find_objects(lab)):
        c=lab[s]==i+1;x,y=a[s][c],b[s][c]
        if x.std()<1 or y.std()<1 or np.corrcoef(x,y)[0,1]<.45: out[s][c]=0
    return out
def ruled(im,k,lines,x,y):
    d=nd.binary_opening(np.asarray(im)<170,np.ones((int(50*k),1)));at=[int(l[min(len(l)-1,y+d.shape[0]//2)])-x for l in lines];return any(d[:,max(0,c-9):c+10].any() for c in at if -9<c<d.shape[1]+9)
def redo(): return json.load(open(T+'redo.json')) if os.path.exists(T+'redo.json') else {}
def finish(job):
    leaf,items,page=job;b=scan(leaf);fb=find.flat(b);k=b.width/2399;full=fb<165;lines,rule=find.column_rules(full,k);out=[]
    for o in items:
        q=o['rect98'];tries=[]
        if o.get('box'):
            o['crop']=[max(0,q[0]-8),max(0,q[1]-8),min(b.width,q[2]+8),min(b.height,q[3]+8)];l,t,r,bt=o['crop'];g=np.asarray(b.crop(o['crop']),float);w0=255-np.clip(g*255/np.percentile(g,85),0,255);w0[rule[t:bt,l:r]]=0;al=(o.get('fit',0),1,1,0,0);zz=1
            for x0,y0,x1,y1 in ([] if o.get('given') else o['words']): w0[max(0,y0-t-4):max(0,y1-t+4),max(0,x0-l-5):max(0,x1-l+5)]=0
            tries=[1]
        for e in ([] if o.get('box') else o['ask']):
            out0=flatten(Image.open(f"{T}{e['sheet']}-out.png"));zz=e['at'][2]/(e['crop'][2]-e['crop'][0]);l,t,r,bt=e['crop'];c=np.asarray(b.crop(e['crop']),float)
            if out0.max()<120: continue
            f=f"{T}fit/{e['sheet']}-{hashlib.md5(repr((e['crop'],e['at'],q)).encode()).hexdigest()[:12]}.json"
            if os.path.exists(f): al=json.load(open(f))
            else: al=refine(c,out0,align(c,[max(0,q[0]-l-4),max(0,q[1]-t-4),q[2]-l+4,q[3]-t+4],out0,zz));store(al,f)
            tries.append((al[0],e['crop'],zz,al,out0))
        if not tries: out.append(dict(o,empty=True,fit=0));continue
        if not o.get('box'): tries.sort(key=lambda x:-x[0]);pick=None
        for x in ([] if o.get('box') else tries):
            if x[0]<tries[0][0]-.1: break
            l,t,r,bt=x[1];w=own(warp(x[4],x[3],(r-l,bt-t)),np.asarray(b.crop(x[1]),float));e=[w[:,:3].max()>65 and l>0,w[:3].max()>65 and t>0,w[:,-3:].max()>65 and r<b.width,w[-3:].max()>65 and bt<b.height]
            if pick is None or sum(e)<pick[0]: pick=(sum(e),x,w)
        if not o.get('box'): _,(_,o['crop'],zz,al,out0),w0=pick;l,t,r,bt=o['crop']
        cut=nd.binary_dilation(w0>65,K,iterations=2);others=[q['rect98'] for q in page if q['id']!=o['id']];m,ink=keep(dict(o,at=[],split=False) if o.get('given') else o,[] if o.get('given') else others,b,nd.binary_fill_holes(cut));z=np.where(m.any(1))[0];z=[t+z[0],t+z[-1]] if len(z) else [t,bt];m&=~beside(rule,*z)[t:bt,l:r];g0=np.asarray(b,float)[t:bt,l:r];stray=(w0>120)&~nd.binary_dilation(g0*255/np.percentile(g0,85)<195,K,iterations=2)&m;
        if o.get('given'): z=np.zeros_like(m);z[q[1]-t:q[3]-t,q[0]-l:q[2]-l]=True;m&=z
        for x0,y0,x1,y1 in o.get('restore',[]): m[max(0,y0-t-1):max(0,y1-t+1),max(0,x0-l-1):max(0,x1-l+1)]=True
        for x0,y0,x1,y1 in o.get('erase',[]): m[max(0,y0-t):max(0,y1-t),max(0,x0-l):max(0,x1-l)]=False
        lab,n=nd.label(ink&m,K)
        if n: a=nd.sum_labels(ink&m,lab,range(1,n+1));big=np.isin(lab,1+np.where(a>(3 if o.get('given') else 12)*k)[0])
        if not n or big.sum()<400: out.append(dict(o,empty=True,fit=al[0]));continue
        ys,xs=np.where(big);h,w=ink.shape;x0,y0,x1,y1=xs.min(),ys.min(),xs.max()+1,ys.max()+1
        touch=[s for s,z,page_ in (('l',x0<3,l==0),('t',y0<3,t==0),('r',x1>w-3,r==b.width),('b',y1>h-3,bt==b.height)) if z and not page_]
        rect=[int(max(0,l+x0-6)),int(max(0,t+y0-6)),int(min(b.width,l+x1+6)),int(min(b.height,t+y1+6))];X0,Y0,X1,Y1=rect
        mm=np.zeros(b.size[::-1],bool);mm[t:bt,l:r]=m;cc=np.zeros_like(mm);cc[t:bt,l:r]=cut;im,seen,raw,_,_=render(b,fb,k,rule,rect,cc[Y0:Y1,X0:X1]&mm[Y0:Y1,X0:X1],mm[Y0:Y1,X0:X1],o,o.get('restore',[]));mm[Y0:Y1,X0:X1]=seen;left=fine_loss(im,raw,cc[Y0:Y1,X0:X1]&seen)
        comp,n=nd.label(ink,K);tot=nd.sum_labels(ink,comp,range(1,n+1));got=nd.sum_labels(ink&m,comp,range(1,n+1));part=(got>.3*tot)&(tot>40);torn=int((tot-got)[part].sum())
        N=o['id'].replace(':','-');im.save(f'{O}crops/{N}-clean.png');np.savez_compressed(f'{T}mask/{N}.npz',m=mm[Y0-min(Y0,120):Y1+120,X0-min(X0,120):X1+120],c=cc[Y0-min(Y0,120):Y1+120,X0-min(X0,120):X1+120],at=[X0-min(X0,120),Y0-min(Y0,120)])
        out.append(dict(o,fineLost=left,rule=ruled(im,k,lines,X0,Y0) and bool((beside(rule,Y0,Y1)[Y0:Y1,X0:X1]&~nd.binary_dilation(np.asarray(im)>200,K)).any()),rect98=rect,found98=o.get('found98') or o['rect98'],touch=touch,fit=al[0],zoom=[round(al[1]/zz,3),round(al[2]/zz,3)],stray=round(100*stray.sum()/max(1,(m&(w0>120)).sum()),2),torn=round(100*torn/max(1,(ink&m).sum()),2)))
    return out
def dehaze(f): a=np.asarray(Image.open(f).convert('L')).copy();a[haze.clear(a)]=255;Image.fromarray(a).save(f)
def elsewhere(o,given):
    n=o['id'].replace(':','-');b=Image.open(f"{find.R}.context/glyphs/pages/{o['page']}.jpg").convert('L');fb=find.flat(b);_,rule=find.column_rules(fb<165,1);q,p,r=o['found98'],o['rect'],o['rect98'];s=(q[2]-q[0])/(p[2]-p[0]);d=np.load(f'{T}mask/{n}.npz');ax,ay=d['at'];big=np.zeros(scan(int(o['page98'][6:])).size[::-1],np.uint8);big[ay:ay+d['m'].shape[0],ax:ax+d['m'].shape[1]]=d['m']*255
    m=nd.binary_dilation(np.asarray(Image.fromarray(big).transform(b.size,Image.AFFINE,(s,0,q[0]-p[0]*s,0,s,q[1]-p[1]*s),Image.BILINEAR))>100,K,iterations=3)
    if given is not True: m[:]=False;m[given[1]:given[3],given[0]:given[2]]=True
    lab,_=nd.label((fb<165)&m,K);a=np.bincount(lab.ravel());a[0]=0;ys,xs=np.where((a>12)[lab]);z=[int(xs.min())-5,int(ys.min())-5,int(xs.max())+6,int(ys.max())+6];X0,Y0,X1,Y1=z
    im,*_=render(b,fb,1,rule,z,m[Y0:Y1,X0:X1],nd.binary_fill_holes(m[Y0:Y1,X0:X1]),{});im.save(f'{O}crops/{n}-clean.png');o['source']={'printing':'1907' if o['page'][1]=='1' else '1895','scan':o['page'],'rect':z,'perPixel':round(1.8/s,3)}
def missing(items,lost):
    with ProcessPoolExecutor(CORES) as ex: C=[x for r in ex.map(recover,[(p,[(c['column'],c['caption']) for c in L]) for p,L in lost.items() if L]) for x in r]
    W=ocr([c[-1] for c in C]) if C else {};out=[]
    for page,leaf,c,want,l,r,f in C:
        L=rows(W.get(f,[]))
        for t in want:
            H=sorted((h for h in locate(t,L) if h['score']>=.55),key=lambda h:(round(h['score'],2),difflib.SequenceMatcher(None,t,h['read'],False).ratio()),reverse=True);joins=bare=None
            for h in H:
                at=[[a+l,b,d+l,e] for a,b,d,e in h['lines']];y=at[0][1];near=[o for o in items if o['page']==page and o['rect98'][0]-60<at[0][2] and o['rect98'][2]+60>at[0][0] and o['rect98'][1]<y-40]
                joins=next((o for o in near if h['score']>=.85 and len(norm(t))>6 and o['at'] and o['at'][-1][1]+12<y<o['at'][-1][3]+45),None);bare=min((o for o in near if not o['caption'] and abs(y-o['rect98'][3])<150),key=lambda o:abs(y-o['rect98'][3]),default=None)
                if joins or bare: break
            else: h=H[0] if H else None
            if not h or not (joins or bare) and h['score']<.6: continue
            at=[[a+l,b,d+l,e] for a,b,d,e in h['lines']]
            if joins or bare:
                o=joins or bare;o.update(caption=(o['caption']+' '+t) if joins else t,at=o['at']+at,read=(o['read']+' '+h['read']).strip(),agree=round(h['score'],2),searched=True);lost[page]=[x for x in lost[page] if x['caption']!=t];continue
            x0,y0,x1,y1=h['lines'][0];m=(x0+x1)//2+l;k=sum(o['page']==page for o in out);out.append({'page':page,'page98':f'1898-n{leaf}','match':1,'n':90+k,'id':f'{page}:c{k}','column':c,'caption':t,'at':[[a+l,b,d+l,e] for a,b,d,e in h['lines']],'read':h['read'],'agree':round(h['score'],2),'split':False,'recovered':True,'rect98':[max(l+4,m-260),max(0,y0-240),min(r-4,m+260),y0-2]});lost[page]=[x for x in lost[page] if x['caption']!=t]
    return out
def words_only(ws,L,R,band=()):
    ws=[w for w in ws if L<=(w['x0']+w['x1'])/2<=R];out=[]
    for l in rows(ws):
        prose=sum(len(norm(w['text'])) for w in l[4])>9 and not any(abs((l[1]+l[3])/2-y)<16 for y in band)
        for i,w in enumerate(l[4]):
            a=len(re.sub(r'[^A-Za-zÀ-ž]','',w['text']));d=re.search(r'\d',w['text']);side=[l[4][i-1]] if i else [];side+=[l[4][i+1]] if i+1<len(l[4]) else []
            if a>1 and not d or prose and any(max(w['x0']-v['x1'],v['x0']-w['x1'])<46 and len(norm(v['text']))>1 for v in side) or a==1 and not d and any(max(w['x0']-v['x1'],v['x0']-w['x1'])<30 and len(v['text'])>1 for v in side): out.append(w)
    return ws,out
def view(o,size):
    X0,Y0,X1,Y1=o['rect98'];n=len(norm(o['caption'] or ''));low=max([q[3] for q in o['at']],default=Y1);deep=max(low+12,Y1+(60 if not n else 50+36*(1+n//max(9,(X1-X0)//15))));return [max(0,X0-70),max(0,Y0-84),min(size[0],X1+70),min(size[1],deep)]
def shoot(job):
    page,items=job;b=scan(int(items[0]['page98'][6:]))
    for o in items: b.crop(view(o,b.size)).save(f"{T}region/{o['id'].replace(':','-')}-view.png")
def audit(job):
    page,items,W=job;b=scan(int(items[0]['page98'][6:]));fb=find.flat(b);k=b.width/2399;lines,rule=find.column_rules(fb<165,k);out=[]
    for o in items:
        N=o['id'].replace(':','-');X0,Y0,X1,Y1=o['rect98'];z=view(o,b.size);w=W.get(f'{T}region/{N}-view.png',[]);w=[dict(v,x0=v['x0']+z[0],x1=v['x1']+z[0],y0=v['y0']+z[1],y1=v['y1']+z[1]) for v in w]
        mid=lines[:,min(b.height-1,(Y0+Y1)//2)];cx=(X0+X1)/2;L=max([x for x in mid if x<cx and x<X0+25],default=0);R=min([x for x in mid if x>cx and x>X1-25],default=b.width);all_,_=words_only(w,L-4,R+4);RR=rows(all_)
        hit=max(locate(o['caption'],[r for r in RR if (r[1]+r[3])/2>Y0+.4*(Y1-Y0)]),key=lambda h:h['score'],default=None) if o['caption'] else None
        if hit: o['at'],o['read'],o['agree']=hit['lines'],hit['read'],round(hit['score'],3)
        elif o['caption']: o['agree'],o['read']=0,''
        if o['caption']:
            near=' '.join(v['text'] for r in RR if r[3]>Y0+.4*(Y1-Y0) for v in r[4]);n=norm(o['caption']);cover=sum(x.size for x in difflib.SequenceMatcher(None,n,norm(near),False).get_matching_blocks() if x.size>2)/max(1,len(n));o['agree']=max(o['agree'],round(cover,3));o['read']=o['read'] if cover<=.93 or len(norm(o['read']))>.9*len(n) else near[:400]
        if not o['caption']: o['read']=' '.join(v['text'] for r in RR if Y1-14<=r[1]<Y1+110 and X0-40<(r[0]+r[2])/2<X1+40 for v in r[4])[:200]
        up=[r for r in RR if r[3]<=Y0+16 and r[2]>X0 and r[0]<X1];o['above']=' '.join(v['text'] for v in max(up,key=lambda r:r[3])[4]) if up else ''
        d=np.load(f'{T}mask/{N}.npz');mm=np.zeros(fb.shape,bool);ax,ay=d['at'];h,ww=d['m'].shape;mm[ay:ay+h,ax:ax+ww]=d['m']
        _,text=words_only(w,L-4,R+4,[(q[1]+q[3])/2 for q in o['at']]);text+=[dict(x0=q[0]-10,y0=q[1]-2,x1=q[2]+75,y1=q[3]+2) for q in o['at']];ink=fb[Y0:Y1,X0:X1]<150;kept=mm[Y0:Y1,X0:X1];tm=np.zeros(ink.shape,bool);other=rule[Y0:Y1,X0:X1].copy()
        for v in text: tm[max(0,v['y0']-5-Y0):max(0,v['y1']+5-Y0),max(0,v['x0']-6-X0):max(0,v['x1']+6-X0)]=True
        for q in [q for q in items if q['id']!=o['id']]: a=q['rect98'];other[max(0,a[1]-Y0):max(0,a[3]-Y0),max(0,a[0]-X0):max(0,a[2]-X0)]=True
        for l in lines:
            for y in range(Y0,Y1): x=l[y]-X0;other[y-Y0,max(0,x-8):max(0,x+9)]=True
        lab,n=nd.label(ink&~kept,K);marks=[]
        for i,s in enumerate(nd.find_objects(lab)):
            c=lab[s]==i+1;a=int(c.sum());hh,wd=c.shape
            if a<22*k*k or max(hh,wd)<7*k or (c&tm[s]).sum()>.4*a or (c&other[s]).sum()>.4*a: continue
            marks.append([a,s[1].start+X0,s[0].start+Y0,s[1].stop+X0,s[0].stop+Y0])
        free=ink&~tm&~other;o['share']=round(float((free&kept).sum()/max(1,free.sum())),3);o['marks']=sorted(marks,reverse=True)[:8]
        bottom=min(z[3],max([q[3] for q in o['at']]+[Y1])+14) if o['at'] else z[3];z=[z[0],z[1],z[2],bottom];g=np.asarray(b.crop(z).convert('RGB')).copy();g[(fb[z[1]:z[3],z[0]:z[2]]<150)&~mm[z[1]:z[3],z[0]:z[2]]]=(255,40,40);im=Image.fromarray(g);dr=ImageDraw.Draw(im)
        for _,a0,b0,a1,b1 in o['marks']: dr.rectangle([a0-z[0]-5,b0-z[1]-5,a1-z[0]+5,b1-z[1]+5],outline=(0,90,255),width=3)
        im.save(f'{T}check/{N}.png');out.append(o)
    return out
def warn(o,page,caps):
    w=[];r=o['rect98'];area=lambda q:max(0,q[2]-q[0])*max(0,q[3]-q[1])
    if o['touch']: w.append('touches the crop edge')
    if o.get('fineLost',0)>25: w.append('fine ink lost')
    if o.get('rule'): w.append('column rule left')
    if o['marks']: w.append('dropped mark')
    if o['share']<.93: w.append('kept little ink')
    if o['fit']<.8 or o['stray']>2: w.append('cutout fits poorly')
    if o['torn']>1: w.append('torn line')
    if o['match']<.75: w.append('weak place match')
    if any(area([max(r[0],q['rect98'][0]),max(r[1],q['rect98'][1]),min(r[2],q['rect98'][2]),min(r[3],q['rect98'][3])])>.05*min(area(r),area(q['rect98'])) for q in page if q['id']!=o['id']): w.append('overlaps another picture')
    if len(page)!=caps: w.append('page counts differ')
    if not o['caption']: w.append('no caption')
    elif o['agree']<.9: w.append('caption not confirmed')
    if o.get('byOrder'): w.append('caption by order')
    if o.get('recovered'): w.append('found by caption')
    if o['split']: w.append('split box')
    if o.get('box'): w.append('cut by box')
    if o.get('left'): w.append('page has a caption left over')
    return w
def run(auto,reg,out):
    for d in ('region','mask','check','fit'): os.makedirs(T+d,exist_ok=True)
    P=[dict(p,figures=[dict(o,n=i) for i,o in enumerate(p['figures']) if o['match']>.6]) for p in json.load(open(O+reg))];low=[(p['page'],i,o['match'],(o.get('caption') or '')[:40]) for p in json.load(open(O+reg)) for i,o in enumerate(p['figures']) if o['match']<=.6];P=[p for p in P if p['figures']]
    with ProcessPoolExecutor(CORES) as ex: R=[x for r in ex.map(prepare,P) for x in r]
    W=ocr([f for *_,f in R]);seen={(p,i):(b,rows(W.get(f,[]))) for p,i,b,f in R};items=[];lost={}
    for p in P: a,b=pair(p,seen);items+=a;lost[p['page']]=b
    size=(10**6,10**6)
    if '--no-ask' not in sys.argv: collect()
    for r in json.load(open(O+auto)):
        if r['page'] not in lost: lost[r['page']]=[{'column':c,'caption':t} for c,t in captions(r['page'])]
    print('boxes without a place on the 1898 page:',low);extra=missing(items,lost);items+=extra;print('captions given to a box after the search:',[(o['id'],o['caption'][:60]) for o in items if o.get('searched')]);print('found by caption:',[(o['id'],o['caption'],o['rect98']) for o in extra])
    for o in items: o['crop']=region(o,scan_size(o),(M,)*4)
    R=redo();W0={o['id']:o for o in json.load(open(O+out))} if R and os.path.exists(O+out) else {}
    for k,v in R.items():
        if not v.keys()&{'boxes','erase','rect','facsimile','specks'} and k in W0: v['boxes']=[m[1:] for m in W0[k]['marks']]
    if R: store(R,T+'redo.json')
    for o in items: o['restore']=R.get(o['id'],{}).get('boxes',[]);o['erase']=R.get(o['id'],{}).get('erase',[]);o['specks']=R.get(o['id'],{}).get('specks',[])
    todo=items;done={};n=0
    while todo and n<3:
        need=[] if '--no-ask' in sys.argv else [o for o in todo if (n or not answer(o,answered())) and not R.get(o['id'],{}).get('local')]
        if need: cutouts(need,f"cut{len({e['sheet'] for e in asked()})}-")
        A=answered();times={}
        for e in A: times[e['id']]=times.get(e['id'],0)+1
        for o in todo: o['ask']=answer(o,A)
        jobs={}
        for o in todo: jobs.setdefault(o['page'],[]).append(o)
        with ProcessPoolExecutor(CORES) as ex: got=[x for r in ex.map(finish,[(int(v[0]['page98'][6:]),v,[q for q in items if q['page']==p]) for p,v in jobs.items()]) for x in r]
        todo=[]
        for o in got:
            done[o['id']]=o;s=o.get('touch') or ('ltrb' if o.get('empty') or o['stray']>2 else '')
            if o['fit']<.45 and not o.get('recovered'): o['empty']=True;s='' if times.get(o['id'],0)>1 else s
            if s and n<2 and times.get(o['id'],0)<3 and '--no-ask' not in sys.argv: c=o['crop'];S=scan_size(o);d=WIDER;todo.append(dict(o,rect98=o.get('found98',o['rect98']),widened=o.get('widened',0)+1,why=''.join(s),empty=False,crop=[max(0,c[0]-d*('l' in s)),max(0,c[1]-d*('t' in s)),min(S[0],c[2]+d*('r' in s)),min(S[1],c[3]+d*('b' in s))]))
        n+=1;print('round',n,'ask again:',[(o['id'],o['why'],o['fit']) for o in todo])
    final=[done[o['id']] for o in items];store([{k:o.get(k) for k in ('id','rect98','caption','fit','match')} for o in final if o.get('empty') or o['fit']<.45],T+'not-cut.json')
    for o in final:
        if o['fit']<.45: o['empty']=True
    void={o['page'] for o in final if o.get('empty')};jobs={}
    for o in final:
        if o['page'] in void and not o.get('empty'): jobs.setdefault(o['page'],[]).append(dict(o,rect98=o.get('found98',o['rect98'])))
    with ProcessPoolExecutor(CORES) as ex: whole={o['id']:o for r in ex.map(finish,[(int(v[0]['page98'][6:]),v,[q for q in items if q['page']==p and not done[q['id']].get('empty')]) for p,v in jobs.items()]) for o in r}
    print('cut again without an empty neighbor:',[(o['id'],o['rect98'],whole[o['id']]['rect98']) for o in final if o['id'] in whole and whole[o['id']]['rect98']!=o['rect98']]);final=[whole.get(o['id'],o) for o in final]
    back=[]
    for o in final:
        box=R.get(o['id'],{}).get('rect')
        if box or (o.get('empty') or o['fit']<.6) and o['caption'] and o['at'] and not o.get('recovered') and o['match']>.75 and not o['split']:
            b,L=seen[o['page'],o['n']];_,w=words_only([w for l in L for w in l[4]],0,10**6);src=next(i for i in items if i['id']==o['id']);back.append(dict(src,**({'rect98':box,'found98':src['rect98'],'given':True} if box else {}),box=True,empty=False,fit=o['fit'],ask=[],words=[[w['x0']+b[0],w['y0']+b[1],w['x1']+b[0],w['y1']+b[1]] for w in w]))
    jobs={}
    for o in back: jobs.setdefault(o['page'],[]).append(o)
    with ProcessPoolExecutor(CORES) as ex: got={o['id']:o for r in ex.map(finish,[(int(v[0]['page98'][6:]),v,[q for q in items if q['page']==p and not done[q['id']].get('empty')]) for p,v in jobs.items()]) for o in r}
    for o in got.values(): o.pop('words',None);o['stray']=0
    final=[got.get(o['id'],o) for o in final];
    for o in final:
        if o.get('empty') and o.get('recovered'): lost[o['page']].append({'column':o['column'],'caption':o['caption']})
    print('cut by the finder box:',list(got));by_order(final,lost)
    print(len(final),'pictures; empty:',[o['id'] for o in final if o.get('empty')]);print('captions without a picture:',[(p,x['caption']) for p,L in lost.items() for x in L])
    full=[o for o in final if not o.get('empty')];pages={}
    for o in full: pages.setdefault(o['page'],[]).append(o)
    with ProcessPoolExecutor(CORES) as ex: list(ex.map(shoot,pages.items()))
    W=ocr([f"{T}region/{o['id'].replace(':','-')}-view.png" for o in full])
    with ProcessPoolExecutor(CORES) as ex: full=[o for r in ex.map(audit,[(p,v,{f:W.get(f,[]) for f in (f"{T}region/{o['id'].replace(':','-')}-view.png" for o in v)}) for p,v in pages.items()]) for o in r]
    for o in full:
        if R.get(o['id'],{}).get('facsimile'): elsewhere(o,R[o['id']]['facsimile'])
        if R.get(o['id'],{}).get('haze'): dehaze(f"{O}crops/{o['id'].replace(':','-')}-clean.png")
    for o in full: o['left']=[x['caption'] for x in lost.get(o['page'],[]) if x['column']==o['column']];o.pop('ask',None);page=[q for q in full if q['page']==o['page']];o['warnings']=warn(o,page,len(captions(o['page'],[q['column'] for q in page])))
    count={}
    for o in full:
        for x in o['warnings']: count[x]=count.get(x,0)+1
    print(len(full),'pictures,',sum(not o['warnings'] for o in full),'without a warning;',count,'spent',round(spent(),2))
    for o in full: print(o['id'],'reg',o['match'],'fit',o['fit'],'x',o['zoom'],'stray',o['stray'],'torn',o['torn'],'share',o['share'],'agree',o['agree'],o['warnings'],[m[0] for m in o['marks']],(o['caption'] or 'NO CAPTION')[:44])
    json.dump(full,open(O+out,'w'),ensure_ascii=False,indent=1)
SIZES={}
def scan_size(o):
    p=o['page98']
    if p not in SIZES: SIZES[p]=Image.open(f'{register.C}{p}.jpg').size
    return SIZES[p]
if __name__=='__main__': run(*sys.argv[1:4])
