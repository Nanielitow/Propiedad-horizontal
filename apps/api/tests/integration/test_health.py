"""El chequeo de salud incluye las migraciones: con la base atrasada, la API no está lista."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


def test_ready_con_migraciones_al_dia() -> None:
    with TestClient(app) as client:
        r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["migraciones"] == "ok"


def test_ready_falla_si_la_base_quedo_atras() -> None:
    with (
        patch("app.main.evaluar", return_value=(False, "atrasada: la base está en 0012")),
        TestClient(app) as client,
    ):
        r = client.get("/health/ready")
    assert r.status_code == 503
    assert r.json()["migraciones"].startswith("atrasada")
