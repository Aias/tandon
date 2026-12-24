import glob,html,json,os,re,subprocess,sys
from PIL import Image
from clean import save
from owners import O,close,label,resolve
from tail import tail
batch,W,base=sys.argv[1:4];W=W.rstrip('/')+'/';partial,check='--partial' in sys.argv,'--check' in sys.argv;B=f'{O}{batch}/'
show=lambda f:subprocess.run(['git','-C',W,'show',f'{base}:{f}'],capture_output=True,text=True,check=True).stdout
work=[json.loads(l) for l in open(B+'work.jsonl')];ids={r['id'] for r in work};final={o['id']:o for o in json.load(open(f'{O}final-{batch}.json'))};A={}
for f in sorted(glob.glob(B+'answers-*.jsonl')):
    for n,l in enumerate(open(f),1):
        if not l.strip(): continue
        a=json.loads(l);w=f'{os.path.basename(f)}:{n}';assert a['id'] in ids,(w,'unknown id',a['id']);assert a['id'] not in A,(w,'answered twice',a['id']);assert a['verdict'] in ('ok','redo','drop'),(w,a['verdict']);assert a['verdict']=='drop' or a.get('alt'),(w,'no alt text');assert a['verdict']=='ok' or a.get('problem'),(w,'no problem named');A[a['id']]=a
open_=[r['id'] for r in work if r['id'] not in A];assert partial or not open_,(len(open_),'without an answer',open_[:8])
D=show('src/dict.jsonl').split('\n');keys={json.loads(l)['key']:i for i,l in enumerate(D) if l};led=[];bad=[];plan=[];done=set(json.load(open(B+'repaired.json'))) if os.path.exists(B+'repaired.json') else set()
for r in work:
    a=A.get(r['id'])
    if not a or a['verdict']=='drop' or a['verdict']=='redo' and r['id'] not in done: continue
    o=a.get('owner') or r['owner'];d=json.loads(D[keys[o['key']]]) if o and o['key'] in keys else None;e=resolve(d,o) if d else None
    if not e: bad.append((r['id'],o));continue
    plan.append((r|({'name':a['name']} if a.get('name') else {}),a,e))
keys_=json.load(open(B+'keys.json')) if os.path.exists(B+'keys.json') else {};KEY=lambda t:'<div class="caption">'+re.sub(r'\*(.+?)\*( ?)',lambda m:f'<i>{m[1]}{m[2]}</i>',t)+'</div>'
assert not bad,('owner not found',bad);names=[r['name'] for r,_,_ in plan];assert len(set(names))==len(names)
used=[n for n in names if any(f'/illustrations/{n}.png' in l for l in D)];assert not used,('name taken by a picture of the entries',used)
if check: print('would place',len(plan),'in',len({e['key'] for _,_,e in plan}),'entries; owner from the checker',sum(bool(a.get('owner')) for _,a,_ in plan),'; from another printing',[(r['name'],r['source']) for r,_,_ in plan if r.get('source')],'; not placed',[(k,a['verdict']) for k,a in A.items() if k not in {r['id'] for r,_,_ in plan}]);sys.exit()
for r,a,e in plan:
    src=r.get('source') or {'printing':'1898','scan':r['scan'],'rect':r['rect'],'perPixel':1.8};name,cap,alt=r['name'],a.get('caption') or r['caption'],a['alt'].strip();im=Image.open(f"{O}crops/{r['id'].replace(':','-')}-clean.png");p=f'{W}public/illustrations/{name}.png';save(im,p);w,h=[round(v/src['perPixel']) for v in im.size]
    fig=f'<figure><img src="/illustrations/{name}.png" width="{w}" height="{h}" alt="{html.escape(alt)}"/>'+(f'<figcaption>{cap}</figcaption>' if cap else '')+'</figure>'+(KEY(keys_[r['id']]) if r['id'] in keys_ else '')
    i=keys[e['key']];d=json.loads(D[i]);t=d['html'];e=resolve(d,a.get('owner') or r['owner']);q=t.index('<div class="def2">',e['at']) if a.get('after') else t.rindex('<div',0,e['at']);z=close(t,q)
    z=tail(t,z)
    while t.startswith('<figure>',z): z=t.index('</figure>',z)+9
    d['html']=t[:z]+fig+t[z:];D[i]=json.dumps(d,ensure_ascii=False,separators=(',',':'));o=final[r['id']]
    led.append({'image':name+'.png','id':r['id'],'key':e['key'],'owner':label(e).replace(', adjective,',', noun,') if a.get('after') else label(e),'certainty':a.get('certainty') or 'certain','printedPage':r['printedPage'],'printing':src['printing'],'scan':src['scan'],'rect':src['rect'],'caption':html.unescape(re.sub('<[^>]+>','',cap)),'display':[w,h],'bytes':os.path.getsize(p),'warnings':r['warnings'],'plateMatch':o['match'],'fit':o['fit'],**({'note':a['note']} if a.get('note') else {})})
open(W+'src/dict.jsonl','w').write('\n'.join(D))
with open(B+'ledger.jsonl','w') as f: f.writelines(json.dumps(x,ensure_ascii=False)+'\n' for x in led)
t=show('public/illustrations/README.md').rstrip('\n');note=' A scan page followed by a year is a page of that printing: [1907](https://archive.org/details/webstersinternat01webs) for Volume I and [1895](https://archive.org/details/webstersinternat02websuoft) for Volume II.';end='sets its caption as text.';t=t.replace(end,end+note) if note not in t and any(x['printing']!='1898' for x in led) else t;assert t.split('\n')[-1].startswith('| `')
open(W+'public/illustrations/README.md','w').write(t+'\n'+''.join(f"| `{x['image']}` | {x['owner']} | {x['printedPage']} | {x['scan'].split('-')[1]}{'' if x['printing']=='1898' else ' ('+x['printing']+')'} | {', '.join(map(str,x['rect']))} |\n" for x in led))
for v in ('redo','drop'): print(v,[(k,a['problem']) for k,a in A.items() if a['verdict']==v and k not in done])
print('placed',len(led),'in',len({x['key'] for x in led}),'entries; without an answer',len(open_),'; bytes',sum(x['bytes'] for x in led))
