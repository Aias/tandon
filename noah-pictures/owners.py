import difflib,functools,glob,html,json,os,re,subprocess,sys,unicodedata
from captions import R,norm
O=R+'.context/dictionary-audit/pictures-pilot/';W=R+'.context/worktrees/pictures-pilot/';EX=R+'.context/dictionary-audit/exhaustive/'
def fold(s): return re.sub(r'[^a-z ]','',unicodedata.normalize('NFKD',html.unescape(re.sub('<[^>]+>','',s)).lower().replace('œ','oe').replace('æ','ae').replace('-',' '))).strip()
def stem(s): return ' '.join('leaf' if w=='leaves' else re.sub(r'(?<=[a-z]{3})(ies|es|s|ae|a|e|us|um|i)$','',w) for w in s.split())
def span(page,order):
    at=sorted(order[k] for k in entries(page) if k in order);runs=[[at[0]]]
    for i in at[1:]:
        if i-runs[-1][-1]>40: runs.append([])
        runs[-1].append(i)
    r=max(runs,key=len);return max(0,r[0]-5),r[-1]+5
def close(h,i,tag='div'):
    n=0
    for m in re.finditer(rf'<(/?){tag}\b[^>]*?(/?)>',h[i:]):
        n+=0 if m[2] else -1 if m[1] else 1
        if n==0: return i+m.end()
def entries(page):
    seen=set()
    for who in ('opus','fable'):
        for f in glob.glob(f'{EX}page-reading-*/out/{who}/{page}-c*.json'):
            for v in json.load(open(f)).values():
                for s in (v if isinstance(v,list) else [v]):
                    m=re.match(r"[^\w]*([^\W\d_][\w\-′'’ʹ\"″* ]*[′'’ʹ\"″*][\w\-′'’ʹ\"″* ]*)",str(s))
                    if m: seen.add(fold(m[1]).replace(' ',''))
    return seen
def elements(key,h):
    hg=0;forms=[];out=[];names=[];sn=sd=pos='';head='';end=-1
    for m in re.finditer(r'<(h2|div)\b[^>]*?class="(hw|col|sn|sd|def|cd|pos|cs)"[^>]*>',h):
        if m.start()<end: continue
        e=close(h,m.start(),m[1])
        if e is None: continue
        raw=h[m.end():e-len(m[1])-3];t=html.unescape(re.sub('<[^>]+>','',raw)).strip();c=m[2]
        if c=='hw':
            if pos or not hg or out and out[-1]['hg']==hg: hg+=1;forms=[]
            forms=forms+[t];sn=sd=pos='';names=[];end=e
        elif c=='pos' and not pos: pos=t
        elif c=='sn': sn,sd,names=t.strip(' .'),'',[]
        elif c=='sd': sd=t.strip()
        elif c=='cs': names=[];sd=''
        elif c=='col':
            if names and names[-1]=='|': names=[]
            if not names: sd=''
            names.append(re.search(r'data-headword="([^"]*)"',m[0])[1] if 'data-headword' in m[0] else t)
        elif c in ('def','cd'):
            end=e;own=[n for n in names if n!='|'] if c=='cd' else [];out.append({'key':key,'hg':hg,'names':own or [key]+[re.sub('[′ʹ″]','',f).replace('-','') for f in forms],'compound':own[0] if own else '','sn':sn,'sd':sd,'pos':pos,'at':m.end(),'raw':raw,'text':fold(raw)})
            if c=='cd': names.append('|')
    return out
LEAD=r'^(one of the|one form of|a form of|section of one form of|section of|diagrammatic figure of an?|part of an?|an?|the)\s+'
def facts(cap):
    ref=re.search(r'\((\d+)\)|, (\d+) \(([a-z])\)',cap);latin=re.findall(r'\b([A-Z][a-zœæë]*\.?) ([a-zœæë]{3,})\)',cap);n=re.split(r'[(.;,]',cap)[0];n=fold(n)
    while re.match(LEAD,n): n=re.sub(LEAD,'',n)
    return stem(n),latin,(ref[1] or ref[2],ref[3]) if ref else (None,None)
def above(e,line): f=fold(line);return difflib.SequenceMatcher(None,f,e['text'],False).find_longest_match().size>=min(14,max(9,len(f)-4))
def kin(a,b):
    k=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)));far=len(a)+len(b)-2*k;return 2-.3*far if k>=4 and far<=4 else 0
def score(e,cap,line=''):
    n,latin,(sn,sd)=facts(cap);s=0;N=[stem(fold(x)) for x in e['names']]
    if any(x.replace(' ','')==n.replace(' ','') for x in N): s+=8+('noun' in e['pos'])
    elif any(x and re.search(rf'\b{re.escape(x)}\b',n) for x in N): s+=3+(2 if e['compound'] else 0)
    else: s+=max((kin(x,w) for x in N for w in n.split()),default=0)
    s+=1.2*any(re.search(rf'\b{re.escape(fold(x))}\b',fold(re.split(r'[(.;,]',cap)[0]+(' '+cap.split(',')[1] if ', or ' in cap else ''))) for x in e['names'] if fold(x))
    t=stem(e['text'])
    if n and re.search(rf'\b{re.escape(n)}\b',t): s+=3 if ' ' in n else 2
    s+=-2 if re.match('see |same as ',e['text']) else .5
    for g,sp in latin: s+=3*(fold(sp) in e['text'])+(1 if len(g)>2 and stem(fold(g)) in t else 0)
    if sn: s+=3 if e['sn']==sn and (not sd or sd in e['sd']) else -1
    return s+2*above(e,line)-.001*e['i']
@functools.cache
def genera(): return {w for t in re.findall(r'class="(?:gen|spn)">([^<]*)',html.unescape(open(R+'src/dict.jsonl',encoding='utf8').read())+html.unescape(open(R+'src/dict.jsonl',encoding='utf8').read().replace('\\"','"'))) for w in t.split()[:1]}
def mark(cap):
    c=html.escape(cap,False).replace("'","’").replace(' ’','’');B='<div class="spn">%s</div>'
    c=re.sub(r'\(([A-Z][a-zœæë]*\.? [a-zœæëA-Z]{3,}(?: [a-z]{3,})?)([),])',lambda m:'('+B%m[1]+m[2],c)
    c=re.sub(r'(?:(?<=[.;,(:\d] )|(?<=and )|(?<=\()|(?<=^))((?:[a-z]′* )*[a-z]|(?:[A-Z]′* )*[A-Z])(?= [A-Z×(‘]|\))(?!\.)',lambda m:m[1] if m[1]=='A' and c.startswith('A ') and m.start()==0 else f'<i>{m[1]}</i>',c)
    c=re.sub(r'(?<=</i> )([A-Z][a-zœæë]+) ([A-Z]?[a-zœæë]{4,})(?=[;.,])',lambda m:B%m[0] if m[1] in genera() else m[0],c)
    return re.sub(r'× ?(?=\d)','× ',c)
def slug(cap): n=re.split(r'[(.;,]',cap)[0];n=fold(n);n=re.sub(LEAD,'',re.sub(LEAD,'',n));return re.sub(' +','-',n.strip())
def text(e): return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>','',e['raw']))).strip()
def place(e): return {'key':e['key'],'homograph':e['hg'],'sense':e['sn'],'part':e['sd'],'compound':e['compound'].strip()}
def label(e): return e['key']+(f", {e['pos'].rstrip('.')}" if e['pos'] else '')+(f" {e['hg']}" if e.get('twin') else '')+(f", compound {e['compound'].strip()}" if e['compound'] else f", sense {e['sn']}" if e['sn'] else ', entry')+(f" {e['sd']}" if e['sd'] else '')
def parts(d):
    E=elements(d['key'],d['html'])
    for e in E: e['twin']=len({x['hg'] for x in E if x['pos']==e['pos']})>1
    return E
def resolve(d,o):
    E=[e for e in parts(d) if (e['hg'] or 1)==(o.get('homograph') or 1)]
    for fields in (('sense','part','compound'),('sense','compound'),('compound',),('sense',)):
        hit=[e for e in E if all((place(e)[f] or '').strip(' .').lower()==(o.get(f) or '').strip(' .').lower() for f in fields)]
        if hit and (o.get('compound') or '').strip().lower()==place(hit[0])['compound'].lower(): return hit[0]
def load(tree,base): return [json.loads(l) for l in subprocess.run(['git','-C',tree,'show',base+':src/dict.jsonl'],capture_output=True,text=True,check=True).stdout.split('\n') if l]
def run(batch,tree,base):
    D=load(tree,base);by={};pages={};out=[];used={f[:-4] for f in subprocess.run(['git','-C',tree,'ls-tree','-r','--name-only',base,'public/illustrations'],capture_output=True,text=True).stdout.replace('public/illustrations/','').split()}
    for d in D: by.setdefault(fold(d['key']).replace(' ',''),[]).append(d)
    shown={d['key']:re.findall(r'<img[^>]*src="/illustrations/([^"]+)',d['html']) for d in D if '/illustrations/' in d['html']};keys=sorted(by);order={k:i for i,k in enumerate(keys)}
    F=json.load(open(f'{O}final-{batch}.json'));F.sort(key=lambda o:(o['page'][1],int(o['page'][4:]),o['column'],o['rect98'][1]))
    for o in F:
        cap,p,line=o['caption'] or '',o['page'],o.get('above','')
        if p not in pages: a,b=span(p,order);pages[p]=[e for k in keys[a:b] for d in by[k] for i,e in enumerate(parts(d)) if e.update(i=i) is None]
        E=pages[p]
        if cap: S=sorted(((score(e,cap,line),-e['i'],i) for i,e in enumerate(E)),reverse=True)
        else: S=sorted(((difflib.SequenceMatcher(None,fold(line),e['text'][-160:],False).find_longest_match().size/8,-e['i'],i) for i,e in enumerate(E)),reverse=True) if len(fold(line))>8 else []
        W=list(o['warnings']);best=E[S[0][2]] if S and S[0][0]>.6 else None;row={'id':o['id'],'page':p,'printedPage':int(p[4:])+(-105 if p[1]=='1' else 953),'column':o['column'],'caption':mark(cap),'captionOnScan':o['read'],'lineAbove':line,'owner':None,'text':'','others':[]}
        if best:
            same=lambda e:(e['key'],e['compound'],e['hg'])==(best['key'],best['compound'],best['hg']);rest=[(s,E[i]) for s,_,i in S[1:]];rival=next(((s,e) for s,e in rest if not same(e)),None);near=next(((s,e) for s,e in rest if same(e)),None);t=S[0][0]
            if t<3 or rival and t-rival[0]<(.9 if rival[1]['key']==best['key'] else 1.9): W.append('owner unsure')
            if near and (t-near[0]<.6 or t-near[0]<1.9 and not above(best,line)): W.append('sense unsure')
            if shown.get(best['key']): W.append('entry already has '+', '.join(shown[best['key']]))
            row|={'owner':place(best),'ownerLabel':label(best),'text':text(best)[:300],'others':[place(e)|{'text':text(e)[:80]} for s,e in rest if s>max(1,t-4.5)][:4]}
        else: W.append('no owner found')
        n=re.sub('[^a-z0-9]+','-',slug(cap) or fold((best or {}).get('compound') or (best or {}).get('key') or p)).strip('-')[:60];k=n;i=2
        while k in used: k=f'{n}-{i}';i+=1
        used.add(k);out.append(row|{'warnings':W,'name':k,'scan':o['page98'],'rect':o['rect98']})
    with open(f'{O}{batch}/work.jsonl','w') as f: f.writelines(json.dumps(r,ensure_ascii=False)+'\n' for r in out)
    c={}
    for r in out:
        for w in r['warnings']: w=w.split(' has ')[0];c[w]=c.get(w,0)+1
    print(len(out),'rows,',sum(not r['warnings'] for r in out),'without a warning',c)
if __name__=='__main__': run(*sys.argv[1:4])
