import json,glob,collections,math
def yukle(d,ak):
    an=json.load(open(f"{d}/{ak}")); pu={}
    for f in glob.glob(f"{d}/puan*.json"): pu.update(json.load(open(f)))
    G=collections.defaultdict(dict)
    for g,(i,m) in an.items(): G[i][m]=pu[g]
    return G
G=yukle(".","kor_f2b_anahtar.json"); GA=yukle("../f2_a","kor_f2a_anahtar.json")
def s(v,k): return (0.5 if (k and v["kucuk_eksik"]) else 1) if v["kod"]=="D" else (0.5 if v["kod"]=="K" else 0)
ids=sorted(G); S=[i for i in ids if i.startswith("S")]; K=[i for i in ids if i.startswith("K")]
def rap(sub,ad):
    for m in ("taban","b"):
        c=collections.Counter(G[i][m]["kod"] for i in sub)
        print(f"{ad:12s} {m:6s} n={len(sub):3d} | normal {100*sum(s(G[i][m],0) for i in sub)/len(sub):5.1f} | katı {100*sum(s(G[i][m],1) for i in sub)/len(sub):5.1f} | "+" ".join(f"{k}{c[k]}" for k in "DKYUR"))
rap(ids,"TÜMÜ"); rap(S,"kapsam içi"); rap(K,"kapsam dışı")
def isaret(k):
    iyi=[i for i in ids if s(G[i]["b"],k)>s(G[i]["taban"],k)]; kot=[i for i in ids if s(G[i]["b"],k)<s(G[i]["taban"],k)]
    n=len(iyi)+len(kot); m=min(len(iyi),len(kot)); p=min(1,2*sum(math.comb(n,j) for j in range(m+1))/2**n) if n else 1
    return iyi,kot,p
for k,ad in ((0,"normal"),(1,"katı")):
    iyi,kot,p=isaret(k); print(f"{ad}: B iyi {len(iyi)} | B kötü {len(kot)} | eşit {len(ids)-len(iyi)-len(kot)} | p={p:.3f}")
for m in ("taban","b"):
    print(m,"hata:",collections.Counter(G[i][m].get("hata_turu") for i in ids if G[i][m]["kod"]!="D").most_common())
iyi,kot,_=isaret(0)
print("--- B kötü"); [print(i,G[i]["taban"]["kod"],"→",G[i]["b"]["kod"],f"[{G[i]['b'].get('hata_turu')}]",G[i]["b"]["gerekce"][:130]) for i in kot]
print("--- B iyi"); [print(i,G[i]["taban"]["kod"],f"[{G[i]['taban'].get('hata_turu')}]","→",G[i]["b"]["kod"]) for i in iyi]
print("--- R kodları:",[(i,m) for i in ids for m in ("taban","b") if G[i][m]["kod"]=="R"])
# puanlayıcı tutarlılığı: taban cevabı iki turda da puanlanan sorular
ort=[i for i in ids if i in GA]
ayni=sum(G[i]["taban"]["kod"]==GA[i]["taban"]["kod"] for i in ort)
# Cohen kappa
c1=[GA[i]["taban"]["kod"] for i in ort]; c2=[G[i]["taban"]["kod"] for i in ort]
po=ayni/len(ort); f1=collections.Counter(c1); f2=collections.Counter(c2); pe=sum(f1[k]*f2[k] for k in "DKYUR")/len(ort)**2
print(f"tutarlılık: taban cevabı iki turda puanlanan {len(ort)} soru | aynı kod {ayni} (%{100*po:.0f}) | Cohen kappa {(po-pe)/(1-pe):.2f}")
print("taban puan farkı (aynı sorular): A turu normal",round(100*sum(s(GA[i]['taban'],0) for i in ort)/len(ort),1),"| B turu",round(100*sum(s(G[i]['taban'],0) for i in ort)/len(ort),1))
