import json,os
B=os.environ['BATCH']
F={o['id']:o for o in json.load(open(f'final-{B}.json'))};W=[json.loads(l) for l in open(f'{B}/work.jsonl')];own=('owner unsure','sense unsure','no owner found')
for w in [w for w in W if w['id'] in F]:
    o=F[w['id']];w['rect']=o['rect98'];w['warnings']=o['warnings']+[x for x in w['warnings'] if x in own or x.startswith('entry already')];w.pop('source',0)
    if o.get('source'): w['source']=o['source']
open(f'{B}/work.jsonl','w').writelines(json.dumps(w,ensure_ascii=False)+'\n' for w in W)
