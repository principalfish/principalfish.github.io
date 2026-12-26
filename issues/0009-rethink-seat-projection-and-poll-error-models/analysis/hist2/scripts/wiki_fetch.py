"""Fetch the Wikipedia constituency pages for the 1983-boundary seats, in batches.

Usage: python -I wiki_fetch.py <pairs.json> <cache dir>

Writes one JSON file per page (pages/<sha1 of title>.json holding title and
wikitext) and titles.json mapping each seat id to the page title that resolved.
Requests are spaced out and every response is cached.
"""

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://en.wikipedia.org/w/api.php"
UA = "research-script/1.0 (generic data check)"
COMPASS = ["North East", "North West", "South East", "South West", "North", "South", "East", "West", "Mid", "Central"]
SUFFIX = " (UK Parliament constituency)"
SPECIAL = {
    "Ynys Mon / Anglesey": ["Ynys Môn"],
    "Durham, City Of": ["City of Durham"],
    "Chester, City Of": ["City of Chester"],
    "Wrekin, The": ["The Wrekin"],
    "Devon West and Torridge": ["Torridge and West Devon"],
    "Hull East": ["Kingston upon Hull East"],
    "Hull North": ["Kingston upon Hull North"],
    "Hull West": ["Kingston upon Hull West"],
}


def candidates(name):
    out = list(SPECIAL.get(name, []))
    out.append(name)
    if "," in name:
        a, b = [x.strip() for x in name.split(",", 1)]
        out.append(f"{b} {a}")
    for c in COMPASS:
        if name.endswith(" " + c):
            out.append(f"{c} {name[: -len(c) - 1]}")
        m = re.match(rf"^(.+?) {c} and (.+)$", name)
        if m:
            out.append(f"{c} {m.group(1)} and {m.group(2)}")
    seen = []
    for t in out:
        for full in (t + SUFFIX,):
            if full not in seen:
                seen.append(full)
    return seen


def call(params, cache_path):
    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as fh:
            return json.load(fh)
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(API, data=data, headers={"User-Agent": UA})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as err:
            if err.code != 429 or attempt == 5:
                raise
            wait = int(err.headers.get("Retry-After") or 0) or 20 * (attempt + 1)
            print(f"429, waiting {wait}s", flush=True)
            time.sleep(min(wait, 120))
    with open(cache_path, "w", encoding="utf-8") as fh:
        json.dump(body, fh)
    time.sleep(3.0)
    return body


def main():
    doc = json.load(open(sys.argv[1], encoding="utf-8"))
    cache = sys.argv[2]
    os.makedirs(f"{cache}/api", exist_ok=True)
    os.makedirs(f"{cache}/pages", exist_ok=True)
    seats = {sid: s["name"] for sid, s in doc["elections"]["1983"]["seats"].items()}
    for key in ("1992",):
        for sid, s in doc.get("dropped", {}).get(key, {}).items():
            seats.setdefault(sid, s["name"])
    cand = {sid: candidates(name) for sid, name in seats.items()}
    titles = sorted({t for ts in cand.values() for t in ts})
    resolved = {}  # requested title -> final title (or None)
    texts = {}
    n = 15
    for i in range(0, len(titles), n):
        batch = titles[i : i + n]
        cont = {}
        part = 0
        final = {t: t for t in batch}
        while True:
            params = {
                "action": "query",
                "format": "json",
                "redirects": "1",
                "prop": "revisions",
                "rvprop": "content",
                "rvslots": "main",
                "titles": "|".join(batch),
                **cont,
            }
            key = hashlib.sha1(json.dumps([batch, cont], sort_keys=True).encode()).hexdigest()[:16]
            body = call(params, f"{cache}/api/{key}.json")
            q = body.get("query", {})
            for m in q.get("normalized", []) + q.get("redirects", []):
                for t in batch:
                    if final[t] == m["from"]:
                        final[t] = m["to"]
            for page in q.get("pages", {}).values():
                if "missing" in page or "invalid" in page:
                    continue
                revs = page.get("revisions")
                if revs:
                    texts[page["title"]] = revs[0]["slots"]["main"]["*"]
            if "continue" in body:
                cont = body["continue"]
                part += 1
                continue
            break
        for t in batch:
            resolved[t] = final[t]
        print(f"batch {i // n + 1}/{(len(titles) + n - 1) // n}: {len(texts)} pages so far", flush=True)
    for title, text in texts.items():
        h = hashlib.sha1(title.encode()).hexdigest()[:16]
        with open(f"{cache}/pages/{h}.json", "w", encoding="utf-8") as fh:
            json.dump({"title": title, "text": text}, fh)
    out = {}
    for sid, ts in cand.items():
        out[sid] = [resolved[t] for t in ts if resolved.get(t) in texts]
    with open(f"{cache}/titles.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("seats:", len(out), "with a page:", sum(1 for v in out.values() if v), "pages:", len(texts))
    print("no page:", [seats[sid] for sid, v in out.items() if not v])


if __name__ == "__main__":
    main()
