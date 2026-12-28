"""Compare YouGov's Sept 2026 MRP constituency table with swing rules applied to the
2024 result AT THE MRP'S OWN REGIONAL SHARES. Read-only on the database.
Usage: python3 -I mrp_vs_swing.py <yougov_csv>
Shows: (1) how proportional the MRP's seat pattern is per party, (2) seats where the MRP
winner differs from flat swing and from an approximation of the site's falling-party rule,
(3) spread compression. One MRP release only: describes that model, not the truth."""
import csv, sqlite3, sys, re, collections, statistics as st

DB = 'file:/home/philiph/dbs/elections.db?mode=ro'
con = sqlite3.connect(DB, uri=True)
rows = con.execute("""select s.seat_name, r.name, p.short_name, v.vote_total, v.elected, v.id
  from votes v join seats s on s.id=v.seat_id join regions r on r.id=s.region_id
  join parties p on p.id=v.party_id where v.election_id=1""").fetchall()
con.execute("select id from elections where id=106277").fetchone()
PMAP = {'conservative':'Con','labour':'Lab','liberaldemocrats':'LD','reformuk':'Ref','SNP':'SNP','green':'Grn','plaidcymru':'PC'}
PARTIES = ['Con','Lab','LD','Ref','SNP','Grn','PC','Oth']
def norm(n): return re.sub(r'[^a-z]', '', n.lower().replace('&','and').replace('ô','o').replace('â','a'))
res = collections.defaultdict(lambda: collections.Counter()); region = {}
for seat, reg, p, v, el, _ in rows:
    res[norm(seat)][PMAP.get(p,'Oth')] += v or 0; region[norm(seat)] = reg
mrp = {}; WN = {}
COL = {'Con':'ConShare','Lab':'LabShare','LD':'LibDemShare','Ref':'ReformShare','SNP':'SNPShare','Grn':'GreenShare','PC':'PlaidShare'}
for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig')):
    d = {k: float(r[c]) for k, c in COL.items()}
    d['Oth'] = float(r['RestoreShare']) + float(r['OthersShare'])
    mrp[norm(r['const_name24'])] = d
    WN[norm(r['const_name24'])] = {'Reform':'Ref','LibDem':'LD','Green':'Grn','Plaid':'PC'}.get(r['WinnerNow'], r['WinnerNow'])
common = [s for s in mrp if s in res]
print('MRP seats', len(mrp), 'matched to DB', len(common), 'unmatched', [s for s in mrp if s not in res][:8])
tot = {s: sum(res[s].values()) for s in common}
sh24 = {s: {p: 100*res[s][p]/tot[s] for p in PARTIES} for s in common}
def winner(d): return max(d, key=d.get)
# Speaker / odd seats: drop where 'Oth' won in 2024 (Speaker, independents) from seat comparisons
keep = [s for s in common if winner(sh24[s]) != 'Oth']
print('kept (2024 winner not Other):', len(keep))
regs = sorted(set(region[s] for s in keep))
def regshare(shares, reg, p):
    ss = [s for s in keep if region[s]==reg]; w = sum(tot[s] for s in ss)
    return sum(shares[s][p]*tot[s] for s in ss)/w
def project(rule):
    out = {}
    for reg in regs:
        ss = [s for s in keep if region[s]==reg]
        for p in PARTIES:
            a, b = regshare(sh24, reg, p), regshare(mrp, reg, p)
            for s in ss:
                x = sh24[s][p]
                flat = x + (b-a); prop = x*b/a if a > 0 else x
                if p == 'Oth': y = x
                elif rule == 'flat' or b >= a: y = flat
                elif rule == 'prop': y = prop
                else:  # site-like: flat if lost <=10% of vote, fully proportional from 40%, linear between
                    loss = 1 - b/a; w = min(1, max(0, (loss-0.10)/0.30)); y = (1-w)*flat + w*prop
                out.setdefault(s, {})[p] = max(0, y)
    return out
def seats_mrp(): return collections.Counter(WN[s] for s in keep)
def seats(shares): return collections.Counter(winner(shares[s]) for s in keep)
print('\nGB shares (2024 vote-weighted): 2024 vs MRP')
W = sum(tot[s] for s in keep)
for p in PARTIES:
    print(f'  {p:4s} {sum(sh24[s][p]*tot[s] for s in keep)/W:5.1f} -> {sum(mrp[s][p]*tot[s] for s in keep)/W:5.1f}')
print('\nSeat totals:        ', dict(seats_mrp()))
for rule in ('flat','site','prop'):
    pr = project(rule); c = seats(pr)
    diff = sum(winner(pr[s]) != WN[s] for s in keep)
    rmse = (sum((pr[s][p]-mrp[s][p])**2 for s in keep for p in ('Con','Lab','LD','Ref','Grn'))/(5*len(keep)))**.5
    print(f'{rule:5s} at MRP regional shares:', {p: c[p] for p in PARTIES}, '| seats with different winner from MRP:', diff, f'| share RMSE vs MRP {rmse:.1f}')
# Proportionality: within-region regression of change on 2024 share, expressed as fraction of the fully proportional slope
print('\nMRP-implied proportionality (0 = flat, 1 = fully proportional), pooled within region:')
for p in ('Lab','Con','LD','Ref','Grn'):
    num = den = 0; pnum = 0
    for reg in regs:
        if reg in ('Scotland','Wales') and p in ('x',): continue
        ss = [s for s in keep if region[s]==reg]
        a, b = regshare(sh24, reg, p), regshare(mrp, reg, p)
        xs = [sh24[s][p] for s in ss]; ys = [mrp[s][p]-sh24[s][p] for s in ss]
        mx, my = st.mean(xs), st.mean(ys)
        num += sum((x-mx)*(y-my) for x, y in zip(xs, ys)); den += sum((x-mx)**2 for x in xs)
        pnum += (b/a - 1)*sum((x-mx)**2 for x in xs)
    slope = num/den; pslope = pnum/den
    print(f'  {p:4s} slope {slope:+.3f}  fully-proportional slope {pslope:+.3f}  fraction {slope/pslope if abs(pslope)>1e-6 else float("nan"):.2f}')
# Compression of spread
print('\nSpread (SD across seats) of party share: 2024 vs MRP vs flat-at-MRP-shares')
fl = project('flat')
for p in ('Lab','Con','LD','Ref','Grn'):
    print(f'  {p:4s} {st.pstdev([sh24[s][p] for s in keep]):5.1f} {st.pstdev([mrp[s][p] for s in keep]):5.1f} {st.pstdev([fl[s][p] for s in keep]):5.1f}')
