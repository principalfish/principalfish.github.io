"""Try fetch_parsed_poll for the index rows of one pollster; print outcome."""
import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runlib  # noqa: E402

pid = sys.argv[1]
idx = json.loads((runlib.fetchlib.ROOT / "index.json").read_text())
mod = runlib.MODULES[pid]
for r in idx:
    if r["pollster_id"] != pid or r["is_mrp"]:
        continue
    url = r["source_url"]
    print("==", r["fieldwork_end"], r["client"], r["sample_size"], url)
    try:
        try:
            p = mod.fetch_parsed_poll(url, year_hint=2024)
        except TypeError:
            p = mod.fetch_parsed_poll(url)
    except Exception as e:  # noqa: BLE001
        print("   FAIL", type(e).__name__, str(e)[:300])
        if "-v" in sys.argv:
            traceback.print_exc()
        continue
    d = p.model_dump()
    print("   OK", d["fieldwork_start"], d["fieldwork_end"], d["sample_size"])
    for k in ("party_percentages", "party_macro_percentages", "party_region_percentages"):
        if k in d:
            first = True
            for party, v in d[k].items():
                if isinstance(v, dict):
                    if first:
                        print("     ", k[6:12], "keys:", list(v))
                        first = False
                    print("       ", f"{party[:14]:14}", " ".join(f"{x:g}" for x in v.values()))
                else:
                    print("     ", k[6:12], f"{party[:14]:14}", v)
    print("     bases", len(d["bases"]), [(b["unweighted_n"], b["weighted_n"]) for b in d["bases"]][:14], {str(b["kind"]) for b in d["bases"]})
