import re
from owners import close
STOP=re.compile(r'<(?:br|figure|h2|/|(?:div|p|table|ul|img)(?: class="(?:sn|sd|note|q|cs|syn|def|def2|cd|col|mcol|caption|illust|fld|pos|ety|usage|tt|pre)"|[ >](?!class=)))')
def tail(t,z):
    e=z
    while e<len(t):
        w=re.compile(r'\s*').match(t,e).end()
        if re.compile(r'(?:&#x2014;|—)').match(t,w) or STOP.match(t,w) or w==len(t): break
        if t[w]=='<':
            m=re.compile(r'<(\w+)').match(t,w)
            if not m: break
            e=close(t,w) if m[1]=='div' else t.index(f'</{m[1]}>',w)+len(m[1])+3
        else:
            m=re.compile(r'[^<]*').match(t,w)[0];d=re.search(r'\s*(?:&#x2014;|—)\s*$',m);n=t[w+len(m):w+len(m)+40]
            if d and re.match(r'<div class="(?:col|mcol|def2|cs)"',n): m=m[:d.start()];e=w+len(m.rstrip());break
            e=w+len(m.rstrip())
            if t[e:w+len(m)] and STOP.match(t,w+len(m)): break
            if m!=m.rstrip(): e=w+len(m)
    return z+len(t[z:e].rstrip())
