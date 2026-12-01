import json, glob, collections
from math import comb
D='/tmp/claude-0/-home-claude/130240c2-80b7-5164-ae5a-d50c2a7a6afa/scratchpad/kor_v2'
an=json.load(open('/root/puan/kor_v2_anahtar.json')); r=json.load(open('/root/puan/ref.json')); S=set(r['S'])
kp={}
for f in sorted(glob.glob(D+'/puan*.json')): kp.update(json.load(open(f)))
print('puan', len(kp), '/', len(an))
G={}
for no,(sid,sv) in an.items():
    if no in kp: G[(sid,sv)]=kp[no]
P={'D':1,'K':.5}
ids=sorted({s for s,_ in G}); ic=[s for s in ids if s in S]; kd=[s for s in ids if s not in S]
def surum(ad):
    out={}
    for s in ids:
        if ad=='v1e': out[s]=G.get((s,'esik2')) or G[(s,'v1')]
        else: out[s]=G[(s,ad)]
    return out
def p(n,k): return min(1,2*sum(comb(n,i) for i in range(k,n+1))/2**n) if n else 1
V={a:surum(a) for a in ['v1','v1e','v2']}
for a,m in V.items():
    sc=100*sum(P.get(m[s]['kod'],0) for s in ic)/len(ic)
    st=100*sum(1 if (m[s]['kod']=='D' and not m[s]['kucuk_eksik']) else .5 if m[s]['kod'] in 'DK' else 0 for s in ic)/len(ic)
    print(f"{a}: kapsam içi {sc:.1f} | katı {st:.1f} | {dict(collections.Counter(m[s]['kod'] for s in ic))} | küçük eksik {sum(m[s]['kucuk_eksik'] for s in ic)} | kapsam dışı D {sum(m[s]['kod']=='D' for s in kd)}/{len(kd)}")
def kiyas(a,b,etk):
    up=[s for s in ic if P.get(V[b][s]['kod'],0)>P.get(V[a][s]['kod'],0)]; dn=[s for s in ic if P.get(V[b][s]['kod'],0)<P.get(V[a][s]['kod'],0)]
    print(f"{etk}: iyileşen {len(up)}, kötüleşen {len(dn)}, p={p(len(up)+len(dn),max(len(up),len(dn))):.3f}")
    return up,dn
kiyas('v1','v1e','eşik etkisi')
up,dn=kiyas('v1e','v2','talimat v2 etkisi (aynı eşik)')
print('İYİLEŞEN:'); [print(' ',s,V['v1e'][s]['kod'],'→',V['v2'][s]['kod'],'|',V['v2'][s]['gerekce'][:120]) for s in up]
print('KÖTÜLEŞEN:'); [print(' ',s,V['v1e'][s]['kod'],'→',V['v2'][s]['kod'],'|',V['v2'][s]['gerekce'][:120],' ||eski:',V['v1e'][s]['gerekce'][:80]) for s in dn]
print('KAPSAM DIŞI:'); [print(' ',s,V['v1'][s]['kod'],V['v1e'][s]['kod'],V['v2'][s]['kod'],'|',V['v2'][s]['gerekce'][:100]) for s in kd]
# test-tekrar: v1 şimdi vs D28 kör
D28=json.load(open('/tmp/claude-0/-home-claude/130240c2-80b7-5164-ae5a-d50c2a7a6afa/scratchpad/kor_tam/birlesik.json'))
d28={x['sid']:x['kor'] for x in D28 if x['m']=='gemma'}
print('v1 tekrar uyumu (D28 kör vs şimdi):', sum(d28[s]==V['v1'][s]['kod'] for s in ids),'/',len(ids), '| D28 kapsam içi', round(100*sum(P.get(d28[s],0) for s in ic)/len(ic),1))
json.dump({f"{s}|{sv}":g for (s,sv),g in G.items()},open(D+'/birlesik.json','w'),ensure_ascii=False,indent=0)
