import json,re,sys
S=sys.argv[1]; b=json.load(open(S+"/before.json")); a=json.load(open(S+"/after.json"))
print("tables same set:", b.keys()==a.keys())
for t in b: print(t, b[t]["n"], a[t]["n"], "same" if b[t]["sha"]==a[t]["sha"] else "CHANGED")
def by(d,t,k):
    o={}
    for r in d[t]["rows"]: o.setdefault(r[k],[]).append(r[1:] if t!="polls" else r)
    return {i:sorted(v,key=repr) for i,v in o.items()}
ch=set()
for t,k in (("polls",0),("poll_rows",1),("poll_bases",1)):
    x,y=by(b,t,k),by(a,t,k); d={i for i in x.keys()|y.keys() if x.get(i)!=y.get(i)}
    print(t,"polls differing:",len(d)); ch|=d
bp={r[0] for r in b["polls"]["rows"]}; ap={r[0] for r in a["polls"]["rows"]}
print("removed",sorted(bp-ap),"added",sorted(ap-bp)); ch-=bp-ap
m={r[0]:r[2] for r in b["polls"]["rows"]}
print("changed polls",len(ch),"map ids",{m[i] for i in ch})
print("orphans",[sum(r[1] not in ap for r in a[t]["rows"]) for t in("poll_rows","poll_bases")])
json.dump(sorted(ch),open(S+"/changed.json","w"))
