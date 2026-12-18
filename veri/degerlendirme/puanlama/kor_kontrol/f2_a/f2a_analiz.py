import json,glob,collections,math
an=json.load(open("kor_f2a_anahtar.json")); pu={}
for f in glob.glob("puan*.json"): pu.update(json.load(open(f)))
G=collections.defaultdict(dict)
for g,(i,m) in an.items(): G[i][m]=pu[g]
def s(v,k): return (0.5 if (k and v["kucuk_eksik"]) else 1) if v["kod"]=="D" else (0.5 if v["kod"]=="K" else 0)
ids=sorted(G); S=[i for i in ids if i.startswith("S")]; K=[i for i in ids if i.startswith("K")]
def rap(sub,ad):
    for m in ("taban","a"):
        c=collections.Counter(G[i][m]["kod"] for i in sub)
        print(f"{ad:12s} {m:6s} n={len(sub):3d} | normal {100*sum(s(G[i][m],0) for i in sub)/len(sub):5.1f} | katı {100*sum(s(G[i][m],1) for i in sub)/len(sub):5.1f} | "+" ".join(f"{k}{c[k]}" for k in "DKYUR"))
rap(ids,"TÜMÜ (133)"); rap(S,"kapsam içi"); rap(K,"kapsam dışı")
def isaret(k):
    iyi=[i for i in ids if s(G[i]["a"],k)>s(G[i]["taban"],k)]; kot=[i for i in ids if s(G[i]["a"],k)<s(G[i]["taban"],k)]
    n=len(iyi)+len(kot); m=min(len(iyi),len(kot)); p=min(1,2*sum(math.comb(n,j) for j in range(m+1))/2**n) if n else 1
    return iyi,kot,p
for k,ad in ((0,"normal"),(1,"katı")):
    iyi,kot,p=isaret(k); print(f"{ad}: A daha iyi {len(iyi)} | A daha kötü {len(kot)} | eşit {len(ids)-len(iyi)-len(kot)} | işaret testi p={p:.3f}")
iyi,kot,_=isaret(0)
print("A iyi:",iyi); print("A kötü:",kot)
for m in ("taban","a"):
    print(m,"hata türleri:",collections.Counter(G[i][m].get("hata_turu") for i in ids if G[i][m]["kod"]!="D").most_common(), "| küçük eksik:",sum(G[i][m]["kucuk_eksik"] for i in ids if G[i][m]["kod"]=="D"))
for i in K+[x for x in ("S137","S185") if x in G]:
    print(i,{m:(G[i][m]["kod"],G[i][m]["gerekce"][:110]) for m in ("taban","a")})
print("--- A'nın kötüleştiği sorular")
for i in kot: print(i, G[i]["taban"]["kod"],"→",G[i]["a"]["kod"],f"[{G[i]['a'].get('hata_turu')}]",G[i]["a"]["gerekce"][:150])
print("--- A'nın iyileştiği sorular")
for i in iyi: print(i, G[i]["taban"]["kod"],f"[{G[i]['taban'].get('hata_turu')}]","→",G[i]["a"]["kod"],G[i]["taban"]["gerekce"][:120])
