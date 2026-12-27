import json,glob,collections,math
an=json.load(open("kor_g100_anahtar.json")); pu={}
for f in glob.glob("puan*.json"): pu.update(json.load(open(f)))
G=collections.defaultdict(dict)
for g,(i,m) in an.items(): G[i][m]=pu[g]
S={x["id"]:x for x in map(json.loads,open("../../../../ft/f2/gercek_100_beklenen.jsonl"))}
def s(v,k): return (0.5 if (k and v["kucuk_eksik"]) else 1) if v["kod"]=="D" else (0.5 if v["kod"]=="K" else 0)
ids=sorted(G)
def rap(sub,ad):
    for m in ("taban","a","b"):
        c=collections.Counter(G[i][m]["kod"] for i in sub)
        print(f"{ad:14s} {m:6s} n={len(sub):3d} | normal {100*sum(s(G[i][m],0) for i in sub)/len(sub):5.1f} | katı {100*sum(s(G[i][m],1) for i in sub)/len(sub):5.1f} | "+" ".join(f"{k}{c[k]}" for k in "DKYUR"))
rap(ids,"TÜMÜ (88)")
for d in ("tam","kismi","yonlendirme","yok"):
    sub=[i for i in ids if S[i]["durum"]==d]
    if sub: rap(sub,d)
def isaret(m,k):
    iyi=[i for i in ids if s(G[i][m],k)>s(G[i]["taban"],k)]; kot=[i for i in ids if s(G[i][m],k)<s(G[i]["taban"],k)]
    n=len(iyi)+len(kot); mm=min(len(iyi),len(kot)); p=min(1,2*sum(math.comb(n,j) for j in range(mm+1))/2**n) if n else 1
    return iyi,kot,p
for m in ("a","b"):
    for k,ad in ((0,"normal"),(1,"katı")):
        iyi,kot,p=isaret(m,k); print(f"{m} {ad}: iyi {len(iyi)} | kötü {len(kot)} | p={p:.3f}")
for m in ("taban","a","b"): print(m,"hata:",collections.Counter(G[i][m].get("hata_turu") for i in ids if G[i][m]["kod"]!="D").most_common())
# özdeş metinli cevaplara aynı kod verilmiş mi (puanlayıcı içi tutarlılık)
D="../../../cevaplar/gelistirme_gemma4-e4b-qat_rag5_"
M={m:{r["id"]:r["cevap"] for r in map(json.loads,open(D+f"g100{e}.jsonl"))} for m,e in (("taban","taban"),("a","a2"),("b","b2"))}
ay=[(i,x,y) for i in ids for x,y in (("taban","a"),("taban","b"),("a","b")) if M[x][i]==M[y][i]]
print("aynı metin çiftleri",len(ay),"aynı kod",sum(G[i][x]["kod"]==G[i][y]["kod"] for i,x,y in ay))
iyi,kot,_=isaret("a",0)
print("--- A kötü:"); [print(" ",i,S[i]["durum"],G[i]["taban"]["kod"],"→",G[i]["a"]["kod"],f"[{G[i]['a'].get('hata_turu')}]",G[i]["a"]["gerekce"][:120]) for i in kot]
print("--- A iyi:"); [print(" ",i,S[i]["durum"],G[i]["taban"]["kod"],f"[{G[i]['taban'].get('hata_turu')}]","→",G[i]["a"]["kod"]) for i in iyi]
