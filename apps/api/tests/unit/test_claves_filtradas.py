"""Comprobación de contraseñas filtradas (k-anonimato) sin salir a internet."""

import hashlib

import httpx
import pytest

from app.services.cuentas import claves_filtradas

CLAVE = "Clave-de-prueba-123"
SHA1 = hashlib.sha1(CLAVE.encode(), usedforsecurity=False).hexdigest().upper()


_REAL = httpx.AsyncClient


def _cliente(handler: object) -> object:
    def fabrica(**kw: object) -> httpx.AsyncClient:
        return _REAL(transport=httpx.MockTransport(handler), **kw)  # type: ignore[arg-type]

    return fabrica


async def test_solo_envia_el_prefijo_y_detecta_la_filtracion(monkeypatch: pytest.MonkeyPatch) -> None:
    pedidas: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        pedidas.append(req)
        return httpx.Response(200, text=f"0000000000000000000000000000000000A:3\r\n{SHA1[5:]}:42\r\nFFFF:0")

    monkeypatch.setattr(claves_filtradas.httpx, "AsyncClient", _cliente(handler))
    assert await claves_filtradas.veces_filtrada(CLAVE) == 42
    url = str(pedidas[0].url)
    assert url.endswith("/range/" + SHA1[:5]) and SHA1[5:] not in url and CLAVE not in url
    assert pedidas[0].headers["Add-Padding"] == "true"


async def test_no_filtrada_y_relleno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        claves_filtradas.httpx,
        "AsyncClient",
        _cliente(lambda _: httpx.Response(200, text=f"ABC:5\n{SHA1[5:]}:0")),  # sufijo de relleno: 0
    )
    assert await claves_filtradas.veces_filtrada(CLAVE) == 0


async def test_si_el_servicio_falla_se_permite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(claves_filtradas.httpx, "AsyncClient", _cliente(lambda _: httpx.Response(503)))
    assert await claves_filtradas.veces_filtrada(CLAVE) == 0

    def caido(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("sin red")

    monkeypatch.setattr(claves_filtradas.httpx, "AsyncClient", _cliente(caido))
    assert await claves_filtradas.veces_filtrada(CLAVE) == 0
