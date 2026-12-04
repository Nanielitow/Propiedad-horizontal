"""Chequeo de que la base esté al día con las migraciones del código."""

from pathlib import Path

from app.db.migraciones import evaluar, revisiones_del_codigo

CADENA = ("0014", "0013", "0012")


def test_al_dia() -> None:
    assert evaluar("0014", CADENA) == (True, "ok")


def test_atrasada_es_error() -> None:
    al_dia, mensaje = evaluar("0012", CADENA)
    assert not al_dia
    assert "0012" in mensaje and "0014" in mensaje and "alembic upgrade head" in mensaje


def test_sin_migraciones_es_error() -> None:
    al_dia, mensaje = evaluar(None, CADENA)
    assert not al_dia and "sin migraciones" in mensaje


def test_base_adelante_no_es_error() -> None:
    # Mientras se despliega: la API nueva ya migró y la vieja sigue respondiendo
    al_dia, mensaje = evaluar("0015", CADENA)
    assert al_dia and "adelante" in mensaje


def test_revisiones_del_codigo_empiezan_por_la_mas_nueva() -> None:
    cadena = revisiones_del_codigo()
    archivos = sorted(p.name.split("_")[0] for p in Path("alembic/versions").glob("0*.py"))
    assert cadena[0] == archivos[-1]
    assert set(cadena) == set(archivos)
