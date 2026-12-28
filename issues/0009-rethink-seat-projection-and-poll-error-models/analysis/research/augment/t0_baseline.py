from lib import *
pairs = load(); tot = 0; flat = 0
for p in pairs:
    s = seats(project(p)); m = misalloc(s, p.actual); tot += m
    f = misalloc(seats(project(p, start=1.0, full=2.0)), p.actual); flat += f
    print(p.label, len(p.names), p.regions[:3], m, f, dict(zip(PARTIES, s)), dict(zip(PARTIES, p.actual)))
print("total rule", tot, "flat", flat)
