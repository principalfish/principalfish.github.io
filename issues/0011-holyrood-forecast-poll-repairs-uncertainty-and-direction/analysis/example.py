from e2e2 import *
b=load(100003,4517,12); a=load(100015,101288,12); nb,na=nat(b['cv']),nat(a['cv'])
rn=dict(c.execute("select id,name from regions")); sn=dict(c.execute("select id,seat_name from seats"))
for P_ in ('Conservative','Scottish National Party'):
    p=ID[P_]; d=na[p]-nb[p]; print(P_,round(nb[p],1),round(na[p],1),'swing',round(d,1))
    for r in b['by']:
        ss=[s for s in b['cv'] if b['R'][s]==r]; R0=100*sum(b['cv'][s].get(p,0) for s in ss)/sum(sum(b['cv'][s].values()) for s in ss)
        f=min(1,max(0,(min(1,-d/R0)-.1)/.3)); rows=[]
        for s in ss:
            x=100*b['cv'][s].get(p,0)/sum(b['cv'][s].values()); y=100*a['cv'][s].get(p,0)/sum(a['cv'][s].values())
            rows.append((round(x,1),'flat',round(max(0,x+d),1),'rule',round(max(0,x+d+f*(d*x/R0-d)),1),'actual',round(y,1),sn[s]))
        rows.sort(); print(' ',rn[r],'region',round(R0,1),'f',round(f,2)); [print('    ',q) for q in (rows[0],rows[1],rows[-2],rows[-1])]
