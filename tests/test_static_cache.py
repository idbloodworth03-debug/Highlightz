"""/static is cached and its text files compressed (site audit, 2026-12-14).

The audit found every /static file sent with no Cache-Control and the
dashboard's compiled script (611 KB) sent uncompressed on every load.
"""

import gzip

from fastapi.testclient import TestClient

from src.dashboard import api, static_files

c = TestClient(api.app)


def test_the_versioned_dashboard_script_is_gzipped_and_kept_a_year():
    r = c.get("/static/dashboard.js?v=abc123", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers["content-encoding"] == "gzip"
    assert r.headers["vary"] == "Accept-Encoding"
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    plain = (api._STATIC_DIR / "dashboard.js").read_bytes()
    assert r.content == plain, "the browser would not get the same script"


def test_a_browser_that_does_not_take_gzip_gets_the_file_as_it_is():
    r = c.get("/static/dashboard.js", headers={"Accept-Encoding": "identity"})
    assert r.status_code == 200 and "content-encoding" not in r.headers
    assert r.headers["cache-control"] == "public, max-age=86400", "an unversioned address must be re-checked"


def test_an_unchanged_file_still_answers_not_modified():
    first = c.get("/static/dashboard.js?v=abc123", headers={"Accept-Encoding": "gzip"})
    again = c.get("/static/dashboard.js?v=abc123",
                  headers={"Accept-Encoding": "gzip", "If-None-Match": first.headers["etag"]})
    assert again.status_code == 304
    assert again.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_pictures_are_cached_but_not_compressed_again():
    r = c.get("/static/logo-mark.png", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200 and "content-encoding" not in r.headers
    assert r.headers["cache-control"] == "public, max-age=86400"


def test_a_missing_file_is_not_cached():
    r = c.get("/static/no-such-file.js")
    assert r.status_code == 404 and "cache-control" not in r.headers


def test_each_file_is_compressed_once_per_version(monkeypatch):
    calls = []
    real = gzip.compress
    monkeypatch.setattr(static_files, "_gz", {})
    monkeypatch.setattr(static_files.gzip, "compress", lambda data, **k: calls.append(1) or real(data, **k))
    for _ in range(3):
        c.get("/static/dashboard.js?v=x", headers={"Accept-Encoding": "gzip"})
    assert len(calls) == 1, "the script was compressed again on every request"
