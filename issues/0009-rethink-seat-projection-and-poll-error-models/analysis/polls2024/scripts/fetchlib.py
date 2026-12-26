"""Cached, polite HTTP fetch helper. All downloads land in ../dl/."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
DL = ROOT / "dl"
DL.mkdir(exist_ok=True)
INDEX = DL / "_index.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
PLAIN_UA = "poll-tables-fetch/1.0"
_last: dict[str, float] = {}


def _index() -> dict[str, dict]:
    if INDEX.exists():
        return json.loads(INDEX.read_text())
    return {}


def _save(idx: dict[str, dict]) -> None:
    INDEX.write_text(json.dumps(idx, indent=1, sort_keys=True))


def cache_path(url: str) -> Path:
    h = hashlib.sha1(url.encode()).hexdigest()[:16]
    tail = re.sub(r"[^A-Za-z0-9._-]", "_", urlsplit(url).path.rsplit("/", 1)[-1])[-60:]
    return DL / f"{h}_{tail or 'index'}"


def fetch(url: str, *, referer: str | None = None, timeout: int = 60, refresh: bool = False) -> bytes:
    """Return the body of *url*, from cache when present. Raises on HTTP errors.

    A failed fetch is cached too (as an error record) so it is not retried.
    """
    idx = _index()
    rec = idx.get(url)
    p = cache_path(url)
    if rec and not refresh:
        if rec.get("error"):
            raise RuntimeError(f"cached failure: {rec['error']}")
        if p.exists():
            return p.read_bytes()
    host = urlsplit(url).netloc
    wait = 1.2 - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    body = final = ctype = None
    last_err: Exception | None = None
    for ua in (UA, PLAIN_UA):
        headers = {"User-Agent": ua, "Accept": "*/*"}
        if referer:
            headers["Referer"] = referer
        try:
            with urlopen(Request(url, headers=headers), timeout=timeout) as r:
                body = r.read()
                final = r.geturl()
                ctype = r.headers.get("Content-Type", "")
            break
        except HTTPError as e:
            last_err = e
            _last[host] = time.time()
            if e.code not in (403, 406, 429, 503):
                break
            time.sleep(1.5)
        except (URLError, TimeoutError, OSError) as e:
            last_err = e
            _last[host] = time.time()
            time.sleep(1.5)
    if body is None:
        e = last_err
        idx = _index()
        idx[url] = {"error": f"{type(e).__name__}: {e}"}
        _save(idx)
        raise RuntimeError(f"{type(e).__name__}: {e}") from e
    _last[host] = time.time()
    p.write_bytes(body)
    idx = _index()
    idx[url] = {"file": p.name, "final_url": final, "content_type": ctype, "bytes": len(body)}
    _save(idx)
    return body


def info(url: str) -> dict:
    return _index().get(url, {})


def forget_errors(substr: str) -> int:
    """Drop cached failures whose URL contains *substr* so they are retried."""
    idx = _index()
    drop = [u for u, r in idx.items() if substr in u and r.get("error")]
    for u in drop:
        del idx[u]
    _save(idx)
    return len(drop)


def wayback_url(url: str, timestamp: str = "20240715") -> str | None:
    """Return a raw-bytes Wayback Machine URL for *url* closest to *timestamp*, or None."""
    import urllib.parse

    api = "https://archive.org/wayback/available?url=" + urllib.parse.quote(url, safe="") + "&timestamp=" + timestamp
    try:
        data = json.loads(fetch(api))
    except (RuntimeError, ValueError):
        return None
    snap = (data.get("archived_snapshots") or {}).get("closest") or {}
    if not snap.get("available") or str(snap.get("status")) != "200":
        return None
    return f"https://web.archive.org/web/{snap['timestamp']}id_/{url}"
