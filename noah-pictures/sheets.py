import glob,json,os,sys
from PIL import Image,ImageDraw,ImageFont
from find import O
B=sys.argv[1];W,H,N,GAP=1900,2000,12,14;F=ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',19)
def cell(r):
    n=r['id'].replace(':','-');a=Image.open(f'{O}{B}/check/{n}.png').convert('RGB');b=Image.open(f'{O}crops/{n}-clean.png').convert('RGB');z=min(.62,(W-6)/(a.width+b.width*.8+8),1100/a.height);f=lambda i,q:i.resize((max(1,round(i.width*q)),max(1,round(i.height*q))),Image.LANCZOS)
    a,b=f(a,z),f(b,z*.8);t=r['id']+('  !' if r['warnings'] else '');c=Image.new('RGB',(max(a.width+b.width+6,int(F.getlength(t))+8),max(a.height,b.height)+24),(200,215,235));c.paste(a,(0,24));c.paste(b,(a.width+6,24));ImageDraw.Draw(c).text((3,2),t,fill=(0,0,150),font=F);return c
def lay(cells):
    out=[];x=y=h=0
    for c in cells:
        if x and x+c.width>W: x=0;y+=h+GAP;h=0
        out.append((c,x,y));x+=c.width+GAP;h=max(h,c.height)
    return out,y+h
if __name__=='__main__':
    R=[json.loads(l) for l in open(f'{O}{B}/work.jsonl')];S=[];cur=[]
    for r in R:
        c=cell(r)
        if cur and (len(cur)==N or lay([x for _,x in cur]+[c])[1]>H): S.append(cur);cur=[]
        cur.append((r['id'],c))
    S.append(cur);[os.remove(f) for f in glob.glob(f'{O}{B}/sheet-*.png')];idx={}
    for i,s in enumerate(S,1):
        P,h=lay([c for _,c in s]);im=Image.new('RGB',(W,h),'white');[im.paste(c,(x,y)) for c,x,y in P];n=f'sheet-{i:02d}.png';im.save(f'{O}{B}/{n}',optimize=True);idx[n]=[k for k,_ in s]
    json.dump(idx,open(f'{O}{B}/sheets.json','w'),indent=1);print(len(S),'sheets',sorted({len(s) for s in S}),'tallest',max(lay([c for _,c in s])[1] for s in S))
