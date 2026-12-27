import sys; sys.argv=['x','2026-12-22']
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('now1.py').read())
op={i for (i,) in con.execute("select id from pollsters where name='Opinium'")}
opp={p for p,ps,_ in polls if ps in op}
ids={v:k for k,v in NAMES.items()}
snp,pc=[i for i,n in con.execute("select id,name from parties where name in ('Scottish National Party','Plaid Cymru') order by name desc")]
sc,wa=reg_id['Scotland'],reg_id['Wales']
import copy
BAD=[227,226,225,224,1074]
orig=copy.deepcopy(dict(allrows))
print('party ids',snp,pc,'| columns',[NAMES[P[k]] for k in show])
dates=[r[0] for r in con.execute("select distinct election_date from elections where type='model_uns' and election_date>='2024-10-04' order by 1")]
pick=[d for d in dates if d[8:]in('01','15')]+[dates[-1]]
for d in pick:
    a=dt.date.fromisoformat(d); out=[]
    for fix in (0,1,2):
        allrows.clear(); allrows.update(copy.deepcopy(orig))
        if fix:
            for p in opp:
                for k in list(allrows[p]):
                    if k[1] in (snp,pc): del allrows[p][k]
        if fix==2:
            for p in BAD: allrows[p]={k:v for k,v in allrows[p].items() if k[0] is None}
        av=averages(a); dd,_=swings(av); out.append((av.get((sc,snp),0),av.get((wa,pc),0),seats(project(dd))))
    o,f,h=out; m=[int(h[2][k])-int(o[2][k]) for k in show]; print(d,'today',[int(o[2][k]) for k in show],'opinium',[int(f[2][k]) for k in show],'+ipsos',[int(h[2][k]) for k in show])
