"""Le frontend compilé est servi compressé et, pour les fichiers à nom haché, mis en cache longtemps."""

import gzip

import brotli
from django.http import HttpResponse
from django.test import RequestFactory
from whitenoise.middleware import WhiteNoiseMiddleware


def _middleware(tmp_path, settings):  # type: ignore[no-untyped-def]
    assets = tmp_path / "assets"
    assets.mkdir()
    body = b"console.log('tek');" * 200
    (assets / "index-AbC_12-x.js").write_bytes(body)
    (assets / "index-AbC_12-x.js.gz").write_bytes(gzip.compress(body))
    (assets / "index-AbC_12-x.js.br").write_bytes(brotli.compress(body))
    (tmp_path / "index.html").write_bytes(b"<div id=root></div>")
    settings.WHITENOISE_ROOT = tmp_path
    return WhiteNoiseMiddleware(lambda request: HttpResponse(status=404))


def test_hashed_assets_are_immutable_and_compressed(tmp_path, settings) -> None:  # type: ignore[no-untyped-def]
    mw = _middleware(tmp_path, settings)
    r = mw(RequestFactory().get("/assets/index-AbC_12-x.js", HTTP_ACCEPT_ENCODING="gzip, br"))
    assert r.status_code == 200
    assert r["Content-Encoding"] == "br"
    assert "immutable" in r["Cache-Control"]
    old = mw(RequestFactory().get("/assets/index-AbC_12-x.js", HTTP_ACCEPT_ENCODING="gzip"))
    assert old["Content-Encoding"] == "gzip"  # navigateur sans Brotli


def test_index_html_is_not_cached_forever(tmp_path, settings) -> None:  # type: ignore[no-untyped-def]
    mw = _middleware(tmp_path, settings)
    r = mw(RequestFactory().get("/index.html"))
    assert r.status_code == 200 and "immutable" not in r["Cache-Control"]
