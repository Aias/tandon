import json,sys
import register
from find import O
B=sys.argv[1];add=json.load(open(f'{O}{B}/add.json'));A=json.load(open(f'{O}{B}/auto.keep.json'));R=json.load(open(f'{O}{B}/reg.keep.json'));a={p['page']:p for p in A};r={p['page']:p for p in R}
if __name__=='__main__':
    for f in add:
        for i in f['drop'] if isinstance(f.get('drop'),list) else [f['drop']] if 'drop' in f else []: r[f['page']]['figures'][i]['match']=0
        if 'rect' not in f: continue
        o={'page':f['page'],'rect':f['rect'],'matte':None,'coverage':0.,'below':'','column':f['column'],'caption':f['caption'],'score':1.}
        n=register.register({'page':f['page'],'figures':[o]})['figures'][0];a[f['page']]['figures'].append(o)
        if f['page'] not in r: r[f['page']]=dict(a[f['page']],figures=[]);R.append(r[f['page']])
        r[f['page']]['figures'].append(n);print(f['page'],len(r[f['page']]['figures'])-1,n['match'],n['rect98'],f['caption'])
    json.dump(A,open(f'{O}auto-{B}.json','w'),ensure_ascii=False,indent=1);json.dump(R,open(f'{O}reg-{B}.json','w'),ensure_ascii=False)
