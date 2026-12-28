"""Where the rule's seat errors sit, given the true regional votes: by nation, and wrong seats by type."""
from lib import *
pairs = load()
tot = {"Scotland": 0, "Wales": 0, "England": 0}; wr = {"Scotland": 0, "Wales": 0, "England": 0}; ns = dict(tot)
for p in pairs:
    x = project(p); w = x.argmax(1); line = []
    for nat in tot:
        m = np.array([(p.regions[r] == nat) if nat != "England" else (p.regions[r] not in ("Scotland", "Wales", "Northern Ireland")) for r in p.region])
        mis = int(np.abs(np.bincount(w[m], minlength=9) - np.bincount(p.winner[m], minlength=9)).sum() // 2)
        tot[nat] += mis; wr[nat] += int((w[m] != p.winner[m]).sum()); ns[nat] += int(m.sum()); line.append(f"{nat} {mis}/{int((w[m] != p.winner[m]).sum())}")
    print(p.label, "net misallocated / wrong seats:", "  ".join(line))
print("ten-election totals, net misallocated within nation:", tot, " wrong seats:", wr, " seat-elections:", ns)
print("wrong seats per 100:", {k: round(100 * wr[k] / ns[k], 1) for k in wr})
