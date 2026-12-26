"""Glue for calling the repo's pure poll parsers with cached, polite downloads.

- Every importer module's ``urlopen`` is replaced by a shim over fetchlib.fetch,
  so all downloads are cached in ../dl/ and sent with a generic User-Agent.
- ``core.db.Database`` is made un-constructible, so no code path reached from
  here can open the database through the repo's ORM.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path
from urllib.request import Request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetchlib  # noqa: E402

import core.db  # noqa: E402


def _no_db(self, *a, **k):  # noqa: ANN001
    raise RuntimeError("database access is disabled in this scratch script")


core.db.Database.__init__ = _no_db  # type: ignore[method-assign]

from importers.polls.westminster.registry import IMPORTERS  # noqa: E402


class _Resp(io.BytesIO):
    def __init__(self, url: str, body: bytes, final: str | None = None) -> None:
        super().__init__(body)
        meta = fetchlib.info(url)
        self._url = final or meta.get("final_url", url)
        self.headers = {"Content-Type": meta.get("content_type", "")}
        self.status = 200
        self.length = 0

    def geturl(self) -> str:
        return self._url

    def info(self):  # noqa: ANN201
        return self.headers

    def getheader(self, name: str, default=None):  # noqa: ANN001, ANN201
        return self.headers.get(name, default)


SERVED_FROM: dict[str, str] = {}  # requested URL -> Wayback URL actually used
FETCHED: list[str] = []  # every URL requested through the shim, in order
_FILE_EXT = (".xlsx", ".xls", ".pdf")


def _is_file_url(url: str) -> bool:
    return url.split("#")[0].split("?")[0].lower().endswith(_FILE_EXT)


def _is_file_body(body: bytes) -> bool:
    return body.startswith((b"PK", b"%PDF", b"\xd0\xcf\x11\xe0"))


def get(url: str, *, referer: str | None = None, timeout: int = 60) -> tuple[bytes, str]:
    """Fetch *url* (cached); fall back to a Wayback copy when the live copy is
    gone (HTTP error) or, for a file URL, is not a workbook/PDF any more.

    Returns (body, url actually served).
    """
    FETCHED.append(url)
    body: bytes | None = None
    err: Exception | None = None
    try:
        body = fetchlib.fetch(url, referer=referer, timeout=timeout)
    except RuntimeError as e:
        err = e
    bad_file = _is_file_url(url) and body is not None and not _is_file_body(body)
    if (body is None or bad_file) and "web.archive.org" not in url and "archive.org/wayback" not in url:
        wb = fetchlib.wayback_url(url.split("#")[0])
        if wb:
            try:
                alt = fetchlib.fetch(wb, timeout=max(timeout, 90))
            except RuntimeError:
                alt = None
            if alt is not None and (not _is_file_url(url) or _is_file_body(alt)):
                SERVED_FROM[url] = wb
                return alt, wb
    if body is None:
        raise err  # type: ignore[misc]
    return body, url


def cached_urlopen(req, timeout: int = 60, **_k):  # noqa: ANN001, ANN201
    url = req.full_url if isinstance(req, Request) else str(req)
    referer = req.get_header("Referer") if isinstance(req, Request) else None
    try:
        body, served = get(url, referer=referer, timeout=timeout)
    except RuntimeError as e:
        # Importers catch URLError/HTTPError/OSError around urlopen.
        from urllib.error import URLError

        raise URLError(str(e)) from e
    return _Resp(url, body, final=url if served != url else None)


for _meta in IMPORTERS.values():
    _mod = _meta["module"]
    if hasattr(_mod, "urlopen"):
        _mod.urlopen = cached_urlopen

MODULES = {k: v["module"] for k, v in IMPORTERS.items()}

import logging  # noqa: E402

logging.getLogger("pypdf").setLevel(logging.CRITICAL)
