b=$1; W=$2; base=$3
cp -n $b/work.jsonl $b/work.keep.jsonl
python3 owners.py $b $W $base | tail -1
python3 - $b <<'E'
import json,glob,sys
b=sys.argv[1]
K=[json.loads(l) for l in open(f'{b}/work.keep.jsonl')];N={json.loads(l)['id']:json.loads(l) for l in open(f'{b}/work.jsonl')};F={o['id'] for o in json.load(open(f'final-{b}.json')) if not o.get('empty')}
ids={k['id'] for k in K};new=[N[i] for i in N if i not in ids];print('new',[(n['id'],n['name'],n['owner'],n['caption'][:40]) for n in new],'gone',[k['id'] for k in K if k['id'] not in F])
open(f'{b}/work.jsonl','w').writelines(json.dumps(w,ensure_ascii=False)+'\n' for w in [dict(k,rect=N[k['id']]['rect'],**({'source':N[k['id']]['source']} if N[k['id']].get('source') else {})) for k in K if k['id'] in F]+new)
A=[json.loads(l) for f in sorted(glob.glob(f'{b}/answers-*.jsonl')) for l in open(f)]
json.dump([a['id'] for a in A if a['verdict']=='redo'],open(f'{b}/repaired.json','w'))
E
BATCH=$b python3 patchwork.py
