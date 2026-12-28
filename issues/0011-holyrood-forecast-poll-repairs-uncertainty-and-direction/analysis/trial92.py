"""Issue 92's merged code tried on Holyrood. Uses the real rule, average settings and simulation."""
import e2e2
from e2e2 import *
from dataclasses import replace
from models.support.uncertainty import load_uncertainty_config
from models.support import monte_carlo as mc
from models.westminster.poll_average import load_poll_average_config,PollAveraging,cap_pollster_weights
UC=load_uncertainty_config(); PC=load_poll_average_config()
print('config',UC.sigma_nat,UC.sigma_reg,UC.sigma_seat,PC.half_life_days,PC.window_half_lives,PC.min_window_days)
OID=ID['Others']
def avg(polls,asof,kind,pday=None,floor=None):
    """returns averages, kish n"""
    if kind=='old': hl,since=30.0,asof-dt.timedelta(365)
    else:
        a=PollAveraging.for_run(asof,replace(PC,polling_day=pday)); hl,since=a.half_life_days,a.since
        if kind=='slowwin': since=asof-dt.timedelta(365)
    u=[(e,re.sub(r'\W.*','',p.lower()),v) for e,p,v in polls if since<=e<=asof and (floor is None or e>floor)]
    if not u: return None,0,0
    w=[.5**((asof-e).days/hl) for e,_,_ in u]
    if kind!='old':
        t=collections.Counter()
        for (e,p,v),x in zip(u,w): t[p]+=x
        cp=cap_pollster_weights(dict(t),PC); w=[x*cp[p]/t[p] for (e,p,v),x in zip(u,w)]
    ws=collections.Counter(); wt=collections.Counter()
    for (e,p,v),x in zip(u,w):
        for n,y in v.items(): ws[n]+=x*y; wt[n]+=x
    return {n:ws[n]/wt[n] for n in ws},sum(w)**2/sum(x*x for x in w),len(u)
def inputs(cfg,seatv,R,B_nat,Rbase,pol,uni,k):
    pc={ID[n]:v for n,v in pol.items()}
    sw_={p:pc[p]-B_nat.get(p,0) for p in pc}; sw_[OID]=max(0,100-sum(pc.values()))-B_nat.get(OID,0)
    var={p:x*(100-x)/(1000*.8/1.5*max(k,1)) for p,x in pc.items()}
    regs=set(R.values())-{None}
    return mc.build_simulation_inputs(config=cfg,seat_party_vote_totals=seatv,region_by_seat_id=R,party_universe=uni,region_swings={r:sw_ for r in regs},region_baseline_shares=Rbase,region_average_shares={},region_variances={},national_average_shares=pc,national_variances=var,additive_party_ids=[OID])
def model(b,pc,pl,kc,kl,cfg,mode,n=4000,seed=7):
    """mode: flat | region (rule inside regions, as merged) | scotland (Scotland as one area for P0)"""
    c_=replace(cfg,simulations=n) if mode!='flat' else replace(cfg,simulations=n,proportional_fall_start=1-1e-9,proportional_fall_full=1.0,sigma_lambda_fall=0,sigma_lambda_rise=0)
    bc,bl=nat(b['cv']),nat(b['rv']); regs=sorted(b['rv'])
    uni=sorted(set(bc)|set(bl)|{ID[x] for x in pc}|{OID}); 
    uni=[p for p in uni if bc.get(p,0)>.3 or bl.get(p,0)>.3 or p in {ID[x] for x in pc}|{OID}]
    def rb(vs):
        o={}
        for r in regs:
            t=collections.Counter(); 
            for s,v in vs.items():
                if b['R'].get(s,s)==r: t.update(v)
            q=sum(t.values()); o[r]={p:100*x/q for p,x in t.items()}
        return o
    cvR=b['R']; cb=rb(b['cv']); lb={r:{p:100*x/sum(v.values()) for p,x in v.items()} for r,v in b['rv'].items()}
    if mode=='scotland': cb={r:bc for r in regs}; lb2={r:bl for r in regs}
    else: lb2=lb
    ci=inputs(c_,{s:v for s,v in b['cv'].items()},cvR,bc,cb,pc,uni,kc); li=inputs(c_,b['rv'],{r:r for r in regs},bl,lb2,pl,uni,kl)
    nl=[len(b['by'][r]) for r in li.seat_ids]; oi=uni.index(OID); reg_of=ci.seat_region
    def seats(cw,ls):
        S_,K_=cw.shape[0],len(uni); W=np.zeros((S_,len(regs),K_))
        for r in range(len(regs)):
            for q in range(K_): W[:,r,q]=(cw[:,reg_of==r]==q).sum(1)
        T=W.sum(1); ls=ls.copy(); ls[:,:,oi]=0
        order=[li.region_ids.index(x) for x in li.seat_ids]
        for i,r in enumerate(order):
            w=W[:,r].copy()
            for _ in range(nl[i]):
                b_=np.argmax(ls[:,i]/(w+1),1); w[np.arange(S_),b_]+=1; T[np.arange(S_),b_]+=1
        return T
    dc,dl=mc.deterministic_projection(ci,c_),mc.deterministic_projection(li,c_)
    central=seats(dc.winner,dl.share)[0]
    lc=replace(c_,sigma_seat=0.0)
    sc,sl=mc.error_scales(ci,c_,dc.share[0]),mc.error_scales(li,lc,dl.share[0]); a,b2=mc.ErrorStreams.from_seed(seed),mc.ErrorStreams.from_seed(seed); out=[]
    for _ in range(n//1000):
        ec,el=mc.draw_errors(a,sc,1000),mc.draw_errors(b2,sl,1000)
        out.append(seats(mc.project_seats_vectorised(ci,ec,c_).winner,mc.project_seats_vectorised(li,el,lc).share))
    return uni,central,np.concatenate(out),{s:uni[w] for s,w in zip(ci.seat_ids,dc.winner[0])}
def show(uni,cen,D,at=None):
    o=[];hit=tot_=0
    for i in np.argsort(-cen):
        lo,hi=np.percentile(D[:,i],[5,95]); p=uni[i]
        if cen[i]==0 and hi==0 and not(at and at.get(p)): continue
        ac=at.get(p,0) if at is not None else None
        if ac is not None: tot_+=1; hit+=lo<=ac<=hi
        o.append(f"{nm(p)} {int(cen[i])} [{int(lo)}-{int(hi)}]"+(f" act {ac}{'' if lo<=ac<=hi else ' MISS'}" if ac is not None else ''))
    return ', '.join(o),hit,tot_
if __name__=='__main__':
    summ=collections.defaultdict(list)
    cfgs={'west σ':UC,'σreg 3':replace(UC,sigma_reg=3.0)}
    for y,bi,ai,day in PAIRS:
        b,a=load(*bi),load(*ai); P=read(int(y)); acw,alt=actual(a); at=tot(acw,alt); nc,nl_=nat(a['cv']),nat(a['rv']); asof=day-dt.timedelta(1)
        print('\n=====',y)
        A={'actual':(({n:nc.get(ID[n],0) for n in MAIN},1e6,0),({n:nl_.get(ID[n],0) for n in MAIN},1e6,0)),'old avg':(avg(P['c'],asof,'old'),avg(P['l'],asof,'old')),'92 avg':(avg(P['c'],asof,'92',day),avg(P['l'],asof,'92',day))}
        for an,(x,z) in A.items():
            if an!='actual': print(an,'polls used',x[2],'vote err c %.2f l %.2f'%tuple(np.mean([abs(v-q.get(ID[n],0)) for n,v in w[0].items()]) for w,q in ((x,nc),(z,nl_))))
            for m in ('flat','region','scotland'):
                for cn,cf in cfgs.items():
                    if cn!='west σ' and an!='92 avg': continue
                    u,cen,D,cw=model(b,x[0],z[0],x[1],z[1],cf,m); t={p:int(v) for p,v in zip(u,cen)}
                    net=sum(abs(t.get(q,0)-at[q]) for q in set(t)|set(at))/2; s,h,k=show(u,cen,D,at)
                    summ[(an,m,cn)].append((net,sum(cw[s_]!=acw[s_] for s_ in cw),h,k)); print(f"{an:8}{m:9}{cn:7} wrong {net:4.1f} | {s}")
    print('\nSUMMARY  seats wrong 2016/2021/2026, constituencies wrong, ranges held')
    for k,v in summ.items(): print(f"{k[0]:8}{k[1]:9}{k[2]:7}",[x[0] for x in v],sum(x[0] for x in v),'const',sum(x[1] for x in v),'held',sum(x[2] for x in v),'of',sum(x[3] for x in v))
