"""House effects in the stored Westminster polls (map 2, national rows), read-only.
(1) How big are standing pollster differences? (2) Does removing them make the daily average
steadier? Simple average: 15-day half-life, sqrt(sample) weights; not the site's exact average."""
import sqlite3, datetime as dt, collections
import numpy as np
con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
rows = con.execute("""select p.id, ps.name, p.fieldwork_end, coalesce(p.sample_size,1000), r.party_id, r.percentage
 from polls p join pollsters ps on ps.id=p.pollster_id join poll_rows r on r.poll_id=p.id
 where p.map_id=2 and r.region_id is null and p.seat_id is null and p.fieldwork_end>='2024-07-05'""").fetchall()
names = dict(con.execute("select id,name from parties").fetchall())
polls = {}
for pid, ps, end, n, party, pct in rows:
    d = polls.setdefault(pid, {"ps": ps, "day": dt.date.fromisoformat(end[:10]), "n": n, "v": {}}); d["v"][party] = pct
polls = [p for p in polls.values() if 90 <= sum(p["v"].values()) <= 110]
print("polls", len(polls), "pollsters", len({p["ps"] for p in polls}), "from", min(p["day"] for p in polls), "to", max(p["day"] for p in polls))
PAR = [pid for pid, nm in names.items() if nm in ("Labour", "Conservative", "Reform UK", "Liberal Democrats", "Green", "Reform")]
PAR = [k for k in PAR if sum(k in p["v"] for p in polls) > len(polls) * 0.8]
print("parties", [names[k] for k in PAR])
days = sorted({p["day"] for p in polls}); d0, d1 = days[0], days[-1]
def avg(day, adj=None, excl=None, hl=15.0, window=60):
    num = np.zeros(len(PAR)); den = np.zeros(len(PAR))
    for p in polls:
        age = (day - p["day"]).days
        if age < 0 or age > window or p is excl: continue
        w = 0.5 ** (age / hl) * np.sqrt(p["n"])
        for j, k in enumerate(PAR):
            if k in p["v"]:
                num[j] += w * (p["v"][k] - (adj.get(p["ps"], np.zeros(len(PAR)))[j] if adj else 0)); den[j] += w
    return num / np.where(den > 0, den, np.nan)
# house effect = pollster's mean deviation from the leave-that-poll-out average at its fieldwork end (>=8 polls)
dev = collections.defaultdict(list)
for p in polls:
    a = avg(p["day"], excl=p)
    if np.isnan(a).any(): continue
    dev[p["ps"]].append(np.array([p["v"].get(k, np.nan) for k in PAR]) - a)
house = {ps: np.nanmean(v, 0) for ps, v in dev.items() if len(v) >= 8}
print("\nstanding difference from the all-pollster average, points (pollsters with 8+ polls):")
for ps, h in sorted(house.items(), key=lambda t: -len(dev[t[0]])):
    print(f"  {ps:22s} n={len(dev[ps]):3d}  " + "  ".join(f"{names[k][:6]} {x:+.1f}" for k, x in zip(PAR, h)))
H = np.array(list(house.values())); print("SD across pollsters:", dict(zip([names[k][:6] for k in PAR], np.round(H.std(0, ddof=1), 2))))
resid = np.concatenate([np.array(v) - house[ps] for ps, v in dev.items() if ps in house]); print("SD of one poll around its own pollster's level:", dict(zip([names[k][:6] for k in PAR], np.round(np.nanstd(resid, 0), 2))))
# steadiness of the daily average, last 365 days
end = d1; start = end - dt.timedelta(days=365)
raw = []; adjd = []
for i in range(366):
    day = start + dt.timedelta(days=i); raw.append(avg(day)); adjd.append(avg(day, adj=house))
raw = np.array(raw); adjd = np.array(adjd)
for lag in (1, 7):
    print(f"RMS {lag}-day change in the average, raw vs house-adjusted:", np.round(np.sqrt(np.nanmean((raw[lag:] - raw[:-lag]) ** 2, 0)), 3), np.round(np.sqrt(np.nanmean((adjd[lag:] - adjd[:-lag]) ** 2, 0)), 3))
# 'roughness': deviation of the daily series from its own 29-day centred mean
def rough(x):
    k = 14; sm = np.array([np.nanmean(x[max(0, i - k): i + k + 1], 0) for i in range(len(x))]); return np.sqrt(np.nanmean((x - sm)[k:-k] ** 2, 0))
print("roughness (RMS gap from own 29-day mean), raw vs adjusted:", np.round(rough(raw), 3), np.round(rough(adjd), 3))
print("mean level shift from adjusting (adjusted minus raw):", np.round(np.nanmean(adjd - raw, 0), 2))
