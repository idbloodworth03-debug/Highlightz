"""/static with caching and compression (site audit, 2026-12-14).

The audit found every file under /static sent with no Cache-Control at all,
and the text ones uncompressed: the dashboard's compiled script, 611 KB, went
over the wire whole on every load (production's nginx compresses HTML only).

  - A file asked for with a version (`?v=`, as the dashboard script is: the
    stamp changes whenever the file does, src/dashboard/bundle.py) is kept for
    a year and never re-checked. Anything else is kept for a day, then
    re-checked against its ETag.
  - Text files (scripts, styles, SVG, JSON) of at least 1 KB are gzipped for a
    browser that accepts it. Each is compressed once per version of the file
    and kept in memory, so the one-vCPU box does not redo it per request.
    Images, fonts and video are already compressed and are left alone.

Same ETag either way, with Vary: Accept-Encoding, so StaticFiles' own
If-None-Match check keeps answering 304 for an unchanged file.
"""

from __future__ import annotations

import gzip
import os
from urllib.parse import parse_qs

from starlette.datastructures import Headers
from starlette.responses import FileResponse, Response
from starlette.staticfiles import StaticFiles

VERSIONED = "public, max-age=31536000, immutable"
UNVERSIONED = "public, max-age=86400"
COMPRESS = {".js", ".mjs", ".css", ".svg", ".json", ".txt", ".xml", ".map"}
MIN_BYTES = 1024

# path -> (mtime, size, gzipped bytes): one entry per file, replaced when it changes.
_gz: dict[str, tuple[float, int, bytes]] = {}


def _gzipped(path: str, st: os.stat_result) -> bytes:
    hit = _gz.get(path)
    if hit and hit[0] == st.st_mtime and hit[1] == st.st_size:
        return hit[2]
    with open(path, "rb") as f:
        data = gzip.compress(f.read(), compresslevel=6, mtime=0)
    _gz[path] = (st.st_mtime, st.st_size, data)
    return data


class CachedStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope) -> Response:
        resp = await super().get_response(path, scope)
        if resp.status_code not in (200, 304):
            return resp
        query = parse_qs((scope.get("query_string") or b"").decode("latin-1"))
        resp.headers["Cache-Control"] = VERSIONED if query.get("v") else UNVERSIONED
        if resp.status_code != 200 or not isinstance(resp, FileResponse) or scope.get("method") != "GET":
            return resp
        file_path = str(resp.path)
        if os.path.splitext(file_path)[1].lower() not in COMPRESS:
            return resp
        if "gzip" not in Headers(scope=scope).get("accept-encoding", "").lower():
            return resp
        st = resp.stat_result if getattr(resp, "stat_result", None) is not None else os.stat(file_path)
        if st.st_size < MIN_BYTES:
            return resp
        body = _gzipped(file_path, st)
        headers = {k: v for k, v in resp.headers.items() if k.lower() not in ("content-length", "accept-ranges")}
        headers["Content-Encoding"] = "gzip"
        headers["Vary"] = "Accept-Encoding"
        return Response(content=body, status_code=200, headers=headers, media_type=resp.media_type)
