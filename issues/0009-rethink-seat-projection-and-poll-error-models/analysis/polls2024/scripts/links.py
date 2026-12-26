"""List candidate data-table links on a cached page."""
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetchlib  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402

PAT = re.compile(r"\.xlsx?(\?|$)|\.pdf(\?|$)|docs\.google\.com/spreadsheets|hubspotusercontent|/hubfs/|data.?tables|\btables\b", re.I)


def table_links(url: str) -> list[tuple[str, str]]:
    html = fetchlib.fetch(url).decode("utf-8", "replace")
    base = fetchlib.info(url).get("final_url", url)
    soup = BeautifulSoup(html, "lxml")
    out = []
    seen = set()
    for a in soup.select("a[href]"):
        href = urljoin(base, a["href"].strip())
        text = " ".join(a.get_text(" ").split())
        if (PAT.search(href) or PAT.search(text)) and href not in seen:
            seen.add(href)
            out.append((href, text[:80]))
    return out


if __name__ == "__main__":
    for u in sys.argv[1:]:
        try:
            print("##", u[:110], "->", fetchlib.info(u).get("final_url", "")[:110] if fetchlib.info(u) else "")
            for href, text in table_links(u):
                print("   ", href[:200], "|", text)
        except Exception as e:  # noqa: BLE001
            print("   FAIL", type(e).__name__, str(e)[:200])
