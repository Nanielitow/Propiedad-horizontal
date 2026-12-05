from typing import Any

from app.core.rate_limit import Limit, hit


class FakeRedis:
    def __init__(self, fail: bool = False) -> None:
        self.data: dict[str, int] = {}
        self.ttl: dict[str, int] = {}
        self.fail = fail

    async def incr(self, name: str) -> int:
        if self.fail:
            raise ConnectionError("redis caído")
        self.data[name] = self.data.get(name, 0) + 1
        return self.data[name]

    async def expire(self, name: str, time: int) -> Any:
        self.ttl[name] = time


LIMIT = Limit("test", 3, 60, "x")


async def test_permite_hasta_el_limite_y_luego_bloquea() -> None:
    redis = FakeRedis()
    results = [await hit(redis, LIMIT, "u1", now=1000.0) for _ in range(4)]
    assert results[:3] == [None, None, None]
    assert results[3] == 20  # 1000 % 60 = 40 -> faltan 20 s para la nueva ventana


async def test_cada_sujeto_tiene_su_propio_contador() -> None:
    redis = FakeRedis()
    for _ in range(3):
        await hit(redis, LIMIT, "u1", now=1000.0)
    assert await hit(redis, LIMIT, "u2", now=1000.0) is None


async def test_la_ventana_siguiente_reinicia_el_contador() -> None:
    redis = FakeRedis()
    for _ in range(4):
        await hit(redis, LIMIT, "u1", now=1000.0)
    assert await hit(redis, LIMIT, "u1", now=1021.0) is None  # nueva ventana (1020-1079)


async def test_expira_la_clave_solo_al_crearla() -> None:
    redis = FakeRedis()
    await hit(redis, LIMIT, "u1", now=1000.0)
    await hit(redis, LIMIT, "u1", now=1000.0)
    assert list(redis.ttl.values()) == [60]


async def test_si_redis_falla_se_permite_la_peticion() -> None:
    assert await hit(FakeRedis(fail=True), LIMIT, "u1") is None


# --- IP del visitante (X-Forwarded-For) ---------------------------------------------------------

from app.core.rate_limit import ip_desde_forwarded  # noqa: E402


def test_ip_sin_cabecera() -> None:
    assert ip_desde_forwarded(None) is None
    assert ip_desde_forwarded("") is None


def test_ip_directa_del_proxy() -> None:
    assert ip_desde_forwarded("190.85.10.4") == "190.85.10.4"


def test_ignora_lo_que_escribe_el_atacante_a_la_izquierda() -> None:
    # El atacante manda «X-Forwarded-For: 8.8.8.8»; Railway añade su IP real a la derecha
    assert ip_desde_forwarded("8.8.8.8, 190.85.10.4") == "190.85.10.4"
    assert ip_desde_forwarded("basura, 1.1.1.1, 190.85.10.4") == "190.85.10.4"


def test_salta_cloudflare_y_la_red_interna() -> None:
    # visitante -> Cloudflare (añade la IP del visitante) -> Railway (añade la de Cloudflare) -> red privada
    assert ip_desde_forwarded("8.8.8.8, 190.85.10.4, 172.70.1.2") == "190.85.10.4"
    assert ip_desde_forwarded("190.85.10.4, 2606:4700::1, 10.0.0.5") == "190.85.10.4"
    assert ip_desde_forwarded("2800:e2:1::7, 100.64.0.3") == "2800:e2:1::7"


def test_solo_intermediarios_no_devuelve_ip() -> None:
    assert ip_desde_forwarded("10.0.0.5, 172.70.1.2") is None
