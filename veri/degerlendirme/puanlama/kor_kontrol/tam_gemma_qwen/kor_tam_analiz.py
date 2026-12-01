import json, glob, collections
D='/tmp/claude-0/-home-claude/130240c2-80b7-5164-ae5a-d50c2a7a6afa/scratchpad/kor_tam'
an=json.load(open('/root/puan/kor_tam_anahtar.json')); n=json.load(open('/root/puan/notlar.json'))
r=json.load(open('/root/puan/ref.json')); S=set(r['S'] if isinstance(r['S'],dict) else [x['ID'] for x in r['S']])
c=json.load(open('/root/puan/cevaplar.json'))
kp={}
for f in sorted(glob.glob(D+'/puan*.json')): kp.update(json.load(open(f)))
print('kör puan sayısı', len(kp))
P={'D':1,'K':.5}
def sc(L): return 100*sum(P.get(x,0) for x in L)/len(L) if L else float('nan')
grp=lambda x:{'D':'D','K':'K'}.get(x,'0')
rows=[]
for no,(sid,m) in an.items():
    if no not in kp: continue
    rows.append(dict(no=no,sid=sid,m=m,ben=n[sid][m][0],kor=kp[no]['kod'],ke=kp[no]['kucuk_eksik'],ic=sid in S,
                     esik=c[m][sid].get('esik_ile_reddedildi')))
for m in ['gemma','qwen']:
    R=[x for x in rows if x['m']==m and x['ic']]; O=[x for x in rows if x['m']==m and not x['ic']]
    ke=sum(x['ke'] for x in R)
    strict=100*sum(1 if (x['kor']=='D' and not x['ke']) else .5 if x['kor'] in('K','D') else 0 for x in R)/len(R) if R else 0
    print(f"{m}: kapsam içi n={len(R)} ben {sc([x['ben'] for x in R]):.1f} | kör {sc([x['kor'] for x in R]):.1f} | kör-katı(küçük eksik=K) {strict:.1f} | küçük eksik {ke}")
    print('   ben ', collections.Counter(x['ben'] for x in R)); print('   kör ', collections.Counter(x['kor'] for x in R))
    print(f"   kapsam dışı n={len(O)} ben D={sum(x['ben']=='D' for x in O)} kör D={sum(x['kor']=='D' for x in O)}")
    print(f"   birebir uyum {sum(x['ben']==x['kor'] for x in R+O)}/{len(R+O)}")
# kappa D/K/0
A=[(grp(x['ben']),grp(x['kor'])) for x in rows]; N=len(A); cats='DK0'
po=sum(a==b for a,b in A)/N; pe=sum((sum(a==k for a,_ in A)/N)*(sum(b==k for _,b in A)/N) for k in cats)
print(f"genel uyum {po*100:.1f}% kappa {(po-pe)/(1-pe):.3f}")
print('çapraz (ben→kör):', collections.Counter(f"{x['ben']}→{x['kor']}" for x in rows if x['ben']!=x['kor']))
# her iki modelin aynı soruda kör kıyası (eşleştirilmiş)
ids=[s for s in S]; kb={(x['sid'],x['m']):x for x in rows}
g=q=t=0
for s in ids:
    a,b=kb.get((s,'gemma')),kb.get((s,'qwen'))
    if a and b:
        va,vb=P.get(a['kor'],0),P.get(b['kor'],0); g+=va>vb; q+=vb>va; t+=va==vb
print(f"kör, aynı soruda: gemma daha iyi {g}, qwen daha iyi {q}, eşit {t}")
# 48'lik önceki körle tekrar tutarlılığı
ka=json.load(open('/root/puan/kor_anahtar.json')); k48=json.load(open('/tmp/claude-0/-home-claude/130240c2-80b7-5164-ae5a-d50c2a7a6afa/scratchpad/kor/kor_puanlar.json'))
tt=[(k48[b]['kod'],kb[(s,m)]['kor']) for b,(s,m) in ka.items() if (s,m) in kb]
print(f"önceki kör ile tekrar uyumu (gemma/qwen ortak): {sum(a==b for a,b in tt)}/{len(tt)}")
json.dump(rows,open(D+'/birlesik.json','w'),ensure_ascii=False,indent=0)
