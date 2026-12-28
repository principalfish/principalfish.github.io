import sqlite3,collections,logging
logging.disable(50)
from importers.polls.holyrood import holyrood_wikipedia_import as m
S='/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/b4c4b50e-392d-40fe-a73e-303814b1d9a5/scratchpad/wiki/'
c=sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro",uri=True)
print(c.execute("select source_url,count(*) from polls p join pollsters s on s.id=p.pollster_id where s.identifier like '%holyrood%' group by 1").fetchall())
for y,like in (('2026','%2026%'),('next','%next%')):
  html=open(S+f'Opinion_polling_for_the_{y}_Scottish_Parliament_election.html').read()
  for b in ('constituency','list'):
    P=m.parse_polls(html,b)
    st=collections.defaultdict(list)
    for i,ident,a,z,n in c.execute("select p.id,s.identifier,substr(p.fieldwork_start,1,10),substr(p.fieldwork_end,1,10),p.sample_size from polls p join pollsters s on s.id=p.pollster_id where p.source_url like ? and s.identifier like ?",(like,'%_holyrood_list' if b=='list' else '%_holyrood')):
        rows={k:v for k,v in c.execute("select pa.name,r.percentage from poll_rows r join parties pa on pa.id=r.party_id where poll_id=?",(i,))}
        st[(ident,a,z)].append((i,n,rows))
    keys=[(m._pollster_identifier(p.pollster_name,b),str(p.fieldwork_start)[:10],str(p.fieldwork_end)[:10]) for p in P]
    pk=collections.Counter(keys)
    print('==',y,b,'page',len(P),'stored',sum(map(len,st.values())),'page dup keys',[k for k,v in pk.items() if v>1],'stored dup keys',[(k,[x[0] for x in v]) for k,v in st.items() if len(v)>1])
    ch=[];same=0;size=0;new=[]
    for k,p in zip(keys,P):
        if k not in st: new.append((k,p.party_percentages)); continue
        i,n,rows=st[k][0]
        if n!=p.sample_size: size+=1
        if rows!=p.party_percentages: ch.append((i,{q:(rows.get(q),p.party_percentages.get(q)) for q in rows|p.party_percentages if rows.get(q)!=p.party_percentages.get(q)}))
        else: same+=1
    print(' same',same,'size differs',size,'changed',len(ch)); 
    for x in ch: print('   ',x)
    print(' new',len(new)); [print('   ',x) for x in new]
    un=[(k,[(x[0],x[2]) for x in v]) for k,v in st.items() if k not in pk]
    print(' unlisted',len(un)); [print('   ',x) for x in un]
