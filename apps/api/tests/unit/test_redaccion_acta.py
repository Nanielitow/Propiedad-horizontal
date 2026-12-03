"""Borrador del acta: orden por el orden del día, avisos que detecta el código y el prompt."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace

from app.models.enums import TipoAsamblea, TipoPunto
from app.services.asambleas.redaccion import (
    BorradorActa,
    PuntoRedactado,
    _porcentajes,
    aplicar_borrador,
    armar_prompt,
    resultado_oficial,
)

TRANSCRIPCION = (
    "[00:00:05] Presidenta: Se verifica el quórum con el 62% de los coeficientes. La mora bajó del 18 al 11%.\n"
    "[00:12:30] Jorge Rincón, 502: Propongo una cuota de 180.000 pesos.\n"
    "[00:20:00] Presidenta: Se aprueba con el 55 por ciento."
)


def _punto(orden: int, titulo: str, **extra: object) -> SimpleNamespace:
    base = {"id": uuid.uuid4(), "orden": orden, "titulo": titulo, "descripcion": None, "tipo": TipoPunto.INFORMATIVO}
    base |= {"resultado": None, "opciones": [], "aprobado": None}
    return SimpleNamespace(**(base | extra))


def _votacion() -> SimpleNamespace:
    return _punto(
        2,
        "Cuota extraordinaria",
        tipo=TipoPunto.VOTACION,
        opciones=["Sí", "No"],
        resultado={"por_opcion": {"Sí": "55", "No": "7"}},
        aprobado=True,
    )


def test_porcentajes_normalizados() -> None:
    assert _porcentajes("el 62% y 55,00 % y 50 por ciento y 7,5%") == {"62", "55", "50", "7.5"}


def test_resultado_oficial() -> None:
    assert (
        resultado_oficial(_votacion(), Decimal(100)) == "APROBADO (Sí: 55,00 % del conjunto; No: 7,00 % del conjunto)"
    )
    assert resultado_oficial(_punto(1, "Informe"), Decimal(100)) == ""


def test_aplicar_borrador_ordena_y_avisa() -> None:
    quorum, cuota, varios = _punto(1, "Verificación del quórum"), _votacion(), _punto(3, "Informe de gestión")
    b = BorradorActa(
        puntos=[
            PuntoRedactado(
                orden=2, inicio="00:12:30", desarrollo="Se aprobó la cuota con el 55 %.", conclusion="Aprobada."
            ),
            PuntoRedactado(orden=1, inicio="00:00:05", desarrollo="Se verificó el quórum (62 %).", conclusion=""),
            PuntoRedactado(orden=99, inicio="", desarrollo="Punto inventado", conclusion=""),  # se descarta
        ],
        proposiciones="",
        observaciones="",
        avisos=["Verificar el apellido del señor Rincón", "  "],
    )
    # El 3 no viene; en el 1 se cuela una cifra que no está en ninguna parte
    b.puntos[1].conclusion = "Asistió el 80 % de las unidades; la mora bajó del 18 % al 11 %."
    puntos, avisos = aplicar_borrador(b, [quorum, cuota, varios], TRANSCRIPCION, Decimal(100))  # type: ignore[arg-type]

    assert [p["punto_id"] for p in puntos] == [str(quorum.id), str(cuota.id), str(varios.id)]
    assert puntos[0]["inicio_segundos"] == 5 and puntos[1]["inicio_segundos"] == 750
    assert puntos[2] == {"punto_id": str(varios.id), "desarrollo": "", "conclusion": "", "inicio_segundos": None}
    assert avisos[0] == "Verificar el apellido del señor Rincón"
    assert any("Punto 3" in a and "no se encontró" in a for a in avisos)
    assert any("Punto 1" in a and "80 %" in a and "18" not in a for a in avisos)  # el 18 sí se dijo en el audio
    assert not any("Punto 2" in a for a in avisos)  # 55 % está en la grabación y en el resultado oficial


def test_no_repite_el_aviso_que_ya_dio_la_ia() -> None:
    b = BorradorActa(puntos=[], proposiciones="", observaciones="", avisos=["El punto 1 no se trató en la grabación."])
    _, avisos = aplicar_borrador(b, [_punto(1, "Quórum"), _punto(10, "Varios")], TRANSCRIPCION, Decimal(100))  # type: ignore[list-item]
    assert avisos[0] == "El punto 1 no se trató en la grabación."
    assert (
        sum("unto 1 " in a or "unto 1 (" in a for a in avisos) == 1
    )  # el 1 no se repite (y "punto 10" no lo confunde)
    assert any(a.startswith("Punto 10 (Varios)") for a in avisos)


def test_prompt_lleva_orden_del_dia_resultado_y_transcripcion() -> None:
    a = SimpleNamespace(
        coeficiente_total=Decimal(100),
        abierta_at=datetime(2027, 3, 14, 19, 0, tzinfo=UTC),
        fecha_hora=datetime(2027, 3, 14, 19, 0, tzinfo=UTC),
        tipo=TipoAsamblea.ORDINARIA,
        presidente="Marta Gómez",
        secretario=None,
    )
    prompt = armar_prompt(a, "Conjunto Los Pinos", [_punto(1, "Verificación del quórum"), _votacion()], TRANSCRIPCION)  # type: ignore[arg-type]
    assert "1. Verificación del quórum" in prompt
    assert "RESULTADO OFICIAL" in prompt and "APROBADO" in prompt
    assert "Presidente: Marta Gómez. Secretario: sin registrar." in prompt
    assert prompt.endswith(TRANSCRIPCION)
