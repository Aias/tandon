cd "$(dirname "$0")"; b=$1; shift; export BATCH=$b OMP_NUM_THREADS=1
python3 - "$b" "$@" <<'P'
import json,sys
b,*p=sys.argv[1:];json.dump([x for x in json.load(open(f'auto-{b}.json')) if x['page'] in p],open(f'auto-one-{b}.json','w'));json.dump([x for x in json.load(open(f'reg-{b}.json')) if x['page'] in p],open(f'reg-one-{b}.json','w'))
P
cp $b/redo.json $b/redo-safe.json; cp $b/not-cut.json $b/not-cut-safe.json 2>/dev/null; cp $b/cut.log $b/cut-safe.log
bash dbg.sh batch.py auto-one-$b.json reg-one-$b.json final-one-$b.json --no-ask > $b/one.log 2>&1; tail -1 $b/one.log
python3 - "$b" <<'P'
import json,sys,shutil
b=sys.argv[1];N={o['id']:o for o in json.load(open(f'final-one-{b}.json'))};F=json.load(open(f'final-{b}.json'));ids=[o['id'] for o in F]
print('ids of the page that the batch has under another name:',[i for i in N if i not in ids])
json.dump([N.get(o['id'],o) for o in F],open(f'final-{b}.json','w'),ensure_ascii=False)
A=json.load(open(f'{b}/redo-safe.json'));json.dump(A,open(f'{b}/redo.json','w'))
P
cp $b/cut-safe.log $b/cut.log; cp $b/not-cut-safe.json $b/not-cut.json 2>/dev/null; true
