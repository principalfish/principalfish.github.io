from e2e2 import *
for y,bi,ai,day in PAIRS:
    b,a=load(*bi),load(*ai); nb,na=nat(b['cv']),nat(a['cv'])
    for n in MAIN[:5]:
        p=ID[n]
        if p not in nb or p not in na or na[p]>=nb[p]: continue
        d=na[p]-nb[p]; E=collections.defaultdict(list)
        for r in b['by']:
            ss=[s for s in b['cv'] if b['R'][s]==r and p in b['cv'][s] and p in a['cv'].get(s,{})]
            al=[s for s in b['cv'] if b['R'][s]==r]; R0=100*sum(b['cv'][s].get(p,0) for s in al)/sum(sum(b['cv'][s].values()) for s in al)
            if not R0: continue
            f=min(1,max(0,(min(1,-d/R0)-.1)/.3)); g=min(1,max(0,(min(1,-d/nb[p])-.1)/.3))
            for s in ss:
                x=100*b['cv'][s][p]/sum(b['cv'][s].values()); t=100*a['cv'][s][p]/sum(a['cv'][s].values()); k='strong' if x>=30 else 'other'
                for m,v in (('flat',x+d),('region',x+d+f*(d*x/R0-d)),('scot',x+d+g*(d*x/nb[p]-d))): E[m,'all'].append(abs(max(0,v)-t)); E[m,k].append(abs(max(0,v)-t))
        print(y,SH[n],round(nb[p],1),'->',round(na[p],1),{f'{m}/{k}':(round(float(np.mean(v)),2),len(v)) for (m,k),v in sorted(E.items())})
