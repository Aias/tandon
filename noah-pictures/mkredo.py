import json,sys,glob,os
b=sys.argv[1];R=json.load(open(f'{b}/redo.json')) if os.path.exists(f'{b}/redo.json') else {}
for f in sorted(glob.glob(f'{b}/answers-*.jsonl')):
    for l in open(f):
        a=json.loads(l)
        if a['verdict']=='redo':
            R[a['id']]=dict(R.get(a['id'],{}),**(a.get('fix') or {}));print(a['id'],json.dumps(a.get('fix')),a['problem'][:150])
        elif a['verdict']=='drop': print('DROP',a['id'],a['problem'])
json.dump(R,open(f'{b}/redo.json','w'));print(len(R))
