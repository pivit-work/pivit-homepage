import re,sys,json,os
D=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(D,"..","..","")
PAGES=["index.html"]+[p+"/index.html" for p in "resource okr one-on-one feedback snippet approval eval meetings org-chart philosophy compare pricing".split()]
INLINE={"br","strong","b","em","span","a","code","i","small","sup","mark","u","wbr","sub"}
HAN=re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
norm=lambda x:re.sub(r"\s+"," ",x).strip()
ids={};order=[]
def add(kind,k,p):
    k=norm(k)
    if k not in ids: ids[k]=[len(order),kind,p]; order.append(k)
for p in PAGES:
    s=open(R+p).read()
    s=re.sub(r"<!--.*?-->","",s,flags=re.S)
    lds=re.findall(r'<script type="application/ld\+json">(.*?)</script>',s,flags=re.S)
    b=re.sub(r"<(script|style)\b.*?</\1>","\x00",s,flags=re.S)
    cur=""
    for tok in re.split(r"(<[^>]+>|\x00)",b):
        m=re.match(r"</?([a-zA-Z0-9]+)",tok)
        if tok=="\x00" or (m and m[1].lower() not in INLINE):
            if HAN.search(re.sub(r"<[^>]+>","",cur)): add("t",cur,p)
            cur=""
        else: cur+=tok
    for m in re.finditer(r'\s(alt|aria-label|content|title|placeholder|data-[a-z-]+|value|label)="([^"]*)"',b):
        if HAN.search(m[2]): add("a",m[2],p)
    def walk(o):
        if isinstance(o,str):
            if HAN.search(o): add("j",o,p)
        elif isinstance(o,list): [walk(x) for x in o]
        elif isinstance(o,dict): [walk(x) for x in o.values()]
    for l in lds: walk(json.loads(l))
json.dump([[i,ids[k][1],ids[k][2],k] for i,k in enumerate(order)],open(os.path.join(D,"ko.json"),"w"),ensure_ascii=False,indent=0)
if __name__=="__main__":
    from collections import Counter
    print(len(order),Counter(v[2] for v in ids.values()),sum(map(len,order)))
