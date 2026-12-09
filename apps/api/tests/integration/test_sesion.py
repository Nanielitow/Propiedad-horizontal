"""Renovación de la sesión: rotación del refresh token con varias peticiones a la vez."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from redis.asyncio import Redis

from app.api.deps import get_db
from app.api.v1.auth import _grace_key, _issue_tokens
from app.core.config import get_settings
from app.core.security import decode_refresh_token
from app.main import app

pytestmark = pytest.mark.integration


class BaseLenta:
    """Solo responde `db.get(User, id)`, con la latencia de una base remota."""

    def __init__(self) -> None:
        self.usuario = SimpleNamespace(is_active=True, sessions_valid_after=None)
        self.falla = False

    async def get(self, _modelo: Any, _id: uuid.UUID) -> Any:
        await asyncio.sleep(0.1)
        if self.falla:
            raise ConnectionError("base caída")
        return self.usuario


@pytest.fixture
async def sesion() -> AsyncIterator[tuple[httpx.AsyncClient, BaseLenta, Redis]]:
    db = BaseLenta()

    async def _db() -> AsyncIterator[Any]:
        yield db

    app.dependency_overrides[get_db] = _db
    redis = app.state.redis = Redis.from_url(get_settings().redis_url)
    transporte = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with httpx.AsyncClient(transport=transporte, base_url="http://test") as http:
            yield http, db, redis
    finally:
        app.dependency_overrides.clear()
        await redis.aclose()


async def _renovar(http: httpx.AsyncClient, token: str) -> httpx.Response:
    return await http.post("/api/v1/auth/refresh", json={"refresh_token": token})


async def test_renovaciones_simultaneas_no_cierran_la_sesion(sesion: Any) -> None:
    """Al vencer el acceso, la página lanza varias peticiones a la vez con el mismo refresh token."""
    http, _, redis = sesion
    viejo = (await _issue_tokens(redis, uuid.uuid4())).refresh_token
    respuestas = await asyncio.gather(*(_renovar(http, viejo) for _ in range(6)))
    assert [r.status_code for r in respuestas] == [200] * 6
    nuevos = {r.json()["refresh_token"] for r in respuestas}
    assert len(nuevos) == 1 and nuevos != {viejo}  # todas reciben el mismo par, no uno cada una
    assert (await _renovar(http, nuevos.pop())).status_code == 200


async def test_token_rotado_no_sirve_pasada_la_gracia(sesion: Any) -> None:
    http, _, redis = sesion
    viejo = (await _issue_tokens(redis, uuid.uuid4())).refresh_token
    assert (await _renovar(http, viejo)).status_code == 200
    await redis.delete(_grace_key(decode_refresh_token(viejo)[1]))  # como si pasaran los 30 s
    assert (await _renovar(http, viejo)).status_code == 401


async def test_un_fallo_de_la_base_no_consume_el_token(sesion: Any) -> None:
    http, db, redis = sesion
    token = (await _issue_tokens(redis, uuid.uuid4())).refresh_token
    db.falla = True
    assert (await _renovar(http, token)).status_code == 500
    db.falla = False
    assert (await _renovar(http, token)).status_code == 200


async def test_usuario_inactivo_no_renueva(sesion: Any) -> None:
    http, db, redis = sesion
    token = (await _issue_tokens(redis, uuid.uuid4())).refresh_token
    db.usuario.is_active = False
    assert (await _renovar(http, token)).status_code == 401
