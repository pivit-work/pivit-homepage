import json,re,sys
D=sys.argv[1] if len(sys.argv)>1 else "."
HAN=re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
L=json.load(open(D+'/ko.json')); ko={i:t for i,_,_,t in L}
import glob
E={}
for f in sorted(glob.glob(D+'/en_*.txt')):
    if f.endswith('pieces.txt'): continue
    for l in open(f).read().splitlines():
        if l: i,e=l.split('|',1); assert int(i) not in E,i; E[int(i)]=e
P=dict(l.rsplit('|',1) for l in open(D+'/en_pieces.txt').read().splitlines() if l)
strip=lambda x:re.sub(r"\s+"," ",re.sub(r"<[^>]+>","",x)).strip()
T={strip(t):i for i,t in ko.items() if i in E}
def comp(s):
    if s in T or s in P: return True
    return any(s[j]==' ' and (s[:j] in T or s[:j] in P) and comp(s[j+1:]) for j in range(len(s)))
def pieces(t):  # 태그로 시작하고 태그로 끝나면 글자 조각별로 옮긴다
    return t.startswith('<') and t.endswith('>') and all(x.strip() in P for x in re.split(r"<[^>]+>",t) if HAN.search(x))
miss={}
for i,k,p,t in L:
    if i in E or t in P or pieces(t) or comp(strip(t)): continue
    miss.setdefault(p,[]).append(i)
tag=lambda s:sorted(re.findall(r"<[^>]+>",s))
for i,e in E.items():
    if HAN.search(e): print("한글 남음",i,e[:60])
    if tag(e)!=tag(ko[i]): print("태그 다름",i,tag(ko[i]),tag(e))
print("옮긴 토막",len(E),"조각",len(P)); [print("빠짐",p,len(v),v) for p,v in miss.items()]
