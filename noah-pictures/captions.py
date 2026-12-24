import json,re,os,functools,collections
R=os.environ['NOAH']+'/'
def norm(s): return re.sub(r'[^a-z]','',s.lower())
@functools.cache
def lexicon():
    p=R+'.context/dictionary-audit/pictures-pilot/lexicon.json'
    if not os.path.exists(p):
        import html
        t=html.unescape(re.sub('<[^>]+>','',open(R+'src/dict.jsonl',encoding='utf8').read()));json.dump(collections.Counter(re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*",t.lower())),open(p,'w'),ensure_ascii=False)
    return json.load(open(p))
def plain(s): return s.lower().replace('œ','oe').replace('æ','ae')
def unbreak(s):
    s=re.sub(r'([^\W\d_])-\s+([a-zæœ])',r'\1-\2',s)
    def one(m):
        w=m[0];j=w.replace('-','');L=lexicon();return w if L.get(w.lower(),0)>L.get(j.lower(),0) or m[2][0].isupper() else j if j.lower() in L or plain(j) in L or w.count('-')==1 and (m[1].lower() not in L or m[2].lower() not in L) else w
    return re.sub(r'([^\W\d_]+)-([^\W\d_]+)',one,s)
def tidy(s): return re.sub(r'\s+',' ',re.sub(r' ([;,.:)])',r'\1',unbreak(s))).strip()
def open_(s): return s.count('(')>s.count(')') or not re.search(r'[.)\]⅛⅙¼½⅓⅔⅕⅐⅑⅒\d]$',s)
TAIL=r'(Nat|Natural|Much|Enlarged|Magnified|Reduced|Greatly|Slightly|Female|Male|Part|Showing|About|Somewhat)\b|[A-Z][ .,;]'
def parted(rows,figures):
    out=[]
    for c in (1,2,3):
        mine=[l for k,l in rows if k==c];spare=sum(f==c for f in figures)-len(mine);done=[]
        for l in mine:
            part=[l[0]]
            for x in l[1:]:
                if spare>0 and mine and not open_(' '.join(part)) and x[0].isupper() and not re.match(TAIL,x): done.append(part);part=[x];spare-=1
                else: part.append(x)
            done.append(part)
        out+=[(c,tidy(' '.join(l))) for l in done]
    return out
@functools.cache
def raw(): return json.load(open(R+'.context/checks/captions.json'))
def captions(page,figures=()):
    best=[]
    for who in ('opus','fable'):
        rows=[]
        for pg,c,t in raw()[who]:
            if pg!=page: continue
            for n,line in enumerate(t.split(' / ')):
                line=re.sub(r'(?i)^[\s\[<{(]*caption\b[\s\]>})]*:?\s*','',line).strip();last=rows[-1] if rows else None
                if last and last[0]==int(c):
                    a,b=last[1][-1].split(),line.split();k=next((k for k in range(min(len(a),len(b)-1),1,-1) if norm(' '.join(a[-k:]))==norm(' '.join(b[:k]))),0);line=' '.join(b[k:])
                if not line or last and last[0]==int(c) and (any(norm(line)==norm(x) for x in last[1]) or len(norm(line))>8 and norm(last[1][-1]).endswith(norm(line))): continue
                if last and last[0]==int(c) and len(norm(last[1][-1]))>6 and open_(last[1][-1]) and norm(line).startswith(norm(last[1][-1])): last[1][-1]=line
                elif last and last[0]==int(c) and (n or open_(last[1][-1]) or open_(' '.join(last[1])) or re.match(r'[a-zæœ(×\d]',line)): last[1].append(line)
                else: rows.append((int(c),[line]))
        best.append(parted(rows,figures))
    size=lambda b:sum(len(norm(t)) for _,t in b)-3*len(b)
    miss=lambda b:sum(abs(sum(f==c for f in figures)-sum(k==c for k,_ in b)) for c in (1,2,3)) if figures else 0
    return max(best,key=lambda b:(-miss(b),size(b)))
if __name__=='__main__':
    import random,sys
    pop=[f'v1-n{i}' for i in range(106,1066)]+[f'v2-n{i}' for i in range(8,729)];draw=random.Random(1913).sample(pop,120)[21:];n=0;out=[]
    for p in draw:
        c=captions(p);n+=len(c);out.append(p)
        if len(out)>17: print(p,len(c),n)
        if n>=int(sys.argv[1]): break
    print(' '.join(out[17:]));print(sum(len(captions(p)) for p in draw[:17]))
    for p in ['v1-n727','v1-n696','v2-n283','v2-n346','v1-n360','v1-n544','v2-n385']: print(p,captions(p))
