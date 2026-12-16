"""Audit P5 : sous ASGI, les fichiers sont servis par un itérateur asynchrone (plus d'avertissement Django)."""

import io

from asgiref.sync import async_to_sync
from django.http import FileResponse, HttpResponse
from django.test import AsyncRequestFactory, RequestFactory

from shared.interface.middleware import AsyncFileResponseMiddleware

DATA = bytes(range(256)) * 1000  # plusieurs morceaux


def _collect(response: FileResponse) -> bytes:
    async def read() -> bytes:
        return b"".join([c async for c in response.streaming_content])  # type: ignore[union-attr]

    return async_to_sync(read)()


def test_file_is_streamed_asynchronously_under_asgi() -> None:
    mw = AsyncFileResponseMiddleware(lambda r: FileResponse(io.BytesIO(DATA)))
    response = mw(AsyncRequestFactory().get("/assets/app.js"))
    assert isinstance(response, FileResponse) and response.is_async
    assert _collect(response) == DATA


def test_wsgi_and_other_responses_are_untouched() -> None:
    mw = AsyncFileResponseMiddleware(lambda r: FileResponse(io.BytesIO(DATA)))
    assert not mw(RequestFactory().get("/assets/app.js")).is_async
    plain = AsyncFileResponseMiddleware(lambda r: HttpResponse(b"ok"))(AsyncRequestFactory().get("/"))
    assert plain.content == b"ok"
